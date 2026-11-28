"""Additions to the tested tool layer, kept in one small module.

get_trend period: adds period day/week/month and a verified_visitors series to the weekly trend tool, so
"registrations by month" or "visitors per event day" come from the same de-duplicated, external-only snapshot
as every other metric instead of ad-hoc SQL over raw rows.

run_sql: person-level views carry person_type, and the tool lists every view's columns, so the model doesn't
guess column names or skip the external-only filter.

L13: a limitation for outside factors such as weather, which the data never records.

describe_data: also returns each target version's goals as citable facts ("the budget used to be X").

calculate: deterministic arithmetic over facts already returned in this conversation
(differences, sums, ratios, what-if multipliers). The result is a new derived fact with
its own id and the formula as its definition, so the grounding guard can trace it and the
user can click it to see how it was computed. The model never has to do sums in its head.
"""
from __future__ import annotations
import ast, operator, re

import pandas as pd

import tools
from growth_data import Fact

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.USub: operator.neg, ast.UAdd: operator.pos}
_FID = re.compile(r"\bF-[0-9a-f]{8}\b")

CALC_SCHEMA = {
    "name": "calculate",
    "description": ("Exact arithmetic for any number you would otherwise work out yourself: a gap, a sum, a share, a "
                    "difference between dates or campaigns, 'what if we doubled it'. Write the expression with fact ids "
                    "from earlier tool results and plain numbers, using + - * / and parentheses, e.g. "
                    "'(F-1a2b3c4d - F-5e6f7a8b) / F-5e6f7a8b'. Returns a new derived fact to cite. Use unit 'pct' when "
                    "the result is a fraction (0.25 means 25%)."),
    "input_schema": {"type": "object", "properties": {
        "expression": {"type": "string", "description": "Arithmetic over fact ids and numbers."},
        "label": {"type": "string", "description": "Short name for the result, e.g. 'registration gap to goal'."},
        "unit": {"type": "string", "enum": ["count", "inr", "pct", "number"]},
    }, "required": ["expression", "label"]},
}


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("only numbers, fact ids, + - * / and parentheses are allowed")


def t_calculate(self, expression: str, label: str, unit: str = "number"):
    expr = str(expression)[:400]
    used = []

    def sub(m):
        fid = m.group(0)
        f = self.facts_seen.get(fid)
        if not f:
            raise ValueError(f"{fid} is not a fact returned in this conversation; fetch it with a tool first")
        if f.get("value") is None:
            raise ValueError(f"{fid} has no value (n/a), so it can't be used in a calculation")
        used.append(fid)
        return repr(float(f["value"]))

    py = _FID.sub(sub, expr).replace("×", "*").replace("÷", "/").replace(",", "")
    try:
        value = _eval(ast.parse(py, mode="eval"))
    except ZeroDivisionError:
        raise ValueError("division by zero: one of the inputs is 0")
    except SyntaxError:
        raise ValueError("could not read the expression; use fact ids, numbers, + - * / and parentheses")
    unit = unit if unit in ("count", "inr", "pct", "number") else "number"
    inputs = [f"{fid} = {self.facts_seen[fid].get('metric')} {self.facts_seen[fid].get('filters') or ''}".strip() for fid in dict.fromkeys(used)]
    f = Fact(metric="calculation", value=value, as_of=str(self.today), filters={"label": str(label)[:80], "expression": expr},
             unit="count" if unit == "number" else unit, evidence="derived",
             definition=f"{label}: {expr}", sources=inputs)
    return {"facts": [f.to_dict()], "result": f.value, "expression": expr, "inputs": inputs,
            "note": "Cite this fact id for the result. It inherits the assumptions of its inputs."}


_weekly_trend = tools.Toolbox.t_get_trend
_RULE = {"day": ("D", "day", "Bucketed by calendar day (IST)."),
         "week": ("W-MON", "week_start", "Bucketed by week starting Monday."),
         "month": ("MS", "month", "Bucketed by calendar month (IST).")}
_VIS_DEF = "Distinct external people with a verified admitted check-in (duplicate scans, internal people and rejected scans excluded)."


def t_get_trend(self, metric, as_of=None, period="week"):
    if period not in _RULE:
        raise ValueError("period must be day, week or month")
    if period == "week" and metric != "verified_visitors":
        return _weekly_trend(self, metric, as_of)
    sn = self._snap(as_of)
    freq, key, how = _RULE[period]
    kw = {"label": "left", "closed": "left"} if period == "week" else {}
    if metric == "registered_people":
        s = sn.regs.set_index("registered_at").person_id.resample(freq, **kw).nunique()
    elif metric == "spend_inr":
        s = sn.daily.set_index("activity_date").marketing_spend_inr.resample(freq, **kw).sum()
    elif metric == "identified_people":
        s = sn.people.set_index("first_seen_at").person_id.resample(freq, **kw).nunique()
    elif metric == "verified_visitors":
        s = sn.admits.set_index("occurred_at").person_id.resample(freq, **kw).nunique()
        s = s[s > 0]
    else:
        raise ValueError(metric)
    s.index = s.index.strftime("%Y-%m" if period == "month" else "%Y-%m-%d")
    d = _VIS_DEF if metric == "verified_visitors" else tools.METRICS[metric][2]
    facts = [Fact(metric=f"{key}_{metric}", value=float(v) if metric == "spend_inr" else int(v), as_of=str(sn.as_of),
                  filters={key: k}, unit="inr" if metric == "spend_inr" else "count", evidence="observed",
                  definition=f"{d} {how}").to_dict() for k, v in s.items()]
    out = {"as_of": str(sn.as_of), "period": period, "facts": facts}
    if metric == "verified_visitors":
        out["note"] = "A person who came on both days counts once per day, so the day counts add up to more than total unique visitors."
    return out


