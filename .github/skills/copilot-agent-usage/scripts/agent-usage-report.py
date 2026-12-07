#!/usr/bin/env python3
"""Build GitHub Copilot agent usage statistics for a workspace or Copilot skill.

Reads the local Copilot session store (read-only), keeps only sessions that belong to the
selected workspace, prices every model call in GitHub AI Credits, measures the
discount against the official list price, and writes per-developer CSV ledgers plus
Markdown summaries under reports/agent-usage/.

With --refresh-prices the price table (model-prices.json) is first updated from the
official GitHub Docs pricing and billing pages. A failed or implausible refresh keeps the
existing table and only prints a warning.
"""

from __future__ import annotations

import argparse
import calendar
import copy
import csv
import getpass
import html
import io
import json
import re
import sqlite3
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

EXIT_SUCCESS = 0
EXIT_FAILURE = 1
EXIT_ERROR = 2

NANO = 1_000_000_000
TOKEN_TYPES = ("input", "cache_read", "cache_write", "output")
DISCOUNT_TOLERANCE = 0.015
DEFAULT_MAIN_AGENT = "Copilot"

CSV_FIELDS = [
    "event_key", "timestamp_utc", "date", "developer", "session_id", "repository", "project", "task",
    "agent", "agent_kind", "subagent_task", "initiator", "model", "selected_model",
    "input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens",
    "reasoning_tokens", "total_tokens", "list_credits", "discount_credits",
    "charged_credits", "discount_pct", "discount_program", "priced", "duration_ms", "work_items",
]
INT_FIELDS = (
    "input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens",
    "reasoning_tokens", "total_tokens", "duration_ms",
)
FLOAT_FIELDS = ("list_credits", "discount_credits", "charged_credits", "discount_pct")
FROZEN_PRICING_FIELDS = ("list_credits", "discount_credits", "discount_pct", "discount_program", "priced")

PRICING_URL = "https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing"
BILLING_URL = "https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/billing"
DOCS_MARKDOWN_API = "https://docs.github.com/api/article/body?pathname="
MIN_PARSED_MODELS = 10
PRICE_COLUMNS = {"input": "input", "cached input": "cache_read", "cache write": "cache_write",
                 "output": "output"}

# Real Azure Boards IDs have at least 5 digits; shorter ones and these are documentation placeholders.
MIN_WORK_ITEM_DIGITS = 5
PLACEHOLDER_WORK_ITEMS = {"12345", "123456", "1234567"}
AB_TAG = re.compile(r"\bAB#(\d+)")
AB_PBI_ARGUMENT = re.compile(r"-AB_PBI_numbers\s+[\"']?((?:AB#)?\d+(?:\s*,\s*(?:AB#)?\d+)*)", re.IGNORECASE)
GH_ISSUE = re.compile(r"(?:https://github\.com/)?(?:(?P<owner>[\w-]+)/(?P<repo>[\w.-]+))?#(?P<number>\d+)")
GH_ISSUE_URL = re.compile(r"https://github\.com/([\w-]+)/([\w.-]+)/issues/(\d+)")
SHELL_TOOLS = {"powershell", "bash", "shell"}
RELEASE_SUBJECT = re.compile(r"^chore: push (?P<solution>\S+) v(?P<version>\d+(?:\.\d+)+) to UAT\b")
UNRELEASED = "(unreleased)"
NO_WORK_ITEM = "(no work item)"


@dataclass
class Budget:
    monthly_credits: float
    overrides: dict
    warn_at: list
    forecast: bool

    @classmethod
    def load(cls, path: Path) -> "Budget | None":
        if not path.is_file():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            monthly_credits=float(data["monthlyCreditsPerDeveloper"]),
            overrides={str(k): float(v) for k, v in data.get("developerOverrides", {}).items()},
            warn_at=sorted(float(value) for value in data.get("warnAtPercent", [80, 100])),
            forecast=bool(data.get("forecast", True)),
        )

    def for_developer(self, developer: str) -> float:
        return self.overrides.get(developer, self.monthly_credits)


class PriceRefreshError(Exception):
    """The fetched pricing page could not be turned into a plausible price table."""


@dataclass
class PriceBook:
    models: dict
    usd_per_credit: float
    programs: list
    retrieved: str = ""
    source: str = ""
    changes: list = field(default_factory=list)

    @classmethod
    def load(cls, path: Path) -> "PriceBook":
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            models=data["models"],
            usd_per_credit=float(data.get("usdPerCredit", 0.01)),
            programs=[(p["name"], float(p["rate"])) for p in data.get("discountPrograms", [])],
            retrieved=data.get("retrieved", ""),
            source=data.get("source", ""),
            changes=list(data.get("changes", [])),
        )

    def nano_per_token(self, usd_per_million: float) -> float:
        return usd_per_million / self.usd_per_credit * NANO / 1_000_000

    def price_factors(self) -> list[float]:
        return [1.0] + [1.0 - rate for _, rate in self.programs]

    def program_for(self, discount_pct: float) -> str:
        if discount_pct < 0.005:
            return ""
        for name, rate in self.programs:
            if abs(discount_pct - rate) <= DISCOUNT_TOLERANCE:
                return name
        return "Other"


@dataclass
class SessionContext:
    main_agents: list = field(default_factory=list)
    selected_models: list = field(default_factory=list)
    subagent_names: dict = field(default_factory=dict)
    subagent_calls: dict = field(default_factory=dict)
    work_items: list = field(default_factory=list)


def valid_work_item(value: str) -> bool:
    # Azure DevOps: at least 5 digits, not a placeholder
    if value.startswith("AB#"):
        return len(value) >= 8 and value not in PLACEHOLDER_WORK_ITEMS
    # GitHub: owner/repo#number or #number format
    if "#" in value:
        return True
    # Raw numbers for Azure DevOps
    return len(value) >= MIN_WORK_ITEM_DIGITS and value not in PLACEHOLDER_WORK_ITEMS


def text_values(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in text_values(item)]
    if isinstance(value, list):
        return [text for item in value for text in text_values(item)]
    return []


