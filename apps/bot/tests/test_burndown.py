"""Runs the plugin in a real Errbot with a fake Jira. All data is made up."""

import logging
import os
import re
import runpy
from datetime import datetime, timedelta
from pathlib import Path
from queue import Empty
from unittest.mock import Mock, patch

import pytest
from errbot.backends.base import Message, Stream
from errbot.backends.test import (
    TestBackend,
    TestBot,
    TestOccupant,
    TestPerson,
    TestRoom,
)
from errbot.bootstrap import bot_config_defaults
from sprint_reports import JiraError
from sprint_reports.sprint import Issue, Sprint

from marcolongol_bot.storage.file_storage import FileStorage

pytest_plugins = ["errbot.backends.test"]

CONFIG_FILE = str(Path(__file__).parents[1] / "config.py")
# Nx passes on the developer's .env, which the tests mustn't depend on.
SETTINGS = {
    "BOT_ADMINS": "you@example.com",
    "BOT_COMPANY_DOMAINS": "example.com",
    "BOT_BACKEND": "Text",
}
with patch.dict(os.environ, SETTINGS):
    CONFIG = runpy.run_path(CONFIG_FILE)
TZ = CONFIG["BOT_TIME_ZONE"]
extra_plugin_dir = CONFIG["BOT_EXTRA_PLUGIN_DIR"]
# The real access rules and storage, so the tests cover them.
extra_config = {
    name: CONFIG[name]
    for name in (
        "BOT_ADMINS",
        "BOT_TIME_ZONE",
        "STORAGE",
        "BOT_EXTRA_STORAGE_PLUGINS_DIR",
        "ACCESS_CONTROLS",
        "ACCESS_CONTROLS_DEFAULT",
    )
}
# Errbot's test helper needs its echo command, from Utils.
extra_config["CORE_PLUGINS"] = (*CONFIG["CORE_PLUGINS"], "Utils")
ADMIN, COLLEAGUE, OUTSIDER = "@you@example.com", "@ana@example.com", "@eve@evil.test"


class FakeJira:
    def __init__(self):
        start = datetime.now(TZ) - timedelta(2)
        issue = Issue("DEMO-1", start, "1", 3)
        self.sprints = [
            Sprint("Sprint 42", start, start + timedelta(12), (issue,), frozenset("5"))
        ]
        self.asked = []

    def active_sprints(self, board):
        self.asked.append(board)
        if board == 404:
            raise JiraError("Jira answered 404 for /private/path")
        return self.sprints


@pytest.fixture(autouse=True)
def credentials(monkeypatch):
    for name in ("URL", "EMAIL", "TOKEN"):
        monkeypatch.setenv(f"JIRA_{name}", "https://jira.example")


@pytest.fixture
def chat(credentials, testbot):
    plugin = testbot.bot.plugin_manager.get_plugin_obj_by_name("Burndown")
    plugin._jira = FakeJira()

    def say(text, who=ADMIN, room="team"):
        msg = Message(text)
        if room:
            msg.to = TestRoom(room, bot=testbot.bot)
            msg.frm = TestOccupant(who, msg.to)
        else:
            msg.to, msg.frm = testbot.bot.bot_identifier, TestPerson(who)
        testbot.bot.callback_message(msg)
        return testbot.pop_message()

    say.plugin, say.next = plugin, testbot.pop_message
    return say


def silent(chat):
    with pytest.raises(Empty):
        chat.next(timeout=0.3)
    return True


def test_link_then_ask_in_the_space(chat):
    assert "now follows payments" in chat("!link 12 payments")
    assert "ideal line" in chat("!burndown", COLLEAGUE)
    assert chat.next().startswith(b"\x89PNG")
    assert chat.plugin._jira.asked == [12, 12]


@pytest.mark.parametrize("who", [ADMIN, COLLEAGUE])
@pytest.mark.parametrize("command", ["burndown", "burndown payments"])
def test_a_board_stays_in_its_space(chat, who, command):
    chat("!link 12 payments")
    for room, answer in ((None, "in its own space"), ("elsewhere", "no board yet")):
        reply = chat(f"!{command}", who, room)
        assert answer in reply and "payments" not in reply
    assert silent(chat)


