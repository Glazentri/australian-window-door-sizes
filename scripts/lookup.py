"""Write exact standard-size candidates as CSV, retaining source evidence."""
import argparse
import csv
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

CATALOGUE = Path(__file__).resolve().parents[1] / "data" / "Australian_Window_Manufacturer_Catalogue.csv"
FILTERS = ("manufacturer", "region", "series", "product_type", "configuration")


def millimetres(text):
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError("expected a number in millimetres") from exc
    if not value.is_finite() or value <= 0:
        raise ValueError("expected a finite positive dimension")
    return value


def matches(rows, basis, width, height, filters):
    for row in rows:
        if row["record_type"] != "standard_size" or row["dimension_basis"] != basis:
            continue
        if any(row[key] != value for key, value in filters.items()):
            continue
        if millimetres(row["width_mm"]) == width and millimetres(row["height_mm"]) == height:
            yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--basis", required=True, help="Exact dimension_basis label")
    parser.add_argument("--width-mm", required=True, type=millimetres)
    parser.add_argument("--height-mm", required=True, type=millimetres)
    for key in FILTERS:
        parser.add_argument("--" + key.replace("_", "-"), help=f"Exact {key} value")
    args = parser.parse_args()
    if not args.basis.strip():
        parser.error("--basis cannot be blank")
    filters = {key: getattr(args, key) for key in FILTERS if getattr(args, key) is not None}
    with CATALOGUE.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        writer = csv.DictWriter(sys.stdout, fieldnames=reader.fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(matches(reader, args.basis, args.width_mm, args.height_mm, filters))


if __name__ == "__main__":
    main()