def extract_github_issues(text: str) -> list[str]:
    """Extract GitHub issue references in formats: #123, owner/repo#123, or full URLs."""
    issues = []
    # Full GitHub URLs: https://github.com/owner/repo/issues/123
    for match in GH_ISSUE_URL.finditer(text):
        owner, repo, number = match.groups()
        issues.append(f"{owner}/{repo}#{number}")
    # Short format: owner/repo#123 or #123
    for match in GH_ISSUE.finditer(text):
        if match.group("owner") and match.group("repo"):
            issues.append(f"{match.group('owner')}/{match.group('repo')}#{match.group('number')}")
        elif match.group("number"):
            # Standalone #123 (only add if not already captured by URL pattern)
            if not any(f"#{match.group('number')}" in issue for issue in issues):
                issues.append(f"#{match.group('number')}")
    return issues


def explicit_work_items(kind: str, data: dict) -> list[str]:
    """Extract work item IDs: AB# (Azure DevOps) and # or owner/repo# (GitHub issues).
    System prompts and tool output are ignored because they are full of example IDs."""
    found: list[str] = []
    if kind == "user.message":
        content = str(data.get("content") or "")
        # Azure DevOps
        found += [f"AB#{id}" for id in AB_TAG.findall(content)]
        # GitHub issues
        found += extract_github_issues(content)
    elif kind == "human_response.recorded":
        content = (data.get("response") or {}).get("content")
        if isinstance(content, dict):
            for key, value in content.items():
                for text in text_values(value):
                    if "work" in key.lower():
                        found += re.findall(r"\d+", text)
                    else:
                        found += [f"AB#{id}" for id in AB_TAG.findall(text)]
                        found += extract_github_issues(text)
    elif kind == "tool.execution_start" and data.get("toolName") in SHELL_TOOLS:
        for text in text_values(data.get("arguments")):
            for match in AB_PBI_ARGUMENT.findall(text):
                found += re.findall(r"\d+", match)
            if re.search(r"\bgit\b[^\n]*\bcommit\b", text):
                found += [f"AB#{id}" for id in AB_TAG.findall(text)]
            # Also extract GitHub issues from shell commands
            found += extract_github_issues(text)
    return [item for item in found if valid_work_item(item)]

def parse_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip().replace("Z", "+00:00")
    if " " in text and "T" not in text:
        text = text.replace(" ", "T")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def value_at(timeline: list, moment: datetime | None, default: str = "") -> str:
    """Return the latest timeline value recorded at or before moment."""
    result = default
    for stamp, value in sorted(timeline, key=lambda item: item[0]):
        if moment is not None and stamp > moment:
            break
        result = value
    return result


def load_session_context(events_path: Path) -> SessionContext:
    context = SessionContext()
    if not events_path.is_file():
        return context
    with events_path.open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if '"type":"s' not in line and "AB" not in line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            kind = event.get("type")
            data = event.get("data") or {}
            agent_id = event.get("agentId")
            if kind in ("user.message", "human_response.recorded", "tool.execution_start"):
                for item in explicit_work_items(kind, data):
                    if item not in context.work_items:
                        context.work_items.append(item)
                continue
            stamp = parse_timestamp(event.get("timestamp") or data.get("startTime"))
            if kind == "session.start" and stamp and data.get("selectedModel"):
                context.selected_models.append((stamp, data["selectedModel"]))
            elif kind == "session.model_change" and not agent_id and stamp and data.get("newModel"):
                context.selected_models.append((stamp, data["newModel"]))
            elif kind == "subagent.selected":
                name = data.get("agentDisplayName") or data.get("agentName") or ""
                if agent_id:
                    context.subagent_names[agent_id] = name
                elif stamp and name:
                    context.main_agents.append((stamp, name))
            elif kind == "subagent.started" and data.get("toolCallId"):
                context.subagent_calls[data["toolCallId"]] = (
                    data.get("agentName") or "", data.get("agentDisplayName") or "")
    return context


def choose_tier(model_price: dict, token_type: str, recorded_rate: float,
                book: PriceBook) -> dict:
    """Pick the price tier whose list rate best explains the recorded (charged) rate."""
    tiers = [model_price["default"]] + ([model_price["long"]] if model_price.get("long") else [])
    if len(tiers) == 1:
        return tiers[0]
    factors = book.price_factors()

    def score(tier: dict) -> float:
        list_rate = book.nano_per_token(float(tier.get(token_type, 0)))
        if list_rate <= 0:
            return float("inf")
        ratio = recorded_rate / list_rate
        return min(abs(ratio - factor) for factor in factors)

    return min(tiers, key=score)


def price_call(details: list, total_nano: int | None, book: PriceBook) -> dict:
    tokens = {token_type: 0 for token_type in TOKEN_TYPES}
    list_nano = 0.0
    charged_from_details = 0.0
    priced = True
    for entry in details:
        token_type = entry.get("tokenType")
        count = int(entry.get("tokenCount") or 0)
        batch = float(entry.get("batchSize") or 1)
        recorded_rate = float(entry.get("costPerBatch") or 0) / batch
        if token_type in tokens:
            tokens[token_type] += count
        charged_entry = count * recorded_rate
        charged_from_details += charged_entry
        if count == 0:
            continue
        model_price = book.models.get(entry.get("model"))
        if not model_price:
            priced = False
            list_nano += charged_entry
            continue
        tier = choose_tier(model_price, token_type, recorded_rate, book)
        list_usd = float(tier.get(token_type, 0))
        list_nano += count * book.nano_per_token(list_usd) if list_usd > 0 else charged_entry

    charged_nano = float(total_nano) if total_nano is not None else charged_from_details
    if list_nano < charged_nano:
        priced = priced and abs(list_nano - charged_nano) < 1
        list_nano = charged_nano
    discount_pct = 1 - charged_nano / list_nano if list_nano > 0 else 0.0
    return {
        "tokens": tokens,
        "list_credits": list_nano / NANO,
        "charged_credits": charged_nano / NANO,
        "discount_credits": (list_nano - charged_nano) / NANO,
        "discount_pct": discount_pct,
        "discount_program": book.program_for(discount_pct),
        "priced": priced,
    }


def clean_text(value: str | None, limit: int = 120) -> str:
    text = re.sub(r"\s+", " ", value or "").strip()
    return text[: limit - 1] + "…" if len(text) > limit else text


def sanitize_developer(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9._-]+", "-", value.strip().lower()).strip("-")
    return cleaned or "unknown"


def in_scope(repository: str | None, cwd: str | None, workspace_root: Path,
             repository_prefix: str | None) -> bool:
    if repository_prefix and repository and repository.lower().startswith(repository_prefix.lower()):
        return True
    return bool(cwd and Path(cwd).is_relative_to(workspace_root))


