from dataclasses import replace

from src.cleaning.verify import independent_totals
from src.config import load_settings


def test_independent_totals_follow_the_cleaning_rules(tmp_path):
    (tmp_path / "orders.csv").write_text(
        "order_id,gmv,discount,delivery_fee,is_test\n"
        "O1,100,10,15,False\n"
        "O1,100,10,15,False\n"
        "O1-R,-40,0,0,False\n"
        "O2,1,50,0,True\n",
        encoding="utf-8",
    )
    totals = independent_totals(replace(load_settings(), raw_dir=tmp_path))

    assert totals == {
        "orders": 1, "gmv": 100, "discount": 10,
        "delivery_fee": 15, "refund_amount": 40,
    }
