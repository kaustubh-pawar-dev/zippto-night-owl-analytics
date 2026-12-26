"""Business Questions page: the 12 answers with their SQL and validation."""
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
ANSWERS = ROOT / "outputs" / "business_answers"


def load_answers(path: Path = ROOT / "docs" / "business_answers.md") -> list[dict]:
    """Read the generated answer table, so the page and the document cannot differ."""
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 5 and cells[0].isdigit():
            rows.append({"number": int(cells[0]), "question": cells[1], "answer": cells[2],
                         "sql": cells[3].strip("`"), "caveat": cells[4]})
    return rows


def plain_numbers(check: pd.DataFrame) -> pd.DataFrame:
    """Show np.float64(475.08) as 475.08. Display only; the file is unchanged."""
    check = check.copy()
    check["pandas_check"] = check["pandas_check"].astype(str).str.replace(
        r"np\.float64\(([^)]*)\)", r"\1", regex=True)
    return check


def render() -> None:
    st.title("Business Questions")
    st.caption("All 12 answers, using cleaned data and each question's stated window. "
               "The sidebar filters do not apply here.")
    try:
        rows = load_answers()
        check = plain_numbers(pd.read_csv(ANSWERS / "answer_check.csv"))
        queries = {row["number"]: (ROOT / row["sql"]).read_text(encoding="utf-8") for row in rows}
    except (OSError, ValueError) as error:
        st.error(f"Could not load the business answers: {error}")
        return
    st.subheader("Validation")
    st.write("Each answer comes from its SQL file and was recomputed separately in pandas "
             "from the raw files. The comparison is below.")
    st.dataframe(check, hide_index=True, width="stretch")
    for row in rows:
        with st.expander(f"Q{row['number']}. {row['question']}"):
            st.markdown(f"**Answer:** {row['answer']}")
            st.write(f"Caveat: {row['caveat']}")
            st.code(queries[row["number"]], language="sql")
    st.download_button("Download all answers (CSV)", pd.DataFrame(rows).to_csv(index=False),
                       "business_answers.csv", "text/csv")
