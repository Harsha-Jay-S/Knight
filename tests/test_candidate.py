import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from candidate import git, snapshot, verify


class TestCandidate(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        git("init", "-q", cwd=self.repo)
        git("config", "user.name", "Fixture", cwd=self.repo)
        git("config", "user.email", "fixture@example.invalid", cwd=self.repo)
        self.package = self.repo / "woman_revamp"
        self.package.mkdir()
        self.module = self.package / "cli.py"
        self.module.write_text("pass\n")
        git("add", ".", cwd=self.repo)
        git("commit", "-qm", "base", cwd=self.repo)
        self.base = git("rev-parse", "HEAD", cwd=self.repo).decode().strip()
        self.patch = self.root / "candidate.patch"

    def test_no_change_exports_empty_patch(self):
        snapshot(self.repo, self.base, self.patch)
        self.assertEqual(self.patch.read_bytes(), b"")
        self.assertEqual(verify(self.repo, self.base, self.patch),
                         git("write-tree", cwd=self.repo).decode().strip())

    def test_all_changes_reach_fresh_checkout(self):
        self.module.write_text("# staged\n")
        git("add", ".", cwd=self.repo)
        self.module.write_text("# final\n")
        (self.package / "added.py").write_text("pass\n")
        snapshot(self.repo, self.base, self.patch)
        self.assertIn(b"+# final", self.patch.read_bytes())
        self.assertIn(b"added.py", self.patch.read_bytes())
        self.assertIn(b"+# staged", git("diff", "--cached", cwd=self.repo))
        clean = self.root / "clean"
        git("clone", "-q", str(self.repo), str(clean), cwd=self.root)
        tree = verify(clean, self.base, self.patch)
        self.assertEqual(tree, git("write-tree", cwd=clean).decode().strip())
        self.assertEqual((clean / "woman_revamp/cli.py").read_text(), "# final\n")

    def test_rejects_outside_path_even_if_staged(self):
        (self.repo / "pyproject.toml").write_text("[build-system]\n")
        git("add", ".", cwd=self.repo)
        with self.assertRaisesRegex(ValueError, "outside policy"):
            snapshot(self.repo, self.base, self.patch)
        self.assertFalse(self.patch.exists())

    def test_rejects_oversized_and_binary_changes(self):
        self.module.write_text("pass\n" * 302)
        with self.assertRaisesRegex(ValueError, "300 lines"):
            snapshot(self.repo, self.base, self.patch)
        self.module.write_bytes(b"\0\0")
        with self.assertRaisesRegex(ValueError, "binary"):
            snapshot(self.repo, self.base, self.patch)

    def test_rejects_symlink(self):
        self.module.unlink()
        self.module.symlink_to("/dev/null")
        with self.assertRaisesRegex(ValueError, "outside policy"):
            snapshot(self.repo, self.base, self.patch)

    def test_rejects_dirty_verification_checkout(self):
        self.module.write_text("# dirty\n")
        self.patch.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "dirty"):
            verify(self.repo, self.base, self.patch)

    def test_rejects_wrong_verification_base(self):
        self.patch.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "pinned base"):
            verify(self.repo, "0" * 40, self.patch)


if __name__ == "__main__":
    unittest.main()
