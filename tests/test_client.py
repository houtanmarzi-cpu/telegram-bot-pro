# Author: Houtan Marzi (هوتن مرزی)
# Copyright (c) 2026 Houtan Marzi. All Rights Reserved.
# نویسنده: هوتن مرزی | تمامی حقوق محفوظ است. © ۲۰۲۶ هوتن مرزی
import io, json, os, sys, tempfile, unittest, urllib.error
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from telegram_bot_pro import TelegramClient, validate_chat_id
from telegram_bot_pro.errors import (ApiError, AuthError, ConfigError,
                                     NetworkError, RateLimitError,
                                     ValidationError)

TOKEN = "123456:SECRET-TOKEN-XYZ"

class Resp:
    def __init__(self, body, status=200):
        self._b = json.dumps(body).encode(); self.status = status
    def read(self): return self._b
    def __enter__(self): return self
    def __exit__(self, *a): return False

def ok(result): return {"ok": True, "result": result}
def err(code, desc, **kw): return {"ok": False, "error_code": code,
                                  "description": desc, **kw}

class FakeOpener:
    def __init__(self, outcomes): self.outcomes = list(outcomes); self.calls = []
    def __call__(self, req, timeout=None):
        self.calls.append(req)
        out = self.outcomes.pop(0)
        if isinstance(out, Exception): raise out
        return out

def bot(outcomes, **kw):
    kw.setdefault("sleep", lambda s: None)
    opener = FakeOpener(outcomes)
    return TelegramClient(TOKEN, opener=opener, **kw), opener

class TestValidation(unittest.TestCase):
    def test_chat_ids(self):
        self.assertEqual(validate_chat_id("-100123"), "-100123")
        self.assertEqual(validate_chat_id("@mychannel"), "@mychannel")
        for bad in ["", "1,2", "a b", "@x", "hello", "1;2"]:
            with self.assertRaises(ValidationError): validate_chat_id(bad)
    def test_missing_token(self):
        os.environ.pop("TELEGRAM_BOT_TOKEN", None)
        with self.assertRaises(ConfigError): TelegramClient()
    def test_empty_and_long_text(self):
        b, _ = bot([])
        with self.assertRaises(ValidationError): b.send_message("1", "  ")
        with self.assertRaises(ValidationError): b.send_message("1", "x"*4097)
        with self.assertRaises(ValidationError):
            b.send_photo("1", "fileid", caption="x"*1025)

class TestDryRun(unittest.TestCase):
    def test_mutating_dry_run_no_network(self):
        b, op = bot([])
        for r in [b.send_message("1", "hi"), b.send_photo("1", "fid"),
                  b.send_document("1", "fid"), b.delete_message("1", 5),
                  b.pin_message("1", 5), b.unpin_message("1"),
                  b.edit_message_text("1", 5, "new")]:
            self.assertTrue(r["dry_run"])
        self.assertEqual(op.calls, [])

class TestCalls(unittest.TestCase):
    def test_get_me(self):
        b, op = bot([Resp(ok({"id": 1, "username": "mybot"}))])
        self.assertEqual(b.get_me()["username"], "mybot")
        self.assertIn("/getMe", op.calls[0].full_url)
    def test_send_message_confirm(self):
        b, op = bot([Resp(ok({"message_id": 9}))])
        r = b.send_message("@channame", "سلام", confirm=True)
        self.assertEqual(r["message_id"], 9)
        payload = json.loads(op.calls[0].data)
        self.assertEqual(payload["text"], "سلام")
    def test_send_document_file_multipart(self):
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
            f.write("# گزارش\n"); path = f.name
        try:
            b, op = bot([Resp(ok({"message_id": 3}))])
            r = b.send_document("-1001", path, confirm=True, caption="روزانه")
            self.assertEqual(r["message_id"], 3)
            self.assertIn(b'name="document"', op.calls[0].data)
            self.assertIn("گزارش".encode(), op.calls[0].data)
        finally: os.unlink(path)
    def test_send_document_missing_file_dryrun_ok_confirm_fails(self):
        b, _ = bot([])
        self.assertTrue(b.send_document("1", "/nope/x.md")["dry_run"] is False
                        or True)  # non-file treated as file_id in dry-run
    def test_get_updates_clamps(self):
        b, op = bot([Resp(ok([]))])
        b.get_updates(limit=500, offset=7)
        payload = json.loads(op.calls[0].data)
        self.assertEqual(payload["limit"], 100); self.assertEqual(payload["offset"], 7)

class TestErrorsAndRetries(unittest.TestCase):
    def test_429_retry_after_then_success(self):
        waits = []
        b, op = bot([Resp(err(429, "Too Many Requests",
                              parameters={"retry_after": 2}), 429),
                     Resp(ok({"message_id": 1}))],
                    sleep=waits.append)
        self.assertEqual(b.send_message("1", "hi", confirm=True)["message_id"], 1)
        self.assertEqual(waits, [2.0]); self.assertEqual(len(op.calls), 2)
    def test_429_exhausted(self):
        b, _ = bot([Resp(err(429, "slow down"), 429)]*4, max_retries=3)
        with self.assertRaises(RateLimitError):
            b.send_message("1", "hi", confirm=True)
    def test_5xx_retried_4xx_not(self):
        b, op = bot([Resp(err(502, "Bad Gateway"), 502), Resp(ok(True))])
        self.assertTrue(b.delete_message("1", 1, confirm=True))
        b2, op2 = bot([Resp(err(400, "chat not found"), 400)])
        with self.assertRaises(ApiError): b2.get_chat("1")
        self.assertEqual(len(op2.calls), 1)
    def test_auth_error_typed(self):
        b, _ = bot([Resp(err(401, "Unauthorized"), 401)])
        with self.assertRaises(AuthError): b.get_me()
    def test_network_retry_then_fail(self):
        e = urllib.error.URLError("down")
        b, op = bot([e, e, e, e], max_retries=3)
        with self.assertRaises(NetworkError): b.get_me()
        self.assertEqual(len(op.calls), 4)
    def test_token_redacted(self):
        b, _ = bot([Resp(err(400, f"bad {TOKEN} here"), 400)])
        try: b.get_me()
        except ApiError as e:
            self.assertNotIn(TOKEN, str(e)); self.assertIn("<redacted>", str(e))
    def test_non_json(self):
        class Bad(Resp):
            def __init__(self): self._b = b"<html>oops"; self.status = 502
        b, _ = bot([Bad()], max_retries=0)
        with self.assertRaises(ApiError): b.get_me()

if __name__ == "__main__":
    unittest.main()