@pytest.mark.parametrize("command", ["link 12 x", "unlink", "schedule off"])
def test_only_admins_change_things(chat, command):
    chat("!link 12 payments")
    for who in (COLLEAGUE, OUTSIDER):
        assert "bot-admin" in (reply := chat(f"!{command}", who)) or (
            "not allowed" in reply
        )
    assert chat.plugin["team"]["name"] == "payments"
    assert chat.plugin["team"]["schedule"]


@pytest.mark.parametrize("who", [OUTSIDER, "@ana@example.com.evil.test", "None"])
@pytest.mark.parametrize("command", ["burndown", "help"])
def test_outsiders_get_nothing(chat, who, command):
    chat("!link 12 payments")
    assert "not allowed" in chat(f"!{command}", who, room=None)


def test_link_checks_its_input_and_the_board(chat):
    assert "/boards/" in chat("!link payments")
    assert "/boards/" in chat("!link 12")
    assert "in the space" in chat("!link 12 payments", room=None)
    reply = chat("!link 404 payments")
    assert "didn't link" in reply and "private" not in reply
    assert not list(chat.plugin.keys())
    chat("!link 12 payments")
    # Refusing a taken name would reveal another space's board.
    assert "now follows payments" in chat("!link 13 payments", room="other")


def test_relinking_keeps_the_schedule(chat):
    chat("!link 12 payments")
    assert "Mon at 10:30" in chat("!schedule Mon 10:30")
    assert "Mon at 10:30" in chat("!link 13 checkout")
    assert "won't post" in chat("!schedule off")
    assert "schedule mon-fri" in chat("!schedule whenever")
    assert "won't post" in chat("!schedule")


def test_unlink(chat):
    assert "no board" in chat("!unlink")
    chat("!link 12 payments")
    assert "no longer follows payments" in chat("!unlink")
    assert "no board yet" in chat("!burndown")


def test_jira_trouble_stays_out_of_the_chat(chat):
    chat("!link 12 payments")
    chat.plugin["team"] = chat.plugin["team"] | {"board": 404}
    reply = chat("!burndown")
    assert "try again later" in reply and "private" not in reply


def test_no_active_sprint(chat):
    chat("!link 12 payments")
    chat.plugin._jira.sprints = []
    assert "no active sprint" in chat("!burndown")
    make_due(chat.plugin)
    assert silent(chat)


def make_due(plugin):
    now = datetime(2026, 1, 5, 9, 0, 10, tzinfo=TZ)
    plugin._checked = now - timedelta(seconds=30)
    plugin._now = lambda: now
    plugin._post_due()


def test_scheduled_posts(chat):
    chat("!link 404 broken")
    chat.plugin["broken"] = {"board": 404, "name": "b", "schedule": "mon 09:00"}
    chat("!link 12 payments")
    chat("!link 12 payments", room="quiet")
    chat("!schedule off", room="quiet")
    make_due(chat.plugin)
    # One board fails, one posts, one is off.
    replies = [chat.next() for _ in range(3)]
    assert any("try again later" in r for r in replies if isinstance(r, str))
    assert sum(isinstance(r, bytes) for r in replies) == 1
    chat.plugin._post_due()
    assert silent(chat)


def test_a_late_check_does_not_post(chat):
    chat("!link 12 payments")
    now = datetime(2026, 1, 5, 11, tzinfo=TZ)
    chat.plugin._checked = now - timedelta(hours=3)
    chat.plugin._now = lambda: now
    chat.plugin._post_due()
    assert silent(chat)


