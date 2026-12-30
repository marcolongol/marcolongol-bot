# bot

The bot itself: Errbot's configuration, a plugin for each feature, and the Helm chart. Rules for agents: [AGENTS.md](AGENTS.md).

## Try it in a terminal

1. Set up the Jira values in `.env`, as described in
   [sprint-reports](../../libs/sprint-reports/README.md#try-it-on-a-real-board).

2. Start the bot from the repo root. Without the flag, Nx hides the prompt:

   ```sh
   pnpm nx run bot:serve --output-style=static
   ```

3. You start as an admin in a direct message. Go to a space, link a board and ask for its
   burndown:

   ```text
   !inroom
   !link 123 payments
   !burndown
   ```

Charts, links and the log are saved in `apps/bot/tmp/`, which git ignores. To see what others
can do, use `!asuser ana@example.com` (a colleague) or `!asuser` (an outsider), and `!asadmin`
to switch back.

## Try it in Webex

1. [Create a bot](https://developer.webex.com/my-apps/new/bot), add it to a test space, and add
   `WEBEX_TOKEN`, `BOT_ADMINS` and `BOT_COMPANY_DOMAINS` to `.env`.
2. Start it with `pnpm nx run bot:serve:webex --output-style=static`.
3. In the space, mention the bot: `@Bot link 123 payments`, then `@Bot burndown`. In a direct
   message, leave the mention out.

The log appears in the terminal. Stop other copies of the bot first: each one answers.

## Try it in a local cluster

`tilt up` from the repo root builds the image and installs the chart on the `k3d-dev` cluster,
with the settings in `.env`. The bot connects to Webex, so stop other copies first.

## Settings

| Variable                               | Meaning                                  | Default                      |
| -------------------------------------- | ---------------------------------------- | ---------------------------- |
| `JIRA_URL`, `JIRA_EMAIL`, `JIRA_TOKEN` | Jira account the bot reads with          | Required                     |
| `TZ`                                   | Time zone for schedules and chart days   | The machine's or container's |
| `BOT_BACKEND`                          | `Text` or `CiscoWebexTeams`              | `Text`                       |
| `WEBEX_TOKEN`                          | The Webex bot's token                    | Required for Webex           |
| `WEBEX_BACKEND_DIR`                    | Folder with the Webex backend            | Set by the dev shell         |
| `BOT_ADMINS`                           | Admins' emails, separated by commas      | `you@example.com`            |
| `BOT_COMPANY_DOMAINS`                  | Email domains that may ask for reports   | `example.com`                |
| `BOT_DATA_DIR`                         | Where links, schedules and logs are kept | `apps/bot/tmp/<backend>`     |
