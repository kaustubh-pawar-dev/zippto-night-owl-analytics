import json

from src.economics.validate import raw_night_economics


def test_hand_worked_night(tmp_path):
    """One store, one night: a refunded order, a cancelled order and a duplicate."""
    header = (
        "order_id,created_at,source_system,status,gmv,discount,delivery_fee,is_test\n"
    )
    first = "O1,2026-09-27T19:30:00Z,legacy_pos,DELIVERED,500,50,25,False\n"
    (tmp_path / "orders.csv").write_text(
        header + first + first
        + "O1-R,2026-09-28 07:00:00,app,REFUNDED,-100,0,0,False\n"
        + "O2,2026-09-28 02:00:00,app,CANCELLED,300,0,25,False\n",
        encoding="utf-8",
    )
    (tmp_path / "cost_sheet.json").write_text(json.dumps({
        "gross_margin_on_goods": 0.22,
        "packaging_cost_per_order": 7,
        "night_store_cost_per_store_per_night_inr": 2300,
    }), encoding="utf-8")
    (tmp_path / "cost_rider_by_hour.csv").write_text(
        "hour,rider_cost_per_order\n1,58\n2,58\n", encoding="utf-8"
    )
    (tmp_path / "stores.csv").write_text(
        "store_id,night_enabled\nS1,True\nS2,False\n", encoding="utf-8"
    )

    # Revenue 0.22 x 350 + 25 = 102; less rider 58 and packaging 7 = 37.
    base = raw_night_economics(tmp_path)
    assert base["cm_before_store_cost"] == 37
    assert base["fully_loaded_cm"] == 37 - 2300
    # Full cash refund: 0.22 x 450 + 25 - 100 - 65 = -41.
    assert raw_night_economics(tmp_path, True)["cm_before_store_cost"] == -41
    # Charging the cancelled order removes another 65.
    assert raw_night_economics(tmp_path, False, True)["cm_before_store_cost"] == -28
