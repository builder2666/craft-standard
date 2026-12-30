"""Compare an approved scope with delivery evidence. Python 3.9+.

Supports the v2 object schema and the legacy positional-array schema.
The script checks consistency (existence, type, file header, freshness,
hash); it cannot prove content is genuine or judge quality.
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

IMAGE = set(".jpg .jpeg .png .webp .gif .exr .bmp .tif .tiff".split())
VIDEO = set(".mp4 .webm .mov .mkv .avi .m4v".split())
AUDIO = set(".wav .ogg .flac .mp3 .m4a .aac .opus".split())
LOG = set(".log .md .json .txt .csv .html .xml".split())
MODEL = set(".glb .gltf .fbx .obj .blend .stl .dae .3ds .max .ma .mb .usd .usdz .ply".split())
DOCUMENT = set(".pdf .docx .pptx .xlsx .odt .ods .odp .md .html .txt .rtf .epub".split())
DATA = set(".csv .json .xlsx .parquet .db .sqlite .sqlite3 .tsv .xml".split())
VISUAL = IMAGE | VIDEO
RULES = {
    "model": [VISUAL, MODEL | LOG],
    "animation": [VIDEO],
    "audio": [AUDIO, VIDEO | LOG],
    "ui": [VISUAL, LOG | VIDEO],
    "interaction": [VISUAL, LOG | VIDEO],
    "rendering": [VISUAL],
    "persistence": [LOG | VIDEO],
    "performance": [LOG],
    "code": [LOG],
    "document": [DOCUMENT],
    "data": [DATA | LOG],
    "general": [],
}
DONE = "已完成并验证"
STATES = (DONE, "已实现待验证", "部分完成", "未完成", "存在阻碍")
REVIEWS = ("通过", "不通过", "待复审", "不可用", "不需要")
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


class InputError(ValueError):
    pass


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise InputError("JSON 中有重复键")
    return obj


def read(path, label):
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise InputError(f"{label} 读取失败：{exc}") from exc
    try:
        data = json.loads(text, object_pairs_hook=unique)
    except (json.JSONDecodeError, InputError) as exc:
        raise InputError(f"{label} 不是有效 JSON：{exc}") from exc
    if not isinstance(data, dict):
        raise InputError(f"{label} 需要 JSON 对象")
    return data


def unwrap(data, label):
    """Return the items dict for v2 ({version, items}) or legacy flat dicts."""
    if "items" in data or "version" in data:
        unknown = set(data) - {"version", "items"}
        if unknown:
            raise InputError(f"{label} 有未知字段：{sorted(unknown)}")
        if data.get("version") != 2 or not isinstance(data.get("items"), dict):
            raise InputError(f"{label} 需要 version=2 且 items 为对象")
        return data["items"]
    return data


def valid_text(s):
    return isinstance(s, str) and bool(s.strip())


def parse_review_required(value, key):
    if isinstance(value, bool):
        return value
    if value in ("需要独审", "需要"):
        return True
    if value in ("不需要独审", "不需要"):
        return False
    raise InputError(f"{key} review_required 无效")


def normalize_scope(raw):
    scope = {}
    for key, spec in raw.items():
        if not valid_text(key):
            raise InputError("编号不能为空")
        if isinstance(spec, dict):
            unknown = set(spec) - {"kind", "title", "target", "review_required"}
            if unknown:
                raise InputError(f"{key} 有未知字段：{sorted(unknown)}")
            kind, title = spec.get("kind"), spec.get("title")
            target = spec.get("target", "正式")
            review_required = parse_review_required(spec.get("review_required", False), key)
        elif isinstance(spec, list) and len(spec) in (2, 3, 4):
            kind, title = spec[:2]
            target = spec[2] if len(spec) >= 3 else "正式"
            review_required = parse_review_required(spec[3], key) if len(spec) == 4 else False
        else:
            raise InputError(f"{key} 要求格式无效")
        if kind not in RULES or not valid_text(title):
            raise InputError(f"{key} 类别或标题无效")
        if target not in ("正式", "原型"):
            raise InputError(f"{key} 目标形态无效")
        scope[key] = {
            "kind": kind, "title": title, "target": target,
            "review_required": review_required,
        }
    if not scope:
        raise InputError("清单为空")
    return scope


def normalize_evidence(value, key):
    if not isinstance(value, list):
        raise InputError(f"{key} 证据需要列表")
    items = []
    for entry in value:
        if valid_text(entry):
            items.append({"path": entry, "sha256": None})
        elif isinstance(entry, dict):
            unknown = set(entry) - {"path", "sha256"}
            if unknown or not valid_text(entry.get("path")):
                raise InputError(f"{key} 证据条目无效")
            sha = entry.get("sha256")
            if sha is not None and not (isinstance(sha, str) and SHA256_RE.match(sha)):
                raise InputError(f"{key} sha256 格式无效")
            items.append({"path": entry["path"], "sha256": sha.lower() if sha else None})
        else:
            raise InputError(f"{key} 证据条目无效")
    return items


def normalize_results(raw, scope):
    extra = set(raw) - set(scope)
    if extra:
        raise InputError(f"出现未约定的编号：{sorted(extra)}")
    results = {}
    for key, item in raw.items():
        if isinstance(item, dict):
            unknown = set(item) - {"state", "evidence", "note", "form", "review"}
            if unknown:
                raise InputError(f"{key} 有未知字段：{sorted(unknown)}")
            state = item.get("state")
            evidence = normalize_evidence(item.get("evidence", []), key)
            note = item.get("note")
            form = item.get("form", "缺失")
            review = item.get("review", "待复审")
        elif isinstance(item, list) and len(item) == 5:
            state, files, note, form, review = item
            evidence = normalize_evidence(files, key)
        else:
            raise InputError(f"{key} 结果格式无效")
        if state not in STATES or not valid_text(note):
            raise InputError(f"{key} 状态或说明无效")
        if form not in ("正式", "原型", "缺失") or review not in REVIEWS:
            raise InputError(f"{key} 交付形态或独审结论无效")
        results[key] = {
            "state": state, "evidence": evidence, "note": note,
            "form": form, "review": review,
        }
    return results


def sniff(path, suffix):
    """True/False when the header clearly matches/mismatches, else None."""
    try:
        with path.open("rb") as fh:
            head = fh.read(128)
    except OSError:
        return False
    if suffix == ".png":
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if suffix in (".jpg", ".jpeg"):
        return head.startswith(b"\xff\xd8\xff")
    if suffix == ".gif":
        return head.startswith((b"GIF87a", b"GIF89a"))
    if suffix == ".webp":
        return head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    if suffix == ".bmp":
        return head.startswith(b"BM")
    if suffix == ".exr":
        return head.startswith(b"\x76\x2f\x31\x01")
    if suffix == ".pdf":
        return head.startswith(b"%PDF-")
    if suffix in (".docx", ".pptx", ".xlsx", ".odt", ".ods", ".odp", ".epub", ".usdz"):
        return head.startswith(b"PK\x03\x04")
    if suffix == ".glb":
        return head.startswith(b"glTF")
    if suffix == ".blend":
        return head.startswith(b"BLENDER")
    if suffix == ".wav":
        return head[:4] == b"RIFF" and head[8:12] == b"WAVE"
    if suffix == ".avi":
        return head[:4] == b"RIFF" and head[8:12] == b"AVI "
    if suffix == ".flac":
        return head.startswith(b"fLaC")
    if suffix in (".ogg", ".opus"):
        return head.startswith(b"OggS")
    if suffix == ".mp3":
        return head.startswith(b"ID3") or (len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0)
    if suffix in (".mp4", ".mov", ".m4v", ".m4a"):
        return len(head) >= 12 and head[4:8] == b"ftyp"
    if suffix in (".webm", ".mkv"):
        return head.startswith(b"\x1a\x45\xdf\xa3")
    if suffix in (".db", ".sqlite", ".sqlite3"):
        return head.startswith(b"SQLite format 3\x00")
    if suffix == ".parquet":
        return head.startswith(b"PAR1")
    text = head.decode("utf-8", errors="ignore").lstrip("\ufeff \t\r\n")
    if suffix == ".gltf":
        return text.startswith("{")
    if suffix == ".fbx":
        return head.startswith(b"Kaydara FBX Binary") or text.startswith("; FBX")
    if suffix == ".obj":
        return any(
            line.startswith(("v ", "vn ", "vt ", "f ", "o ", "g ", "mtllib ", "#"))
            for line in text.splitlines()
        )
    if suffix == ".stl":
        return text.startswith("solid") or None
    return None


def sha256_of(path):
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_evidence(item, base_dir, since_epoch):
    formats = set()
    gaps = []
    seen = set()
    for entry in item["evidence"]:
        name = entry["path"]
        path = base_dir / name  # absolute names stay absolute
        try:
            resolved = str(path.resolve())
        except OSError:
            resolved = str(path)
        if resolved in seen:
            gaps.append("证据重复 " + name)
            continue
        seen.add(resolved)
        try:
            stat = path.stat()
            usable = path.is_file() and stat.st_size > 0
        except OSError:
            usable = False
        if not usable:
            gaps.append("文件缺失或为空 " + name)
            continue
        if since_epoch is not None and stat.st_mtime < since_epoch - 2:
            gaps.append("证据早于任务开始时间 " + name)
        if entry["sha256"] and sha256_of(path) != entry["sha256"]:
            gaps.append("哈希不一致 " + name)
            continue
        suffix = path.suffix.lower()
        if sniff(path, suffix) is False:
            gaps.append("文件头与扩展名不符 " + name)
            continue
        formats.add(suffix)
    return formats, gaps


def escape(field):
    return (
        str(field)
        .replace("\r", " ")
        .replace("\n", " ")
        .replace("|", r"\|")
    )


def parse_since(value):
    if value is None:
        return None
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise InputError(f"--since 不是有效 ISO 时间：{value}") from exc
    if moment.tzinfo is None:
        moment = moment.astimezone()
    return moment.timestamp()


def main(argv=None):
    parser = argparse.ArgumentParser(description="对照范围清单检查交付证据")
    parser.add_argument("scope", type=Path)
    parser.add_argument("results", type=Path)
    parser.add_argument("--since", help="任务开始时间（ISO 8601），证据须不早于此时")
    args = parser.parse_args(argv)
    since_epoch = parse_since(args.since)

    scope = normalize_scope(unwrap(read(args.scope, "scope.json"), "scope.json"))
    results = normalize_results(
        unwrap(read(args.results, "results.json"), "results.json"), scope
    )

    rows = []
    passed = True
    for key, spec in scope.items():
        item = results.get(key, {
            "state": "未完成", "evidence": [], "note": "缺少验收记录",
            "form": "缺失", "review": "待复审",
        })
        state, form, review, note = item["state"], item["form"], item["review"], item["note"]
        formats, gaps = check_evidence(item, args.results.parent, since_epoch)

        if state in (DONE, "已实现待验证") and (
            not formats or any(not formats & group for group in RULES[spec["kind"]])
        ):
            gaps.append("缺少对应类型的实测证据")

        if state == DONE:
            if form != spec["target"]:
                gaps.append("交付形态与约定不符")
                if form == "缺失":
                    state = "未完成"
                elif form == "原型":
                    state = "部分完成"
            if review == "不通过":
                gaps.append("独立审查不通过")
                state = "未完成"
            elif spec["review_required"] and review != "通过":
                gaps.append("需要独立审查但尚未通过")
            if gaps and state == DONE:
                state = "已实现待验证"

        gaps = list(dict.fromkeys(gaps))
        if gaps:
            separator = " " if note.rstrip().endswith(("。", ".", "！", "!", "？", "?", "；", ";")) else "。 "
            note = note.rstrip() + separator + "，".join(gaps)

        display_state = state
        if state == DONE:
            marks = []
            if spec["target"] == "原型":
                marks.append("原型")
            if review != "通过":
                marks.append("未独审")
            if marks:
                display_state = f"{state}（{'，'.join(marks)}）"
        display_review = review
        if not spec["review_required"] and review not in ("通过", "不通过"):
            display_review = "不需要"

        passed = passed and state == DONE
        rows.append([
            key, spec["title"], display_state, form, display_review,
            "、".join(e["path"] for e in item["evidence"]) or "—", note,
        ])

    # Validate and compute everything before printing, so an input error
    # never leaves a partial table on stdout.
    print("| " + " | ".join(map(escape, ["编号", "要求", "状态", "形态", "独审", "证据", "结果及缺口"])) + " |")
    print("| " + " | ".join(["---"] * 7) + " |")
    for row in rows:
        print("| " + " | ".join(map(escape, row)) + " |")
    return 0 if passed else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        sys.exit(main())
    except InputError as exc:
        print(exc, file=sys.stderr)
        sys.exit(2)
