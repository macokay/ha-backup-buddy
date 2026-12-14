import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("app", Path(__file__).parents[1] / "backup_buddy" / "app.py")
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class TargetTest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(app.parse_target("100.64.0.10"), ("100.64.0.10", 8080))
        self.assertEqual(app.parse_target("buddy.example.ts.net:9000"), ("buddy.example.ts.net", 9000))

    def test_rejects_anything_that_could_reach_the_socat_command(self):
        for value in ("", None, "a b", "host:0", "host:70000", "host,fork", "host!!x", "-x", "$(id):1"):
            self.assertIsNone(app.parse_target(value), value)


class InboxTest(unittest.TestCase):
    def test_only_files_inside_the_inbox(self):
        with tempfile.TemporaryDirectory() as folder:
            inbox = Path(folder) / "inbox"
            inbox.mkdir()
            (inbox / "a.tar").write_text("x")
            (Path(folder) / "secret").write_text("x")
            (inbox / "link").symlink_to(Path(folder) / "secret")
            self.assertEqual(app.stored_file("a.tar", inbox), inbox / "a.tar")
            for name in ("../secret", "/etc/passwd", "link", "", "..", ".hidden"):
                self.assertIsNone(app.stored_file(name, inbox), name)
            self.assertEqual(app.used_bytes(inbox), 1 + (inbox / "link").lstat().st_size)


if __name__ == "__main__":
    unittest.main()
