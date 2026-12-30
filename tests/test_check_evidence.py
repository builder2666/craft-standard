"""Tests for scripts/check_evidence.py. Run: python -m unittest discover tests"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check_evidence.py"
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 32
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
GLB = b"glTF" + b"\x02\x00\x00\x00" + b"\x00" * 32


class CheckEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_check(self, scope, results, files=(), extra=()):
        for name, content in files:
            path = self.dir / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        (self.dir / "scope.json").write_text(json.dumps(scope, ensure_ascii=False), encoding="utf-8")
        (self.dir / "results.json").write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(self.dir / "scope.json"),
             str(self.dir / "results.json"), *extra],
            capture_output=True, text=True, encoding="utf-8",
        )

    def test_no_review_required_can_complete(self):
        r = self.run_check(
            {"version": 2, "items": {"A": {"kind": "general", "title": "小改动"}}},
            {"version": 2, "items": {"A": {
                "state": "已完成并验证", "evidence": ["e.txt"], "note": "已实测",
                "form": "正式", "review": "不需要"}}},
            [("e.txt", b"ok")],
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("未独审", r.stdout)

    def test_review_required_blocks_completion(self):
        r = self.run_check(
            {"A": ["general", "高风险项", "正式", True]},
            {"A": ["已完成并验证", ["e.txt"], "已实测", "正式", "待复审"]},
            [("e.txt", b"ok")],
        )
        self.assertEqual(r.returncode, 1)
        self.assertIn("已实现待验证", r.stdout)

    def test_fake_mp4_rejected(self):
        r = self.run_check(
            {"A": ["animation", "飞入"]},
            {"A": ["已完成并验证", ["capture.mp4"], "已回看", "正式", "通过"]},
            [("capture.mp4", b"not a video")],
        )
        self.assertEqual(r.returncode, 1)
        self.assertIn("文件头与扩展名不符", r.stdout)

    def test_stale_evidence_flagged_with_since(self):
        r = self.run_check(
            {"A": ["animation", "飞入"]},
            {"A": ["已完成并验证", ["capture.mp4"], "已回看", "正式", "通过"]},
            [("capture.mp4", MP4)],
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        os.utime(self.dir / "capture.mp4", (946684800, 946684800))  # 2000-01-01
        r = self.run_check(
            {"A": ["animation", "飞入"]},
            {"A": ["已完成并验证", ["capture.mp4"], "已回看", "正式", "通过"]},
            extra=("--since", "2026-12-17T12:00:00+08:00"),
        )
        self.assertEqual(r.returncode, 1)
        self.assertIn("早于任务开始时间", r.stdout)

    def test_model_file_counts(self):
        r = self.run_check(
            {"A": ["model", "角色模型"]},
            {"A": ["已完成并验证", ["hero.glb", "front.png"], "已检查", "正式", "通过"]},
            [("hero.glb", GLB), ("front.png", PNG)],
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_code_needs_test_log_not_source(self):
        r = self.run_check(
            {"A": ["code", "修 Bug"]},
            {"A": ["已完成并验证", ["main.py"], "改好了", "正式", "通过"]},
            [("main.py", b"print(1)")],
        )
        self.assertEqual(r.returncode, 1)

    def test_invalid_row_prints_no_partial_table(self):
        r = self.run_check(
            {"A": ["general", "第一项"], "B": ["bogus", "第二项"]},
            {"A": ["已完成并验证", ["e.txt"], "ok", "正式", "通过"]},
            [("e.txt", b"ok")],
        )
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stdout, "")

    def test_cr_and_pipe_escaped(self):
        r = self.run_check(
            {"A": ["general", "标题"]},
            {"A": ["已完成并验证", ["e.txt"], "第一行\r第二行 | 管道", "正式", "通过"]},
            [("e.txt", b"ok")],
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(r.stdout.strip().splitlines()), 3)

    def test_sha256_mismatch(self):
        digest = hashlib.sha256(b"real").hexdigest()
        r = self.run_check(
            {"version": 2, "items": {"A": {"kind": "general", "title": "交付"}}},
            {"version": 2, "items": {"A": {
                "state": "已完成并验证",
                "evidence": [{"path": "e.txt", "sha256": digest}],
                "note": "已核对", "form": "正式", "review": "通过"}}},
            [("e.txt", b"swapped")],
        )
        self.assertEqual(r.returncode, 1)
        self.assertIn("哈希不一致", r.stdout)

    def test_prototype_marked(self):
        r = self.run_check(
            {"A": ["general", "原型验证", "原型"]},
            {"A": ["已完成并验证", ["e.txt"], "方向成立", "原型", "通过"]},
            [("e.txt", b"ok")],
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("已完成并验证（原型）", r.stdout)


if __name__ == "__main__":
    unittest.main()
