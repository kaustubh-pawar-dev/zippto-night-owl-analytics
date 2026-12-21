from dataclasses import replace

import pytest

from src.cleaning.normalise import connect_with_raw_orders, create_staging, run
from src.config import load_settings

REAL = load_settings()
HEADER = (
    "order_id,customer_id,store_id,rider_id,city,created_at,source_system,status,"
    "gmv,discount,delivery_fee,promo_code,promised_minutes,delivered_minutes,is_test\n"
)


def stage(tmp_path, rows):
    """Stage a few hand-written orders: (id, city, created_at, source)."""
    lines = [
        f"{i},C1,S1,R1,{city},{created},{source},DELIVERED,100,0,15,,10,9,False\n"
        for i, city, created, source in rows
    ]
    (tmp_path / "orders.csv").write_text(HEADER + "".join(lines), encoding="utf-8")
    with connect_with_raw_orders(tmp_path, REAL) as con:
        create_staging(con)
        return con.execute("SELECT * FROM stg_orders").df().set_index("order_id")


@pytest.mark.parametrize(
    "created, source, hour, night",
    [
        ("2026-09-27 23:59:59", "app", 23, False),
        ("2026-09-28 00:00:00", "app", 0, True),
        ("2026-09-28 03:59:59", "app", 3, True),
        ("2026-09-28 04:00:00", "app", 4, False),
        ("2026-09-27T18:29:59Z", "legacy_pos", 23, False),
        ("2026-09-27T18:30:00Z", "legacy_pos", 0, True),
    ],
)
def test_night_boundaries_in_ist(tmp_path, created, source, hour, night):
    row = stage(tmp_path, [("O1", "Mumbai", created, source)]).loc["O1"]
    assert row["order_hour"] == hour
    assert bool(row["is_night"]) is night


def test_utc_order_moves_to_next_local_day_and_week(tmp_path):
    # Sunday 20:00 UTC is Monday 01:30 in India.
    row = stage(tmp_path, [("O1", "Mumbai", "2026-09-27T20:00:00Z", "legacy_pos")])
    row = row.loc["O1"]
    assert str(row["order_date"])[:10] == "2026-09-28"
    assert str(row["week_start"])[:10] == "2026-09-28"
    assert row["store_night_id"] == "S1_2026-09-28"


def test_city_variants_are_mapped_and_unknown_is_flagged(tmp_path):
    staged = stage(tmp_path, [
        ("O1", "bengaluru ", "2026-10-01 10:00:00", "app"),
        ("O2", "Pune", "2026-10-01 10:00:00", "app"),
    ])
    assert staged.loc["O1", "city"] == "Bengaluru"
    assert bool(staged.loc["O2", "city_unmapped"]) is True


def test_unknown_source_system_stops_the_pipeline(tmp_path):
    with pytest.raises(ValueError):
        stage(tmp_path, [("O1", "Mumbai", "2026-10-01 10:00:00", "kiosk")])


@pytest.mark.skipif(not REAL.raw_zip.exists(), reason="dataset not available")
def test_real_normalisation(tmp_path):
    settings = replace(
        REAL,
        raw_dir=tmp_path / "raw",
        processed_dir=tmp_path / "processed",
        quality_output_dir=tmp_path / "out",
    )
    result = run(settings)
    evidence = result["evidence"].set_index(["app_read_as", "legacy_read_as"])

    assert result["rows"] == 340249
    assert result["first_night"] == "2026-09-28"
    best = evidence.loc[("IST", "UTC")]
    assert best["matching_pairs"] == best["pairs"] > 0
    assert evidence["matching_pairs"].sum() == best["matching_pairs"]
    assert result["mapping"]["city"].notna().all()