def project_name(repository: str | None, cwd: str | None, workspace_root: Path) -> str:
    """Workspace sub-project: the first folder under the workspace root, else the repository name."""
    if cwd:
        root = str(workspace_root).rstrip("\\/")
        normalized = cwd.rstrip("\\/")
        if normalized.lower().startswith(root.lower() + "\\") or normalized.lower().startswith(root.lower() + "/"):
            first = re.split(r"[\\/]", normalized[len(root) + 1:], maxsplit=1)[0]
            if first:
                return first
    if repository:
        return repository.rstrip("/").rsplit("/", 1)[-1]
    return "(unknown)"


def collect_rows(db_path: Path, session_state: Path, book: PriceBook, workspace_root: Path,
                 repository_prefix: str | None, developer: str) -> list[dict]:
    connection = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        query = """
            SELECT e.id, e.event_id, e.session_id, e.agent_id, e.parent_tool_call_id, e.model,
                   e.input_tokens, e.output_tokens, e.cache_read_tokens, e.cache_write_tokens,
                   e.reasoning_tokens, e.total_nano_aiu, e.duration_ms, e.initiator,
                   e.token_details_json, e.created_at, s.repository, s.cwd, s.summary
            FROM assistant_usage_events e JOIN sessions s ON s.id = e.session_id
            ORDER BY e.created_at, e.id
        """
        records = [dict(row) for row in connection.execute(query)]
    finally:
        connection.close()

    contexts: dict[str, SessionContext] = {}
    rows = []
    for record in records:
        if not in_scope(record["repository"], record["cwd"], workspace_root, repository_prefix):
            continue
        session_id = record["session_id"]
        if session_id not in contexts:
            contexts[session_id] = load_session_context(session_state / session_id / "events.jsonl")
        context = contexts[session_id]
        stamp = parse_timestamp(record["created_at"])
        details = json.loads(record["token_details_json"]) if record["token_details_json"] else []
        if not details:
            details = fallback_details(record)
        pricing = price_call(details, record["total_nano_aiu"], book)

        initiator = record["initiator"] or ""
        main_agent = value_at(context.main_agents, stamp, DEFAULT_MAIN_AGENT)
        subagent_task = ""
        if record["agent_id"]:
            agent_kind = "sub-agent"
            call_agent, call_name = context.subagent_calls.get(record["parent_tool_call_id"] or "", ("", ""))
            agent = context.subagent_names.get(record["agent_id"]) or call_agent or "sub-agent"
            subagent_task = "" if call_name in ("", "none") else call_name
        elif initiator == "compaction":
            agent_kind, agent = "compaction", main_agent
        else:
            agent_kind, agent = "main", main_agent

        tokens = pricing["tokens"]
        total_tokens = sum(tokens.values())
        rows.append({
            "event_key": record["event_id"] or f"{session_id}:{record['id']}",
            "timestamp_utc": stamp.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if stamp else "",
            "date": stamp.astimezone().strftime("%Y-%m-%d") if stamp else "",
            "developer": developer,
            "session_id": session_id,
            "repository": record["repository"] or "",
            "project": project_name(record["repository"], record["cwd"], workspace_root),
            "task": clean_text(record["summary"]) or "(no summary)",
            "agent": clean_text(agent, 60),
            "agent_kind": agent_kind,
            "subagent_task": clean_text(subagent_task, 60),
            "initiator": initiator,
            "model": record["model"],
            "selected_model": value_at(context.selected_models, stamp, ""),
            "input_tokens": tokens["input"],
            "cache_read_tokens": tokens["cache_read"],
            "cache_write_tokens": tokens["cache_write"],
            "output_tokens": tokens["output"],
            "reasoning_tokens": int(record["reasoning_tokens"] or 0),
            "total_tokens": total_tokens,
            "list_credits": pricing["list_credits"],
            "discount_credits": pricing["discount_credits"],
            "charged_credits": pricing["charged_credits"],
            "discount_pct": pricing["discount_pct"],
            "discount_program": pricing["discount_program"],
            "priced": "yes" if pricing["priced"] else "no",
            "duration_ms": int(record["duration_ms"] or 0),
            "work_items": " ".join(context.work_items),
        })
    return rows

 
def fallback_details(record: dict) -> list:
    """Approximate a token breakdown when the store has no token_details_json."""
    cache_read = int(record["cache_read_tokens"] or 0)
    cache_write = int(record["cache_write_tokens"] or 0)
    uncached = max(int(record["input_tokens"] or 0) - cache_read - cache_write, 0)
    counts = {"input": uncached, "cache_read": cache_read, "cache_write": cache_write,
              "output": int(record["output_tokens"] or 0)}
    return [{"tokenType": key, "tokenCount": value, "batchSize": 1, "costPerBatch": 0,
             "model": None} for key, value in counts.items()]


def format_row(row: dict) -> dict:
    formatted = {}
    for name in CSV_FIELDS:
        value = row.get(name, "")
        if name in FLOAT_FIELDS:
            value = f"{float(value or 0):.6f}"
        formatted[name] = value
    return formatted


def parse_row(row: dict) -> dict:
    parsed = dict(row)
    parsed["project"] = row.get("project") or "(unknown)"
    for name in INT_FIELDS:
        parsed[name] = int(float(row.get(name) or 0))
    for name in FLOAT_FIELDS:
        parsed[name] = float(row.get(name) or 0)
    return parsed


def read_csv(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return [parse_row(row) for row in csv.DictReader(handle)]


def write_if_changed(path: Path, content: str) -> bool:
    if path.is_file() and path.read_text(encoding="utf-8") == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="")
    return True


def write_ledgers(rows: list[dict], output: Path, developer: str, months: set[str] | None) -> list[Path]:
    """Merge new rows into data/<yyyy-MM>/<developer>.csv; existing rows are kept."""
    by_month: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        month = row["date"][:7]
        if months is None or month in months:
            by_month[month].append(row)
    changed = []
    for month, month_rows in sorted(by_month.items()):
        path = output / "data" / month / f"{developer}.csv"
        merged = {row["event_key"]: row for row in read_csv(path)}
        for row in month_rows:
            previous = merged.get(row["event_key"])
            # Keep the list price a call was first priced at, so price-table updates never reprice history.
            if previous is not None and previous.get("priced") == "yes":
                row = {**row, **{name: previous[name] for name in FROZEN_PRICING_FIELDS}}
            if previous is not None and not row.get("work_items") and previous.get("work_items"):
                row = {**row, "work_items": previous["work_items"]}
            merged[row["event_key"]] = row
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in sorted(merged.values(), key=lambda item: (item["timestamp_utc"], item["event_key"])):
            writer.writerow(format_row(row))
        if write_if_changed(path, buffer.getvalue()):
            changed.append(path)
    return changed


