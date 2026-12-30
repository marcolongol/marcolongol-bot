# marcolongol-bot

A chat bot that helps software teams keep track of their work. It runs on Webex and is built
on [Errbot](https://github.com/errbotio/errbot), so it can move to other chat apps.

## What it does

| Feature             | What you get                                                                                 |
| ------------------- | -------------------------------------------------------------------------------------------- |
| **Sprint burndown** | A chart of how a Jira board's active sprint is going, when you ask and on a schedule you set |

![Burndown chart with made-up data](libs/sprint-reports/burndown-reference.png)

It's the first feature; others can be added next to it. Send the bot `help` to see its commands.

## Run it

- **In a terminal or a local cluster:** see [apps/bot](apps/bot/README.md).
- **In Kubernetes:** install the Helm chart from `oci://ghcr.io/marcolongol/charts/marcolongol-bot`.
  It needs a Secret with the [settings](apps/bot/README.md#settings).

## Learn more

- [PROJECT.md](PROJECT.md): goals, scope, architecture and roadmap
- [AGENTS.md](AGENTS.md): rules for coding agents

Licensed under the [GPLv3](LICENSE).
