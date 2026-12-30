"""Errbot settings. Started from `errbot --init`."""

import logging
import os
from pathlib import Path
from zoneinfo import ZoneInfo

import marcolongol_bot


def _emails(name: str, default: str) -> list[str]:
    return [e.strip().lower() for e in os.environ.get(name, default).split(",")]


def _time_zone() -> ZoneInfo:
    """The machine's or container's own zone, by name so clock changes work."""
    linked = os.path.realpath("/etc/localtime").partition("zoneinfo/")[2]
    return ZoneInfo(os.environ.get("TZ") or linked or "UTC")


_package = Path(marcolongol_bot.__file__).parent
_admins = _emails("BOT_ADMINS", "you@example.com")
_domains = _emails("BOT_COMPANY_DOMAINS", "example.com")

BACKEND = os.environ.get("BOT_BACKEND", "Text")
BOT_EXTRA_BACKEND_DIR = os.environ.get("WEBEX_BACKEND_DIR")
BOT_EXTRA_PLUGIN_DIR = str(_package / "plugins")
# TODO: go back to Errbot's default storage and delete marcolongol_bot/storage once
# https://github.com/errbotio/errbot/pull/1790 is released (not in 6.2.1).
STORAGE = "File"
BOT_EXTRA_STORAGE_PLUGINS_DIR = str(_package / "storage")

# The others include a web server and installing plugins from chat. Our plugin has its
# own help, because Errbot's also lists its internals.
CORE_PLUGINS = ("ACLs", "CommandNotFoundFilter")
BOT_ADMINS = tuple(_admins)
BOT_TIME_ZONE = _time_zone()

if BACKEND == "Text":
    CORE_PLUGINS += ("TextCmds",)
    # The text backend writes people as "@email", or "#room/email" in a room.
    BOT_ADMINS = tuple(p + e for e in _admins for p in ("@", "#*/"))
    TEXT_DEMO_MODE = True  # Shows each answer once instead of in six formats.
else:
    from webexpythonsdk import WebexAPI

    BOT_IDENTITY = {"TOKEN": os.environ["WEBEX_TOKEN"]}
    # In a space, Webex only delivers messages that mention the bot, and they start
    # with its name. People can shorten a mention to the first word.
    _name = WebexAPI(BOT_IDENTITY["TOKEN"]).people.me().displayName
    _first = _name.split()[0]
    _names = (_name, _first, f"@{_name}", f"@{_first}")
    BOT_PREFIX = f"{_name} "
    BOT_ALT_PREFIXES = (*_names, *(f"{n} !" for n in _names), "!")
    BOT_ALT_PREFIX_SEPARATORS = (",", ":", " ")
    BOT_ALT_PREFIX_CASEINSENSITIVE = True
    BOT_PREFIX_OPTIONAL_ON_CHAT = True
    # The backend logs every message it gets, with the sender.
    logging.getLogger().addFilter(lambda r: not str(r.msg).startswith("Message from "))

ACCESS_CONTROLS_DEFAULT = {"allowusers": (*BOT_ADMINS, *(f"*@{d}" for d in _domains))}
# Admin commands act on the space they're sent in, so allow them in spaces.
ACCESS_CONTROLS = {"Burndown:*": {"allowmuc": True}}

# Each backend gets its own folder: they name spaces differently.
BOT_DATA_DIR = os.environ.get(
    "BOT_DATA_DIR", str(Path(__file__).parent / "tmp" / BACKEND)
)
Path(BOT_DATA_DIR).mkdir(parents=True, exist_ok=True)
# The terminal is for chatting in text mode. Otherwise the log goes there, not to a file
# that would grow forever.
BOT_LOG_FILE = str(Path(BOT_DATA_DIR) / "errbot.log") if BACKEND == "Text" else None
BOT_LOG_LEVEL = logging.INFO
AUTOINSTALL_DEPS = False
