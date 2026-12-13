import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts import lookup, validate


class LookupTests(unittest.TestCase):
    def test_exact_basis_and_product(self):
        command = [sys.executable, str(Path(lookup.__file__)), "--basis", "Frame size",
                   "--width-mm", "910.0", "--height-mm", "600"]
        output = subprocess.check_output(command, text=True)
        rows = list(csv.DictReader(output.splitlines(keepends=True)))
        self.assertEqual([r["record_id"] for r in rows], ["AU-006858", "AU-007025"])
        self.assertTrue(all(r["source_url"] for r in rows))
        self.assertEqual(list(lookup.matches(rows, "Frame size", 910, 600,
                                             {"configuration": "SF"})), rows[1:])
        self.assertFalse(list(lookup.matches(rows, "Frame size", 600, 910, {})))
        self.assertFalse(list(lookup.matches(rows, "frame size", 910, 600, {})))

    def test_dimensions(self):
        for value in ("0", "-1", "NaN", "inf", "", "abc"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                lookup.millimetres(value)
        self.assertNotEqual(lookup.millimetres("910.00000000000001"), 910)


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        (self.data / "sources.csv").write_text("source_id,source_url\na,url\n")
        self.record = dict(record_id="1", record_type="standard_size", manufacturer="Brand",
                           source_id="a", source_url="url", width_mm="10", height_mm="15",
                           dimension_basis="Frame size", width_axis_mm="10,20", max_width_mm="")
        self.snapshot = dict(total_records=1, standard=1, sources=1, manufacturers=1,
                             other_size=0, size_total=1, grids=0, limits=0, options=0, leads=0,
                             size_types={k: int(k == "standard_size") for k in validate.SIZE_TYPES})

    def check(self, *rows):
        (self.data / "snapshot.json").write_text(json.dumps(self.snapshot))
        with (self.data / validate.CATALOGUE).open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=self.record.keys())
            writer.writeheader()
            writer.writerows(rows)
        return validate.validate(self.data)

    def test_valid(self):
        self.assertEqual(self.check(self.record), ({"standard_size": 1}, 1))

    def test_invalid_fields(self):
        for key, value in (("record_id", ""), ("record_type", "unknown"), ("manufacturer", ""),
                           ("source_id", "b"), ("source_url", "other"), ("dimension_basis", " "),
                           ("width_mm", ""), ("height_mm", "-1"), ("max_width_mm", "inf")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.check({**self.record, key: value})

    def test_duplicate_ids(self):
        with self.assertRaisesRegex(ValueError, "duplicate record"):
            self.check(self.record, self.record)
        with (self.data / "sources.csv").open("a") as file:
            file.write("a,url\n")
        with self.assertRaisesRegex(ValueError, "duplicate source"):
            self.check(self.record)

    def test_snapshot(self):
        self.snapshot["limits"] = 1
        with self.assertRaisesRegex(ValueError, "limits"):
            self.check(self.record)
