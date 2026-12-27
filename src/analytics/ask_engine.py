"""Ask the Data engine: fixed SQL templates over the dashboard tables, read-only.

Question text never becomes SQL. Column names come from the lists here and every
user value is bound as a parameter."""
import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path

import duckdb
import pandas as pd

from src.analytics.ask_parser import (CITIES, Query, Unsupported, check_input, normalise,
                                      parse)
from src.dashboard.metrics import DATA_DIR, GOODS_MARGIN, NIGHT_BAND, load_tables

ROOT = Path(__file__).resolve().parents[2]
CUBE_COLUMNS = ["order_date", "week_start", "period", "city", "hour_band", "is_night",
                "experiment_group", "orders", "gmv", "refund_amount", "contribution_margin",
                "on_time_orders", "timed_orders"]
NIGHT_COLUMNS = ["order_date", "week_start", "period", "city", "hour_band",
                 "experiment_group", "allocated_store_cost"]
BAND_COLUMNS = ["customer_key", "week_start", "period", "city", "hour_band", "is_night",
                "experiment_group", "orders"]
FILTER_COLUMNS = ("city", "hour_band", "is_night", "experiment_group", "period")
GROUP_COLUMNS = ("city", "week_start", "order_date", "hour_band", "is_night",
                 "experiment_group")
CUSTOMER_METRICS = ("active_customers", "repeat_rate")

# metric: (label, unit, definition)
METRICS = {
    "orders": ("Delivered orders", "count", "Delivered genuine orders."),
    "gmv": ("GMV", "inr", "Gross value of delivered orders, before discount and refunds."),
    "net_gmv": ("Net GMV", "inr", "GMV minus refunded goods value."),
    "aov": ("Average order value", "inr", "GMV divided by delivered orders."),
    "cm": ("Contribution margin", "inr",
           "Order margin minus night store cost, plus 22% of refunded goods value "
           "(the cost sheet formula)."),
    "cm_per_order": ("Contribution margin per order", "inr",
                     "Order margin minus night store cost, plus 22% of refunded goods value, "
                     "divided by orders."),
    "refund_rate": ("Refund rate", "pct", "Refunded goods value as a share of GMV."),
    "on_time_rate": ("On-time delivery", "pct",
                     "Orders within the promised minutes, of orders with delivery minutes."),
    "night_share": ("Night order share", "pct",
                    "Delivered 00:00-04:00 IST orders as a share of delivered orders."),
    "active_customers": ("Active customers", "count",
                         "Customers with at least one delivered order in the selection."),
    "repeat_rate": ("Repeat rate", "pct",
                    "Customers with 2 or more delivered orders, of active customers."),
}


# columns shown as evidence for each metric, so the headline can be reconciled
SUPPORT = {
    "orders": ["orders"],
    "gmv": ["orders", "gmv"],
    "net_gmv": ["gmv", "refunds", "net_gmv"],
    "aov": ["gmv", "orders", "aov"],
    "cm": ["orders", "order_margin", "store_cost", "refunds", "cm", "cm_after_refunds"],
    "cm_per_order": ["order_margin", "store_cost", "refunds", "cm", "orders", "cm_per_order"],
    "refund_rate": ["refunds", "gmv", "refund_rate"],
    "on_time_rate": ["on_time", "timed", "on_time_rate"],
    "night_share": ["night_orders", "orders", "night_share"],
    "active_customers": ["active_customers"],
    "repeat_rate": ["repeat_customers", "active_customers", "repeat_rate"],
}
LABELS = {
    "city": "City", "week_start": "Week starting", "order_date": "Date",
    "hour_band": "Hour band", "is_night": "Night or day",
    "experiment_group": "Experiment group", "orders": "Delivered orders", "gmv": "GMV (INR)",
    "refunds": "Refunded goods (INR)", "net_gmv": "Net GMV (INR)",
    "aov": "Average order value (INR)", "order_margin": "Order margin (INR)",
    "store_cost": "Night store cost (INR)", "cm": "Contribution margin (INR)",
    "cm_after_refunds": "Margin after refunds (INR)", "cm_per_order": "Margin per order (INR)",
    "refund_rate": "Refund rate (%)", "on_time": "Orders on time",
    "timed": "Orders with delivery time", "on_time_rate": "On-time delivery (%)",
    "night_orders": "Night orders", "night_share": "Night order share (%)",
    "active_customers": "Active customers", "repeat_customers": "Repeat customers",
    "repeat_rate": "Repeat rate (%)", "forecast": "Forecast orders",
}


