"""Compare an approved scope with delivery evidence. Python 3.9+."""
import json
from pathlib import Path
import sys

IMAGE = set(".jpg .jpeg .png .webp .exr".split())
VIDEO = set(".mp4 .webm .mov .mkv .avi".split())
AUDIO = set(".wav .ogg .flac .mp3 .m4a".split())
LOG = set(".log .md .json .txt .csv .html".split())
VISUAL = IMAGE | VIDEO
RULES = {
    "model": [VISUAL, LOG], "animation": [VIDEO], "audio": [AUDIO, VIDEO | LOG],
    "ui": [VISUAL, LOG | VIDEO], "interaction": [VISUAL, LOG | VIDEO],
    "rendering": [VISUAL], "persistence": [LOG | VIDEO], "performance": [LOG],
    "general": []
}
DONE = "已完成并验证"
STATES = (DONE, "已实现待验证", "部分完成", "未完成", "存在阻碍")


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("重复编号")
    return obj


def read(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError("需要 JSON 对象")
    return data


def valid_text(s):
    return isinstance(s, str) and bool(s.strip())


def row(*fields):
    print("| " + " | ".join(s.replace("|", r"\|").replace("\n", " ") for s in fields) + " |")


def main():
    if len(sys.argv) != 3:
        raise ValueError("python check_evidence.py scope.json results.json")
    scope_file, results_file = map(Path, sys.argv[1:])
    scope, results = read(scope_file), read(results_file)
    if not scope or results.keys() - scope.keys():
        raise ValueError("清单为空或出现未约定的编号")
    row("编号", "要求", "状态", "形态", "独审", "证据", "结果及缺口")
    row(*(["---"] * 7))
    passed = True
    for key, spec in scope.items():
        if not valid_text(key) or not isinstance(spec, list) or len(spec) not in (2, 3) or not all(map(valid_text, spec)):
            raise ValueError(f"无效的要求 {key}")
        kind, title = spec[:2]
        target = spec[2] if len(spec) == 3 else "正式"
        if target not in ("正式", "原型"):
            raise ValueError(f"{key} 目标形态无效")
        item = results.get(key, ["未完成", [], "缺少验收记录", "缺失", "待复审"])
        if kind not in RULES or not isinstance(item, list) or len(item) != 5:
            raise ValueError(f"{key} 类别或结果无效")
        state, files, note, form, review = item
        if form not in ("正式", "原型", "缺失") or review not in ("通过", "不通过", "待复审", "不可用"):
            raise ValueError(f"{key} 交付形态或独审结论无效")
        if state not in STATES or not valid_text(note) or not isinstance(files, list) or not all(map(valid_text, files)):
            raise ValueError(f"{key} 状态、文件或说明无效")
        formats = set()
        gaps = []
        for name in files:
            path = results_file.parent / name
            if not path.is_file() or not path.stat().st_size:
                gaps.append("文件缺失或为空 " + name)
            else:
                formats.add(path.suffix.lower())
        if state == DONE and (not formats or any(not formats & group for group in RULES[kind])):
            gaps.append("缺少对应类型的实测证据")
        if state == DONE and (form != target or review != "通过"):
            gaps.append("交付形态与约定不符或独审未通过")
            if form == "缺失" or review == "不通过":
                state = "未完成"
            elif form == "原型":
                state = "部分完成"
        if gaps:
            if state == DONE:
                state = "已实现待验证"
            note += "。 " + "，".join(gaps)
        passed &= state == DONE
        row(key, title, state, form, review, "、".join(files) or "—", note)
    return 0 if passed else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as exc:
        print(exc, file=sys.stderr)
        sys.exit(2)
