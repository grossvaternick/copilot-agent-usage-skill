# Copilot Agent Usage Skill

A custom skill for GitHub Copilot that provides insights into local Copilot model calls, tokens, AI Credits, and usage analytics for the current workspace.

## About

This repository contains a Copilot SDK extension developed by Mykola Boiko for tracking and analyzing GitHub Copilot usage within VS Code workspaces. The skill helps developers monitor their Copilot consumption without committing or publishing a formal report.

## Features

### Core Analytics
- **Local Usage Tracking**: Summarize Copilot model calls and token usage for the workspace
- **Cost Analysis**: View AI Credits and discount calculations for workspace-local usage
- **Workspace-Focused**: Monitor usage specific to the current project, not account-wide billing
- **Developer Tracking**: Usage metrics broken down by individual developer
- **Model Comparison**: Compare costs and performance across different AI models (Claude, GPT, Gemini, etc.)
- **Token Breakdown**: Track input tokens, cache read/write tokens, and output tokens separately

### Interactive Dashboard
- **Real-Time Filtering**: Filter usage by date ranges, developers, models, agents, and work items
- **Dynamic Visualizations**:
  - Credits Per Day chart showing daily usage by model
  - Cumulative graph tracking total credit consumption trend
  - Share by Model pie chart showing credit distribution
  - By Model breakdown bar chart with detailed per-model usage
- **Key Metrics Display**: Charged credits, USD cost, total tokens, API calls, sessions, and discount percentage
- **Cache Efficiency**: Monitor cache hit rates and cost efficiency metrics
- **Export Functionality**: Download data as CSV for further analysis
- **Search Sessions**: Search and filter specific sessions and work items

### Text Reports
- **Monthly Summaries**: Ledger totals for charged credits, tokens, calls, and discounts per month
- **AI Credit Calculations**: List price vs. charged credits with discount percentages
- **Call Statistics**: Project API call counts and pricing per call
- **Session Tracking**: Session counts and duration metrics
- **Work Item Linking**: Correlate usage with Azure DevOps or GitHub work items and tasks
- **Price Transparency**: Model pricing reference table showing cost per token type
- **Timestamp Records**: UTC timestamps for every tracked usage event
- **Discount Programs**: Track and analyze discount programs and their impact

### Data & Privacy
- **Local Processing**: All data processing happens locally—no information is uploaded or shared
- **Read-Only Access**: The skill operates read-only on your session data
- **CSV Exports**: Full ledger data in machine-readable format for custom analysis
- **Cached Pricing**: Uses cached data from GitHub Docs (no session data is transmitted)

## Usage

Use this skill when you need to:
- Check workspace-local Copilot model calls
- Review token consumption and AI Credits
- Analyze usage costs and available discounts
- Understand Copilot usage patterns for a specific project

> **Note**: This skill is designed for workspace-level insights only. For account-wide billing and usage, refer to your GitHub Copilot settings.

## Agent Usage Report

Here's a sample of the usage analytics this skill provides:

### Interactive Dashboard
Explore your usage interactively with real-time filtering and visualization:

![Interactive Copilot agent usage dashboard with dynamic charts and analytics](./img/agent_dashboard.png)

**Dashboard Features:**
- **Date Range Filtering** — Filter usage by custom date ranges or preset months
- **Developer Selection** — View usage per developer or across the team
- **Model Comparison** — Compare costs and performance across different AI models (Claude, GPT, etc.)
- **Key Metrics** — Display of:
  - **Charged Credits** with daily trend visualization
  - **Charged USD** cost tracking
  - **Total Tokens** consumed (input, cache read, cache write, output)
  - **API Calls** count over time
  - **Sessions** tracked
  - **Discount** percentage and savings
- **Credits Per Day Chart** — Stacked bar chart showing daily usage by model
- **Cumulative Graph** — Track total credit consumption trend over time
- **Share by Model** — Pie chart showing which models consume the most credits
- **By Model Breakdown** — Horizontal bar chart detailing usage per individual model
- **Export Functionality** — Download data as CSV for further analysis
- **Dynamic Filtering** — Filter by Kind, Agent, and search specific sessions
- **Cache Hit Tracking** — Monitor cache efficiency with the cache hit percentage metric
- **Avg Credits/Call** — Understand cost efficiency of your Copilot usage

### Monthly Overview
![Agent usage report - monthly totals and program discounts](./img/agent_usage.png)

### Detailed Breakdowns
The skill provides comprehensive breakdowns by multiple dimensions:

![Agent usage breakdown by day, developer, agent, model, work item, and task](./img/agent_usage_1.png)

### Price and Model Changes
Track model pricing updates and newly available AI models:

![Agent usage showing task details and price table changes](./img/agent_usage_2.png)

### Text Report Features
Markdown reports provide detailed ledger data and analysis:

- **Monthly Summaries** — Ledger totals for charged credits, tokens, calls, and discounts per month
- **Developer Tracking** — Usage metrics broken down by individual developer
- **Model Analysis** — Detailed cost and token metrics per AI model (Claude, GPT, Gemini, etc.)
- **Token Breakdown** — Input tokens, cache read/write tokens, and output tokens tracked separately
- **AI Credit Calculations** — List price vs. charged credits with discount percentages
- **Call Statistics** — Project API call counts and pricing per call
- **Session Tracking** — Session counts and duration metrics
- **Work Item Linking** — Correlate usage with Azure DevOps or GitHub work items and tasks
- **Price Transparency** — Model pricing reference table showing cost per token type
- **CSV Export** — Full ledger data in machine-readable format for custom analysis
- **Timestamp Records** — UTC timestamps for every tracked usage event
- **Discount Programs** — Track and analyze discount programs and their impact
- **Performance Metrics** — Cache hit rates and cost efficiency analysis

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
- **Interactive Dashboard** (`dashboard.html`) — Open in your browser for real-time filtering, charts, and analysis
- **Monthly summaries** (`2026-12.md`, etc.) — Markdown reports with ledger data
- **Detailed CSV data** (token breakdown by agent, model, and work item)
- **Index file** (`README.md`) linking all available months

**To access the dashboard:**
- Open `{workspace}/reports/copilot-agent-usage/dashboard.html` in your web browser
- Use the dashboard to filter by date, developer, model, and explore interactive charts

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
