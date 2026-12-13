"""Check structure, source links and snapshot totals in one catalogue pass."""
import csv
import json
import math
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
CATALOGUE = "Australian_Window_Manufacturer_Catalogue.csv"
SIZE_TYPES = ("standard_size", "chart_group_size", "corner_wing", "corner_pair",
              "size_review", "example_size")
OTHER_TYPES = {"limits": "dimensional_limit", "grids": "chart_axes",
               "options": "product_option", "leads": "directory_lead"}
ALLOWED = set(SIZE_TYPES).union(OTHER_TYPES.values())


def header(reader, required):
    fields = next(reader, [])
    missing = set(required).difference(fields)
    if missing or len(set(fields)) != len(fields) or "" in fields:
        raise ValueError(f"Invalid or duplicate CSV headings. Missing: {sorted(missing)}")
    return {name: i for i, name in enumerate(fields)}


def source_urls(path):
    urls = {}
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, strict=True)
        fields = header(reader, ("source_id", "source_url"))
        for row in reader:
            if not row:
                continue
            if len(row) != len(fields):
                raise ValueError(f"sources.csv line {reader.line_num}: wrong column count")
            sid, url = row[fields["source_id"]], row[fields["source_url"]]
            if not sid.strip() or not url.strip() or sid in urls:
                raise ValueError(f"sources.csv line {reader.line_num}: invalid or duplicate source {sid!r}")
            urls[sid] = url
    return urls


def validate(data=DATA):
    urls = source_urls(data / "sources.csv")
    counts = Counter()
    seen = set()
    manufacturers = set()
    with (data / CATALOGUE).open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, strict=True)
        fields = header(reader, ("record_id", "record_type", "manufacturer",
                                 "source_id", "source_url", "width_mm",
                                 "height_mm", "dimension_basis"))
        # Resolve offsets once. Axis cells contain lists, not scalar lengths.
        lengths = [(i, key) for key, i in fields.items()
                   if key.endswith("_mm") and "_axis_" not in key]
        for row in reader:
            if not row:
                continue
            if len(row) != len(fields):
                raise ValueError(f"{CATALOGUE} line {reader.line_num}: wrong column count")
            rid = row[fields["record_id"]]
            if not rid.strip() or rid in seen:
                raise ValueError(f"Line {reader.line_num}: missing or duplicate record ID {rid!r}")
            seen.add(rid)
            kind = row[fields["record_type"]]
            brand = row[fields["manufacturer"]]
            if kind not in ALLOWED or not brand.strip():
                raise ValueError(f"{rid}: invalid record type or missing manufacturer")
            if urls.get(row[fields["source_id"]]) != row[fields["source_url"]]:
                raise ValueError(f"{rid}: unknown source ID or mismatched source URL")
            if kind == "standard_size":
                for key in ("width_mm", "height_mm", "dimension_basis"):
                    if not row[fields[key]].strip():
                        raise ValueError(f"{rid}: missing {key}")
            for i, key in lengths:
                if row[i]:
                    try:
                        value = float(row[i])
                    except ValueError as exc:
                        raise ValueError(f"{rid}: invalid {key} {row[i]!r}") from exc
                    if not math.isfinite(value) or value <= 0:
                        raise ValueError(f"{rid}: expected finite positive {key}")
            if kind != "directory_lead":
                manufacturers.add(brand)
            counts[kind] += 1

    sizes = {kind: counts[kind] for kind in SIZE_TYPES}
    actual = dict(total_records=len(seen), sources=len(urls), manufacturers=len(manufacturers),
                  standard=counts["standard_size"], size_types=sizes, size_total=sum(sizes.values()),
                  other_size=sum(sizes.values()) - counts["standard_size"])
    actual.update({key: counts[kind] for key, kind in OTHER_TYPES.items()})
    snapshot = json.loads((data / "snapshot.json").read_text(encoding="utf-8"))
    for key, value in actual.items():
        if snapshot.get(key) != value:
            raise ValueError(f"snapshot.json {key}: expected {snapshot.get(key)!r}, found {value!r}")
    return counts, len(urls)


if __name__ == "__main__":
    try:
        counts, sources = validate()
    except (ValueError, csv.Error, OSError) as error:
        raise SystemExit(f"Validation failed: {error}") from error
    print(f"OK: {sum(counts.values()):,} records, {sources:,} sources.")
    print(dict(counts))
