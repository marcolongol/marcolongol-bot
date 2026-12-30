# apps/bot

**Scaffold only, no code yet.** The Errbot plugin and its deployment. See the root `AGENTS.md`
for general rules and `PROJECT.md` for behavior.

- **Owns:** commands, permission checks, board links, schedules, sending messages.
- **Doesn't own:** Jira calls, burndown math or drawing. Those go in `libs/sprint-reports`.
- Use Errbot's generic API only (`botcmd`, `start_poller`, `send`, `send_stream_request`,
  plugin storage). Anything Webex-only blocks the move to Slack or Discord; if it can't be
  avoided, tell the owner first.
- Check permissions on every command. Deny when the sender's email is missing.
- Never pass Jira error bodies or stack traces to chat; log them without tokens.
- Webex backend: `marksull/err-backend-cisco-webex-teams`, pinned to commit
  `675c480dae283473dc795a85db1522174bfe0c66`. It isn't on PyPI.
- Storage is a file on a persistent volume, so run one replica with the `Recreate` strategy.
- The Helm chart (`chart/`) has no Service, Ingress, HTTPRoute or autoscaler.
- Develop with `errbot --text` before using a real Webex space.
