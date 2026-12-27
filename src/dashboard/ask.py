"""Ask the Data page: a chat over the dashboard data. All answers come from ask_engine."""
import logging

import plotly.express as px
import streamlit as st

from src.analytics import ask_engine as engine

HISTORY = "ask_history"
KEEP = 20  # questions kept in the conversation
EXAMPLES = [
    "Which city has the most negative margin per night order?",
    "Contribution margin night vs day",
    "GMV in Mumbai from 1 October to 7 October",
    "Weekly orders",
    "Repeat rate for night orders",
    "Did free delivery work?",
]


@st.cache_resource(show_spinner="Loading order data...")
def cached_data() -> engine.Data:
    return engine.load_data()


def answer(question: str, data: engine.Data) -> engine.Result:
    try:
        return engine.ask(question, data)
    except Exception:  # the page must stay usable; details go to the server log
        logging.getLogger(__name__).exception("Ask the Data failed")
        return engine.Result("unsupported", "I could not calculate that. Please try one "
                                            "of the example questions.")


def show(number: int, question: str, result: engine.Result) -> None:
    with st.chat_message("user"):
        st.text(question)  # plain text, so typed markdown is not interpreted
    with st.chat_message("assistant"):
        if result.status == "unsupported":
            st.warning(result.answer)
            return
        if result.status == "empty":
            st.info(result.answer)
        else:
            st.markdown(result.answer)
        if result.chart and result.table is not None:
            chart = px.bar(result.table, x=result.chart, y=result.value,
                           labels={result.chart: "", result.value: ""})
            chart.update_xaxes(categoryorder="array",
                               categoryarray=result.table[result.chart].tolist())
            st.plotly_chart(chart, width="stretch", key=f"ask_chart_{number}")
        for limit in result.limits:
            st.caption(limit)
        with st.expander("How this was calculated"):
            st.markdown(f"**Definition:** {result.definition}")
            if result.table is not None:
                st.markdown("**Supporting figures**")
                st.dataframe(result.table, hide_index=True, width="stretch",
                             key=f"ask_table_{number}")
            if result.sql:
                st.markdown("**Query** (read-only)")
                st.code(result.sql, language="sql")
            if result.params:
                st.text("Values bound to ? in order: "
                        + ", ".join(str(value) for value in result.params))


def reset() -> None:
    st.session_state[HISTORY] = []


def render() -> None:
    st.title("Ask the Data")
    st.caption("Ask about delivered orders in plain English. This is a rule-based tool, not "
               "a language model: it declines questions it does not understand. The sidebar "
               "filters do not apply; name any filter in your question.")
    try:
        data = cached_data()
    except (OSError, ValueError, KeyError) as error:
        st.error(f"Could not load the dashboard data: {error}")
        return
    with st.expander("What can I ask?"):
        st.markdown(
            "- **Measures:** orders, GMV, net GMV, average order value, contribution margin "
            "(total or per order), refund rate, on-time rate, night order share, active "
            "customers, repeat rate.\n"
            "- **Filters:** city, date or date range, week, hour band, night or day, "
            "experiment group, before or since launch.\n"
            f"- **Data:** {data.first:%d %b %Y} to {data.last:%d %b %Y}.\n"
            "- **One question at a time.** Follow-ups such as 'and Mumbai?' are not read.\n\n"
            "Examples:\n" + "\n".join(f"- {example}" for example in EXAMPLES))
    history = st.session_state.setdefault(HISTORY, [])
    question = st.chat_input("Ask a question about the data", max_chars=300)
    if question and question.strip():
        history.append((question, answer(question, data)))
        del history[:-KEEP]
    if history:
        st.button("Clear conversation", on_click=reset)
    for number, (asked, result) in enumerate(history):
        show(number, asked, result)
