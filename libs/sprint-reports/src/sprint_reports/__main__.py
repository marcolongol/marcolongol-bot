"""Try it on a real board: python -m sprint_reports BOARD_ID TIME_ZONE OUTPUT_FOLDER"""

import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import Jira, JiraError, burndown, details, headline, render, standup

if len(sys.argv) != 4:
    sys.exit(__doc__)
board, zone, folder = int(sys.argv[1]), ZoneInfo(sys.argv[2]), Path(sys.argv[3])
jira = Jira(*(os.environ[f"JIRA_{name}"] for name in ("URL", "EMAIL", "TOKEN")))
folder.mkdir(parents=True, exist_ok=True)
try:
    sprints = jira.active_sprints(board)
except JiraError as error:
    sys.exit(str(error))
if not sprints:
    print("No active sprint")
for number, sprint in enumerate(sprints, 1):
    report = burndown(sprint, datetime.now(zone))
    file = folder / f"burndown-{number}.png"
    file.write_bytes(render(report))
    print(headline(report), details(report), sep="\n")
    print(*(f"{label}: {value}" for label, value in standup(report)), file, sep="\n")