def aggregate(rows: list[dict], key) -> list[tuple]:
    groups: dict = defaultdict(lambda: {"calls": 0, "sessions": set(), "input_tokens": 0,
                                        "cache_read_tokens": 0, "cache_write_tokens": 0,
                                        "output_tokens": 0, "total_tokens": 0, "list_credits": 0.0,
                                        "discount_credits": 0.0, "charged_credits": 0.0})
    for row in rows:
        group = groups[key(row)]
        group["calls"] += 1
        group["sessions"].add(row["session_id"])
        for name in ("input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens",
                     "total_tokens", "list_credits", "discount_credits", "charged_credits"):
            group[name] += row[name]
    return list(groups.items())


def tokens(value: int) -> str:
    return f"{value:,}".replace(",", "'")


def credits(value: float) -> str:
    return f"{value:,.2f}".replace(",", "'")


def usd(value: float, book: PriceBook) -> str:
    return "$" + f"{value * book.usd_per_credit:,.2f}".replace(",", "'")


def pct(group: dict) -> str:
    if group["list_credits"] <= 0:
        return "0.0%"
    return f"{group['discount_credits'] / group['list_credits'] * 100:.1f}%"


def md_escape(value: str) -> str:
    return str(value).replace("|", "\\|")


def md_table(headers: list[str], rows: list[list[str]], numeric_from: int) -> str:
    align = ["---" if index < numeric_from else "---:" for index in range(len(headers))]
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(align) + " |"]
    lines += ["| " + " | ".join(md_escape(cell) for cell in row) + " |" for row in rows]
    return "\n".join(lines)


METRIC_HEADERS = ["Calls", "Input", "Cache read", "Cache write", "Output", "Total tokens",
                  "List credits", "Discount", "Discount %", "Charged credits", "Charged USD"]


def metric_cells(group: dict, book: PriceBook) -> list[str]:
    return [tokens(group["calls"]), tokens(group["input_tokens"]), tokens(group["cache_read_tokens"]),
            tokens(group["cache_write_tokens"]), tokens(group["output_tokens"]),
            tokens(group["total_tokens"]), credits(group["list_credits"]),
            credits(group["discount_credits"]), pct(group), credits(group["charged_credits"]),
            usd(group["charged_credits"], book)]


def grouped_section(title: str, label_headers: list[str], rows: list[dict], key, book: PriceBook,
                    sort_by_label: bool = False) -> str:
    groups = aggregate(rows, key)
    if sort_by_label:
        groups.sort(key=lambda item: item[0])
    else:
        groups.sort(key=lambda item: (-item[1]["charged_credits"], str(item[0])))
    table_rows = []
    for label, group in groups:
        labels = list(label) if isinstance(label, tuple) else [label]
        table_rows.append([str(value) or "-" for value in labels] + metric_cells(group, book))
    return f"## {title}\n\n" + md_table(label_headers + METRIC_HEADERS, table_rows, len(label_headers))


def budget_rows(month: str, rows: list[dict], budget: Budget, now: datetime) -> list[dict]:
    """Charged credits against the monthly budget for each developer, with a linear month-end forecast."""
    local_now = now.astimezone()
    current = local_now.strftime("%Y-%m")
    year, month_number = (int(part) for part in month.split("-"))
    days = calendar.monthrange(year, month_number)[1]
    charged: dict[str, float] = defaultdict(float)
    for row in rows:
        charged[row["developer"]] += row["charged_credits"]
    result = []
    for developer in sorted(charged):
        limit = budget.for_developer(developer)
        used = charged[developer]
        forecast = used / local_now.day * days if month == current else used
        used_pct = used / limit * 100 if limit > 0 else 0.0
        forecast_pct = forecast / limit * 100 if limit > 0 else 0.0
        reached = [level for level in budget.warn_at if used_pct >= level]
        forecast_over = budget.forecast and month == current and forecast_pct >= 100
        if used_pct >= 100:
            status = "Over budget"
        elif reached:
            status = f"Reached {reached[-1]:g}%" + (", forecast over budget" if forecast_over else "")
        elif forecast_over:
            status = "Forecast over budget"
        else:
            status = "OK"
        result.append({"developer": developer, "budget": limit, "charged": used, "used_pct": used_pct,
                       "forecast": forecast, "forecast_pct": forecast_pct, "status": status,
                       "current": month == current})
    return result


def budget_markdown(month: str, rows: list[dict], budget: Budget, book: PriceBook, now: datetime) -> str:
    table_rows = []
    for item in budget_rows(month, rows, budget, now):
        forecast = (f"{credits(item['forecast'])} ({item['forecast_pct']:.1f}%)"
                    if budget.forecast and item["current"] else "-")
        table_rows.append([item["developer"], credits(item["budget"]), usd(item["budget"], book),
                           credits(item["charged"]), f"{item['used_pct']:.1f}%", forecast, item["status"]])
    levels = ", ".join(f"{level:g}%" for level in budget.warn_at)
    return "\n".join([
        "## Budget",
        "",
        f"Monthly budget per developer from `budget.json`; warnings at {levels} of the budget"
        + (" and when the month-end forecast (month-to-date daily average) exceeds it." if budget.forecast else "."),
        "",
        md_table(["Developer", "Budget credits", "Budget USD", "Charged credits", "Used", "Forecast", "Status"],
                 table_rows, 1),
    ])


def budget_alerts(month: str, rows: list[dict], budget: Budget, developer: str, now: datetime) -> list[str]:
    alerts = []
    for item in budget_rows(month, rows, budget, now):
        if item["developer"] != developer or item["status"] == "OK":
            continue
        message = (f"Agent budget {month} ({developer}): {credits(item['charged'])} of "
                   f"{credits(item['budget'])} credits used ({item['used_pct']:.1f}%)")
        if budget.forecast and item["current"]:
            message += f", month-end forecast {credits(item['forecast'])} ({item['forecast_pct']:.1f}%)"
        alerts.append(f"{message} - {item['status']}.")
    return alerts


@dataclass
class Release:
    when: datetime
    version: str
    work_items: list


