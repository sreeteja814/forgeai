"""Tool registry. The factory may attach only what a brief needs.

Each tool declares:
  * `precondition(docs)`  - hard requirement on the data (csv_lookup needs a CSV)
  * `triggers`            - words in the brief/requirements that evidence a need
A tool is attached only if the LLM says it is needed AND the deterministic
evidence agrees (see generator.select_tools). That two-key rule is what keeps a
weather tool out of an HR agent even when the small model gets excited.
"""
from __future__ import annotations

import ast
import datetime as _dt
import json
import operator
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Callable

from .docs import Document


@dataclass
class Tool:
    name: str
    description: str
    args_schema: dict
    triggers: list[str]
    run: Callable[..., str]
    precondition: Callable[[list[Document]], tuple[bool, str]] = field(default=lambda docs: (True, ""))


# ---------------------------------------------------------------- csv lookup
def make_csv_runner(docs: list[Document]):
    tables = {d.name: d for d in docs if d.kind == "csv"}

    def run(file: str = "", column: str = "", value: str = "", max_rows: int = 10, **_) -> str:
        if not tables:
            return "ERROR: no CSV tables available"
        d = tables.get(file) or (next(iter(tables.values())) if len(tables) == 1 else None)
        if d is None:
            # tolerate partial names
            cand = [t for t in tables if file and file.lower() in t.lower()]
            if not cand:
                return f"ERROR: unknown file {file!r}. Available: {list(tables)}"
            d = tables[cand[0]]
        if not value:
            return json.dumps({"file": d.name, "columns": d.columns, "row_count": len(d.rows)})
        cols = [c for c in d.columns if c.lower() == column.lower()] if column else []
        v = str(value).lower().strip()
        hits = []
        for r in d.rows:
            fields = [r.get(cols[0], "")] if cols else list(r.values())
            if any(v in str(f).lower() for f in fields):
                hits.append(r)
        if not hits:
            # token-level fallback: all query tokens present somewhere in the row
            toks = [t for t in re.findall(r"[a-z0-9]+", v) if len(t) > 1]
            for r in d.rows:
                blob = " ".join(map(str, r.values())).lower()
                if toks and all(t in blob for t in toks):
                    hits.append(r)
        return json.dumps({"file": d.name, "matches": len(hits), "rows": hits[: int(max_rows)]})
    return run


def _csv_pre(docs):
    n = sum(1 for d in docs if d.kind == "csv")
    return (n > 0, "requires at least one CSV in the document folder" if n == 0 else f"{n} CSV table(s) present")


# ---------------------------------------------------------------- calculator
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.Mod: operator.mod, ast.FloorDiv: operator.floordiv,
        ast.USub: operator.neg, ast.UAdd: operator.pos}
_FUNCS = {"round": round, "min": min, "max": max, "abs": abs, "sum": lambda *a: sum(a)}


def safe_eval(expr: str) -> float:
    expr = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", expr)   # 12,500 -> 12500, keep round(x, 2)
    expr = expr.replace("^", "**").replace("×", "*").replace("$", "")
    if len(expr) > 200:
        raise ValueError("expression too long")
    node = ast.parse(expr, mode="eval").body

    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            l, r = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(r) > 10:
                raise ValueError("exponent too large")
            return _OPS[type(n.op)](l, r)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS:
            return _FUNCS[n.func.id](*[ev(a) for a in n.args])
        raise ValueError(f"unsupported expression element: {ast.dump(n)[:60]}")
    return ev(node)


def calculator(expression: str = "", **_) -> str:
    try:
        v = safe_eval(expression)
        if isinstance(v, float):
            v = round(v, 6)
        return json.dumps({"expression": expression, "result": v})
    except Exception as e:  # noqa: BLE001
        return f"ERROR: {e}"


# ---------------------------------------------------------------- weather
def weather(location: str = "", **_) -> str:
    try:
        g = json.load(urllib.request.urlopen(
            "https://geocoding-api.open-meteo.com/v1/search?count=1&name=" + urllib.parse.quote(location), timeout=10))
        if not g.get("results"):
            return f"ERROR: location {location!r} not found"
        r = g["results"][0]
        w = json.load(urllib.request.urlopen(
            f"https://api.open-meteo.com/v1/forecast?latitude={r['latitude']}&longitude={r['longitude']}"
            "&current=temperature_2m,wind_speed_10m,precipitation&daily=temperature_2m_max,temperature_2m_min"
            "&forecast_days=3", timeout=10))
        return json.dumps({"location": f"{r['name']}, {r.get('country', '')}", "current": w.get("current"),
                           "daily": w.get("daily")})
    except Exception as e:  # noqa: BLE001
        return f"ERROR: weather lookup failed: {e}"


def current_date(**_) -> str:
    now = _dt.datetime.now()
    return json.dumps({"date": now.date().isoformat(), "weekday": now.strftime("%A"), "time": now.strftime("%H:%M")})


# ---------------------------------------------------------------- registry
def build_registry(docs: list[Document]) -> dict[str, Tool]:
    return {
        "csv_lookup": Tool(
            "csv_lookup",
            "Look up rows in a CSV table from the document folder. Use for catalogue/table facts "
            "(part numbers, prices, stock, specs).",
            {"file": "csv file name", "column": "column to match (optional)", "value": "text to search for"},
            ["table", "catalogue", "catalog", "csv", "part", "parts", "spares", "price", "prices", "stock",
             "inventory", "sku", "lookup", "look up", "list of", "rows", "procure", "supplier", "item"],
            make_csv_runner(docs), _csv_pre),
        "calculator": Tool(
            "calculator",
            "Evaluate an arithmetic expression exactly (totals, quantities x unit price, percentages, "
            "day counts). Never do arithmetic in your head.",
            {"expression": "e.g. 12 * 45.5 * 1.18"},
            ["calculate", "calculation", "compute", "total", "cost", "quote", "quantity", "quantities",
             "sum", "percentage", "percent", "discount", "budget", "how many", "arithmetic", "pro-rata",
             "prorated", "pro rata", "multiply", "estimate"],
            calculator),
        "weather": Tool(
            "weather",
            "Get current weather and a 3-day forecast for a named place (open-meteo, keyless).",
            {"location": "city or port name"},
            ["weather", "forecast", "temperature", "wind", "rain", "storm", "sea state", "climate today"],
            weather),
        "current_date": Tool(
            "current_date",
            "Return today's date and weekday. Use when the answer depends on the current date "
            "(deadlines, lead times, 'by when', 'how many days until').",
            {},
            ["today", "current date", "date", "deadline", "by when", "lead time", "delivery date", "days until",
             "expiry", "expire", "due", "this week", "this month", "how long until"],
            current_date),
    }
