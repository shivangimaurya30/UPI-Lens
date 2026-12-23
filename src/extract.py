"""Reconstruct the 2025 input from public, archived NPCI remitter tables.

This optional step only needs the standard library. By default it verifies
the bundled extract. To refresh, use --write after inspecting any changes.
"""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "Anubhavkumarkanth/upi-pulse"
COMMIT = "f6b25962687b00fa92f29d44ce3fea0b96afa84a"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
FIELDS = [
    "id", "year", "month", "sr_no", "upi_remitter_banks", "total_volume_in_mn",
    "approved_percent", "bd_percent", "td_percent",
]


def serialize(records):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return buffer.getvalue().encode("utf-8")


def extract(local=None):
    records, metadata = [], []
    for month in MONTHS:
        name = f"top50_remitter_2025_{month}.json"
        url = f"https://raw.githubusercontent.com/{ARCHIVE}/{COMMIT}/data/raw/npci/{name}"
        official = ("https://www.npci.org.in/api/ecosystem-statistics/get-statistics?"
                    "product_name=UPI&tab_name=top50-member&type_name=remitter"
                    f"&year=2025&month={month}&page_no=1&sort_by=asc&size=50&locale=en")
        if local:
            payload = (local / name).read_bytes()
        else:
            with urlopen(url, timeout=45) as response:
                payload = response.read()
        data = json.loads(payload)["data"]
        rows = data["results"]
        if len(rows) != 50 or int(data["totalCount"]) != 50:
            raise ValueError(f"Unexpected row count for {name}")
        for row in rows:
            if (row["product_name"], row["type_name"], str(row["year"]), row["month"]) != (
                "UPI", "remitter", "2025", month
            ):
                raise ValueError(f"Unexpected data series in {name}")
            records.append({field: row[field] for field in FIELDS})
        metadata.append(dict(month=month, rows=len(rows), npci_url=official,
                             archive_url=url, sha256=hashlib.sha256(payload).hexdigest()))
    return {"remitters_2025.csv": serialize(records), "sources.csv": serialize(metadata)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, help="Folder of 12 archived JSON responses")
    parser.add_argument("--write", action="store_true", help="Replace the CSV snapshot and manifest")
    args = parser.parse_args()
    for filename, content in extract(args.local).items():
        dest = ROOT / "data" / filename
        if args.write:
            dest.write_bytes(content)
        elif content != dest.read_bytes().replace(b"\r\n", b"\n"):
            raise SystemExit(f"{filename} differs from the archive")
        print("Wrote" if args.write else "Verified", filename)
