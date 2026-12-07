"""A small nonprofit receipt workflow with stable flag assignment."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, Callable


BASE_URL = "https://api.infrai.cc"


class InfraiError(RuntimeError):
    def __init__(self, error: Any, status: int):
        self.error = error
        self.status = status
        super().__init__(str(error))


def _request(method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
    key = os.environ["INFRAI_API_KEY"]
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"{BASE_URL}{path}", data=body, method=method,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                status = response.status
                raw = response.read().decode("utf-8")
                headers = response.headers
        except urllib.error.HTTPError as response:
            status = response.code
            raw = response.read().decode("utf-8")
            headers = response.headers
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Infrai transport error: {exc.reason}") from exc

        envelope = json.loads(raw)
        if not envelope.get("ok"):
            raise InfraiError(envelope.get("error") or {"message": "request rejected"}, status)
        if status == 429 and attempt < 3:
            retry_after = headers.get("Retry-After")
            delay = float(retry_after) if retry_after else 2**attempt
            time.sleep(delay)
            continue
        return envelope.get("data")
    raise RuntimeError("request retry limit reached")


def _flag_value(key: str, user_id: str) -> Any:
    query = urllib.parse.quote(key, safe="")
    return _request("GET", f"/v1/flags/get_value/{query}", {"user_id": user_id})


def _user(user_id: str) -> Any:
    return _request("GET", f"/v1/auth/user/get/{urllib.parse.quote(user_id, safe='')}")


infrai = SimpleNamespace(
    flags=SimpleNamespace(get_value=_flag_value),
    auth=SimpleNamespace(user=SimpleNamespace(get=_user)),
)


@dataclass(frozen=True)
class DonationReceipt:
    donor_name: str
    amount_cents: int
    campaign: str


def choose_receipt_variant(receipt: DonationReceipt, flag_value: Any) -> str:
    """Turn the server assignment into a visible receipt rendering choice."""
    if flag_value in ("on", "treatment", "variant_b", True):
        return "detailed_receipt"
    return "plain_receipt"


def deliver_receipt(
    receipt: DonationReceipt,
    user_id: str,
    flag_key: str,
    lookup: Callable[[str, str], Any] = infrai.flags.get_value,
) -> dict[str, Any]:
    assignment = lookup(flag_key, user_id)
    variant = choose_receipt_variant(receipt, assignment)
    return {
        "campaign": receipt.campaign,
        "donor": receipt.donor_name,
        "amount_cents": receipt.amount_cents,
        "variant": variant,
        "stable_for": user_id,
    }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Render one donor receipt variant")
    parser.add_argument("--user-id", required=True)
    parser.add_argument("--flag-key", required=True)
    parser.add_argument("--donor", default="Community donor")
    parser.add_argument("--amount-cents", type=int, default=2500)
    parser.add_argument("--campaign", default="spring-food-drive")
    args = parser.parse_args()
    receipt = DonationReceipt(args.donor, args.amount_cents, args.campaign)
    infrai.auth.user.get(args.user_id)
    print(json.dumps(deliver_receipt(receipt, args.user_id, args.flag_key), indent=2))


if __name__ == "__main__":
    main()
