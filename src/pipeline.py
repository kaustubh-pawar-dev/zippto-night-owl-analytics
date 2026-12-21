"""Rebuild every data output from the raw ZIP with one command."""
import json

from src.cleaning import build_clean, normalise
from src.cleaning.build_marts import build_marts
from src.cleaning.detect import build_issue_register
from src.cleaning.dictionary import write_dictionary
from src.cleaning.report import build_report
from src.cleaning.verify import verify
from src.config import PROJECT_ROOT, Settings, load_settings
from src.ingestion.inventory import build_inventory
from src.ingestion.profile import build_profile

DICTIONARY_PATH = PROJECT_ROOT / "docs" / "data_dictionary.md"
REPORT_PATH = PROJECT_ROOT / "docs" / "data_quality_report.md"


def run_pipeline(
    settings: Settings,
    dictionary_path=DICTIONARY_PATH,
    report_path=REPORT_PATH,
) -> dict:
    """Run the stages in order. Any failed check stops the whole run."""
    build_inventory(settings)
    build_profile(settings)
    build_issue_register(settings)
    normalise.run(settings)
    build_clean.run(settings)
    summary = build_marts(settings)
    write_dictionary(settings, dictionary_path)
    verify(settings)
    build_report(settings, report_path)

    output = settings.quality_output_dir / "pipeline_summary.json"
    output.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(run_pipeline(load_settings()), indent=2))
