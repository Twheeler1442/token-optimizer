"""Rebuild the no-install variants from the portable prompt with Python 3."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
HEADER = """---
name: token-optimizer
description: Use when someone asks to activate Token Optimizer, maintain compact project decisions, create a portable project checkpoint, or resume from one without installing a CLI.
---

"""


def build():
    body = (ROOT / "Token_Optimizer_Prompt.txt").read_text(encoding="utf-8")
    name = "token-optimizer/SKILL.md"
    data = (HEADER + body).encode("utf-8")
    (ROOT / name).parent.mkdir(exist_ok=True)
    (ROOT / name).write_bytes(data)
    with ZipFile(ROOT / "token-optimizer.zip", "w") as z:
        info = ZipInfo(name)
        info.external_attr = 0o100644 << 16
        z.writestr(info, data)


if __name__ == "__main__":
    build()
