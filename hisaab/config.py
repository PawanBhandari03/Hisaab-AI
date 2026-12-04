from __future__ import annotations

import functools
import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
INBOX = DATA / "inbox"
RUNTIME = ROOT / "runtime"
load_dotenv(ROOT / ".env")

CACHE = Path(os.environ.get("HISAAB_CACHE") or ROOT / ".cache")


def env(name: str) -> str:
    return os.environ.get(name, "").strip()


@functools.cache
def rules() -> dict[str, Any]:
    return yaml.safe_load((DATA / "rules.yaml").read_text(encoding="utf-8"))


def model(role: str) -> str:
    return rules()["models"][role]
