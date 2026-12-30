# sprint-reports

Turns the active sprints of a Jira Cloud board into burndown data and charts. It only reads
from Jira. Rules for agents: [AGENTS.md](AGENTS.md).

```python
jira = Jira("https://example.atlassian.net", email, token)
for report in jira.burndowns(board_id, datetime.now(ZoneInfo("Europe/London"))):
    print(headline(report), details(report))
    png = render(report)
```

## Try it on a real board

1. Create `.env` in the repo root (git ignores it):

   ```sh
   JIRA_URL=https://example.atlassian.net
   JIRA_EMAIL=you@example.com
   JIRA_TOKEN=your-api-token
   ```

   A token **with scopes** (recommended) only works with another URL:
   `https://api.atlassian.com/ex/jira/CLOUD_ID`. Find the ID at
   `https://example.atlassian.net/_edge/tenant_info`. It needs these read-only scopes:
   `read:board-scope.admin:jira-software`, `read:project:jira`,
   `read:sprint:jira-software`, `read:issue-details:jira`, `read:jql:jira` and
   `read:jira-work`.

2. Run it with your board's ID, the number after `/boards/` in its URL:

   ```sh
   uv run --env-file .env python -m sprint_reports 123 Europe/London reports
   ```

The charts are saved in `reports/`, which git also ignores. The
[Inter](https://github.com/rsms/inter) font is included under its own license, in
`src/sprint_reports/fonts/LICENSE.txt`.
