#!/usr/bin/env python3
"""Unit and integration tests for W52.bench-index-private-val-guard."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

AUTONOMOUS_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = AUTONOMOUS_DIR.parent.parent
sys.path.insert(0, str(AUTONOMOUS_DIR))

import private_val_guard as pvg  # noqa: E402
import importlib.util  # noqa: E402

_plan_edit_spec = importlib.util.spec_from_file_location("plan_edit_mod", AUTONOMOUS_DIR / "plan-edit.py")
plan_edit = importlib.util.module_from_spec(_plan_edit_spec)
_plan_edit_spec.loader.exec_module(plan_edit)


SAMPLE_DENYLIST = {
    "schema_version": 1,
    "titles": ["Secret Codex of Somewhere Rare"],
    "urls": ["https://www.secret-archive.example.org/item/998877/"],
    "shelfmarks": ["MS-Lat. 42-B"],
    "page_ids": ["pv_opaque_page_0042"],
    "hashes": ["deadbeefcafebabe0123456789abcdef0123456789abcdef0123456789abcdef"],
}

ALL_SECRETS = [
    "Secret Codex of Somewhere Rare",
    "secret-archive.example.org/item/998877",
    "MS-Lat. 42-B",
    "pv_opaque_page_0042",
    "deadbeefcafebabe0123456789abcdef0123456789abcdef0123456789abcdef",
    "deadbeefcafe",
]


def _write_denylist(pdir: Path, data=None) -> Path:
    pdir.mkdir(parents=True, exist_ok=True)
    path = pdir / pvg.DENYLIST_FILENAME
    path.write_text(json.dumps(SAMPLE_DENYLIST if data is None else data), encoding="utf-8")
    return path


def _assert_redacted(tc: unittest.TestCase, message: str) -> None:
    low = message.lower()
    for secret in ALL_SECRETS:
        tc.assertNotIn(secret.lower(), low, f"Secret leaked in diagnostic: {message!r}")


def _init_git_repo(root: Path) -> None:
    subprocess.run(["/usr/bin/git", "init", "-q", str(root)], check=True)
    subprocess.run(["/usr/bin/git", "-C", str(root), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["/usr/bin/git", "-C", str(root), "config", "user.name", "Test User"], check=True)
    (root / "README.md").write_text("hello\n", encoding="utf-8")
    subprocess.run(["/usr/bin/git", "-C", str(root), "add", "README.md"], check=True)
    subprocess.run(["/usr/bin/git", "-C", str(root), "commit", "-q", "--no-verify", "-m", "init"], check=True)


class PrivateValGuardTests(unittest.TestCase):
    def test_absent_private_dir_allows_normal_and_blocks_static_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp) / "does-not-exist"
            status = pvg.status_report(private_dir=pdir)
            self.assertIn("absent", status)
            pvg.check_text("PV-01 opaque note", surface="note", private_dir=pdir)
            pvg.check_paths(["ArchiveOCRBench/README.md"], private_dir=pdir)
            with self.assertRaises(pvg.GuardError) as ctx:
                pvg.check_paths(["docs/private-val-v1/manifest.jsonl"], private_dir=pdir)
            self.assertIn("private_path=1", str(ctx.exception))
            self.assertNotIn("manifest.jsonl", str(ctx.exception))

    def test_fail_closed_conditions(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)

            # 1. Folder exists without denylist.json
            empty_dir = base / "no-denylist"
            empty_dir.mkdir()
            with self.assertRaises(pvg.GuardError) as ctx:
                pvg.check_text("hello", private_dir=empty_dir)
            self.assertIn("without denylist.json", str(ctx.exception))

            # 2. Dangling symlink
            dangling = base / "dangling"
            dangling.symlink_to(base / "missing-target")
            with self.assertRaises(pvg.GuardError):
                pvg.check_text("hello", private_dir=dangling)

            # 3. Non-directory file
            not_dir = base / "not-a-dir"
            not_dir.write_text("oops", encoding="utf-8")
            with self.assertRaises(pvg.GuardError):
                pvg.check_text("hello", private_dir=not_dir)

            # 4. Invalid JSON
            bad_json = base / "bad-json"
            bad_json.mkdir()
            (bad_json / pvg.DENYLIST_FILENAME).write_text("{broken", encoding="utf-8")
            with self.assertRaises(pvg.GuardError):
                pvg.check_text("hello", private_dir=bad_json)

            # 5. Wrong schema_version
            bad_ver = base / "bad-ver"
            _write_denylist(bad_ver, {**SAMPLE_DENYLIST, "schema_version": 99})
            with self.assertRaises(pvg.GuardError):
                pvg.check_text("hello", private_dir=bad_ver)

            # 6. Missing required category key
            missing_key = base / "missing-key"
            d = dict(SAMPLE_DENYLIST)
            del d["shelfmarks"]
            _write_denylist(missing_key, d)
            with self.assertRaises(pvg.GuardError):
                pvg.check_text("hello", private_dir=missing_key)

            # 7. Non-string entry in category list
            bad_entry = base / "bad-entry"
            _write_denylist(bad_entry, {**SAMPLE_DENYLIST, "urls": [123]})
            with self.assertRaises(pvg.GuardError):
                pvg.check_text("hello", private_dir=bad_entry)

            # 8. Empty denylist while private folder has other files
            empty_with_files = base / "empty-with-files"
            _write_denylist(empty_with_files, {
                "schema_version": 1,
                "titles": [], "urls": [], "shelfmarks": [], "page_ids": [], "hashes": [],
            })
            (empty_with_files / "manifest.jsonl").write_text("{}\n", encoding="utf-8")
            with self.assertRaises(pvg.GuardError):
                pvg.check_text("hello", private_dir=empty_with_files)

    def test_detects_all_five_categories_with_redaction_and_exact_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp) / "priv"
            _write_denylist(pdir)

            cases = [
                ("titles", "Reading secret   codex\nof somewhere rare today"),
                ("urls", "See secret-archive.example.org/item/998877 for details"),
                ("urls", "Full link https://WWW.SECRET-ARCHIVE.EXAMPLE.ORG/item/998877/"),
                ("shelfmarks", "Cited as MS-Lat. 42-B in notes"),
                ("shelfmarks", "Normalized mslat42b variant"),
                ("page_ids", "Page PV_OPAQUE_PAGE_0042 looks clean"),
                ("hashes", "sha256: deadbeefcafebabe0123456789abcdef0123456789abcdef0123456789abcdef"),
                ("hashes", "short hash deadbeefcafe matches prefix"),
            ]
            for expected_cat, sample in cases:
                with self.subTest(category=expected_cat, sample=sample):
                    with self.assertRaises(pvg.GuardError) as ctx:
                        pvg.check_text(sample, surface="unit", private_dir=pdir)
                    msg = str(ctx.exception)
                    self.assertIn(f"{expected_cat}=1", msg)
                    _assert_redacted(self, msg)

            # Clean opaque text passes
            pvg.check_text("PV-01..PV-12 opaque counts: 12 clusters, 120 pages.", private_dir=pdir)
            # Status prints counts only
            status = pvg.status_report(private_dir=pdir)
            self.assertIn("titles=1", status)
            _assert_redacted(self, status)

    def test_pre_commit_checks_staged_content_paths_and_deletions(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            pdir = base / "priv"
            _write_denylist(pdir)
            repo = base / "repo"
            _init_git_repo(repo)

            # Clean staged file passes
            (repo / "notes.md").write_text("PV-01 scored 10 pages\n", encoding="utf-8")
            subprocess.run(["/usr/bin/git", "-C", str(repo), "add", "notes.md"], check=True)
            pvg.check_staged(cwd=repo, private_dir=pdir)

            # Staged content leak is blocked with redacted diagnostic
            (repo / "notes.md").write_text("Ref: MS-Lat. 42-B\n", encoding="utf-8")
            subprocess.run(["/usr/bin/git", "-C", str(repo), "add", "notes.md"], check=True)
            with self.assertRaises(pvg.GuardError) as ctx:
                pvg.check_staged(cwd=repo, private_dir=pdir)
            self.assertIn("staged content", str(ctx.exception))
            self.assertIn("shelfmarks=1", str(ctx.exception))
            _assert_redacted(self, str(ctx.exception))

            # Unstage notes.md, stage a file whose PATH contains a denylisted page_id
            subprocess.run(["/usr/bin/git", "-C", str(repo), "reset", "-q", "HEAD", "--", "notes.md"], check=True)
            bad_file = repo / "pv_opaque_page_0042.txt"
            bad_file.write_text("clean content\n", encoding="utf-8")
            subprocess.run(["/usr/bin/git", "-C", str(repo), "add", bad_file.name], check=True)
            with self.assertRaises(pvg.GuardError) as ctx:
                pvg.check_staged(cwd=repo, private_dir=pdir)
            self.assertIn("staged path", str(ctx.exception))
            self.assertIn("page_ids=1", str(ctx.exception))
            _assert_redacted(self, str(ctx.exception))

            # Committing a deletion of an already-tracked file passes
            subprocess.run(["/usr/bin/git", "-C", str(repo), "reset", "-q", "HEAD", "--", bad_file.name], check=True)
            bad_file.unlink()
            subprocess.run(["/usr/bin/git", "-C", str(repo), "rm", "-q", "README.md"], check=True)
            pvg.check_staged(cwd=repo, private_dir=pdir)

    def test_pre_commit_handles_partial_index_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            pdir = base / "priv"
            _write_denylist(pdir)
            repo = base / "repo"
            _init_git_repo(repo)

            # Working tree has a leak, but custom GIT_INDEX_FILE only stages clean content
            (repo / "leak.md").write_text("deadbeefcafe\n", encoding="utf-8")
            (repo / "clean.md").write_text("PV-02 ok\n", encoding="utf-8")
            alt_index = base / "alt.index"
            env = {**os.environ, "GIT_INDEX_FILE": str(alt_index)}
            subprocess.run(["/usr/bin/git", "-C", str(repo), "read-tree", "HEAD"], env=env, check=True)
            subprocess.run(["/usr/bin/git", "-C", str(repo), "add", "clean.md"], env=env, check=True)
            pvg.check_staged(cwd=repo, env=env, private_dir=pdir)

            # Staging leak.md into alt index blocks it
            subprocess.run(["/usr/bin/git", "-C", str(repo), "add", "leak.md"], env=env, check=True)
            with self.assertRaises(pvg.GuardError) as ctx:
                pvg.check_staged(cwd=repo, env=env, private_dir=pdir)
            self.assertIn("hashes=1", str(ctx.exception))
            _assert_redacted(self, str(ctx.exception))

    def test_commit_msg_and_comment_stripping(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            pdir = base / "priv"
            _write_denylist(pdir)

            # Comment-only mention is ignored
            msg_comment = base / "msg_comment.txt"
            msg_comment.write_text("chore: update PV-03\n# Secret Codex of Somewhere Rare\n", encoding="utf-8")
            pvg.check_commit_msg_file(msg_comment, private_dir=pdir)

            # Real leak in commit message is blocked and redacted
            msg_leak = base / "msg_leak.txt"
            msg_leak.write_text("feat: add Secret Codex of Somewhere Rare\n", encoding="utf-8")
            with self.assertRaises(pvg.GuardError) as ctx:
                pvg.check_commit_msg_file(msg_leak, private_dir=pdir)
            self.assertIn("commit message", str(ctx.exception))
            self.assertIn("titles=1", str(ctx.exception))
            _assert_redacted(self, str(ctx.exception))

    def test_plan_edit_blocks_leak_and_preserves_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            pdir = base / "priv"
            _write_denylist(pdir)
            plan = base / "AUTONOMOUS_PLAN.md"
            original_plan = "# Plan\n\n## WORK QUEUE\n\n## Session Log\n"
            plan.write_text(original_plan, encoding="utf-8")

            with mock.patch.object(pvg, "DEFAULT_PRIVATE_DIR", pdir):
                # Clean log succeeds
                plan_edit.edit(plan, "log", ["2026-12-22: PV-01 opaque count updated"])
                after_clean = plan.read_text(encoding="utf-8")
                self.assertIn("PV-01 opaque count updated", after_clean)

                # Leaked URL/hash in log is blocked and plan is unchanged
                with self.assertRaises(ValueError) as ctx:
                    plan_edit.edit(plan, "log", ["leaked https://www.secret-archive.example.org/item/998877/"])
                self.assertIn("urls=1", str(ctx.exception))
                _assert_redacted(self, str(ctx.exception))
                self.assertEqual(plan.read_text(encoding="utf-8"), after_clean)

                # Missing denylist when private dir exists blocks plan-edit
                empty_dir = base / "empty-priv"
                empty_dir.mkdir()
                with mock.patch.object(pvg, "DEFAULT_PRIVATE_DIR", empty_dir):
                    with self.assertRaises(ValueError) as ctx:
                        plan_edit.edit(plan, "log", ["should fail closed"])
                    self.assertIn("without denylist.json", str(ctx.exception))
                    self.assertEqual(plan.read_text(encoding="utf-8"), after_clean)

    def test_cli_modes_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp) / "priv"
            _write_denylist(pdir)
            script = str(AUTONOMOUS_DIR / "private_val_guard.py")

            ok = subprocess.run(
                [sys.executable, script, "--private-dir", str(pdir), "--check-text", "--surface", "stdin"],
                input="PV-12 opaque\n", text=True, capture_output=True, check=False,
            )
            self.assertEqual(ok.returncode, 0, ok.stderr)

            bad = subprocess.run(
                [sys.executable, script, "--private-dir", str(pdir), "--check-text", "--surface", "stdin"],
                input="Secret Codex of Somewhere Rare\n", text=True, capture_output=True, check=False,
            )
            self.assertEqual(bad.returncode, 1)
            self.assertIn("titles=1", bad.stderr)
            _assert_redacted(self, bad.stderr)

            beta = subprocess.run(
                ["/bin/bash", str(AUTONOMOUS_DIR / "beta-freeze.sh"), "--commit-msg", str(pdir / "denylist.json")],
                env={**os.environ, "BETA_FREEZE_ACTIVE": "0"},
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(beta.returncode, 0, beta.stderr)


if __name__ == "__main__":
    unittest.main()
