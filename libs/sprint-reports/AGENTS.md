# libs/sprint-reports

Turns a Jira board's active sprints into burndown data and a PNG.
See the root `AGENTS.md` for general rules and `PROJECT.md` for the burndown rules.

- **Never import Errbot or a chat SDK.** The caller gets data and PNG bytes and decides
  how to send them.
- Keep three parts separate: fetching from Jira, calculating, drawing. `jira.py` returns
  sprint data and knows nothing about reports. The calculation is pure: no network, no clock
  (pass "now" in), so tests need no mocks. `README.md` lists what goes in which file.
- Read columns, statuses and the estimation field from the board configuration. Never
  hardcode a status name or custom field ID.
- Handle Jira's pagination and rate limits (HTTP 429 with `Retry-After`).
- Store and compare times with a time zone. Days are cut in the configured time zone.
- Test the calculation with made-up changelogs: scope added, issue reopened, estimate
  changed, unestimated issue, weekend, subtask ignored, issue removed.
- Match the reference chart in `burndown-reference.png`, and look at the
  output after changing the drawing.
- It's versioned on its own (`libs` release group), so a report change is a
  `feat(sprint-reports)` or `fix(sprint-reports)` commit.
