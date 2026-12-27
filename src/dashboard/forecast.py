"""Night Demand Forecast page. Reads the saved forecast files and refits nothing."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.analytics import forecast_backtest as fb
from src.analytics import forecast_outlook as fo

LABELS = {"last_value": "Last value", "moving_average_7": "7-day moving average",
          "seasonal_naive": "Seasonal naive", "weekday_mean_4w": "Weekday average",
          "exp_smoothing": "Exponential smoothing", "damped_trend": "Damped trend"}
# fixed, so a city keeps its colour under any filter
COLOURS = {"Bengaluru": "#56B4E9", "Gurugram": "#E69F00", "Hyderabad": "#009E73",
           "Mumbai": "#CC79A7"}
# file name: required columns
FILES = {
    "daily_night_demand": ["date", "city", "orders"],
    "forecast": ["date", "city", "forecast", "lower", "upper"],
    "backtest_metrics": ["level", "method", "train_days", "mae", "rmse", "wape_pct",
                         "bias_pct"],
    "backtest_predictions": ["method", "train_days", "city", "date", "actual", "forecast"],
    "range_coverage": ["level", "coverage_pct", "range_shown"],
}


def load() -> dict:
    tables = {}
    for name, columns in FILES.items():
        table = pd.read_csv(fb.OUTPUT_DIR / f"{name}.csv", usecols=columns)
        if table.empty:
            raise ValueError(f"{name}.csv has no rows")
        if "date" in table:
            table["date"] = pd.to_datetime(table["date"])
        tables[name] = table
    return tables


def city_table(outlook: pd.DataFrame, cities: list, include_total: bool) -> pd.DataFrame:
    rows = []
    for city in cities + ([fo.TOTAL] if include_total else []):
        part = outlook[outlook["city"] == city]
        first = part.iloc[0]
        shown = not pd.isna(first["lower"])
        rows.append({"City": city, "Daily forecast": f"{first['forecast']:,.1f}",
                     "Approximate daily range": f"{first['lower']:,.1f} to {first['upper']:,.1f}"
                     if shown else "Not shown",
                     "Four-week total": f"{part['forecast'].sum():,.0f}"})
    return pd.DataFrame(rows)


def window_coverage(predictions: pd.DataFrame, method: str) -> pd.DataFrame:
    """Coverage of each held-out window, by city, using the Step 3 range rule."""
    ratios = fo.error_ratios(predictions[predictions["method"] == method])
    rows = []
    for days in sorted(ratios["train_days"].unique()):
        for city, group in ratios.groupby("city"):
            held = group[group["train_days"] == days]["ratio"]
            low, high = group[group["train_days"] != days]["ratio"].quantile(list(fo.QUANTILES))
            rows.append({"City": city, "Training days": days,
                         "Coverage %": round(100 * held.between(low, high).mean(), 1)})
    return pd.DataFrame(rows).pivot(index="City", columns="Training days", values="Coverage %")


def method_table(metrics: pd.DataFrame) -> pd.DataFrame:
    mean = metrics.groupby(["level", "method"])[["mae", "rmse", "wape_pct", "bias_pct"]].mean()
    city, total = mean.loc["city"], mean.loc["total"]
    order = [m for m in fb.METHODS if m in city.index]
    table = city.loc[order].assign(total_wape=total.loc[order, "wape_pct"]).round(2)
    table.index = [LABELS.get(m, m) for m in order]
    table.columns = ["City MAE", "City RMSE", "City WAPE %", "City bias %", "All-city WAPE %"]
    return table.rename_axis("Method").reset_index()


def demand_chart(history: pd.DataFrame, outlook: pd.DataFrame, cities: list):
    data = pd.concat([
        history.assign(Series="Actual"),
        outlook.rename(columns={"forecast": "orders"}).assign(Series="Forecast")])
    data = data[data["city"].isin(cities)]
    chart = px.line(data, x="date", y="orders", color="city", line_dash="Series",
                    color_discrete_map=COLOURS,
                    category_orders={"city": cities, "Series": ["Actual", "Forecast"]},
                    labels={"date": "", "orders": "Delivered night orders", "city": "City"})
    band = outlook[outlook["city"].isin(cities)].dropna(subset=["lower", "upper"])
    if len(cities) == 1 and not band.empty:
        chart.add_trace(go.Scatter(x=band["date"], y=band["upper"], mode="lines",
                                   line={"width": 0}, showlegend=False, hoverinfo="skip"))
        chart.add_trace(go.Scatter(x=band["date"], y=band["lower"], mode="lines",
                                   line={"width": 0}, fill="tonexty", name="Approximate range",
                                   fillcolor="rgba(128,128,128,0.25)"))
    chart.add_vline(x=outlook["date"].min(), line_dash="dot", line_color="gray")
    chart.update_yaxes(rangemode="tozero")
    return chart


def render(cities: tuple = ()) -> None:
    st.title("Night Demand Forecast")
    st.write("How many delivered night orders would each city see in the four weeks after "
             "the observed data?")
    try:
        tables = load()
        method = fb.choose(tables["backtest_metrics"])
    except (OSError, ValueError, KeyError) as error:
        st.error(f"Could not load the forecast files: {error}")
        return
    history, outlook = tables["daily_night_demand"], tables["forecast"]
    start, end = outlook["date"].min(), outlook["date"].max()
    days = outlook["date"].nunique()
    period = f"{start:%d %b %Y} to {end:%d %b %Y}"
    st.warning(f"Retrospective forecast for {period}. This period has passed, and no actual "
               "orders for it are loaded, so the forecast's accuracy for it is unknown.")
    st.caption("Only the City filter applies. Period, hour band, week and experiment group "
               "filters do not.")

    available = sorted(history["city"].unique())
    selected = [c for c in available if c in cities] if cities else available
    if not selected:
        st.warning("No forecast exists for the selected cities.")
        return
    all_cities = selected == available
    keys = [fo.TOTAL] if all_cities else selected
    total = outlook.loc[outlook["city"].isin(keys), "forecast"].sum()

    cards = st.columns(3)
    cards[0].metric("Four-week forecast", f"{total:,.0f}")
    cards[1].metric("Daily average", f"{total / days:,.1f}")
    cards[2].metric("Forecast days", f"{days}")
    st.write(f"**Method:** {LABELS.get(method, method)}. **Period:** {period}.")

    st.subheader("Actual demand and forecast")
    st.plotly_chart(demand_chart(history, outlook, selected), width="stretch")
    st.caption("Solid lines are actual orders, dashed lines are forecasts. The dotted line "
               "marks the first forecast day. A flat forecast is expected from an average.")

    st.subheader("Forecast by city")
    st.dataframe(city_table(outlook, selected, all_cities), hide_index=True, width="stretch")
    coverage = tables["range_coverage"]
    for row in coverage.itertuples():
        verdict = "shown" if row.range_shown else "not shown"
        level = "All-city" if row.level == fo.TOTAL else "Single-city"
        st.markdown(f"- {level} range coverage in backtests: {row.coverage_pct:.1f}% "
                    f"(range {verdict}).")
    low, high = fo.ACCEPTED_COVERAGE
    st.caption(f"A range uses the middle 80% of past errors and is shown only if its pooled "
               f"coverage is {low:.0f}% to {high:.0f}%. It is not a guaranteed interval. "
               "Daily ranges must not be added into a four-week or all-city range.")

    st.subheader("Model validation")
    st.markdown(
        f"Each method was trained on the first {', '.join(map(str, fb.TRAIN_DAYS))} days and "
        f"tested on the following {fb.HORIZON} days. Scores below are averages of the three "
        "windows.\n\n"
        f"**Selection rule:** start with the simplest method. A more complex one replaces it "
        f"only if it lowers city-level WAPE by at least {fb.MIN_GAIN:.0%} and wins at least "
        f"{fb.MIN_WINS} windows.")
    st.dataframe(method_table(tables["backtest_metrics"]), hide_index=True, width="stretch")
    st.caption("Selection uses city-level WAPE. All-city WAPE can rank methods differently "
               "because city errors partly cancel. Positive bias means over-forecasting.")

    predictions = tables["backtest_predictions"]
    chosen = predictions[predictions["method"] == method]
    rows = []
    for city in selected:
        scores = pd.DataFrame([fb.score(g["actual"], g["forecast"]) for _, g in
                               chosen[chosen["city"] == city].groupby("train_days")]).mean()
        rows.append({"City": city, "MAE": round(scores["mae"], 2),
                     "RMSE": round(scores["rmse"], 2), "WAPE %": round(scores["wape_pct"], 2),
                     "Bias %": round(scores["bias_pct"], 2)})
    st.markdown("**Selected method by city**")
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.markdown("**Range coverage (%) by held-out window**")
    st.dataframe(window_coverage(predictions, method).reset_index()
                 .rename(columns=lambda c: c if c == "City" else f"Trained on {c} days"),
                 hide_index=True, width="stretch")

    st.subheader("Limitations")
    st.markdown(
        "- Only eight weeks of observed data are available, so monthly and yearly "
        "seasonality cannot be established.\n"
        "- The forecast repeats one level and does not model weekdays, holidays or "
        "promotions.\n"
        "- The backtest windows overlap, and the method was chosen on the same windows used "
        "to score it, so the reported errors may be optimistic.\n"
        "- Pooled coverage hides differences between windows. Check the latest window above "
        "before relying on a range.\n"
        "- The all-city range is not shown because its coverage fell below the threshold.")
