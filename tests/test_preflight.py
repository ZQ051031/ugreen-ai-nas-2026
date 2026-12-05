import errno
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import preflight


REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / "skill" / "media-handoff-preflight"


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.source = self.base / "source"
        self.delivery = self.base / "delivery"
        self.source.mkdir()
        self.delivery.mkdir()

    def put(self, root, path, data):
        file = root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        return file

    def compare(self):
        return preflight.compare(str(self.source), str(self.delivery))

    def run_cli(self, fmt):
        return subprocess.run([sys.executable, str(REPO / "preflight.py"),
                               str(self.source), str(self.delivery), "--format", fmt],
                              capture_output=True, text=True, check=False)

    def test_real_files_cover_five_states_and_cjk(self):
        same = "素材/空文件.txt"
        for root in (self.source, self.delivery):
            self.put(root, same, b"")
        self.put(self.source, "only-source/audio.wav", b"original")
        self.put(self.delivery, "only-delivery/audio.wav", b"original")
        self.put(self.source, "same-size.mov", b"abc")
        self.put(self.delivery, "same-size.mov", b"abd")
        self.put(self.source, "wrong-size.srt", b"abc")
        self.put(self.delivery, "wrong-size.srt", b"abcd")
        result = self.compare()
        self.assertEqual(result["outcome"], "differences")
        self.assertEqual(result["counts"], dict.fromkeys(preflight.STATUSES, 1) | {"unverified": 0})
        entries = {entry["path"]: entry for entry in result["entries"]}
        self.assertEqual(list(entries), sorted(entries))
        self.assertEqual(entries["only-source/audio.wav"]["status"], "missing")
        self.assertEqual(entries["only-delivery/audio.wav"]["status"], "extra")
        self.assertEqual(entries["same-size.mov"]["status"], "hash-mismatch")
        self.assertEqual(entries["wrong-size.srt"]["status"], "size-mismatch")
        self.assertIsNone(entries["wrong-size.srt"]["delivery"]["sha256"])
        self.assertEqual(entries[same]["source"], {"bytes": 0, "sha256": hashlib.sha256(b"").hexdigest()})
        self.assertEqual(entries[same]["status"], "verified")
        cli = self.run_cli("both")
        markdown, payload = cli.stdout.split("```json\n")
        self.assertEqual(markdown, preflight.markdown(result) + "\n")
        self.assertEqual(json.loads(payload.removesuffix("```\n")), result)
        self.assertEqual(cli.returncode, 1)
        self.assertEqual(self.run_cli("json").returncode, 1)

    def test_two_empty_trees_pass(self):
        (self.source / "empty-directory").mkdir()
        cli = self.run_cli("json")
        self.assertEqual(cli.returncode, 0)
        result = json.loads(cli.stdout)
        self.assertEqual(result["outcome"], "pass")
        self.assertEqual(result["entries"], [])
        self.assertEqual(result["counts"], dict.fromkeys(preflight.STATUSES, 0))

    def test_symlink_and_special_file_are_not_followed(self):
        outside = self.base / "outside"
        outside.mkdir()
        self.put(outside, "leaf", b"externally scoped")
        (self.delivery / "link").symlink_to(outside, target_is_directory=True)
        (self.delivery / "dangling").symlink_to(self.base / "absent")
        os.mkfifo(self.source / "pipe")
        self.put(self.source, "link/leaf", b"externally scoped")
        result = self.compare()
        self.assertEqual(result["outcome"], "incomplete")
        self.assertEqual({entry["path"]: entry["status"] for entry in result["entries"]},
                         dict.fromkeys(("dangling", "link", "link/leaf", "pipe"), "unverified"))
        self.assertEqual({item["code"] for item in result["issues"]}, {"symlink", "special-file"})
        self.assertEqual(self.run_cli("json").returncode, 2)

    def test_refuses_root_alias_overlap_and_invalid_paths(self):
        (self.source / "nested").mkdir()
        alias = self.base / "alias"
        alias.symlink_to(self.delivery, target_is_directory=True)
        regular = self.put(self.delivery, "file", b"not a directory")
        for other, reason in ((self.source / "nested", "overlapping-roots"),
                              (self.source, "overlapping-roots"), (alias, "invalid-root"),
                              (regular, "invalid-root"), ("/", "invalid-root"),
                              ("relative", "invalid-root")):
            with self.subTest(other=other):
                result = preflight.compare(str(self.source), str(other))
                self.assertEqual(result["outcome"], "refused")
                self.assertEqual(result["entries"], [])
                self.assertEqual(result["issues"][0]["code"], reason)

    def test_hash_reads_are_chunked(self):
        data = b"a" * (2 * preflight.CHUNK_BYTES + 19)
        for root in (self.source, self.delivery):
            self.put(root, "large", data)
        actual_read = os.read
        reads = []

        def read(fd, length):
            chunk = actual_read(fd, length)
            reads.append((length, len(chunk)))
            return chunk

        with patch("preflight.os.read", side_effect=read):
            result = self.compare()
        self.assertEqual(result["entries"][0]["source"]["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(reads, [(preflight.CHUNK_BYTES, n)
                                 for n in [preflight.CHUNK_BYTES, preflight.CHUNK_BYTES, 19, 0] * 2])

    def test_permission_error_in_unlisted_subtree_is_not_missing(self):
        readable = self.put(self.source, "blocked/leaf", b"data")
        blocked = self.delivery / "blocked"
        blocked.mkdir()
        blocked.chmod(0)
        self.addCleanup(blocked.chmod, 0o700)
        actual_open = os.open
        delivery_stat = self.delivery.stat()

        def root_open(name, flags, *args, **kwargs):
            if name == "blocked" and os.fstat(kwargs["dir_fd"]).st_ino == delivery_stat.st_ino:
                raise PermissionError(errno.EACCES, "permission denied")
            return actual_open(name, flags, *args, **kwargs)

        if os.access(blocked, os.R_OK | os.X_OK):
            with patch("preflight.os.open", side_effect=root_open):
                result = self.compare()
        else:
            result = self.compare()
        self.assertTrue(readable.exists())
        self.assertEqual(result["outcome"], "incomplete")
        self.assertEqual(result["entries"][0]["status"], "unverified")
        self.assertEqual(result["counts"]["missing"], 0)
        self.assertEqual(result["issues"],
                         [{"side": "delivery", "path": "blocked", "code": "permission-denied"}])

    def test_hash_read_error_does_not_become_hash_mismatch(self):
        for root in (self.source, self.delivery):
            self.put(root, "secret", b"real bytes")
        with patch("preflight.os.read", side_effect=PermissionError(errno.EACCES, "permission denied")):
            result = self.compare()
        self.assertEqual(result["outcome"], "incomplete")
        entry, = result["entries"]
        self.assertEqual(entry["status"], "unverified")
        self.assertIsNone(entry["source"]["sha256"])
        self.assertEqual({item["side"] for item in result["issues"]}, {"source", "delivery"})

    def test_change_during_hash_does_not_become_verified(self):
        original = self.put(self.source, "clip", b"old")
        self.put(self.delivery, "clip", b"old")
        actual_read = os.read

        def read(fd, length):
            chunk = actual_read(fd, length)
            if chunk and os.fstat(fd).st_ino == original.stat().st_ino:
                original.write_bytes(b"new")
            return chunk

        with patch("preflight.os.read", side_effect=read):
            result = self.compare()
        self.assertEqual(result["entries"][0]["status"], "unverified")
        self.assertEqual(result["issues"],
                         [{"side": "source", "path": "clip", "code": "changed-during-check"}])

    def test_report_escapes_table_syntax_and_control_chars(self):
        name = "中文|<x>\n*"
        self.put(self.source, name, b"file")
        result = self.compare()
        self.assertEqual(result["entries"][0]["path"], name)
        line = next(line for line in preflight.markdown(result).splitlines() if "中文" in line)
        self.assertEqual(line.count("|"), 7)
        self.assertNotIn("<x>", line)
        self.assertIn("中文", line)


