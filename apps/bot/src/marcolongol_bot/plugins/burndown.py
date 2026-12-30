import os
from collections.abc import Iterator
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from errbot import BotPlugin, botcmd
from errbot.backends.base import Identifier, Message, Room
from sprint_reports import Jira, burndown, headline, render

from marcolongol_bot.schedule import Schedule

DEFAULT_SCHEDULE = "mon-fri 09:00"
HELP = """\
**Hi! I share sprint burndowns from Jira.** Ask me like this: `{p}burndown`

- `burndown` shows how this space's sprint is going
- `burndown NAME` does the same for another board
- `boards` lists the boards I know

**Admins can also set up a space:**

- `link 123 NAME` connects a Jira board; the number is in its web address
- `unlink` disconnects the board and stops the scheduled posts
- `schedule` tells you when I post here
- `schedule mon-fri 09:00` changes that, and `schedule off` stops it
"""
JIRA_FAILED = "I couldn't read that board from Jira. Please try again later."


class Burndown(BotPlugin):
    """Sprint burndowns from Jira"""

    # Storage holds one link per space, by the space's ID:
    # {"board": 123, "name": "payments", "schedule": "mon-fri 09:00" or None}

    def activate(self) -> None:
        self._jira = Jira(*(os.environ[f"JIRA_{n}"] for n in ("URL", "EMAIL", "TOKEN")))
        super().activate()
        self._checked = self._now()
        self.start_poller(30, self._post_due)

    @botcmd
    def burndown(self, msg: Message, args: str) -> str | None:
        """Show the burndown of this space's board, or of a board by name"""
        name = args.strip()
        if name:
            link = next((k for k in self._links() if _same(k["name"], name)), None)
        else:
            link = self.get(_space_id(msg.frm.room)) if msg.is_group else None
        if not link:
            return self._known_boards()
        self._post(msg.frm.room if msg.is_group else msg.frm, link)
        return None

    @botcmd
    def help(self, msg: Message, args: str) -> str:
        """Show what the bot can do"""
        # Errbot's own help also lists its internals, so config.py turns it off.
        return HELP.format(p=self._prefix)

    @botcmd
    def boards(self, msg: Message, args: str) -> str:
        """List the boards you can ask about"""
        return self._known_boards()

    @botcmd(admin_only=True)
    def link(self, msg: Message, args: str) -> Iterator[str]:
        """Link a Jira board to this space: link 123 payments"""
        board, _, name = args.strip().partition(" ")
        name = name.strip()
        if not msg.is_group:
            yield "Use this in the space that should get the reports."
            return
        if not (board.isascii() and board.isdigit() and name):
            yield (
                f"Try `{self._prefix}link 123 payments`: the number after `/boards/` in"
                " the board's address, then a short name for it."
            )
            return
        if any(
            _same(k["name"], name) and k["board"] != int(board) for k in self._links()
        ):
            yield f"Another board is already called {name}. Pick a different name."
            return
        try:
            self._jira.active_sprints(int(board))
        except Exception:
            self.log.exception("Couldn't read board %s", board)
            yield (
                f"I couldn't read board {board} from Jira, so I didn't link it."
                " Check the number and that the bot's Jira account can see it."
            )
            return
        space = _space_id(msg.frm.room)
        old = self.get(space)
        schedule = old["schedule"] if old else DEFAULT_SCHEDULE
        self[space] = {"board": int(board), "name": name, "schedule": schedule}
        yield f"Done, this space now follows {name}. {self._when(schedule)}"

    @botcmd(admin_only=True)
    def unlink(self, msg: Message, args: str) -> str:
        """Unlink this space's board and stop its posts"""
        space = _space_id(msg.frm.room) if msg.is_group else None
        if space not in self:
            return "This space has no board yet."
        name = self[space]["name"]
        del self[space]
        return f"Done, this space no longer follows {name}. I've stopped posting here."

    @botcmd(admin_only=True)
    def schedule(self, msg: Message, args: str) -> str:
        """Show or set when this space gets its report: mon-fri 09:00, or off"""
        space = _space_id(msg.frm.room) if msg.is_group else None
        if space not in self:
            return "This space has no board yet."
        text = " ".join(args.lower().split())
        if text:
            if text != "off":
                try:
                    Schedule.parse(text)
                except ValueError:
                    return (
                        f"Try `{self._prefix}schedule mon-fri 09:00`,"
                        f" `{self._prefix}schedule mon,wed 14:30` or"
                        f" `{self._prefix}schedule off`."
                    )
            self[space] = self[space] | {"schedule": None if text == "off" else text}
        return self._when(self[space]["schedule"])

    def _post_due(self) -> None:
        now = self._now()
        # The limit keeps a machine that was asleep from posting late.
        last = max(self._checked, now - timedelta(minutes=10))
        self._checked = now
        for space, link in list(self.items()):
            if link["schedule"] and Schedule.parse(link["schedule"]).due(last, now):
                try:
                    self._post(self.query_room(space), link, scheduled=True)
                except Exception:  # One space's trouble mustn't stop the others.
                    self.log.exception("Couldn't post %s", link["name"])

    def _post(
        self, to: Identifier, link: dict[str, Any], scheduled: bool = False
    ) -> None:
        # Errbot would show the text of an unexpected error in chat.
        try:
            sprints = self._jira.active_sprints(link["board"])
            reports = [burndown(sprint, self._now()) for sprint in sprints]
            posts = [(headline(report), render(report)) for report in reports]
        except Exception:
            self.log.exception("Couldn't report on board %s", link["board"])
            self.send(to, JIRA_FAILED)
            return
        if not posts and not scheduled:
            self.send(to, f"{link['name']} has no active sprint right now.")
        try:
            for number, (text, png) in enumerate(posts, 1):
                self._send_chart(to, text, png, number)
        except Exception:
            self.log.exception("Couldn't send the chart of board %s", link["board"])
            self.send(to, "I couldn't post the chart. Please try again later.")

    def _send_chart(self, to: Identifier, text: str, png: bytes, number: int) -> None:
        if self.mode == "text":  # A terminal can't show it.
            path = Path(self.bot_config.BOT_DATA_DIR) / f"burndown-{number}.png"
            path.write_bytes(png)
            self.send(to, f"{text}\n\nChart saved to {path}")
        elif webex := getattr(self._bot, "webex_teams_api", None):
            # Errbot can only send a file on its own. This keeps both in one message.
            with TemporaryDirectory() as folder:
                path = Path(folder) / "burndown.png"
                path.write_bytes(png)
                webex.messages.create(
                    roomId=to.room.id, markdown=text, files=[str(path)]
                )
        else:
            self.send(to, text)
            self.send_stream_request(
                to, BytesIO(png), "burndown.png", len(png), "image/png"
            )

    def _links(self) -> list[dict[str, Any]]:
        return list(self.values())

    def _known_boards(self) -> str:
        names = sorted(
            {k["name"].casefold(): k["name"] for k in self._links()}.values()
        )
        if not names:
            return "I don't know any boards yet. An admin can link one in a space."
        return (
            f"I know these boards: {', '.join(names)}."
            f" To see one, try `{self._prefix}burndown {names[0]}`."
        )

    def _when(self, schedule: str | None) -> str:
        if not schedule:
            return "I won't post on a schedule here."
        days, at = schedule.split()
        days = days.title().replace(",", ", ")
        zone = self.bot_config.BOT_TIME_ZONE
        return f"I'll post the burndown here {days} at {at} ({zone} time)."

    def _now(self) -> datetime:
        return datetime.now(self.bot_config.BOT_TIME_ZONE)

    @property
    def _prefix(self) -> str:
        prefix = str(self.bot_config.BOT_PREFIX)
        return prefix if prefix == "!" else f"@{prefix}"  # Reads as a mention.


def _space_id(room: Room) -> str:
    # Webex names a room by its title, which can change, but gives it an ID too.
    return str(getattr(room, "id", None) or room)


def _same(a: str, b: str) -> bool:
    return a.casefold() == b.casefold()
