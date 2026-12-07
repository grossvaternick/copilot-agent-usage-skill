---
name: copilot-agent-usage
description: Summarize local GitHub Copilot model calls, tokens, AI Credits, and discounts for the current workspace without committing or publishing a report. Use for workspace-local Copilot usage or cost requests, not for pipeline commands or account-wide billing. Brought to you by sl-ch-ops/sl-ch-lc-monitoringeasy.
argument-hint: "[yyyy-MM] [refresh prices]"
---

# Local Copilot agent usage

Generate and summarize a local report using the bundled Python reporter. This
skill leaves repository-specific pipelines and their shared reports alone.

## Prerequisites

Use a local terminal with Python 3.11 or later and access to the local Copilot
session store. The reporter opens the store read-only. Do not open or export raw
session logs yourself.

## Quick start

1. Use the current workspace root. In a multi-root workspace, ask which folder to
   report on if the user did not specify one. Do not broaden the scope to the
   parent directory or other repositories.
2. Resolve the [bundled reporter](./scripts/agent-usage-report.py) relative to
   this skill file, not relative to the workspace. Run it with the absolute
   workspace root and an absolute output folder under that workspace named
   `reports/copilot-agent-usage`. Keep this folder separate from any
   repository-managed reports.
3. Use the cached prices by default. If the default table is missing, explain
   that initializing it fetches public GitHub Docs and ask before adding
   `--refresh-prices`, unless the user already requested a price refresh. Only
   use a different price table if the user supplies one explicitly.
4. On success, use `<yyyy-MM>.md` for a requested month or `README.md` for all
   months. If the requested monthly summary does not exist, say there is no
   report data for that month. Do not use the script's workspace-wide call
   count or another month's totals in its place. If the summary exists, label
   the figures as ledger totals: they may include retained calls rather than
   only calls read on this run. If the index has no month entries, say there
   is no report data. Use the aggregate table for calls, total tokens,
   charged AI Credits, and discounts, and link to the generated summary.
   Do not read or quote session summaries or developer-level data by default.
   Do not stage, commit, push, upload, or invoke a repository pipeline.

## Parameters

| Option | Use |
| --- | --- |
| `--workspace-root` | Absolute path to the selected workspace folder |
| `--output` | Absolute path to its `reports/copilot-agent-usage` folder |
| `--month yyyy-MM` | Refresh only this month's ledger; omit to refresh all available months |
| `--refresh-prices` | Fetch public GitHub Docs prices; no session data is sent |
| `--prices` | Use an existing price table supplied by the user |

## Script reference

In PowerShell, with `$reporter`, `$workspace`, and `$output` set to the absolute
paths:

```powershell
python $reporter --workspace-root $workspace --output $output
```

In Bash, with the equivalent variables set:

```bash
python3 "$reporter" --workspace-root "$workspace" --output "$output"
```

## Troubleshooting

If Python or the session store is unavailable, or the reporter exits with an
error, explain the blocker. Do not report existing files as a successful refresh.

> Brought to you by sl-ch-ops/sl-ch-lc-monitoringeasy
 