_describe = tools.Toolbox.t_describe_data
_GOALS = ("identified_external_people_goal", "registration_goal", "unique_external_visitors_goal", "marketing_budget_inr")


def t_describe_data(self, **kw):
    """Same as before, plus one citable fact per target version and goal, so 'the budget used to be X' can be cited."""
    out = _describe(self, **kw)
    T = self.store.t["Targets"].sort_values("effective_at")
    for _, r in T.iterrows():
        for g in _GOALS:
            if g in r and r[g] == r[g]:
                out.setdefault("facts", []).append(Fact(
                    metric=g, value=float(r[g]), as_of=str(pd.Timestamp(r["effective_at"]).date()),
                    filters={"target_version": str(r.get("target_version")), "effective_at": str(r["effective_at"])},
                    unit="inr" if g == "marketing_budget_inr" else "count", evidence="plan",
                    definition=f"{g} in target version '{r.get('target_version')}', in force from {r['effective_at']}").to_dict())
    return out


_PERSON_VIEWS = {"v_registrations", "v_status_history", "v_checkins", "v_interactions"}


def _sql_db(self):
    """Same views as before, but every person-level view also carries person_type, so 'external only' is one
    WHERE clause instead of a join the model tends to skip."""
    import sqlite3
    con = sqlite3.connect(":memory:")
    ptype = self.store.t["People"].drop_duplicates("person_id", keep="last").set_index("person_id").person_type
    for v, (sheet, cols) in self.VIEWS.items():
        df = self.store.t[sheet]
        df = (df[cols] if cols else df).copy()
        if v in _PERSON_VIEWS:
            df["person_type"] = df.person_id.map(ptype)
        for c in df.columns:
            if pd.api.types.is_datetime64_any_dtype(df[c]):
                df[c] = df[c].dt.strftime("%Y-%m-%d %H:%M:%S")
        df.to_sql(v, con, index=False)
    pd.DataFrame(self.store.tasks or [], columns=tools.TASK_COLS).to_sql("v_tasks", con, index=False)
    allowed = set(self.VIEWS) | {"v_tasks"}

    def auth(action, a1, a2, db, src):
        if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION):
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ:
            return sqlite3.SQLITE_OK if a1 in allowed else sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_DENY
    con.set_authorizer(auth)
    return con


def _sql_description():
    cols = {v: (c or ["effective_at", *_GOALS, "target_version"]) + (["person_type"] if v in _PERSON_VIEWS else [])
            for v, (_, c) in tools.Toolbox.VIEWS.items()}
    return ("Read-only SQL (SQLite dialect) over these views and columns: "
            + "; ".join(f"{v}({', '.join(c)})" for v, c in cols.items())
            + "; v_tasks. Rows are raw: import duplicates, internal/test people (person_type <> 'external') and every "
              "status are included, so filter person_type = 'external', count DISTINCT person_id, and state the filters. "
              "Max 200 rows. Use only when no metric tool fits: for counts by day, week or month use get_trend.")


def install():
    if any(s["name"] == "calculate" for s in tools.TOOL_SCHEMAS):
        return
    tools.LIMITATIONS.setdefault("L13", "No weather, traffic, exam calendars, competing events or other outside "
                                        "factors are recorded, so their effect on turnout cannot be measured.")
    for s in tools.TOOL_SCHEMAS:
        if s["name"] == "get_trend":
            s["description"] = ("Registrations, identified people, spend or verified visitors over time, by day, week "
                                "(weeks start Monday) or calendar month. Use this, not run_sql, for any 'by day', 'by week' "
                                "or 'by month' question, including visitors per event day.")
            s["input_schema"]["properties"]["period"] = {"type": "string", "enum": ["day", "week", "month"]}
            s["input_schema"]["properties"]["metric"]["enum"] = ["registered_people", "identified_people", "spend_inr", "verified_visitors"]
    tools.Toolbox.t_get_trend = t_get_trend
    tools.Toolbox.t_describe_data = t_describe_data
    tools.Toolbox._sql_db = _sql_db
    for s in tools.TOOL_SCHEMAS:
        if s["name"] == "run_sql":
            s["description"] = _sql_description()
    tools.TOOL_SCHEMAS.append(CALC_SCHEMA)
    tools.READ_TOOLS.add("calculate")
    tools.Toolbox.t_calculate = t_calculate


install()
