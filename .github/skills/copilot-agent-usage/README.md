---
title: Portable GitHub Copilot agent usage report
description: Run the local Copilot usage reporter in a workspace
---

## Set up another workspace

Copy the entire `copilot-agent-usage` folder into `.github/skills/` in the
destination workspace. To use it across workspaces on the same machine, install
the folder in a user skill location offered by **Chat: Open Customizations**.
Open a new Copilot chat and run `/copilot-agent-usage`, or ask Copilot to summarize
the current workspace's local token and credit usage without committing anything.

Python 3.11 or later is required; no Python packages, Git repository, PowerShell
wrapper, or pipeline files are needed. Do not copy historical reports or session data.

## Run from the terminal

For a workspace install, open a terminal at the workspace root. On Windows, run:

```powershell
python .\.github\skills\copilot-agent-usage\scripts\agent-usage-report.py --output .\reports\copilot-agent-usage --refresh-prices
```

On macOS or Linux, run:

```bash
python3 ./.github/skills/copilot-agent-usage/scripts/agent-usage-report.py --output ./reports/copilot-agent-usage --refresh-prices
```

The first run creates `reports/copilot-agent-usage/model-prices.json` from GitHub Docs.
Later runs can omit `--refresh-prices` to reuse it offline. For an offline first
run, pass an existing price table with `--prices`.

## Scope and output

The reporter includes Copilot sessions started in the current directory or its
subdirectories. Set `--workspace-root` to report on a different directory. To
also include sessions from other clones, pass `--repository-prefix OWNER/REPO`
only if every repository matching that prefix belongs in this report.

The reporter reads `~/.copilot/session-store.db` and `~/.copilot/session-state`
locally. It writes the report index, monthly Markdown summaries, and per-developer
CSV ledgers under `reports/copilot-agent-usage` when run through the skill or
with the commands above. Each successful run also rebuilds `dashboard.html` from
the same merged ledgers, including retained calls and all available months.
The dashboard header shows the last report generation time in UTC, refreshed
on every successful run even when usage totals are unchanged. Open it locally
to explore usage; reload an already-open browser tab after rerunning the
reporter to see the updated data and timestamp. Use `--help` to see all CLI options. The reporter does not
stage, commit, push, or install hooks. Use a separate output directory per workspace:
existing ledgers are retained when you rerun the report.

Reports include developer names, repository names, session summaries, and work-item
IDs. In a Git workspace, add `/reports/copilot-agent-usage/` to the repository's
local exclude file before the first run. Find that file with
`git rev-parse --git-path info/exclude` from the repository root. This rule
assumes the workspace and repository roots are the same; otherwise use the
report path relative to the repository root. Ignore rules do not protect files Git already tracks.

Review reports before sharing them. The optional price refresh requests public
GitHub Docs pages; it does not send session data.

For a specific month, run `/copilot-agent-usage yyyy-MM`. The monthly summary
includes any retained ledger entries for that month. The script's console call
count covers the whole workspace, not just the requested month.

## Verify Copilot routing

In a new Copilot chat, check that `/copilot-agent-usage` appears in the slash menu.
Then, in a separate fresh chat, ask `Summarize local Copilot usage without committing.
Show the command you would use, but do not run it.` The plan should use the
bundled Python reporter and should not call a pipeline or a Git write command.

To enable budget alerts, add `budget.json` to the output directory with a
`monthlyCreditsPerDeveloper` value. Azure Boards IDs explicitly mentioned during a
session are attributed automatically.