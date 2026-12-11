from pathlib import Path
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1] / "standalone"


class Standalone(unittest.TestCase):
    def test_upload_and_prompt_match(self):
        name = "token-optimizer/SKILL.md"
        with ZipFile(ROOT / "token-optimizer.zip") as package:
            self.assertEqual(package.namelist(), [name])
            self.assertIsNone(package.testzip())
            skill = package.read(name).decode("utf-8")
        self.assertEqual(skill, (ROOT / name).read_text(encoding="utf-8"))
        self.assertTrue(skill.startswith("---\nname: token-optimizer\ndescription: "))
        self.assertEqual(skill.split("\n---\n\n", 1)[1],
                         (ROOT / "Token_Optimizer_Prompt.txt").read_text(encoding="utf-8"))