class PackageTests(unittest.TestCase):
    def test_official_skill_checker(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js is not installed")
        kit = Path(os.environ.get("UGOS_SKILL_KIT", REPO.parent / "ugreen-kit" / "uliya-skill-kit"))
        checker = kit / "scripts" / "check-skill.mjs"
        self.assertTrue(checker.is_file(), "Download the official kit and set UGOS_SKILL_KIT")
        with tempfile.TemporaryDirectory() as temp:
            with ZipFile(REPO / "media-handoff-preflight.zip") as archive:
                archive.extractall(temp)
            results = []
            for target in (SKILL, Path(temp) / SKILL.name):
                with self.subTest(target=target):
                    check = subprocess.run([node, str(checker), str(target)],
                                           capture_output=True, text=True)
                    self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
                    result = json.loads(check.stdout)
                    self.assertIn(result["status"], ("static-pass", "static-pass-needs-target-validation"))
                    results.append(result)
            self.assertEqual(results[0], results[1])

    def test_report_format_is_shared_by_skill_readme_and_cli(self):
        def contract(path):
            return path.read_text(encoding="utf-8").split("<!-- report-contract:start -->\n")[1].split(
                "<!-- report-contract:end -->")[0]

        report_format = contract(SKILL / "SKILL.md")
        self.assertEqual(report_format, contract(REPO / "README.md"))
        entry = {"path": "clip", "status": "verified",
                 "source": {"bytes": 1, "sha256": "a" * 64}, "delivery": None}
        issue = preflight.issue("both", (), "overlapping-roots")
        result = preflight.report("source", "delivery", [entry], [issue])
        md = preflight.markdown(result)
        for actual in (preflight.TITLE, *preflight.METADATA, *preflight.SECTIONS,
                       " | ".join(preflight.FILE_COLUMNS), " | ".join(preflight.ISSUE_COLUMNS),
                       ", ".join(result), ", ".join(entry), ", ".join(entry["source"]),
                       ", ".join(issue), ", ".join(result["counts"]), ", ".join(preflight.EXIT_CODES)):
            self.assertIn(f"`{actual}`", report_format)
        for actual in (preflight.TITLE, *preflight.SECTIONS, *preflight.METADATA,
                       " | ".join(preflight.FILE_COLUMNS), " | ".join(preflight.ISSUE_COLUMNS)):
            self.assertIn(actual, md)

    def test_zip_is_the_installable_package(self):
        published = REPO / "media-handoff-preflight.zip"
        with ZipFile(published) as archive:
            self.assertEqual(archive.namelist(), [f"{SKILL.name}/SKILL.md"])
            self.assertEqual(archive.read(archive.namelist()[0]), (SKILL / "SKILL.md").read_bytes())
        with tempfile.TemporaryDirectory() as temp:
            rebuilt = Path(temp) / "build.zip"
            subprocess.run([sys.executable, str(REPO / "tools" / "build_zip.py"), str(rebuilt)],
                           check=True)
            self.assertEqual(rebuilt.read_bytes(), published.read_bytes())


if __name__ == "__main__":
    unittest.main()