def load_releases(repo: Path) -> list[Release]:
    """UAT push commits ('chore: push <Solution> v<version> to UAT ... (AB#...)') from every branch.
    Returns an empty list when the folder is not a git repository or git is unavailable."""
    try:
        result = subprocess.run(["git", "-C", str(repo), "log", "--all", "--format=%cI%x09%s"],
                                capture_output=True, text=True, encoding="utf-8", errors="replace",
                                timeout=60, check=False)
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0:
        return []
    releases: dict[str, Release] = {}
    for line in result.stdout.splitlines():
        stamp, _, subject = line.partition("\t")
        match = RELEASE_SUBJECT.match(subject)
        when = parse_timestamp(stamp)
        if not match or not when:
            continue
        items = list(dict.fromkeys(item for item in AB_TAG.findall(subject) if valid_work_item(item)))
        # The same release can exist on several branches after a rebase; keep the earliest copy.
        previous = releases.get(subject)
        if previous is None or when < previous.when:
            releases[subject] = Release(when, match.group("version"), items)
    return sorted(releases.values(), key=lambda release: release.when)


def work_item_attribution(row: dict, releases: list[Release] | None) -> tuple[list[str], str]:
    """Explicit session IDs first; otherwise the IDs of the next UAT push after the call."""
    explicit = (row.get("work_items") or "").split()
    if explicit:
        return [f"AB#{item}" for item in explicit], "session"
    if releases is None:
        return [NO_WORK_ITEM], "not specified in session"
    stamp = parse_timestamp(row.get("timestamp_utc"))
    if stamp is not None:
        for release in releases:
            if release.when >= stamp:
                labels = [f"AB#{item}" for item in release.work_items] or [NO_WORK_ITEM]
                return labels, f"release v{release.version}"
    return [UNRELEASED], "after last release"


def work_item_markdown(rows: list[dict], releases: list[Release] | None, book: PriceBook) -> str:
    split_fields = ("total_tokens", "list_credits", "discount_credits", "charged_credits")
    groups: dict = defaultdict(lambda: {"calls": 0, "sessions": set(), "sources": set(),
                                        **{name: 0.0 for name in split_fields}})
    for row in rows:
        labels, source = work_item_attribution(row, releases)
        for label in labels:
            group = groups[label]
            group["calls"] += 1
            group["sessions"].add(row["session_id"])
            group["sources"].add(source)
            for name in split_fields:
                group[name] += row[name] / len(labels)
    table_rows = []
    for label, group in sorted(groups.items(), key=lambda item: (-item[1]["charged_credits"], item[0])):
        table_rows.append([label, ", ".join(sorted(group["sources"])), tokens(len(group["sessions"])),
                           tokens(group["calls"]), tokens(round(group["total_tokens"])),
                           credits(group["list_credits"]), credits(group["discount_credits"]),
                           credits(group["charged_credits"]), usd(group["charged_credits"], book)])
    release_note = "" if releases is None else (
        " Other calls belong to the next `push ... to UAT` commit after them; calls after the "
        f"latest UAT push are `{UNRELEASED}`.")
    return "\n".join([
        "## By work item",
        "",
        "Azure Boards IDs come from the session first (AB# typed by the user, ask_user answers, "
        f"`-AB_PBI_numbers`, or `git commit` messages).{release_note} "
        "A call with several IDs is split evenly, so tokens and credits add up to "
        "the monthly total; Sessions and Calls count every work item a call touches.",
        "",
        md_table(["Work item", "Attribution", "Sessions", "Calls", "Total tokens", "List credits",
                  "Discount credits", "Charged credits", "Charged USD"], table_rows, 2),
    ])


def price_changes_markdown(month: str, book: PriceBook) -> str:
    table_rows = []
    for change in book.changes:
        date = str(change.get("date", ""))
        if not date.startswith(month):
            continue
        table_rows += [[date, "Added model", f"`{model}`"] for model in change.get("added", [])]
        table_rows += [[date, "Repriced model", md_escape(text)] for text in change.get("repriced", [])]
        table_rows += [[date, "Discount program", md_escape(text)] for text in change.get("programs", [])]
    if not table_rows:
        return ""
    return "\n".join([
        "## Price table changes",
        "",
        "Changes the automatic refresh applied to `model-prices.json` this month. Calls priced "
        "before a change keep their original list price.",
        "",
        md_table(["Date", "Change", "Details"], table_rows, 3),
    ])


def project_section(rows: list[dict], book: PriceBook) -> list[str]:
    """By-project table; empty unless the rows span more than one workspace project."""
    if len({row["project"] for row in rows}) < 2:
        return []
    return [grouped_section("By project", ["Project"], rows, lambda row: row["project"], book), ""]


