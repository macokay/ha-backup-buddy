import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "backup_buddy"))

import app  # noqa: E402
import invite  # noqa: E402
import page  # noqa: E402
import settings  # noqa: E402

CODE = (
    "Anna",
    "100.64.0.10:8080",
    "a-long-password",
    "tskey-auth-abc123-DEF456",
    "tag:backup-sender",
)


class TargetTest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(app.parse_target("100.64.0.10"), ("100.64.0.10", 8080))
        self.assertEqual(
            app.parse_target("buddy.example.ts.net:9000"),
            ("buddy.example.ts.net", 9000),
        )

    def test_rejects_anything_that_could_reach_the_socat_command(self):
        for value in (
            "",
            None,
            "a b",
            "host:0",
            "host:70000",
            "host,fork",
            "host!!x",
            "-x",
            "$(id):1",
        ):
            self.assertIsNone(app.parse_target(value), value)


class CodeTest(unittest.TestCase):
    def test_round_trip(self):
        self.assertEqual(
            invite.decode(f"  {invite.encode(*CODE)}\n"),
            {
                "name": "Anna",
                "address": "100.64.0.10:8080",
                "password": CODE[2],
                "key": CODE[3],
                "tag": CODE[4],
            },
        )

    def test_rejects_codes_that_point_elsewhere_or_carry_something_else(self):
        bad = {
            1: ["192.168.1.1:8080", "evil.example.com:80", "host,fork"],
            2: ["short"],
            3: ["$(id)", ""],
            4: ["admin"],
        }
        for index, values in bad.items():
            for value in values:
                fields = list(CODE)
                fields[index] = value
                with self.assertRaises(ValueError, msg=value):
                    invite.decode(invite.encode(*fields))
        for text in ("", "BB1-", "BB1-bm90IGpzb24", "hello"):
            with self.assertRaises(ValueError, msg=text):
                invite.decode(text)


class SettingsTest(unittest.TestCase):
    def test_modes(self):
        self.assertIsNone(settings.mode_of({"receive": False, "send_to": ""}))
        new, relogin = settings.apply({}, {"mode": "receive", "name": "Bo"})
        self.assertEqual(settings.mode_of(new), "receive")
        self.assertGreaterEqual(len(new["receive_password"]), 24)
        self.assertFalse(relogin)
        new, relogin = settings.apply(
            new, {"mode": "both", "code": invite.encode(*CODE)}
        )
        self.assertEqual(settings.mode_of(new), "both")
        self.assertEqual(
            (new["send_to"], new["send_password"], new["buddy_name"]),
            ("100.64.0.10:8080", CODE[2], "Anna"),
        )
        self.assertTrue(relogin)
        kept, relogin = settings.apply(new, {"mode": "send"})
        self.assertEqual(settings.mode_of(kept), "send")
        self.assertFalse(relogin)

    def test_language_choice_is_kept_and_unknown_values_mean_the_browser(self):
        new, _ = settings.apply({}, {"mode": "receive", "language": "en"})
        self.assertEqual(new["language"], "en")
        new, _ = settings.apply(new, {"mode": "receive", "language": "xx"})
        self.assertEqual(new["language"], "")

    def test_errors(self):
        for form, key in (
            ({}, "err_mode"),
            ({"mode": "send"}, "err_need_code"),
            ({"mode": "send", "code": "x"}, "err_code"),
        ):
            with self.assertRaisesRegex(ValueError, key):
                settings.apply({}, form)


class FakeNode:
    def status(self):
        return {"BackendState": "Running", "Self": {"TailscaleIPs": ["100.64.0.20"]}}


class PageTest(unittest.TestCase):
    def render(self, **options):
        app.DATA = Path(tempfile.mkdtemp())
        buddy = app.Buddy.__new__(app.Buddy)
        buddy.options = options
        buddy.name = options.get("name", "")
        buddy.password = options.get("receive_password", "")
        buddy.receive = bool(options.get("receive"))
        buddy.target = app.parse_target(options.get("send_to"))
        buddy.send_password = options.get("send_password", "")
        buddy.quota = 10 * 1024**3
        buddy.csrf = "token-123"
        buddy.nodes = {"receive": FakeNode()} if buddy.receive else {}
        return page.render(buddy, "da")

    def test_first_start_shows_only_the_setup_form(self):
        body = self.render(receive=False)
        self.assertIn("Hvad vil du?", body)
        self.assertNotIn("Din kode", body)

    def test_every_form_carries_the_token(self):
        options = {"receive": True, "receive_password": "a-long-password"}
        body = self.render(**options)
        forms = body.count("<form ")
        self.assertGreaterEqual(forms, 2)
        self.assertEqual(body.count("name='_t' value='token-123'"), forms)

    def test_code_needs_a_tailscale_key(self):
        options = {
            "receive": True,
            "receive_password": "a-long-password",
            "name": "<b>",
        }
        self.assertNotIn(invite.PREFIX + "ey", self.render(**options))
        body = self.render(**options, invite_key="tskey-auth-abc123-DEF456")
        self.assertIn(invite.PREFIX + "ey", body)
        self.assertNotIn("<b>'", body)
        self.assertNotIn("tskey-auth-abc123", body)


class InboxTest(unittest.TestCase):
    def test_delete_takes_the_details_file_too(self):
        with tempfile.TemporaryDirectory() as folder:
            inbox = Path(folder)
            for name in ("a.tar", "a.metadata.json", "b.tar"):
                (inbox / name).write_text("x")
            self.assertTrue(app.remove_backup("a.tar", inbox))
            self.assertEqual(sorted(p.name for p in inbox.iterdir()), ["b.tar"])
            self.assertFalse(app.remove_backup("../b.tar", inbox))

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
            self.assertEqual(
                app.used_bytes(inbox), 1 + (inbox / "link").lstat().st_size
            )


if __name__ == "__main__":
    unittest.main()