@dataclass
class Result:
    status: str  # "ok", "empty" or "unsupported"
    answer: str
    table: pd.DataFrame | None = None
    sql: str = ""
    params: list = field(default_factory=list)
    definition: str = ""
    limits: list = field(default_factory=list)
    chart: str | None = None  # column to use as the chart's x axis
    value: str = ""  # column to plot


@dataclass
class Data:
    cube: pd.DataFrame
    night: pd.DataFrame
    band: pd.DataFrame
    first: dt.date
    last: dt.date


def load_data(data_dir: Path = DATA_DIR) -> Data:
    cube, night = load_tables(data_dir)
    band = pd.read_parquet(data_dir / "dash_customer_band.parquet")
    band["week_start"] = pd.to_datetime(band["week_start"])
    launch = cube.loc[cube["period"] == "post_launch", "order_date"].min()
    band["period"] = (band["week_start"] >= launch).map(
        {True: "post_launch", False: "pre_launch"})
    return Data(cube[CUBE_COLUMNS], night[NIGHT_COLUMNS], band[BAND_COLUMNS],
                cube["order_date"].min().date(), cube["order_date"].max().date())


def _where(query: Query, columns: list, date_column: str) -> tuple[str, list]:
    clauses, params = [], []
    for column, values in query.filters.items():
        if column not in FILTER_COLUMNS:
            raise ValueError(f"filter not allowed: {column}")
        if column not in columns:
            if column == "is_night":  # the night table holds night orders only
                clauses.append("TRUE" if True in values else "FALSE")
                continue
            raise ValueError(f"column missing: {column}")
        clauses.append(f"{column} IN ({', '.join('?' * len(values))})")
        params += values
    if query.start:
        clauses.append(f"CAST({date_column} AS DATE) BETWEEN ? AND ?")
        params += [query.start, query.end]
    return " AND ".join(clauses) or "TRUE", params


def build_sql(query: Query) -> tuple[str, list]:
    group = query.group
    if group is not None and group not in GROUP_COLUMNS:
        raise ValueError(f"grouping not allowed: {group}")
    key = group or "'All'"
    if query.metric in CUSTOMER_METRICS:
        if group == "order_date":
            raise Unsupported("Customer measures are weekly, so they cannot be daily.")
        if query.start and (query.start.weekday() != 0 or query.end.weekday() != 6):
            raise Unsupported("Customer measures need whole weeks, Monday to Sunday, "
                              "for example 'week of 5 October'.")
        where, params = _where(query, BAND_COLUMNS, "week_start")
        return f"""WITH per_customer AS (
    SELECT {key} AS grp, customer_key, SUM(orders) AS n
    FROM band WHERE {where} GROUP BY ALL
)
SELECT grp, COUNT(*) AS active_customers,
       COUNT(*) FILTER (WHERE n >= 2) AS repeat_customers,
       100.0 * COUNT(*) FILTER (WHERE n >= 2) / COUNT(*) AS repeat_rate
FROM per_customer GROUP BY grp ORDER BY grp""", params
    night_columns = NIGHT_COLUMNS
    if group == "is_night":
        night_key = "TRUE"
    else:
        night_key = key
    where, params = _where(query, CUBE_COLUMNS, "order_date")
    night_where, night_params = _where(query, night_columns, "order_date")
    return f"""WITH c AS (
    SELECT {key} AS grp, SUM(orders) AS orders, SUM(gmv) AS gmv,
           SUM(refund_amount) AS refunds, SUM(contribution_margin) AS order_margin,
           SUM(on_time_orders) AS on_time, SUM(timed_orders) AS timed,
           SUM(CASE WHEN is_night THEN orders ELSE 0 END) AS night_orders
    FROM cube WHERE {where} GROUP BY ALL
), s AS (
    SELECT {night_key} AS grp, SUM(allocated_store_cost) AS store_cost
    FROM night WHERE {night_where} GROUP BY ALL
), j AS (
    SELECT c.*, COALESCE(s.store_cost, 0) AS store_cost
    FROM c LEFT JOIN s USING (grp)
)
SELECT grp, orders, gmv, refunds, order_margin, store_cost, night_orders, on_time, timed,
       gmv - refunds AS net_gmv,
       gmv / NULLIF(orders, 0) AS aov,
       order_margin - store_cost + {GOODS_MARGIN} * refunds AS cm,
       (order_margin - store_cost + {GOODS_MARGIN} * refunds) / NULLIF(orders, 0)
           AS cm_per_order,
       order_margin - store_cost AS cm_after_refunds,
       100.0 * refunds / NULLIF(gmv, 0) AS refund_rate,
       100.0 * on_time / NULLIF(timed, 0) AS on_time_rate,
       100.0 * night_orders / NULLIF(orders, 0) AS night_share
FROM j ORDER BY grp""", params + night_params


