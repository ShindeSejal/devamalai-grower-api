# Task 5: REST API with Per-User Access

A local FastAPI service for the fictional Devamalai co-operative. It reads CSV files at startup and returns only bills the requesting identity is authorized to see.

## Access rule

A grower can read only their own bills. A helper can read the bills of the grower who granted permission until and including the day in `valid_until`, never after that day. A clerk may see bills of growers in their own centre for the three newest billing cycles only. A phone may have multiple grants, but each grant is checked individually; no applicable grant means no access.

## Start the API

Use Python 3.10 or newer. From the repository directory:

```bash
python -m venv .venv
```

Activate the environment (Windows PowerShell: `.\.venv\Scripts\Activate.ps1`; macOS/Linux: `source .venv/bin/activate`), then run:

```bash
python -m pip install -r requirements.txt
python generate_demo_data.py
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

The generator creates three completely invented CSVs with non-dialable example identifiers in `data/`. It refuses to overwrite existing files. Open http://127.0.0.1:8000/docs for interactive documentation.

**Using the original Torodo dataset locally:** extract the supplied starter kit on your own computer. Set `DV_DATA_DIR` to its private `data` directory (PowerShell: `$env:DV_DATA_DIR = "C:\path\to\starter\data"`; macOS/Linux: `export DV_DATA_DIR=/path/to/starter/data`) before running the server or tests. The app loads the exact `growers.csv`, `bills.csv` and `access.csv` schemas with no changes required. The original dataset and individual results are kept off GitHub; generated CSVs are ignored by Git. The app uses the local date for expiry or an optional `DV_TODAY` ISO date override for demonstrations.

## API addresses

| Request | Header | Result |
| --- | --- | --- |
| GET `/health` | None; public non-sensitive check | 200, `{"status":"ok"}` |
| GET `/growers/{code}/bills` | `X-Phone` | 200 with authorized bills |

A missing or unrecognized identity is **401**; an unknown grower (after identity lookup) is **404**; a known grower without active permission is **403**. Error responses contain no bill data. Bill routes use `Cache-Control: private, no-store`. The highest version per grower/cycle is retained and items are sorted from newest to oldest. Decimal strings preserve exact money and kilogram formatting.

## Example

Use a second terminal (PowerShell users can type `curl.exe`):

```bash
curl -H "X-Phone: 0000000001" http://127.0.0.1:8000/growers/DEMO-A/bills
```

HTTP 200 OK. The demo response contains four billing cycles. The newest item is:

```json
{
  "grower_code": "DEMO-A",
  "bills": [
    {
      "grower_code": "DEMO-A",
      "cycle": "2026-08-C1",
      "version": 2,
      "kg": "11.00",
      "gross_inr": "110.00",
      "deductions_inr": "10.00",
      "net_inr": "100.00",
      "paid_on": "2026-08-10"
    }
  ]
}
```

For readability only the first item is shown. Requesting DEMO-C using the same demo identity returns HTTP 403 with `{"error":"Access denied"}`. All identifiers and amounts in this example were independently invented solely as test fixtures.

## Why a phone number alone is not a safe login (three sentences)

A phone number is an identifier, not proof that its owner is making the request. Anyone who knows or guesses a registered number can impersonate it by setting the X-Phone header. Real authentication should verify possession with a time-limited one-time code or another secure login mechanism, use protected sessions and require HTTPS.

## Tests

After generating the demo CSVs or configuring the supplied data path, run:

```bash
python -m unittest discover -s tests -v
```

All eleven tests passed with both the independent demo dataset and the supplied dataset, including the five required cases:

| Case | Expected | Result |
| --- | --- | --- |
| Own bills | 200, only own bills | PASS |
| Other grower's bills | 403, no bills | PASS |
| No header | 401 | PASS |
| Unknown grower | 404 | PASS |
| Expired permission | 403, no bills | PASS |

Additional tests cover health, unrecognized identity, inclusive expiry boundary, clerk centre and cycle scope, bill revision ordering, and overlapping grants. The tests use a controlled date. See the actual [demo test output](results/test-output.txt) and [original-dataset test output](results/original-dataset-tests.txt).

The supplied dataset was tested privately: 240 growers, 328 access records, and 2,445 input bills consolidated into 2,368 latest versions across 13 cycles. No original individual data is published.

## Scope

This is the required certificate edition, not the optional advanced contract with OTP authentication, pagination, rate limits, access logs or questions. The header is intentionally a training-only identification mechanism; never deploy the service publicly with real data. The optional full version's checker and internship report/slides are not included. AI assistance was used to implement and test the code; review and run it before submission.
