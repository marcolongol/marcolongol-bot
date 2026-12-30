# apps/bot

The Errbot plugin and its deployment. See the root `AGENTS.md`
for general rules and `PROJECT.md` for behavior.

- **Owns:** commands, permission checks, board links, schedules, sending messages.
- **Doesn't own:** Jira calls, burndown math or drawing. Those go in `libs/sprint-reports`.
- Use Errbot's generic API only (`botcmd`, `start_poller`, `send`, `send_stream_request`,
  plugin storage). Anything Webex-only blocks the move to Slack or Discord; if it can't be
  avoided, tell the owner first.
  One exception so far: `_send_chart` calls Webex directly to keep text and chart in one
  message, and falls back to two messages elsewhere.
- A new command also needs a line in `HELP`: Errbot's own help is off.
- Permissions are Errbot's access rules in `config.py`: company domains by default, plus
  `admin_only=True` on commands that change something. A sender without an email is refused.
- Catch errors around every Jira call: Errbot shows the text of an uncaught one in chat.
- Keep `CORE_PLUGINS` short. The others include a web server and installing plugins from chat.
- `storage/` replaces Errbot's file storage, which fails across threads on Python 3.13. Tests
  use it too; Errbot's in-memory default hides such bugs. Remove it when
  [errbot#1790](https://github.com/errbotio/errbot/pull/1790) is released.
- Never pass Jira error bodies or stack traces to chat; log them without tokens.
- Webex backend: `marksull/err-backend-cisco-webex-teams`, pinned to commit
  `675c480dae283473dc795a85db1522174bfe0c66` in `flake.nix`. It isn't on PyPI.
- Storage is a file on a persistent volume, so run one replica with the `Recreate` strategy.
- The Helm chart (`chart/`) has no Service, Ingress, HTTPRoute or autoscaler.
- Develop in text mode (see `README.md`) before using a real Webex space.
