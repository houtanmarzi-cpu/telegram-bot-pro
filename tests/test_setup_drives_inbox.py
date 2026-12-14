# Author: Houtan Marzi (هوتن مرزی)
# Copyright (c) 2026 Houtan Marzi. All Rights Reserved.
# نویسنده: هوتن مرزی | تمامی حقوق محفوظ است. © ۲۰۲۶ هوتن مرزی
import io, json, os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from telegram_bot_pro.config import (Config, DriveConfig, load_config,
                                     recommended_privacy, save_config)
from telegram_bot_pro.drives import (GoogleDriveAdapter, LocalFolderAdapter,
                                     NotConfiguredError, SamsungCloudAdapter,
                                     UnsupportedDriveError, make_adapter)
from telegram_bot_pro.errors import ConfigError
from telegram_bot_pro.inbox import InboxQueue, poll_drive, poll_telegram
from telegram_bot_pro.setup_wizard import run_setup


def scripted(answers):
    it = iter(answers)
    return lambda prompt="": next(it, "")


class TestWizard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg_path = Path(self.tmp.name) / "config.json"
        self.out = []
    def tearDown(self):
        self.tmp.cleanup()
    def run_wiz(self, answers, **kw):
        return run_setup(input_fn=scripted(answers),
                         print_fn=self.out.append,
                         config_path=self.cfg_path, **kw)
    def test_fa_private_inbox_defaults_privacy_off(self):
        # lang=fa, use=private, privacy=default, botfather=y, chat blank,
        # drive=none
        cfg = self.run_wiz(["1", "1", "", "y", "", "1"])
        self.assertEqual((cfg.language, cfg.use_case, cfg.privacy_mode),
                         ("fa", "private_inbox", "off"))
        text = "\n".join(self.out)
        self.assertIn("/setprivacy", text); self.assertIn("Disable", text)
        self.assertIn("Privacy Mode", text)
        saved = json.loads(self.cfg_path.read_text())
        self.assertEqual(saved["privacy_mode"], "off")
        self.assertNotIn("token", json.dumps(saved).lower())
    def test_en_public_group_defaults_privacy_on(self):
        cfg = self.run_wiz(["2", "2", "", "y", "-1009", "1"])
        self.assertEqual((cfg.language, cfg.use_case, cfg.privacy_mode,
                          cfg.chat_id), ("en", "public_group", "on", "-1009"))
        self.assertIn("Enable", "\n".join(self.out))
    def test_user_can_override_recommendation(self):
        # private inbox but explicitly choose ON (2)
        cfg = self.run_wiz(["1", "1", "2", "y", "", "1"])
        self.assertEqual(cfg.privacy_mode, "on")
    def test_rerun_changes_choices(self):
        self.run_wiz(["1", "1", "", "y", "", "1"])
        cfg = self.run_wiz([], language="en", use_case="channel",
                           privacy_mode="on", chat_id="@chan",
                           drive_provider="none", non_interactive=True)
        self.assertEqual(load_config(self.cfg_path).use_case, "channel")
        self.assertEqual(cfg.privacy_mode, "on")
    def test_samsung_choice_becomes_local_with_note(self):
        folder = self.tmp.name
        cfg = self.run_wiz(["1", "1", "", "y", "", "6", folder])
        self.assertEqual(cfg.drive.provider, "local")
        self.assertIn("سامسونگ", "\n".join(self.out))
    def test_recommended_privacy(self):
        self.assertEqual(recommended_privacy("private_inbox"), "off")
        self.assertEqual(recommended_privacy("public_group"), "on")
        self.assertEqual(recommended_privacy("channel"), "on")
    def test_config_refuses_secrets(self):
        with self.assertRaises(ConfigError):
            Config.from_dict({"token": "123:abc"})
        with self.assertRaises(ConfigError):
            Config.from_dict({"drive": {"provider": "local",
                                        "access_token": "x"}})


