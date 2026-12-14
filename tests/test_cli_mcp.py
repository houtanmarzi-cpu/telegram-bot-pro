# Author: Houtan Marzi (هوتن مرزی)
# Copyright (c) 2026 Houtan Marzi. All Rights Reserved.
# نویسنده: هوتن مرزی | تمامی حقوق محفوظ است. © ۲۰۲۶ هوتن مرزی
import io, json, os, sys, unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ["TELEGRAM_BOT_TOKEN"] = "123456:SECRET"
from telegram_bot_pro import cli
from telegram_bot_pro.mcp_server import handle, tool_list
from telegram_bot_pro import TelegramClient

class TestCli(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(argv)
        return code, out.getvalue(), err.getvalue()
    def test_dry_run_send_document(self):
        code, out, _ = self.run_cli(
            ["send-document", "--chat-id", "-1001", "--document", "report.md"])
        self.assertEqual(code, 0); self.assertTrue(json.loads(out)["dry_run"])
    def test_invalid_chat_id_exit_1(self):
        code, _, err = self.run_cli(
            ["send-message", "--chat-id", "1,2", "--text", "hi"])
        self.assertEqual(code, 1); self.assertIn("ValidationError", err)

class TestMcp(unittest.TestCase):
    def setUp(self):
        self.bot = TelegramClient("123456:SECRET",
                                  opener=lambda req, timeout=None: (_ for _ in ()).throw(AssertionError("network!")),
                                  sleep=lambda s: None)
    def test_tools_list_has_document(self):
        names = [t["name"] for t in tool_list()]
        self.assertIn("telegram_send_document", names)
        self.assertEqual(len(names), 10)
    def test_initialize_and_call_dry_run(self):
        r = handle(self.bot, {"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertEqual(r["result"]["serverInfo"]["name"], "telegram-bot-pro")
        r = handle(self.bot, {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                              "params": {"name": "telegram_send_message",
                                         "arguments": {"chat_id": "1", "text": "hi"}}})
        self.assertFalse(r["result"]["isError"])
        self.assertIn("dry_run", r["result"]["content"][0]["text"])
    def test_unknown_tool_and_method(self):
        r = handle(self.bot, {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                              "params": {"name": "nope", "arguments": {}}})
        self.assertTrue(r["result"]["isError"])
        r = handle(self.bot, {"jsonrpc": "2.0", "id": 4, "method": "bogus"})
        self.assertEqual(r["error"]["code"], -32601)
    def test_notification_no_reply(self):
        self.assertIsNone(handle(self.bot, {"method": "notifications/initialized"}))

if __name__ == "__main__":
    unittest.main()