def test_time_zone_is_the_containers(monkeypatch, tmp_path):
    monkeypatch.setenv("BOT_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("TZ", "Asia/Tokyo")
    assert runpy.run_path(CONFIG_FILE)["BOT_TIME_ZONE"].key == "Asia/Tokyo"


@pytest.mark.parametrize(
    "text",
    [
        "Sprint Bot burndown",
        "sprint bot !burndown",
        "Sprint burndown",
        "Sprint Bot, burndown",
        "!burndown",
        "@Sprint Bot burndown",
    ],
)
def test_webex_mentions(monkeypatch, tmp_path, text):
    for name, value in {
        "BOT_BACKEND": "CiscoWebexTeams",
        "WEBEX_TOKEN": "fake",
        "BOT_DATA_DIR": str(tmp_path),
    }.items():
        monkeypatch.setenv(name, value)
    with patch("webexpythonsdk.WebexAPI") as api:
        api.return_value.people.me.return_value.displayName = "Sprint Bot"
        config = runpy.run_path(CONFIG_FILE)
    names = [n for n in config if n.startswith("BOT_") and "PREFIX" in n]
    bot = TestBot(extra_config={"BOT_ASYNC": False} | {n: config[n] for n in names})
    bot_config_defaults(bot.bot_config)
    errbot = TestBackend(bot.bot_config)
    errbot.commands = {"burndown": None}
    msg = Message(text, frm=TestPerson("a"), to=TestPerson("b"))
    with patch.object(errbot, "_process_command") as run:
        errbot.process_message(msg)
    assert run.call_args.args[1] == "burndown"


def test_links_survive_a_restart(chat):
    chat("!link 12 payments")
    chat("!link 13 checkout", room="other")
    chat("!unlink", room="other")
    folder = Path(chat.plugin.bot_config.BOT_DATA_DIR)
    saved = FileStorage(folder / "Burndown.pickle")
    assert saved.keys() == ["team"]
    assert saved.get("team")["name"] == "payments"


def test_the_upload_file_lasts_until_the_backend_closes_it(chat, monkeypatch):
    # The Webex backend reads the file by name on another thread, then closes it.
    streams = []

    def request(to, file, *rest):
        streams.append(Stream(to, file, *rest))

    monkeypatch.setattr(chat.plugin, "send_stream_request", request)
    chat.plugin._send_chart(TestPerson(ADMIN), "text", b"\x89PNG", 1)
    path = Path(streams[0].raw.name)
    assert path.read_bytes() == b"\x89PNG"
    streams[0].close()
    assert not path.exists()


def test_sending_trouble_stays_out_of_the_chat(chat, monkeypatch):
    chat("!link 12 payments")
    broken = Mock(side_effect=RuntimeError("private"))
    monkeypatch.setattr(chat.plugin, "_send_chart", broken)
    assert chat("!burndown") == "I couldn't post the chart. Please try again later."


def test_help_shows_only_our_commands(chat):
    text = chat("!help", COLLEAGUE)
    for command in ("burndown", "link", "unlink", "schedule"):
        assert f"{command} " in text
    assert "rrbot" not in text and "about" not in text


def test_commands_read_as_mentions(chat):
    chat.plugin.bot_config.BOT_PREFIX = "Sprint Bot "
    assert "@Sprint Bot burndown" in chat.plugin.help(None, "")


def test_the_image_and_dev_shell_use_the_same_webex_backend():
    root = Path(CONFIG_FILE).parents[2]
    commits = [
        set(re.findall(r"webex-teams(?:\.git#|/)([0-9a-f]{40})", file.read_text()))
        for file in (root / "flake.nix", root / "apps/bot/Dockerfile")
    ]
    assert commits[0] == commits[1] and len(commits[0]) == 1


def test_messages_stay_out_of_the_log(monkeypatch, tmp_path, caplog):
    monkeypatch.setenv("BOT_BACKEND", "CiscoWebexTeams")
    monkeypatch.setenv("WEBEX_TOKEN", "fake")
    monkeypatch.setenv("BOT_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(logging.getLogger(), "filters", [])
    with patch("webexpythonsdk.WebexAPI") as api:
        api.return_value.people.me.return_value.displayName = "Sprint Bot"
        runpy.run_path(CONFIG_FILE)
    with caplog.at_level(logging.INFO):
        logging.info("Message from ana@example.com: hello")
        logging.info("WebSocket Opened")
    assert caplog.messages == ["WebSocket Opened"]
