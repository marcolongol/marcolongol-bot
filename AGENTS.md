# AGENTS.md

Rules for coding agents. Read [PROJECT.md](PROJECT.md) for goals, scope and architecture.

@PROJECT.md

Don't add a `CLAUDE.md`: Claude Code reads `AGENTS.md` only when there is none.

**Current state:** `libs/sprint-reports` works on a real board. `apps/bot` works in Errbot's
text mode and has posted a chart to a Webex test space. The image, chart and Tilt loop work on k3d.
CI and the Release workflow run on GitHub.

## Hard rules

- **Scaffold with the CLI, never by hand.** For any tool or framework, use its generator
  or command first, then edit the result. Hand-write a file only when no generator exists.
  Commands are under [Scaffolding](#scaffolding).
- **This repo is public.** Never write the employer's name, Jira site, project or board
  names, Webex spaces, people, email addresses or real sprint data anywhere: code, docs,
  tests, fixtures, screenshots or commit messages. Use made-up data.
- **Secrets** come from environment variables locally and 1Password in the cluster. Never
  commit, print or log them.
- **`libs/sprint-reports` never imports Errbot** or any chat SDK. `apps/bot` holds no
  Jira or burndown logic.
- **Jira is read-only.** Never call an endpoint that changes data.
- **Don't expose ports.** The bot only makes outbound connections.
- **Stay in v1 scope** (see PROJECT.md). Don't add code for later features.

## Git

- **Now, until the owner says the minimal version works:** commit directly to local
  `main`, for history only. **Never push** unless the owner says so.
- **After the scaffold, CI and a minimal working version exist, once the owner announces
  the switch:** work on branches and open pull requests, as in `marcolongo.dev`. Never
  push to `main`; never merge.
- Conventional Commits with the project as scope: `feat(bot): …`, `fix(sprint-reports): …`.
  They drive versions and changelogs.
- Stage files by name, not with `git add -A`.
- Run `nx release` only with `--dry-run`: a real run commits, tags, pushes and publishes. Real
  releases go through the Release workflow, started by the owner. If publishing fails, run it
  again: it pushes only what's missing from GHCR.

## Decisions

- `docs/` is the owner's local folder and is ignored by git. **Never commit it or link to
  it** from committed files. It may be missing in a fresh clone.
- When it's there, each decision has a record in `docs/decisions/`. `accepted` means the owner chose it.
  `assumed` means an agent picked a default and the owner hasn't objected.
- Never reverse an `accepted` decision without asking.
- **Tell the owner about every new implicit decision before implementing it**, then add a
  record and a row in the index. Put anything other agents must follow in this file or
  PROJECT.md too.

## Scaffolding

Check flags with `--help` and preview Nx generators with `--dry-run`; don't guess.

| To create                | Use                                                                                    |
| ------------------------ | -------------------------------------------------------------------------------------- |
| Nx workspace             | `nx init` in this repo, or `create-nx-workspace` elsewhere and move it in              |
| Python project           | `nx g @nxlv/python:uv-project` (with `ruff`, `pytest`, `--srcDir`, `--buildSystem=uv`) |
| Python dependency        | `nx run <project>:add --name <package>`; add `--local` for a workspace library         |
| Python release setup     | `nx g @nxlv/python:enable-releases`                                                    |
| Docker targets           | `nx add @nx/docker`                                                                    |
| Helm setup               | `nx g @nx-extensions/helm:init --appVersion=project --release`                         |
| Helm chart               | `nx g @nx-extensions/helm:chart --project=bot`                                         |
| Errbot config and plugin | `errbot --init`, `errbot --new-plugin`                                                 |
| Node dependency          | `pnpm add`                                                                             |
| Flake inputs             | `nix flake lock`, `nix flake update <input>`                                           |

`apps/bot` and `libs/sprint-reports` already contain an `AGENTS.md`. Keep it when
generators run there.

## Conventions

- Follow the sibling repo `marcolongo.dev` for the flake, Nx, CI, Helm, Tilt and release
  setup unless a decision record says otherwise.
- Run tasks through Nx with the workspace's package manager: `pnpm nx run <project>:<target>`,
  `pnpm nx affected -t lint test build`.
- The dev shell is `flake.nix` + `modules/flake`, loaded by direnv. Tools come from the
  flake, never from a global install.
- Python 3.13. Errbot doesn't declare support for newer versions.
- Errbot pins exact versions of some packages, such as `requests` and `jinja2`. Both
  projects must resolve together with those pins.
- Renovate updates dependencies with the shared presets from `marcolongol/.github`. Put only
  repo-specific rules in `.github/renovate.json5`.
- Every non-trivial piece of logic ships with tests.
- Comments are one line and say why, not what.

- Loosen `nx run <project>:add` version ranges that conflict with Errbot's exact pins, such
  as `requests==2.32.5`.

## Before handing back

- `pnpm nx run-many -t lint typecheck test build helm-lint helm-template`
- `pnpm nx run bot:docker:build` after changing the image or dependencies
- `pnpm nx format:check` and `nix fmt -- --check .`
- Look at the rendered PNG after any chart change.
- Check that links resolve, the docs agree with each other and nothing private slipped in.