def monthly_markdown(month: str, rows: list[dict], book: PriceBook,
                     budget: Budget | None = None, now: datetime | None = None,
                     releases: list[Release] | None = None, project: str = "this workspace") -> str:
    total = aggregate(rows, lambda _: "total")[0][1]
    through = max(row["timestamp_utc"] for row in rows)
    developers = sorted({row["developer"] for row in rows})
    unpriced = sorted({row["model"] for row in rows if row["priced"] == "no"})

    sessions = defaultdict(list)
    for row in rows:
        sessions[row["session_id"]].append(row)
    session_rows = []
    for session_id, items in sorted(sessions.items(), key=lambda item: (min(r["date"] for r in item[1]), item[0]), reverse=True):
        group = aggregate(items, lambda _: "s")[0][1]
        agents = sorted({row["agent"] for row in items})
        models = sorted({row["model"] for row in items})
        session_rows.append([
            min(row["date"] for row in items), items[0]["developer"], items[0]["task"],
            ", ".join(agents), ", ".join(models), tokens(group["calls"]),
            tokens(group["total_tokens"]), credits(group["list_credits"]),
            credits(group["discount_credits"]), credits(group["charged_credits"]),
            usd(group["charged_credits"], book)])

    parts = [
        "<!-- markdownlint-disable-file MD013 -->",
        "<!-- Generated by the Copilot agent usage reporter. Do not edit by hand. -->",
        f"# Agent usage {month}",
        "",
        f"Project-wide GitHub Copilot agent usage for {project} in {month}, "
        f"covering {len(developers)} developer(s): {', '.join(developers)}. "
        f"Data through {through}.",
        "",
        f"Credits are GitHub AI Credits (1 credit = ${book.usd_per_credit:.2f} USD). "
        f"List credits use the official per-token prices in `model-prices.json` "
        f"(retrieved {book.retrieved}). Charged credits are the amounts Copilot recorded. "
        "Discount is list minus charged.",
        "",
        "## Monthly total",
        "",
        md_table(["Metric", "Value"], [
            ["Sessions", tokens(len(total["sessions"]))],
            ["Model calls", tokens(total["calls"])],
            ["Input tokens (uncached)", tokens(total["input_tokens"])],
            ["Cache read tokens", tokens(total["cache_read_tokens"])],
            ["Cache write tokens", tokens(total["cache_write_tokens"])],
            ["Output tokens", tokens(total["output_tokens"])],
            ["Total tokens", tokens(total["total_tokens"])],
            ["List price credits", credits(total["list_credits"])],
            ["Discount credits", f"{credits(total['discount_credits'])} ({pct(total)})"],
            ["Charged credits", credits(total["charged_credits"])],
            ["Charged USD", usd(total["charged_credits"], book)],
        ], 1),
        "",
        grouped_section("Discounts by program", ["Program"], rows,
                        lambda row: row["discount_program"] or "No discount", book),
        "",
    ]
    if budget:
        parts += [budget_markdown(month, rows, budget, book, now or datetime.now(timezone.utc)), ""]
    parts += [
        grouped_section("By day", ["Date"], rows, lambda row: row["date"], book, sort_by_label=True),
        "",
        grouped_section("By developer", ["Developer"], rows, lambda row: row["developer"], book),
        "",
        *project_section(rows, book),
        grouped_section("By agent", ["Agent", "Kind"], rows,
                        lambda row: (row["agent"], row["agent_kind"]), book),
        "",
        grouped_section("By model", ["Model"], rows, lambda row: row["model"], book),
        "",
        work_item_markdown(rows, releases, book),
        "",
        grouped_section("By day, agent, and model", ["Date", "Agent", "Model"], rows,
                        lambda row: (row["date"], row["agent"], row["model"]), book, sort_by_label=True),
        "",
        "## By task",
        "",
        md_table(["Date", "Developer", "Task", "Agents", "Models", "Calls", "Total tokens",
                  "List credits", "Discount", "Charged credits", "Charged USD"], session_rows, 5),
    ]
    if unpriced:
        parts += ["", "## Models without a list price", "",
                  "Add these models to `model-prices.json`; their discount is reported as zero: "
                  + ", ".join(f"`{model}`" for model in unpriced) + "."]
    changes = price_changes_markdown(month, book)
    if changes:
        parts += ["", changes]
    return "\n".join(parts) + "\n"


def index_markdown(month_rows: dict[str, list[dict]], book: PriceBook, project: str,
                   has_methodology: bool) -> str:
    table_rows = []
    all_rows = []
    for month in sorted(month_rows, reverse=True):
        rows = month_rows[month]
        all_rows += rows
        group = aggregate(rows, lambda _: "m")[0][1]
        table_rows.append([f"[{month}]({month}.md)", tokens(len(group["sessions"]))]
                          + metric_cells(group, book))
    if all_rows:
        group = aggregate(all_rows, lambda _: "t")[0][1]
        table_rows.append(["**Project total**", tokens(len(group["sessions"]))] + metric_cells(group, book))
    return "\n".join([
        "<!-- markdownlint-disable-file MD013 -->",
        "<!-- Generated by the Copilot agent usage reporter. Do not edit by hand. -->",
        "# Agent usage",
        "",
        f"Monthly GitHub Copilot agent cost for {project}, across all developers. "
        f"1 credit = ${book.usd_per_credit:.2f} USD. Discounts compare charged credits against the "
        f"official list prices in `model-prices.json` (retrieved {book.retrieved}).",
        "",
        "Per-call ledgers live in `data/<yyyy-MM>/<developer>.csv`."
        + (" See [methodology.md](methodology.md) for how the report is calculated." if has_methodology else ""),
        "",
        md_table(["Month", "Sessions"] + METRIC_HEADERS, table_rows, 1),
        "",
        *project_section(all_rows, book),
    ]).rstrip("\n") + "\n"


def write_summaries(output: Path, book: PriceBook, budget: Budget | None = None,
                    now: datetime | None = None, releases: list[Release] | None = None,
                    project: str = "this workspace") -> list[Path]:
    month_rows: dict[str, list[dict]] = {}
    data_root = output / "data"
    if data_root.is_dir():
        for month_dir in sorted(p for p in data_root.iterdir() if p.is_dir()):
            rows = [row for csv_path in sorted(month_dir.glob("*.csv")) for row in read_csv(csv_path)]
            if rows:
                month_rows[month_dir.name] = rows
    changed = []
    for month, rows in month_rows.items():
        path = output / f"{month}.md"
        if write_if_changed(path, monthly_markdown(month, rows, book, budget, now, releases, project)):
            changed.append(path)
    if write_if_changed(output / "README.md",
                        index_markdown(month_rows, book, project, (output / "methodology.md").is_file())):
        changed.append(output / "README.md")
    if month_rows and write_if_changed(output / "dashboard.html", dashboard_html(month_rows, book, project, releases)):
        changed.append(output / "dashboard.html")
    return changed


DASHBOARD_FIELDS = ("date", "developer", "project", "session_id", "agent", "agent_kind", "initiator",
                    "model", "input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens",
                    "total_tokens", "list_credits", "discount_credits", "charged_credits", "duration_ms",
                    "timestamp_utc")
DASHBOARD_TEMPLATE = Path(__file__).parent.parent / "dashboard-template.html"


def dashboard_html(month_rows: dict[str, list[dict]], book: PriceBook, project: str,
                   releases: list[Release] | None = None) -> str:
    """Self-contained dashboard; includes the session task and attributed Azure Boards IDs."""
    data = []
    for rows in month_rows.values():
        for row in rows:
            item = {name: row[name] for name in DASHBOARD_FIELDS}
            item["task"] = row["task"]
            item["wi"] = work_item_attribution(row, releases)[0]
            data.append(item)
    payload = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    return (DASHBOARD_TEMPLATE.read_text(encoding="utf-8").replace("__PROJECT__", html.escape(project.replace("\\|", "|")))
            .replace("__USD__", repr(float(book.usd_per_credit))).replace("__DATA__", payload))


def docs_markdown_url(page_url: str) -> str:
    return DOCS_MARKDOWN_API + quote(urlparse(page_url).path)


def fetch_text(url: str, timeout: float = 20) -> str:
    request = Request(url, headers={"User-Agent": "copilot-agent-usage-report"})
    with urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8")


