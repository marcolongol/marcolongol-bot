# bot

Errbot plugin that posts sprint burndowns. Rules for agents: [AGENTS.md](AGENTS.md).

## Try it in a terminal

1. Set up the Jira values in `.env`, as described in
   [sprint-reports](../../libs/sprint-reports/README.md#try-it-on-a-real-board), and add your
   time zone:

   ```sh
   BOT_TIME_ZONE=Europe/London
   ```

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

## Settings

| Variable                               | Meaning                                  | Default           |
| -------------------------------------- | ---------------------------------------- | ----------------- |
| `JIRA_URL`, `JIRA_EMAIL`, `JIRA_TOKEN` | Jira account the bot reads with          | Required          |
| `BOT_TIME_ZONE`                        | Time zone for schedules and chart days   | `UTC`             |
| `BOT_ADMINS`                           | Admins' emails, separated by commas      | `you@example.com` |
| `BOT_COMPANY_DOMAINS`                  | Email domains that may ask for reports   | `example.com`     |
| `BOT_DATA_DIR`                         | Where links, schedules and logs are kept | `apps/bot/tmp`    |