class TestDrives(unittest.TestCase):
    def test_local_adapter_lists_files(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.md").write_text("hi")
            Path(d, ".hidden").write_text("x")
            items = LocalFolderAdapter(d).list_items()
            self.assertEqual([i.name for i in items], ["a.md"])
    def test_oauth_without_token_gives_instructions(self):
        env = dict(os.environ); env.pop("GOOGLE_DRIVE_ACCESS_TOKEN", None)
        with unittest.mock.patch.dict(os.environ, env, clear=True):
            adapter = GoogleDriveAdapter()
            self.assertFalse(adapter.status()["configured"])
            with self.assertRaises(NotConfiguredError) as ctx:
                adapter.list_items()
            self.assertIn("GOOGLE_DRIVE_ACCESS_TOKEN", str(ctx.exception))
    def test_google_drive_with_fake_opener(self):
        payload = json.dumps({"files": [{"id": "f1", "name": "r.md",
                                         "size": "10"}]}).encode()
        class Resp:
            status = 200
            def read(self): return payload
            def __enter__(self): return self
            def __exit__(self, *a): pass
        adapter = GoogleDriveAdapter(token="t",
                                     opener=lambda req, timeout=None: Resp())
        items = adapter.list_items()
        self.assertEqual(items[0].name, "r.md")
    def test_samsung_unsupported_documented(self):
        adapter = SamsungCloudAdapter()
        self.assertFalse(adapter.status()["supported"])
        with self.assertRaises(UnsupportedDriveError):
            adapter.list_items()
    def test_make_adapter_none_and_unknown(self):
        self.assertIsNone(make_adapter(DriveConfig(provider="none")))
        with self.assertRaises(ConfigError):
            make_adapter(DriveConfig(provider="bogus"))


class FakeClient:
    def __init__(self, updates): self.updates = updates
    def get_updates(self, offset=None, allowed_updates=None):
        return [u for u in self.updates
                if offset is None or u["update_id"] >= offset]


class TestInbox(unittest.TestCase):
    def test_queue_dedupe_and_done(self):
        with tempfile.TemporaryDirectory() as d:
            q = InboxQueue(Path(d) / "q.jsonl")
            self.assertTrue(q.enqueue("telegram", "1/1", "text", "hi"))
            self.assertFalse(q.enqueue("telegram", "1/1", "text", "hi"))
            self.assertEqual(len(q.pending()), 1)
            self.assertTrue(q.mark_done("telegram:1/1"))
            self.assertEqual(q.pending(), [])
    def test_poll_telegram_queues_and_offsets(self):
        updates = [
            {"update_id": 10, "message": {"message_id": 1,
             "chat": {"id": -1001}, "text": "check https://x.example/a"}},
            {"update_id": 11, "message": {"message_id": 2,
             "chat": {"id": -1001},
             "document": {"file_id": "F", "file_name": "r.md"}}},
            {"update_id": 12, "message": {"message_id": 3,
             "chat": {"id": -9999}, "text": "other group"}}]
        with tempfile.TemporaryDirectory() as d:
            q = InboxQueue(Path(d) / "q.jsonl")
            state = Path(d) / "state.json"
            r = poll_telegram(FakeClient(updates), q, state,
                              chat_id="-1001")
            self.assertEqual(r["queued"], 2)
            kinds = sorted(i["kind"] for i in q.pending())
            self.assertEqual(kinds, ["document", "link"])
            r2 = poll_telegram(FakeClient(updates), q, state,
                               chat_id="-1001")
            self.assertEqual(r2["queued"], 0)  # offset + dedupe
    def test_poll_drive_queues_new_files_once(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "new.md").write_text("x")
            q = InboxQueue(Path(d) / "q.jsonl")
            adapter = LocalFolderAdapter(d)
            self.assertEqual(poll_drive(adapter, q)["queued"], 1)
            self.assertEqual(poll_drive(adapter, q)["queued"], 0)


if __name__ == "__main__":
    unittest.main()
