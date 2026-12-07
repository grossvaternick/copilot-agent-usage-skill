# Copilot Agent Usage Skill

A custom skill for GitHub Copilot that provides insights into local Copilot model calls, tokens, AI Credits, and usage analytics for the current workspace.

## About

This repository contains a Copilot SDK extension developed by Mykola Boiko for tracking and analyzing GitHub Copilot usage within VS Code workspaces. The skill helps developers monitor their Copilot consumption without committing or publishing a formal report.

## Features

- **Local Usage Tracking**: Summarize Copilot model calls and token usage for the workspace
- **Cost Analysis**: View AI Credits and discount calculations for workspace-local usage
- **Workspace-Focused**: Monitor usage specific to the current project, not account-wide billing

## Usage

Use this skill when you need to:
- Check workspace-local Copilot model calls
- Review token consumption and AI Credits
- Analyze usage costs and available discounts
- Understand Copilot usage patterns for a specific project

> **Note**: This skill is designed for workspace-level insights only. For account-wide billing and usage, refer to your GitHub Copilot settings.

## Agent Usage Report

Here's a sample of the usage analytics this skill provides:

### Monthly Overview
![Agent usage report - monthly totals and program discounts](./img/agent_usage.png)

### Detailed Breakdowns
The skill provides comprehensive breakdowns by multiple dimensions:

![Agent usage breakdown by day, developer, agent, model, work item, and task](./img/agent_usage_1.png)

### Price and Model Changes
Track model pricing updates and newly available AI models:

![Agent usage showing task details and price table changes](./img/agent_usage_2.png)

## Development

This repository is structured as a Copilot custom skill plugin and includes:
- `.github/` - GitHub workflows, instructions, and agent definitions
- Skill implementations and configurations

## Getting Started

### Step 1: Copy the Skill Folder

Copy the skill folder (`.github/skills/copilot-agent-usage`) from this repository to your Copilot extensions directory. The skill contains all the necessary scripts and configurations to track and report your Copilot usage.

**Location:**
- Source: `{repository}/.github/skills/copilot-agent-usage/`
- Target: Your Copilot custom extensions folder (typically in VS Code's plugin directory)

### Step 2: Verify Skill Discovery

Open VS Code and check that the skill is discovered:
1. Open the **Command Palette** (`Ctrl+Shift+P` or `Cmd+Shift+P`)
2. Search for and run: **Copilot: List Custom Skills** or **Copilot: Show Loaded Skills**
3. Confirm that **copilot-agent-usage** appears in the list of available skills

**Expected skill name:** `copilot-agent-usage`

### Step 3: Run the Skill

Invoke the skill in your Copilot chat:
1. Open Copilot in VS Code
2. Type: `/copilot-agent-usage`
3. The skill will automatically:
   - Analyze your local Copilot session data
   - Generate a usage report with token counts, AI Credits, and cost analysis
   - Save the report to `reports/copilot-agent-usage/` in your workspace

The report includes:
- **Monthly summaries** (`2026-12.md`, etc.)
- **Detailed CSV data** (token breakdown by agent, model, and work item)
- **Index file** (`README.md`) linking all available months

### Full Workflow Example

```
1. Copy .github/skills/copilot-agent-usage → Your Copilot extensions
2. Restart VS Code
3. Verify skill appears in Copilot: List Custom Skills
4. Open Copilot chat and run: /copilot-agent-usage
5. Reports are generated in: {workspace}/reports/copilot-agent-usage/
```

## Requirements

- **Python 3.11 or later** (for the bundled usage reporter)
- **VS Code with Copilot extension** (for skill discovery and execution)
- **Local session store** (automatically available with Copilot installed)

## Notes

- The skill operates **read-only** on your session data — no information is uploaded or shared
- Reports are generated **locally** in your workspace under `reports/copilot-agent-usage/`
- Usage pricing uses **cached data** from GitHub Docs (no session data is transmitted)
- Use `--refresh-prices` with the reporter script to fetch the latest pricing if needed

## Author

**Mykola Boiko** (@grossvaternick)

## License

This project is licensed under the **MIT License** — see the [LICENSE](./LICENSE) file for details.

You are free to use, modify, and distribute this software with attribution.
