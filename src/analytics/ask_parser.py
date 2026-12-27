"""Rule-based parser for Ask the Data. A word it cannot account for means refusal."""
import datetime as dt
import re
from dataclasses import dataclass, field


class Unsupported(ValueError):
    """The question cannot be answered safely. The message is shown to the user."""


@dataclass
class Query:
    metric: str
    filters: dict = field(default_factory=dict)  # column: list of values
    start: dt.date | None = None
    end: dt.date | None = None
    group: str | None = None
    order: str | None = None  # "highest" or "lowest"
    notes: list = field(default_factory=list)


METRICS = {
    "cm_per_order": ["average contribution margin per order", "contribution margin per order",
                     "average margin per order", "margin per order", "cm per order",
                     "profit per order", "loss per order"],
    "cm": ["contribution margin", "margin", "cm", "profit", "profitability",
           "making or losing money", "making money", "losing money", "make money",
           "lose money"],
    "aov": ["average order value", "aov"],
    "net_gmv": ["net gmv"],
    "gmv": ["gross merchandise value", "gmv", "sales"],
    "refund_rate": ["refund rate"],
    "on_time_rate": ["on time delivery rate", "on time percentage", "on time delivery",
                     "on time rate", "on time", "ontime"],
    "night_share": ["night order share", "share of night orders", "night share"],
    "repeat_rate": ["repeat rate"],
    "active_customers": ["active customers", "unique customers", "how many customers",
                         "number of customers"],
    "orders": ["number of orders", "order volume", "order count", "orders", "order"],
}
CITIES = {"bengaluru": "Bengaluru", "bangalore": "Bengaluru", "gurugram": "Gurugram",
          "gurgaon": "Gurugram", "hyderabad": "Hyderabad", "mumbai": "Mumbai"}
BANDS = {"early morning": "04-08 Early", "04 08": "04-08 Early", "morning": "08-12 Morning",
         "08 12": "08-12 Morning", "afternoon": "12-17 Afternoon",
         "12 17": "12-17 Afternoon", "evening": "17-22 Evening", "17 22": "17-22 Evening",
         "late evening": "22-24 Late", "22 24": "22-24 Late"}
NIGHT = ["midnight to 4 am", "midnight to 4am", "late night", "night time", "nighttime",
         "00 04", "night"]
DAY = ["daytime", "day time", "day"]
GROUPS = {"control group": "control", "control": "control",
          "free delivery group": "free_delivery", "free delivery": "free_delivery"}
PERIODS = {"since launch": "post_launch", "after launch": "post_launch",
           "post launch": "post_launch", "before launch": "pre_launch",
           "pre launch": "pre_launch"}
ALL_WEEKS = ["all 16 weeks", "all sixteen weeks", "all weeks", "all time", "entire period"]
GROUP_BY = {
    "city": ["by city", "per city", "each city", "across cities", "city wise", "which city",
             "rank cities", "rank the cities"],
    "week_start": ["by week", "which week", "per week", "each week", "weekly", "week wise"],
    "order_date": ["by date", "which date", "per day", "each day", "daily"],
    "hour_band": ["by hour band", "by time of day", "each hour band", "which hour band"],
    "experiment_group": ["by experiment group", "each experiment group"],
    "is_night": ["night vs day", "night versus day", "night and day", "day vs night",
                 "day versus night", "day and night"],
}
ORDERING = {"most negative": "lowest", "highest": "highest", "most": "highest",
            "lowest": "lowest", "least": "lowest"}
PERCENTAGES = ("refund_rate", "on_time_rate", "night_share", "repeat_rate")
FILLER = set("""a an and are at by can city cities compare did do does for from give had has
have how i in is it many me much of on or our please show tell the there to
total versus vs was we were what with which rank between during overall all""".split())

MONTHS = {name: number for number, names in enumerate(
    ["january jan", "february feb", "march mar", "april apr", "may", "june jun",
     "july jul", "august aug", "september sep sept", "october oct", "november nov",
     "december dec"], 1) for name in names.split()}
MONTH = "(?:" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\b"
DATE = (rf"(?:\b\d{{4}}-\d{{2}}-\d{{2}}\b|\b\d{{1,2}}(?:st|nd|rd|th)? (?:of )?{MONTH}"
        rf"(?: \d{{4}})?|\b{MONTH} \d{{1,2}}(?:st|nd|rd|th)?\b(?: \d{{4}})?)")


