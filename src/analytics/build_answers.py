"""Run, check and document all twelve business questions."""
import json

from src.analytics.questions import OUTPUT_DIR, headline, run_all
from src.analytics.questions_check import check_answers
from src.analytics.register import write_register
from src.config import PROJECT_ROOT, load_settings

REGISTER_PATH = PROJECT_ROOT / "docs" / "business_answers.md"


def main() -> None:
    settings = load_settings()
    results = run_all(settings)
    check = check_answers(settings, results)
    (OUTPUT_DIR / "headline_answers.json").write_text(
        json.dumps(headline(results), indent=2, default=str), encoding="utf-8"
    )
    write_register(results, check, REGISTER_PATH)
    print(check[["answer", "match"]].to_string(index=False))
    print(f"\nWrote {REGISTER_PATH}")


if __name__ == "__main__":
    main()
