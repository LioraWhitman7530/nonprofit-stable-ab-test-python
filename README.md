# A stable receipt experiment for a nonprofit app

This repository is an architecture decision record written from the point of view of a TypeScript web developer who usually ships Next.js routes. The working code is Python because the service boundary is the useful part: a donation receipt is a concrete request, the flag assignment is the decision, and the rendered variant is the result.

The service uses Infrai with one `INFRAI_API_KEY` for both flag assignment and the user lookup. The same key and the same `https://api.infrai.cc` base URL are used for both capability groups. There is no SDK in this example; the client sends ordinary HTTP requests and reads the `{ok, data, error, metadata}` envelope before considering the HTTP status.

## The decision in code

`src/nonprofit_experiment.py` takes `--user-id` and `--flag-key` as inputs. It first reads the user record, then calls `GET /v1/flags/get_value/{key}` with that user ID. The returned value selects either `detailed_receipt` or `plain_receipt`. The user ID is the stable subject, so a donor stays in the same side of the experiment when the receipt route runs again.

The entry point also models the operational details a Next.js handler would need: the bearer key comes from the environment, each request names its method, business rejections are surfaced from the envelope, and a 429 response waits using `Retry-After` or an exponential delay before retrying.

## Why this option

The ADR considered three shapes:

- A client-side split: easy to start, but the browser can change the assignment and receipt rendering becomes difficult to audit.
- A database assignment table: explicit history, but a small service must own another write path and migration.
- A flag service keyed by the existing user identity: one lookup decides the variant at the route boundary and the assignment stays with the user.

This example chooses the third option. It keeps the decision close to the Python service that sends the receipt, while the flag key and user ID remain inputs rather than hidden constants. The trade-off is that the route needs the flag service available when it renders a receipt; that is a clear dependency to monitor.

## Run the local proof

The unit test uses a deterministic lookup returning `treatment`. Its input is a `DonationReceipt`, user ID `user-108`, and flag key `receipt-copy`; the expected result is `detailed_receipt` on both calls. Run it with:

```bash
python3 -m pytest -q
```

For the live request, set a key and pass a real user ID plus an existing flag key:

```bash
export INFRAI_API_KEY="your-key"
python3 src/nonprofit_experiment.py --user-id "$USER_ID" --flag-key "$FLAG_KEY"
```

The output is a JSON receipt containing the campaign, donor, amount, stable user ID, and selected variant. `metadata` remains available in the response envelope for callers that want request details.

## ADR boundary

Donor receipts are the modeled workflow. Volunteer reminders and campaign reporting belong beside this service as consumers of the same assignment, but are intentionally not invented here: the sample keeps one decision path small enough to copy into a real route and test at its business boundary.

## Production notes: Nonprofit Stable Ab Test Python

Quick start is above. For a real deployment you'll also need: The details below apply to Nonprofit Stable Ab Test Python.

**Account & key**

**Nonprofit Stable Ab Test Python:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.
