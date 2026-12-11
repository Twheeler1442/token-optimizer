import io
import json
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from token_optimizer.client import request, turn
from token_optimizer.memory import Memory, validate

USAGE = (100, 30, 0, 0)
ANSWER = 'Example:\n```python\nprint("hello")\n```'
EDIT = {"set": [{"key": "goal.current", "value": "weekly"}], "remove": []}


def replies(edit=EDIT):
    return Mock(side_effect=[(ANSWER, USAGE, "end_turn"),
                             (json.dumps(edit), USAGE, "tool_use")])


class Recovery(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        self.m = Memory(self.path, "demo")
        self.addCleanup(self.m.db.close)

    def ask(self, send, **kwargs):
        return turn(self.m, "Use weekly", "anthropic", "test", accept=True, send=send, **kwargs)

    def test_legacy_fences_and_truncation(self):
        envelope = json.dumps(dict(answer=ANSWER, set={"goal.current":"daily"}, remove=[]))
        res = self.ask(Mock(return_value=("```json\n" + envelope + "\n```", USAGE)))
        self.assertEqual(res["answer"], ANSWER)
        self.assertTrue(res["applied"])
        partial = '{"answer":"hello'
        res = self.ask(Mock(return_value=(partial, USAGE)))
        self.assertEqual(res["answer"], partial)
        self.assertTrue(res["warnings"])

    def test_truncation_never_writes(self):
        for reason in ("max_tokens", "length", "refusal", None):
            send = Mock(return_value=(ANSWER, USAGE, reason))
            res = self.ask(send)
            self.assertEqual(res["answer"], ANSWER)
            self.assertTrue(res["warnings"])
            self.assertEqual(send.call_count, 1)
        self.assertEqual(self.m.read(), (0, {}))

    def test_failed_extraction(self):
        for error in (TimeoutError("timeout"), ("{", USAGE, "tool_use"),
                      (json.dumps(EDIT), USAGE, "max_tokens"),
                      ('{"set":[{"key":"facts..","value":"v"}],"remove":[]}', USAGE, "tool_use")):
            res = self.ask(Mock(side_effect=[(ANSWER, USAGE, "end_turn"), error]))
            self.assertEqual(res["answer"], ANSWER)
            self.assertIn("not saved", res["warnings"][0])
        self.assertEqual(self.m.read(), (0, {}))

    def test_conflict(self):
        def race(*args, **kwargs):
            if kwargs.get("extract"):
                self.m.patch(0, {"goal.current": "newer"}, [])
                return json.dumps(EDIT), USAGE, "tool_use"
            return ANSWER, USAGE, "end_turn"
        res = self.ask(race)
        self.assertEqual(res["answer"], ANSWER)
        self.assertEqual(res["proposed"]["base"], 0)
        self.assertEqual(res["proposed"]["set"]["goal.current"], "weekly")
        self.assertIn("stale", res["warnings"][0])
        self.assertEqual(self.m.read()[1]["goal.current"], "newer")

    def test_db_errors(self):
        with patch.object(self.m, "patch", side_effect=sqlite3.OperationalError("locked")), \
             patch.object(self.m, "log", side_effect=sqlite3.OperationalError("full")):
            res = self.ask(replies())
        self.assertEqual(res["answer"], ANSWER)
        self.assertTrue(res["proposed"])
        self.assertIn("locked", res["warnings"][-1])

    def test_noop_and_usage(self):
        self.assertTrue(self.ask(replies())["applied"])
        res = self.ask(replies())
        self.assertFalse(res["applied"])
        self.assertEqual(res["input_tokens"], 200)
        self.assertEqual(self.m.stats()[0]["accepted"], 1)
        self.assertEqual(self.m.stats()[0]["calls"], 4)

    def test_followup_is_explicit(self):
        self.ask(replies(), answer_only=True)
        self.assertIsNone(self.m.last())
        self.ask(replies(), save_last=True)
        send = replies()
        self.ask(send, with_last=True)
        self.assertEqual(json.loads(send.call_args_list[0].args[2])["previous_answer"], ANSWER)
        self.assertNotIn("previous_answer", json.loads(send.call_args_list[1].args[2]))
        self.m.patch(1, {}, ["goal.current"])
        self.assertIsNone(self.m.last())

    def test_keys(self):
        for k in ["facts..", "facts.x.", "goal.x..y", "tasks."]:
            with self.assertRaises(ValueError):
                validate({k:"x"}, [])
        validate({"facts.x.y":"ok"}, [])

    @unittest.skipUnless(os.name == "posix", "POSIX permissions")
    def test_permissions(self):
        path = self.path / "demo.sqlite3"
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        path.chmod(0o644)
        Memory(self.path, "demo").db.close()
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def cli(self, *args, ok=True):
        env = os.environ.copy()
        env.pop("ANTHROPIC_API_KEY", None)
        result = subprocess.run([sys.executable, "-m", "token_optimizer", "--home", str(self.path),
                                 "-p", "cli", *args], capture_output=True, text=True, env=env)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return json.loads(result.stdout) if ok else result.stderr

    def test_cli(self):
        for i in range(6):
            self.cli("remember", f"goal.field{i}", "a" * 480)
        self.assertEqual(len(self.cli("preview", "task")["memory"]), 6)
        self.assertIn("exceeds", self.cli("preview", "task", "--budget", "2400", ok=False))
        self.cli("forget", "goal.field1")
        self.assertEqual(self.cli("show")["revision"], 7)
        self.assertIn("Set the ANTHROPIC_API_KEY", self.cli("ask", "--model", "m", "q", ok=False))

    @patch.dict(os.environ, ANTHROPIC_API_KEY="secret", OPENAI_API_KEY="secret")
    @patch("token_optimizer.client.urlopen")
    def test_http_error(self, send):
        error = json.dumps({"error":{"message":"model not found secret " + "x"*600}}).encode()
        send.side_effect = HTTPError("url",404,"error",{},io.BytesIO(error))
        with self.assertRaisesRegex(ValueError, "model not found") as caught:
            request("openai", "bad", "hi")
        self.assertNotIn("secret", str(caught.exception))
        self.assertLess(len(str(caught.exception)), 300)

    @patch.dict(os.environ, ANTHROPIC_API_KEY="a", OPENAI_API_KEY="o")
    @patch("token_optimizer.client.urlopen")
    def test_provider_contracts(self, send):
        reader = send.return_value.__enter__.return_value.read
        reader.side_effect = [json.dumps(x) for x in [
            dict(content=[dict(type="text",text=ANSWER)],stop_reason="end_turn"),
            dict(content=[dict(type="tool_use",name="memory_patch",input=EDIT)],stop_reason="tool_use"),
            dict(choices=[dict(message=dict(content=ANSWER),finish_reason="stop")]),
            dict(choices=[dict(message=dict(content=json.dumps(EDIT)),finish_reason="stop")])]]
        for provider in ("anthropic","openai"):
            result = turn(self.m,"q",provider,"model",max_tokens=9234)
            self.assertEqual(result["answer"], ANSWER)
            self.assertEqual(result["proposed"]["set"]["goal.current"], "weekly")
        a,b,c,d = [json.loads(call.args[0].data) for call in send.call_args_list]
        self.assertEqual(a["max_tokens"],9234)
        self.assertNotIn("tools", a)
        self.assertEqual(b["tool_choice"]["type"],"tool")
        self.assertNotIn("response_format",c)
        self.assertTrue(d["response_format"]["json_schema"]["strict"])