def model_id(name: str) -> str:
    """Map a docs display name (e.g. 'GPT-6.1 Terra[^promo]') to a Copilot model id."""
    text = re.sub(r"\[\^[^\]]*\]", "", name).strip()
    if not text or "(" in text:
        return ""
    return re.sub(r"\s+", "-", text.lower())


def parse_money(cell: str) -> float | None:
    match = re.fullmatch(r"\$\s*([\d,]*\.?\d+)", cell.strip())
    return float(match.group(1).replace(",", "")) if match else None


def parse_threshold(cell: str) -> int | None:
    match = re.search(r"(\d+(?:\.\d+)?)\s*([KM])?", cell)
    if not match:
        return None
    scale = {"K": 1_000, "M": 1_000_000}.get(match.group(2) or "", 1)
    return int(float(match.group(1)) * scale)


def split_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def parse_pricing_markdown(text: str) -> dict:
    """Read every per-token model table (USD per 1M tokens) from the pricing page."""
    models: dict[str, dict] = {}
    headers: list[str] | None = None
    for line in text.splitlines() + [""]:
        if not line.lstrip().startswith("|"):
            headers = None
            continue
        cells = split_row(line)
        if headers is None:
            headers = [cell.lower() for cell in cells]
            continue
        if all(re.fullmatch(r":?-*:?", cell) for cell in cells):
            continue
        if "model" not in headers or "input" not in headers or "output" not in headers:
            continue
        row = dict(zip(headers, cells))
        identifier = model_id(row.get("model", ""))
        if not identifier:
            continue
        prices = {}
        for column, token_type in PRICE_COLUMNS.items():
            prices[token_type] = parse_money(row.get(column, "")) or 0.0
        if prices["input"] <= 0 or prices["output"] <= 0:
            continue
        entry = models.setdefault(identifier, {})
        entry["long" if "long" in row.get("tier", "").lower() else "default"] = prices
        threshold = parse_threshold(row.get("threshold (input tokens)", ""))
        if threshold:
            entry["threshold"] = threshold
    result = {}
    for identifier, entry in models.items():
        if "default" not in entry:
            continue
        ordered = {"threshold": entry["threshold"]} if entry.get("threshold") and entry.get("long") else {}
        ordered["default"] = entry["default"]
        if entry.get("long"):
            ordered["long"] = entry["long"]
        result[identifier] = ordered
    return result


def parse_discount_programs(text: str) -> list[dict]:
    """Find sentences like 'Through November 30, 2026, ... 30% discount on model costs when using Copilot Fusion.'"""
    programs = []
    for sentence in re.split(r"(?<=\.)\s+|\n", text):
        match = re.search(r"(\d+(?:\.\d+)?)% discount on model costs (?:when |while )?using "
                          r"([A-Za-z][A-Za-z ]*?)(?= in |[.,;]|$)", sentence)
        if not match:
            continue
        name = match.group(2).strip()
        program = {"name": name[0].upper() + name[1:], "rate": round(float(match.group(1)) / 100, 4)}
        until = re.search(r"[Tt]hrough ([A-Z][a-z]+ \d{1,2}, \d{4})", sentence)
        if until:
            program["until"] = datetime.strptime(until.group(1), "%B %d, %Y").strftime("%Y-%m-%d")
        if all(existing["name"].casefold() != program["name"].casefold() for existing in programs):
            programs.append(program)
    return programs


def describe_reprice(model: str, old: dict, new: dict) -> str:
    parts = []
    if old.get("threshold") != new.get("threshold"):
        parts.append(f"threshold {old.get('threshold') or '-'} -> {new.get('threshold') or '-'}")
    for tier in ("default", "long"):
        before, after = old.get(tier) or {}, new.get(tier) or {}
        for token_type in TOKEN_TYPES:
            if before.get(token_type) != after.get(token_type):
                prefix = "" if tier == "default" else "long "
                was = "-" if before.get(token_type) is None else f"${before[token_type]:g}"
                now = "-" if after.get(token_type) is None else f"${after[token_type]:g}"
                parts.append(f"{prefix}{token_type} {was} -> {now}")
    return f"{model}: " + ", ".join(parts)


def describe_programs(before: list[dict], after: list[dict]) -> list[str]:
    result = []
    for program in after:
        old = next((item for item in before if item["name"].casefold() == program["name"].casefold()), None)
        until = f" until {program['until']}" if program.get("until") else ""
        if old is None:
            result.append(f"{program['name']}: {program['rate']:.0%} discount added{until}")
            continue
        if old.get("rate") != program.get("rate"):
            result.append(f"{program['name']}: {old['rate']:.0%} -> {program['rate']:.0%}")
        if old.get("until") != program.get("until"):
            result.append(f"{program['name']}: until {old.get('until') or '-'} -> {program.get('until') or '-'}")
    return result


def merge_price_table(data: dict, models: dict, programs: list[dict], today: str) -> tuple[dict, bool]:
    """Apply fetched prices and discounts. Models and programs missing from the page are kept
    because historical calls still need them. Every change is logged under 'changes'."""
    updated = copy.deepcopy(data)
    updated["models"] = {**data.get("models", {}), **models}
    current = updated.setdefault("discountPrograms", [])
    for program in programs:
        existing = next((item for item in current if item["name"].casefold() == program["name"].casefold()), None)
        if existing is None:
            current.append({"name": program["name"], "rate": program["rate"], "source": BILLING_URL,
                            **({"until": program["until"]} if "until" in program else {})})
            continue
        existing["rate"] = program["rate"]
        if "until" in program:
            existing["until"] = program["until"]
    changed = updated != data
    if changed:
        updated["retrieved"] = today
        old_models = data.get("models", {})
        entry = {"date": today,
                 "added": sorted(set(models) - set(old_models)),
                 "repriced": [describe_reprice(name, old_models[name], models[name])
                              for name in sorted(models) if name in old_models and old_models[name] != models[name]],
                 "programs": describe_programs(data.get("discountPrograms", []), current)}
        updated["changes"] = list(updated.get("changes", [])) + [{k: v for k, v in entry.items() if v}]
    return updated, changed


