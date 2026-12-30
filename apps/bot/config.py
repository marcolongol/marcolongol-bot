"""Errbot settings. Started from `errbot --init`."""

import logging
import os
from pathlib import Path
from zoneinfo import ZoneInfo

import marcolongol_bot


def _emails(name: str, default: str) -> list[str]:
    return [e.strip().lower() for e in os.environ.get(name, default).split(",")]


_package = Path(marcolongol_bot.__file__).parent

BACKEND = "Text"
STORAGE = "File"
BOT_EXTRA_STORAGE_PLUGINS_DIR = str(_package / "storage")
BOT_EXTRA_PLUGIN_DIR = str(_package / "plugins")

_admins = _emails("BOT_ADMINS", "you@example.com")
_domains = _emails("BOT_COMPANY_DOMAINS", "example.com")
# The text backend writes people as "@email", or "#room/email" in a room.
BOT_ADMINS = tuple(p + e for e in _admins for p in ("@", "#*/"))
BOT_TIME_ZONE = ZoneInfo(os.environ.get("BOT_TIME_ZONE", "UTC"))

ACCESS_CONTROLS_DEFAULT = {"allowusers": (*BOT_ADMINS, *(f"*@{d}" for d in _domains))}
# Admin commands act on the space they're sent in, so allow them in spaces.
ACCESS_CONTROLS = {"Burndown:*": {"allowmuc": True}}
# The others include a web server and installing plugins from chat.
CORE_PLUGINS = ("ACLs", "CommandNotFoundFilter", "Help", "TextCmds")

BOT_DATA_DIR = os.environ.get("BOT_DATA_DIR", str(Path(__file__).parent / "tmp"))
Path(BOT_DATA_DIR).mkdir(parents=True, exist_ok=True)
AUTOINSTALL_DEPS = False

BOT_LOG_FILE = str(Path(BOT_DATA_DIR) / "errbot.log")
BOT_LOG_LEVEL = logging.INFO
TEXT_DEMO_MODE = True  # Shows each answer once instead of in six formats.