def _connect(data: Data) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(config={"enable_external_access": False})
    for name in ("cube", "night", "band"):
        con.register(name, getattr(data, name))
    con.execute("SET lock_configuration = true")  # no later setting changes
    return con


def _format(value: float, unit: str) -> str:
    if unit == "count":
        return f"{value:,.0f}"
    if unit == "pct":
        return f"{value:.2f}%"
    return f"{'-' if value < 0 else ''}INR {abs(value):,.2f}"


def _name(column: str, value) -> str:
    if column == "is_night":
        return "Night" if value else "Day"
    if column in ("week_start", "order_date"):
        return f"{value:%d %b %Y}"
    return str(value).replace("free_delivery", "free delivery")


def _scope(query: Query) -> str:
    parts = []
    for column, values in query.filters.items():
        if column == "period":
            parts.append("since launch" if values == ["post_launch"] else "before launch")
        else:
            parts.append(" and ".join(_name(column, v) for v in values))
    if query.start:
        parts.append(f"{query.start:%d %b %Y} to {query.end:%d %b %Y}")
    return ", ".join(parts) or "all 16 weeks"


def run(query: Query, data: Data) -> Result:
    label, unit, definition = METRICS[query.metric]
    sql, params = build_sql(query)
    with _connect(data) as con:
        table = con.execute(sql, params).df()
    limits = list(query.notes)
    if query.metric.startswith("cm"):
        limits.append("Cancelled orders are treated as costing nothing.")
    if "experiment_group" in query.filters or query.group == "experiment_group":
        limits.append("Filtered group figures are descriptive, not an experiment test.")
    evidence = {"sql": sql, "params": params, "definition": definition, "limits": limits}
    counted = "active_customers" if query.metric in CUSTOMER_METRICS else "orders"
    table = table[table[counted] > 0]
    if table.empty:
        return Result("empty", f"No delivered orders match: {_scope(query)}.", **evidence)
    if query.order:
        table = table.sort_values(query.metric, ascending=query.order == "lowest")
    table = table.reset_index(drop=True)
    if query.group is None:
        value = table[query.metric].iloc[0]
        text = "not defined" if pd.isna(value) else _format(value, unit)
        answer = f"**{label}** ({_scope(query)}): **{text}**."
    else:
        table["grp"] = [_name(query.group, v) for v in table["grp"]]
        lines = [f"- {g}: {_format(v, unit)}" for g, v in zip(table["grp"], table[query.metric])
                 if not pd.isna(v)]
        lead = f"**{label}** ({_scope(query)})"
        if query.order and lines:
            noun = label if "GMV" in label else label.lower()
            lead = f"**{table['grp'].iloc[0]}** has the {query.order} {noun} " \
                   f"({_scope(query)})"
        answer = lead + ":\n" + "\n".join(lines[:12])
        if len(lines) > 12:
            answer = (f"{lead}. The chart shows all {len(lines)} values; the figures are "
                      "under 'How this was calculated'.")
    columns = (["grp"] if query.group else []) + SUPPORT[query.metric]
    labels = {**LABELS, "grp": LABELS.get(query.group)}
    shown = table[columns].round(2).rename(columns=labels)
    chart = labels["grp"] if query.group and len(table) > 1 else None
    return Result("ok", answer, shown, chart=chart, value=LABELS[query.metric], **evidence)


def official_questions() -> dict:
    """The 12 assessment answers as published, keyed by number."""
    rows = {}
    for line in (ROOT / "docs" / "business_answers.md").read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 5 and cells[0].isdigit():
            rows[int(cells[0])] = {"question": cells[1], "answer": cells[2],
                                   "sql": cells[3].strip("`"), "caveat": cells[4]}
    return rows