def _date(text: str) -> dt.date:
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            return dt.date.fromisoformat(text)
        words = [w for w in re.sub(r"(\d)(st|nd|rd|th)", r"\1", text).split() if w != "of"]
        month = next(MONTHS[w] for w in words if w in MONTHS)
        numbers = [int(w) for w in words if w.isdigit()]
        day = next(n for n in numbers if n <= 31)
        year = next((n for n in numbers if n > 31), 2026)
        return dt.date(year, month, day)
    except ValueError as error:
        raise Unsupported(f"'{text}' is not a valid date.") from error


def _week(day: dt.date) -> tuple[dt.date, dt.date]:
    monday = day - dt.timedelta(days=day.weekday())
    return monday, monday + dt.timedelta(days=6)


def _dates(text: str, first: dt.date, last: dt.date) -> tuple:
    """Return (remaining text, start, end, notes). At most one date expression."""
    found, notes = [], []

    def take(pattern, make):
        nonlocal text
        for match in list(re.finditer(pattern, text)):
            found.append(make(match))
        text = re.sub(pattern, " | ", text)

    take(rf"(?:from|between) ({DATE}) (?:to|and|until|-) ({DATE})",
         lambda m: (_date(m[1]), _date(m[2])))
    take(rf"\bweek (?:of|starting|beginning) ({DATE})", lambda m: _week(_date(m[1])))
    take(rf"({DATE}) (?:to|until|-) ({DATE})", lambda m: (_date(m[1]), _date(m[2])))
    take(DATE, lambda m: (_date(m[0]), _date(m[0])))

    def month(match):
        number, year = MONTHS[match[1]], int(match[2] or 2026)
        start = dt.date(year, number, 1)
        end = dt.date(year + number // 12, number % 12 + 1, 1) - dt.timedelta(days=1)
        if end >= first and start <= last and (start < first or end > last):
            notes.append("The data covers only part of that month.")
            start, end = max(start, first), min(end, last)
        return start, end

    take(rf"\b({'|'.join(sorted(MONTHS, key=len, reverse=True))})\b(?: (\d{{4}}))?", month)

    def last_week(_):
        notes.append("'Last week' means the last week in the data, not the current week.")
        return _week(last)

    take(r"\blast week\b", last_week)
    if len(found) > 1:
        raise Unsupported("Please ask about one date or date range at a time.")
    if not found:
        return text, None, None, notes
    start, end = found[0]
    if start > end:
        raise Unsupported("The start date is after the end date.")
    if start < first or end > last:
        raise Unsupported(f"The data covers {first:%d %b %Y} to {last:%d %b %Y} only.")
    return text, start, end, notes


# characters that can be ignored without changing what a question means
ALLOWED = re.compile(r"[a-z0-9 \t\n\-\u2013\u2014\u2018\u2019\u201c\u201d'\"?.,:()%&/]*")


def check_input(question: str) -> None:
    """Refuse input that normalising would silently change, such as other scripts."""
    if len(question) > 300:
        raise Unsupported("Please keep the question under 300 characters.")
    if not question.strip():
        raise Unsupported("Please type a question.")
    if not ALLOWED.fullmatch(question.lower().strip().rstrip("!")):
        raise Unsupported("Please use plain English letters, numbers and simple "
                          "punctuation. I will not skip characters I cannot read.")


def normalise(question: str) -> str:
    text = question.lower().replace("\u2013", "-").replace("%", " percent ")
    text = re.sub(r"(?<!\d{4})(?<!-\d\d)-(?!\d\d-)", " ", text)  # keep ISO dates
    return " ".join(re.sub(r"[^a-z0-9\- ]", " ", text).split())


def parse(question: str, first: dt.date, last: dt.date) -> Query:
    check_input(question)
    text = normalise(question)
    text, start, end, notes = _dates(text, first, last)
    if re.search(r"\b(by day|a day|day before|day after)\b", text):
        raise Unsupported("'Day' is unclear here. Ask 'daily' for a date breakdown, or "
                          "'day orders' for orders outside 00:00-04:00.")
    text = re.sub(r"\bper (night|day) order\b", r"per order \1", text)
    text = re.sub(r"\b(?:share|percent|percentage) of orders( since launch)?(?: that)? "
                  r"are night orders\b", r"night share\1", text)
    if re.search(r"\b(how many|number of|count of) cities\b", text):
        raise Unsupported("I cannot count cities. Ask for a measure by city instead.")

    # "highest loss" means the lowest margin, so ranking words are reversed for loss wording
    loss = bool(re.search(r"\b(loss per order|losing money|lose money)\b",
                          text.replace("making or losing money", " "))
                and "most negative" not in text)

    def take(phrase: str) -> bool:
        nonlocal text
        text, count = re.subn(rf"(?<![\w-]){re.escape(phrase)}(?![\w-])", " | ", text)
        return count > 0

    def longest_first(mapping: dict) -> list:
        return [value for key, value in
                sorted(mapping.items(), key=lambda item: -len(item[0])) if take(key)]

    groups = [column for column, phrases in GROUP_BY.items()
              if any([take(p) for p in sorted(phrases, key=len, reverse=True)])]
    phrases = {phrase: metric for metric, names in METRICS.items() for phrase in names}
    metrics = list(dict.fromkeys(longest_first(phrases)))
    if len(metrics) > 1 and "orders" in metrics:
        metrics.remove("orders")  # "margin of night orders": orders is only the noun
    if metrics == ["orders"] and re.search(r"\bhow much\b", text):
        raise Unsupported("Do you mean the number of orders, or their GMV?")
    bands = list(dict.fromkeys(longest_first(BANDS)))
    night = any([take(p) for p in NIGHT])
    day = any([take(p) for p in DAY])
    experiment = list(dict.fromkeys(longest_first(GROUPS)))
    periods = list(dict.fromkeys(longest_first(PERIODS)))
    all_weeks = any([take(p) for p in ALL_WEEKS])
    cities = list(dict.fromkeys(longest_first(CITIES)))
    order = list(dict.fromkeys(longest_first(ORDERING)))

    ignored = FILLER | ({"percent", "percentage", "rate"} if metrics and metrics[0] in
                        PERCENTAGES else set())
    unknown = [w for w in text.split() if w != "|" and w not in ignored]
    if unknown:
        raise Unsupported(f"I don't understand: {', '.join(unknown[:5])}.")
    if len(metrics) != 1:
        raise Unsupported("Please name exactly one metric, such as orders, GMV or "
                          "contribution margin.")
    metric = metrics[0]
    if night and day:
        groups = list(dict.fromkeys(groups + ["is_night"]))
    if len(cities) > 1 and "city" not in groups:
        groups.append("city")
    if len(experiment) > 1 and "experiment_group" not in groups:
        groups.append("experiment_group")
    if len(bands) > 1 and "hour_band" not in groups:
        groups.append("hour_band")
    if len(groups) > 1:
        raise Unsupported("I can break a result down one way at a time.")
    if len(order) > 1 or (order and not groups):
        raise Unsupported("To rank results, say what to rank, for example 'which city'.")
    if len(periods) + all_weeks > 1:
        raise Unsupported("Please ask about one period at a time.")
    if bands and (night or "is_night" in groups):
        raise Unsupported("Night is 00:00-04:00 and cannot be combined with another band.")
    if metric == "night_share" and (night or day or bands or groups == ["is_night"]
                                    or groups == ["hour_band"]):
        raise Unsupported("Night order share cannot also be filtered by time of day.")

    if loss and order:
        order = ["lowest" if order[0] == "highest" else "highest"]
        notes.append("Loss is read as negative margin, so this ranks by margin. "
                     "A positive figure is not a loss.")

    filters = {}
    if cities:
        filters["city"] = cities
    if bands:
        filters["hour_band"] = bands
    if experiment:
        filters["experiment_group"] = experiment
    if night != day:
        filters["is_night"] = [night]
    if periods:
        filters["period"] = periods
    elif not all_weeks and start is None and groups != ["week_start"]:
        filters["period"] = ["post_launch"]
        notes.append("No date was given, so this covers the period since launch.")
    return Query(metric, filters, start, end, groups[0] if groups else None,
                 order[0] if order else None, notes)
