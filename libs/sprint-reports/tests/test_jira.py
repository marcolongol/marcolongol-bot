"""The fake answers copy the shapes in Jira's API docs; the data is made up."""

from datetime import UTC, datetime
from unittest.mock import Mock

import pytest
import requests

from sprint_reports import Jira, JiraError, burndown

NOW = datetime(2026, 1, 7, 12, tzinfo=UTC)
JAN_6 = 1767700800  # noon UTC, in epoch seconds


def issue(id_, status, points, subtask=False):
    return {
        "id": id_,
        "key": f"DEMO-{id_}",
        "fields": {
            "status": {"id": status, "name": "Ready for QA"},
            "created": "2026-01-01T10:00:00.000+0000",
            "issuetype": {"subtask": subtask},
            "customfield_1": points,
        },
    }


def change(created, **item):
    return {"created": created, "items": [item]}


def answers(**override):
    return {
        "sprint": [
            {
                "values": [
                    {
                        "id": 7,
                        "name": "Sprint 42",
                        "startDate": "2026-01-05T09:00:00.000Z",
                        "endDate": "2026-01-16T17:00:00.000Z",
                    }
                ]
            }
        ],
        "configuration": [
            {
                "filter": {"id": "1001"},
                "columnConfig": {
                    "columns": [
                        {"name": "To do", "statuses": [{"id": "1"}]},
                        {"name": "Done", "statuses": [{"id": "5"}, {"id": "6"}]},
                        {"name": "Empty", "statuses": []},
                    ]
                },
                "estimation": {"type": "field", "field": {"fieldId": "customfield_1"}},
            }
        ],
        "jql": [
            {"issues": [issue("1", "6", 3.0)], "nextPageToken": "next"},
            {"issues": [issue("2", "1", 5.0), issue("3", "1", 9.0, subtask=True)]},
        ],
        "bulkfetch": [
            {
                "issueChangeLogs": [
                    {
                        "issueId": "1",
                        "changeHistories": [
                            change(JAN_6, fieldId="status", **{"from": "1"})
                        ],
                    }
                ],
                "nextPageToken": "more",
            },
            {
                "issueChangeLogs": [
                    {
                        "issueId": "2",
                        "changeHistories": [
                            change(
                                "2026-01-06T12:00:00.000+0000",
                                field="Sprint",
                                fieldId="customfield_9",
                                **{"from": "3, 17"},
                            ),
                            change(
                                "2026-01-07T09:00:00.000+0000",
                                fieldId="customfield_1",
                                fromString="2",
                            ),
                            change(JAN_6, field="summary", fieldId="summary"),
                        ],
                    }
                ]
            },
        ],
    } | override


@pytest.fixture
def jira(monkeypatch):
    def connect(replies):
        def request(self, method, url, **kwargs):
            sent.append((method, url, kwargs))
            body = replies[url.rsplit("/", 1)[1]].pop(0)
            return Mock(ok=True, json=lambda: body)

        monkeypatch.setattr(requests.Session, "request", request)
        return Jira("https://jira.example/", "me", "secret")

    sent = []
    connect.sent = sent
    return connect


def test_reads_a_board(jira):
    [sprint] = jira(answers()).active_sprints(1)
    b = burndown(sprint, NOW)
    # Issue 1 is done on the 6th. Issue 2 joins that day with 2 points, 5 since today.
    assert b.points == [3, 3, 2, 5]
    assert b.added == {2: 2, 3: 3}
    assert b.total.issues == 2  # the subtask is left out
    # Issue 1 is done, so its status name doesn't count.
    assert (b.ready.points, b.ready.issues) == (5, 1)
    tokens = [
        (kw.get("params") or kw.get("json") or {}).get("nextPageToken")
        for _, _, kw in jira.sent
    ]
    assert tokens == [None, None, None, "next", None, "more"]
    assert jira.sent[2][2]["params"]["jql"] == "filter = 1001 AND sprint = 7"


def test_no_active_sprint(jira):
    assert jira(answers(sprint=[{"values": []}])).active_sprints(1) == []


@pytest.mark.parametrize(
    "estimation",
    [
        {"type": "issueCount"},
        {"type": "field", "field": {"fieldId": "timeoriginalestimate"}},
    ],
)
def test_board_without_story_points(jira, estimation):
    replies = answers()
    replies["configuration"][0]["estimation"] = estimation
    [sprint] = jira(replies).active_sprints(1)
    b = burndown(sprint, NOW)
    assert (b.total.points, b.total.issues) == (0, 2)


def test_errors_hide_the_response_and_credentials(monkeypatch):
    reply = Mock(ok=False, status_code=401, text="private details")
    monkeypatch.setattr(requests.Session, "request", lambda *a, **k: reply)
    with pytest.raises(JiraError) as error:
        Jira("https://jira.example", "me", "secret").active_sprints(1)
    assert "401" in str(error.value)
    assert "private" not in str(error.value) and "secret" not in str(error.value)


def test_refuses_plain_http():
    with pytest.raises(ValueError, match="https"):
        Jira("http://jira.example", "me", "secret")
