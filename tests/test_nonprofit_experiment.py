import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from nonprofit_experiment import DonationReceipt, choose_receipt_variant, deliver_receipt


def test_same_user_assignment_selects_the_detailed_receipt():
    receipt = DonationReceipt("Asha", 3000, "school-lunches")
    calls = []

    def stable_lookup(flag_key, user_id):
        calls.append((flag_key, user_id))
        return "treatment"

    first = deliver_receipt(receipt, "user-108", "receipt-copy", stable_lookup)
    second = deliver_receipt(receipt, "user-108", "receipt-copy", stable_lookup)

    assert first["variant"] == "detailed_receipt"
    assert second["variant"] == first["variant"]
    assert calls == [("receipt-copy", "user-108"), ("receipt-copy", "user-108")]


def test_control_assignment_keeps_plain_receipt():
    assert choose_receipt_variant(DonationReceipt("Bo", 100, "appeal"), "off") == "plain_receipt"
