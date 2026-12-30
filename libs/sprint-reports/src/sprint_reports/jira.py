"""Read-only Jira Cloud client."""

from collections.abc import Iterator
from datetime import UTC, datetime
from itertools import batched
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

from .burndown import Burndown, Change, Issue, Sprint, burndown


class JiraError(Exception):
    """A failed request. The message holds no response body or credentials."""


class Jira:
    def __init__(self, url: str, email: str, token: str) -> None:
        if not url.startswith("https://"):
            raise ValueError("The Jira URL must start with https://")
        self._url = url.rstrip("/")
        self._session = requests.Session()
        self._session.auth = (email, token)
        # POST is safe to retry: the only one we send is a read.
        retry = Retry(
            total=4,
            backoff_factor=1,
            status_forcelist=(429, 502, 503, 504),
            allowed_methods=("GET", "POST"),
            raise_on_status=False,
        )
        self._session.mount("https://", HTTPAdapter(max_retries=retry))

    def burndowns(
        self, board_id: int, now: datetime, ready_status: str = "Ready for QA"
    ) -> list[Burndown]:
        """One burndown per active sprint. Days are cut in now's time zone."""
        sprints = self._active_sprints(board_id)
        if not sprints:
            return []
        config = self._call("GET", f"/rest/agile/1.0/board/{board_id}/configuration")
        columns = [
            {status["id"] for status in column["statuses"]}
            for column in config["columnConfig"]["columns"]
        ]
        # Jira treats the last column with statuses as the done column.
        done: set[str] = next((c for c in reversed(columns) if c), set())
        # Boards can also count issues (no field) or estimate time (a built-in field).
        points_field = config.get("estimation", {}).get("field", {}).get("fieldId")
        if points_field and not points_field.startswith("customfield_"):
            points_field = None
        return [
            burndown(
                s,
                self._issues(config["filter"]["id"], s.id, points_field),
                done,
                now,
                ready_status,
            )
            for s in sprints
        ]

    def _active_sprints(self, board_id: int) -> list[Sprint]:
        # Not paginated: a page holds 50, far more than any board runs at once.
        page = self._call(
            "GET", f"/rest/agile/1.0/board/{board_id}/sprint", {"state": "active"}
        )
        return [
            Sprint(s["id"], s["name"], _time(s["startDate"]), _time(s["endDate"]))
            for s in page["values"]
        ]

    def _issues(
        self, filter_id: str, sprint_id: int, points_field: str | None
    ) -> list[Issue]:
        fields = ["status", "created", "issuetype", *filter(None, [points_field])]
        found = [
            issue
            for page in self._pages(
                "GET",
                "/rest/api/3/search/jql",
                {
                    # The board's filter leaves out what the board doesn't show.
                    "jql": f"filter = {filter_id} AND sprint = {sprint_id}",
                    "fields": ",".join(fields),
                    "maxResults": 100,
                },
            )
            for issue in page["issues"]
            if not issue["fields"]["issuetype"]["subtask"]
        ]
        changes = self._changes([i["id"] for i in found], sprint_id, points_field)
        return [
            Issue(
                key=i["key"],
                created=_time(i["fields"]["created"]),
                status=i["fields"]["status"]["id"],
                status_name=i["fields"]["status"]["name"],
                points=i["fields"].get(points_field) if points_field else None,
                changes=tuple(sorted(changes.get(i["id"], []), key=lambda c: c.at)),
            )
            for i in found
        ]

    def _changes(
        self, issue_ids: list[str], sprint_id: int, points_field: str | None
    ) -> dict[str, list[Change]]:
        changes: dict[str, list[Change]] = {}
        for batch in batched(issue_ids, 1000, strict=False):
            for page in self._pages(
                "POST", "/rest/api/3/changelog/bulkfetch", {"issueIdsOrKeys": batch}
            ):
                for log in page["issueChangeLogs"]:
                    changes.setdefault(log["issueId"], []).extend(
                        change
                        for history in log["changeHistories"]
                        for item in history["items"]
                        if (change := _change(history, item, sprint_id, points_field))
                    )
        return changes

    def _pages(self, method: str, path: str, params: dict[str, Any]) -> Iterator[Any]:
        while True:
            page = self._call(method, path, params)
            yield page
            if not page.get("nextPageToken"):
                return
            params = params | {"nextPageToken": page["nextPageToken"]}

    def _call(
        self, method: str, path: str, params: dict[str, Any] | None = None
    ) -> Any:
        try:
            response = self._session.request(
                method,
                self._url + path,
                params=params if method == "GET" else None,
                json=params if method == "POST" else None,
                timeout=30,
            )
        except requests.RequestException as error:
            raise JiraError(f"Couldn't reach Jira ({type(error).__name__})") from error
        if response.status_code == 401:
            raise JiraError(
                f"Jira answered 401 for {path}. Check the email, token and scopes."
                " A token with scopes needs the api.atlassian.com URL (see README)."
            )
        if not response.ok:
            raise JiraError(f"Jira answered {response.status_code} for {path}")
        return response.json()


def _change(
    history: dict[str, Any],
    item: dict[str, Any],
    sprint_id: int,
    points_field: str | None,
) -> Change | None:
    at = _time(history["created"])
    if item.get("fieldId") == "status":
        return Change(at, "status", item["from"])
    if points_field and item.get("fieldId") == points_field:
        value = item.get("fromString")
        return Change(at, "points", float(value) if value else None)
    # The sprint field's ID differs per site. "from" looks like "12, 34".
    if item.get("field") == "Sprint":
        sprints = (item.get("from") or "").replace(" ", "").split(",")
        return Change(at, "in_sprint", str(sprint_id) in sprints)
    return None


def _time(value: str | int) -> datetime:
    # The changelog schema says ISO text, but Jira's own example shows epoch seconds.
    if isinstance(value, int):
        return datetime.fromtimestamp(value / 1000 if value > 1e11 else value, UTC)
    return datetime.fromisoformat(value)