def dump_price_table(data: dict) -> str:
    """Serialize with one model, program, or change per line so price changes stay readable in git diffs."""
    compact = {"separators": (", ", ": ")}
    lines = []
    for key, value in data.items():
        if key in ("models", "discountPrograms", "changes") and value:
            items = list(value.items()) if isinstance(value, dict) else list(enumerate(value))
            opener, closer = ("{", "}") if isinstance(value, dict) else ("[", "]")
            body = [f"    {json.dumps(k)}: {json.dumps(v, **compact)}" if isinstance(value, dict)
                    else f"    {json.dumps(v, **compact)}" for k, v in items]
            lines.append(f"  {json.dumps(key)}: {opener}\n" + ",\n".join(body) + f"\n  {closer}")
        else:
            lines.append(f"  {json.dumps(key)}: {json.dumps(value, **compact)}")
    return "{\n" + ",\n".join(lines) + "\n}\n"


def refresh_price_table(path: Path, fetch=None, today: str | None = None, *, initialize: bool = False) -> str:
    fetch = fetch or fetch_text
    today = today or datetime.now().astimezone().strftime("%Y-%m-%d")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        if not initialize:
            raise
        data = {"source": PRICING_URL, "usdPerCredit": 0.01, "models": {}}
    models = parse_pricing_markdown(fetch(docs_markdown_url(data.get("source") or PRICING_URL)))
    if len(models) < MIN_PARSED_MODELS:
        raise PriceRefreshError(f"only {len(models)} model price(s) parsed; the pricing page format may have changed")
    programs = parse_discount_programs(fetch(docs_markdown_url(BILLING_URL)))
    updated, changed = merge_price_table(data, models, programs, today)
    if not changed:
        return f"Price table up to date ({len(models)} models checked)."
    change = updated["changes"][-1]
    added, repriced = change.get("added", []), change.get("repriced", [])
    write_if_changed(path, dump_price_table(updated))
    parts = [f"{len(added)} added", f"{len(repriced)} repriced"]
    if added:
        parts.append("new: " + ", ".join(added))
    if repriced:
        parts.append("changed: " + "; ".join(repriced))
    if change.get("programs"):
        parts.append("discounts: " + "; ".join(change["programs"]))
    return "PRICE CHANGE: price table updated (" + "; ".join(parts) + ")."


def create_parser() -> argparse.ArgumentParser:
    copilot_home = Path.home() / ".copilot"
    parser = argparse.ArgumentParser(description="Build GitHub Copilot agent usage reports for a workspace.")
    parser.add_argument("--db", type=Path, default=copilot_home / "session-store.db")
    parser.add_argument("--session-state", type=Path, default=copilot_home / "session-state")
    parser.add_argument("--output", type=Path, help="Report folder (default: <workspace-root>/reports/agent-usage)")
    parser.add_argument("--prices", type=Path, default=None,
                        help="Price table (default: <output>/model-prices.json)")
    parser.add_argument("--workspace-root", type=Path, default=Path.cwd(),
                        help="Include sessions started here or below (default: current directory)")
    parser.add_argument("--repository-prefix", help="Also include sessions whose repository starts with this value")
    parser.add_argument("--project-name", help="Report display name (default: workspace folder name)")
    parser.add_argument("--developer", default=getpass.getuser())
    parser.add_argument("--month", action="append", default=None,
                        help="Only refresh ledgers for this yyyy-MM month (repeatable)")
    parser.add_argument("--refresh-prices", action="store_true",
                        help="Update the price table from GitHub Docs before pricing calls")
    parser.add_argument("--budget", type=Path, default=None,
                        help="Monthly budget file (default: <output>/budget.json; skipped when missing)")
    parser.add_argument("--releases-repo", type=Path,
                        help="Git repository whose UAT push commits define work-item release windows")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = create_parser().parse_args(argv)
    workspace_root = args.workspace_root.resolve()
    output = args.output or workspace_root / "reports" / "agent-usage"
    project = md_escape(args.project_name or workspace_root.name or "this workspace")
    prices_path = args.prices or output / "model-prices.json"
    if not args.db.is_file():
        print(f"Copilot session store not found: {args.db}", file=sys.stderr)
        return EXIT_ERROR
    initialize_prices = args.refresh_prices and args.prices is None
    if not prices_path.is_file() and not initialize_prices:
        hint = " Use --refresh-prices to initialize the default table." if args.prices is None else ""
        print(f"Price table not found: {prices_path}.{hint}", file=sys.stderr)
        return EXIT_ERROR
    if args.month and any(not re.fullmatch(r"\d{4}-\d{2}", month) for month in args.month):
        print("--month must use the yyyy-MM format.", file=sys.stderr)
        return EXIT_ERROR

    if args.refresh_prices:
        try:
            print(refresh_price_table(prices_path, initialize=initialize_prices))
        except (URLError, OSError, ValueError, KeyError, PriceRefreshError) as error:
            if not prices_path.is_file():
                print(f"Could not initialize price table {prices_path}: {error}", file=sys.stderr)
                return EXIT_FAILURE
            print(f"WARNING: price table not refreshed, using the existing one: {error}", file=sys.stderr)

    book = PriceBook.load(prices_path)
    developer = sanitize_developer(args.developer)
    try:
        rows = collect_rows(args.db, args.session_state, book, workspace_root,
                            args.repository_prefix, developer)
    except sqlite3.Error as error:
        print(f"Could not read the Copilot session store: {error}", file=sys.stderr)
        return EXIT_FAILURE

    changed = write_ledgers(rows, output, developer, set(args.month) if args.month else None)
    try:
        budget = Budget.load(args.budget or output / "budget.json")
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"WARNING: budget.json ignored: {error}", file=sys.stderr)
        budget = None
    now = datetime.now(timezone.utc)
    releases = load_releases(args.releases_repo) if args.releases_repo else None
    changed += write_summaries(output, book, budget, now, releases, project)

    current_month = now.astimezone().strftime("%Y-%m")
    current = read_csv(output / "data" / current_month / f"{developer}.csv")
    if current:
        group = aggregate(current, lambda _: "c")[0][1]
        print(f"Agent usage {current_month} ({developer}): {tokens(group['total_tokens'])} tokens, "
              f"{credits(group['charged_credits'])} credits charged ({usd(group['charged_credits'], book)}), "
              f"{credits(group['discount_credits'])} credits discount ({pct(group)}).")
        if budget:
            for alert in budget_alerts(current_month, current, budget, developer, now):
                print(f"WARNING: {alert}", file=sys.stderr)
    print(f"Agent usage report: {len(rows)} project call(s) read, {len(changed)} file(s) updated.")
    for path in changed:
        print(f"  updated {path}")
    return EXIT_SUCCESS


if __name__ == "__main__":
    sys.exit(main())
 