def _official(text: str) -> Result | None:
    rows = official_questions()
    match = re.fullmatch(r"(?:q|question ) ?(\d{1,2})", text)
    number = int(match[1]) if match else next(
        (n for n, row in rows.items() if normalise(row["question"]) == text), None)
    if number not in rows:
        return None
    row = rows[number]
    return Result("ok", f"**Assessment question {number}:** {row['answer']}",
                  sql=(ROOT / row["sql"]).read_text(encoding="utf-8"),
                  definition="Published answer, quoted as saved.", limits=[row["caveat"]])


def _only(text: str, allowed: str, cities: bool = False) -> None:
    accepted = set(allowed.split()) | (set(CITIES) if cities else set())
    extra = [w for w in text.split() if w not in accepted]
    if extra:
        raise Unsupported("I can quote the saved result only, not one filtered or changed "
                          f"by: {', '.join(extra[:5])}.")


def _forecast(text: str) -> Result | None:
    if not re.search(r"\b(forecast\w*|predict\w*)\b", text):
        return None
    _only(text, "forecast forecasted predict predicted prediction demand night order orders "
                "what is are the a of for in show me give by city each how many next four 4 "
                "weeks and", cities=True)
    cities = list(dict.fromkeys(CITIES[w] for w in text.split() if w in CITIES))
    saved = pd.read_csv(ROOT / "outputs" / "forecast" / "forecast.csv", parse_dates=["date"])
    keys = cities or [c for c in saved["city"].unique() if c != "All cities"]
    part = saved[saved["city"].isin(keys)]
    table = part.groupby("city", as_index=False)["forecast"].sum()
    start, end = saved["date"].min(), saved["date"].max()
    total = table["forecast"].sum()
    return Result(
        "ok", f"**Saved forecast** of delivered night orders, {start:%d %b} to "
              f"{end:%d %b %Y}, {' and '.join(cities) or 'all cities'}: **{total:,.0f}**.",
        table.round(2).rename(columns=LABELS),
        definition="Sum of the saved daily forecast (7-day moving average).",
        limits=["Retrospective: this period has passed and its accuracy is unknown.",
                "Based on only eight weeks of night orders."],
        chart=LABELS["city"] if len(table) > 1 else None, value=LABELS["forecast"])


def _experiment(text: str) -> Result | None:
    asked = "free delivery" in text and re.search(
        r"\b(effect|impact|uplift|lift|work|worked|increase|increased)\b", text)
    if not asked:
        return None
    _only(text, "did does do has have free delivery effect impact uplift lift work worked "
                "increase increased of the on in what was is night orders order margin experiment")
    folder = ROOT / "outputs" / "experiments"
    results = pd.read_csv(folder / "experiment_results.csv").set_index("metric")
    weekly = pd.read_csv(folder / "weekly_effects.csv")
    weekly = weekly[weekly["metric"] == "Night orders per assigned customer"]
    last = weekly.sort_values("week").iloc[-1]
    names = ["Night orders per assigned customer", "Night margin per assigned customer"]
    orders, margin = results.loc[names[0]], results.loc[names[1]]
    answer = (f"Free delivery changed night orders per assigned customer by "
              f"**{orders['rel_lift_pct']:+.2f}%** (95% interval {orders['lift_ci_low']:+.2f}% "
              f"to {orders['lift_ci_high']:+.2f}%) and night margin per assigned customer by "
              f"**{margin['rel_lift_pct']:+.2f}%**. In week {int(last['week'])} the order "
              f"change was {last['rel_lift_pct']:+.2f}%.")
    columns = ["control", "treatment", "rel_lift_pct", "p_value"]
    shown = results.loc[names, columns].reset_index().rename(columns={
        "metric": "Measure", "control": "Control", "treatment": "Free delivery",
        "rel_lift_pct": "Change (%)", "p_value": "p-value"})
    return Result("ok", answer, shown,
                  definition="Saved experiment results, per assigned customer.",
                  limits=["The average hides a fading effect; see the weekly results.",
                          "Night margin here follows the experiment page's definition."])


def ask(question: str, data: Data) -> Result:
    try:
        check_input(question)
        text = normalise(question)
        for saved in (_official, _forecast, _experiment):
            result = saved(text)
            if result:
                return result
        return run(parse(question, data.first, data.last), data)
    except Unsupported as error:
        return Result("unsupported", str(error))
