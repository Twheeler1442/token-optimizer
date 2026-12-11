import json
import tempfile
import unittest
from unittest.mock import patch
from token_optimizer.memory import Memory, select
from token_optimizer.client import turn, request
from token_optimizer.__main__ import demo


class Tests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = folder.name
        self.m = self.open("project")
        self.seed = {"decisions.db":"Postgres","goal.output":"CSV","facts.shoes":"blue"}
        self.m.patch(0,self.seed,[])

    def open(self, project):
        m = Memory(self.home, project)
        self.addCleanup(m.db.close)
        return m

    def ask(self, updates, apply=True, remove=None):
        def send(provider, model, payload):
            self.payload = json.loads(payload)
            return json.dumps(dict(answer="OK",set=updates,remove=remove or [])), (100,20,0,0)
        return turn(self.m,"Switch to SQLite","test","test",accept=apply,send=send)

    def test_update_and_restart(self):
        self.ask({"decisions.db":"SQLite"})
        self.assertEqual(self.open("project").read(),(2,{**self.seed,"decisions.db":"SQLite"}))
        self.assertNotIn("facts.shoes",self.payload["memory"])
        self.assertEqual(self.m.stats()[0]["input_tokens"],100)

    def test_scope(self):
        self.assertEqual(self.open("second").read(), (0,{}))
        with self.assertRaises(ValueError):
            self.open("../second")

    def test_stale(self):
        other = self.open("project")
        self.ask({"decisions.db":"SQLite"})
        with self.assertRaises(ValueError):
            other.patch(1,{},["goal.output"])

    def test_read_only(self):
        self.assertEqual(self.ask({"goal.output":"JSON"},False)["proposed"]["base"],1)
        self.ask({})
        self.assertEqual(self.m.read(), (1,self.seed))

    def test_forget(self):
        self.ask({},remove=["decisions.db"])
        self.assertNotIn("decisions.db",self.m.read()[1])

    def test_budget(self):
        with self.assertRaises(ValueError):
            select(self.seed,budget=5)
        self.assertIn("facts.shoes",select(self.seed,"shoes?"))
        self.assertIn("facts.shoes",select(self.seed,include=["facts.shoes"]))

    def test_invalid_edits(self):
        for changes in ({"facts.shoes":"red"},{"wrong":"test"},{"goal.x":"a"*501}):
            result = self.ask(changes)
            self.assertEqual(result["answer"], "OK")
            self.assertTrue(result["warnings"])
        self.assertEqual(self.m.read(),(1,self.seed))

    def test_atomic(self):
        with self.assertRaises(ValueError):
            self.m.patch(1,{"goal.x"+str(i):"a"*500 for i in range(10)},["goal.output"])
        self.assertEqual(self.m.read(),(1,self.seed))

    def test_no_replay(self):
        for i in range(50):
            self.ask({})
        self.assertEqual(set(self.payload),{"memory","latest_user_message"})
        self.assertEqual(self.m.stats()[0]["calls"],50)
        self.assertLess(demo()["bounded_payload_chars"],demo()["replay_payload_chars"])

    @patch.dict("os.environ",ANTHROPIC_API_KEY="test",OPENAI_API_KEY="test")
    @patch("token_optimizer.client.urlopen")
    def test_providers(self, mock):
        response = mock.return_value.__enter__.return_value
        response.read.return_value = json.dumps(dict(content=[dict(type="text",text="a")],
            usage=dict(input_tokens=10,output_tokens=2,cache_read_input_tokens=3,cache_creation_input_tokens=1)))
        self.assertEqual(request("anthropic","model","hi"),("a",(14,2,3,1),None))
        response.read.return_value = json.dumps(dict(choices=[dict(message=dict(content="b"))],
            usage=dict(prompt_tokens=10,completion_tokens=2,prompt_tokens_details=dict(cached_tokens=3))))
        self.assertEqual(request("openai","model","hi"),("b",(10,2,3,0),None))
