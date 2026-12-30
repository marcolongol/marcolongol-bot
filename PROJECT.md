# Project

## Goal

A Webex bot that watches the active sprint of a Jira board and shows the team how it's
going, both on a schedule and on request. It must be able to move to Slack or Discord
without changes to the report logic.

We found no ready-made Webex bot that does this.

## Version 1

**In scope**

- One report: the **burndown** of each active sprint, as a PNG with a short text line.
- Story points as the main figure, with issue count alongside.
- Standup figures drawn in the chart: work closed since the last workday, work ready for QA,
  and what would be left if that work passes.
- Scheduled posts, with days and time set per space, and on-demand requests.
- Admins link a Jira board to a Webex space through chat.
- Anyone in the company can request a report in a space that has a linked board.

**Out of scope:** burnup, pace summary, risk list, Slack and Discord, AI features, an MCP
server, a web interface, closed or future sprints, and any write to Jira.

## Behavior

**Permissions**

| Who                                | Can                                                                      |
| ---------------------------------- | ------------------------------------------------------------------------ |
| Admins (emails listed in config)   | Link and unlink boards, change a space's schedule, plus everything below |
| Anyone with a company email domain | Request the burndown of a space's board, in that space                   |
| Everyone else                      | Nothing                                                                  |

The company check covers who _asks_. External guests in a space can still see what is
posted there.

**Linking:** one board per space. A board's name and reports appear only in the space it's linked
in, never in a direct message or another space.

**Commands:** `!burndown` for everyone in the company; `!link NUMBER NAME`,
`!unlink` and `!schedule [mon-fri 09:00 | off]` for admins, in the space they apply to. Linking
reads the board from Jira first, so a wrong number is caught.

**Schedule:** Monday to Friday at 09:00 by default, in the container's time zone. Posts
missed while the bot is down are not sent late. If Jira fails at that time, the bot says so.

**Active sprints:** one chart for each active sprint. With none active, a request gets a
plain answer and a scheduled post is skipped.

## Burndown rules

- **Done** means the issue is in the board's last column that has statuses, as Jira defines it.
- History is rebuilt from Jira's issue changelog. There are no daily snapshots.
- Subtasks are excluded.
- Unestimated issues count as 0 points, and the report says how many there are.
- Work finished before the sprint started isn't counted.
- Scope added mid-sprint, including raised estimates, raises the line and is marked on the
  chart.
- "Ahead" or "behind" compares the work left with the ideal line at that moment, which
  falls evenly through each workday.
- If nothing is estimated, the report shows issues only.
- **Closed yesterday** covers midnight to midnight. After a weekend it starts on Friday. It's
  left out on the sprint's first day.
- **Ready for QA** counts open work in the status with that name right now. The name is a
  parameter, `ready_status`.
- The ideal line runs from the points committed at sprint start to 0 at sprint end, and
  stays flat on weekends. There is no holiday calendar.

**Known gap, to check early:** issues removed from a sprint may be missing when we list
that sprint's issues, which would make past days lower than in Jira's own chart. Compare
the first real chart with Jira's before trusting it.

## Chart style

![Reference burndown chart with made-up data](libs/sprint-reports/burndown-reference.png)

This image is the visual reference (made-up data). Keep: a headline that states the
result, the key numbers below it, one points line with issue counts in the labels, a blue
line over a light fill, a dashed gray ideal line, shaded weekends, and the Inter font bundled
in the image. Never use two y-axes. Don't ship matplotlib's default look.

The darker slice is the work closed since the last workday. The orange drop from today's dot
shows where the line lands if all "Ready for QA" work passes. Without estimates, the line shows
issues instead.

## Architecture (planned)

```mermaid
flowchart LR
    chat[Webex] <-->|websocket + API| bot[apps/bot<br/>Errbot plugin]
    bot --> lib[libs/sprint-reports]
    lib -->|read-only| jira[Jira Cloud]
    bot --> store[(Errbot storage<br/>persistent volume)]
```

| Path                  | Role                                                  | Knows about              |
| --------------------- | ----------------------------------------------------- | ------------------------ |
| `apps/bot`            | Commands, permissions, board links, schedule, sending | Errbot, `sprint-reports` |
| `apps/bot/chart`      | Helm chart                                            | Kubernetes               |
| `libs/sprint-reports` | Jira client, burndown calculation, chart rendering    | Jira, matplotlib         |

Errbot is the chat abstraction. Don't add another provider interface on top of it.

**Useful Jira endpoints** (all `GET` unless noted):

- `/rest/agile/1.0/board/{boardId}/configuration`: columns, their statuses and the
  estimation field, so nothing is hardcoded
- `/rest/agile/1.0/board/{boardId}/sprint?state=active`
- `/rest/api/3/search/jql` with the board's filter and the sprint. It needs fewer token
  scopes than the board's own issue endpoints, whose `/rest/agile/1.0` versions stop working
  on 30 January 2027.
- `POST /rest/api/3/changelog/bulkfetch` (a read, despite the `POST`)

## Deployment (planned)

- This repo builds the image and the Helm chart and publishes both to GHCR.
- The separate `homelab-cluster` repo deploys them with Flux, in the bot's own namespace,
  with settings from 1Password, hourly volume backups and one replica.
- There is no network policy, like the other apps there. The bot accepts no connections.
- The bot stays separate from OpenClaw, n8n and other personal automation.

**Blocker for going live, not for development:** the owner must confirm that the employer
allows a Jira token and sprint data on personal infrastructure.

## Releases

`nx release` with conventional commits, as in `marcolongo.dev`: `{projectName}@{version}`
tags, a changelog and GitHub release per project, and a manual workflow that dry-runs by
default. Every project is versioned independently:

| Group    | Contains                       | Published to                                   |
| -------- | ------------------------------ | ---------------------------------------------- |
| `libs`   | `sprint-reports`               | Not published; version, tag and changelog only |
| `app`    | `bot` Docker image             | GHCR                                           |
| `charts` | Helm charts (`tag:helm-chart`) | GHCR (OCI)                                     |

## Roadmap

1. **Docs** (done).
2. **Scaffold** (done): flake, Nx workspace, both Python projects, Helm chart, all with CLIs.
3. **Burndown library:** done, and matches Jira on a real board.
4. **Bot:** works in Errbot's text mode; being tried in a Webex test space.
5. **CI, image, Tilt loop and releases** (done, first release pending). The owner then announces the switch to pull requests.
6. **Deploy** from `homelab-cluster`, once the blocker above is cleared.

## Risks

- **Webex websockets aren't a documented bot API.** Cisco could change them. Scheduled
  posts use the normal API and would keep working. The fallback is webhooks, which need a
  public URL.
- **The Webex backend is a small project** (24 GitHub stars in December 2026). It's pinned
  to a commit, and we fork it if it stalls.
- **Admins can link any board the bot's Jira account can see, in any space.** Use a dedicated Jira
  account that sees only the boards it needs.
