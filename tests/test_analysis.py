"""Run offline from the project root with python -m unittest discover -s tests."""
import csv
from decimal import Decimal as D
import json
from pathlib import Path
import sqlite3
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pandas as pd

from src import analyze


class ReliabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = pd.read_csv(analyze.SOURCE, dtype=str)
        cls.frame, cls.audit = analyze.prepare(cls.raw)
        cls.db = sqlite3.connect(":memory:")
        cls.results = analyze.load_sql(cls.db, cls.frame)

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def test_calendar_and_key(self):
        self.assertEqual(self.audit["observations"], 600)
        self.assertEqual(self.audit["members"], 58)
        self.assertEqual(self.audit["always_present"], 44)
        self.assertFalse(self.frame.duplicated(["period", "member"]).any())
        self.assertTrue(self.results["monthly"].members.eq(50).all())

    def test_duplicated_serial_preserves_two_records(self):
        self.assertEqual(self.audit["serial_issues"],
                         {"2025-09-01": {"duplicated": [30], "missing": [39]}})
        sep = self.frame.query("period == '2025-09-01' and source_rank == 30")
        self.assertEqual(sep.member.nunique(), 2)

    def test_malformed_inputs_rejected(self):
        for column, bad in [("td_percent", "102%"), ("td_percent", "0.8"),
                            ("total_volume_in_mn", "-3"), ("total_volume_in_mn", "3,4"),
                            ("approved_percent", "0%"), ("upi_remitter_banks", ""),
                            ("id", self.raw.iloc[1].id), ("bd_percent", None),
                            ("upi_remitter_banks", self.raw.iloc[1].upi_remitter_banks)]:
            changed = self.raw.copy()
            changed.loc[0, column] = bad
            with self.subTest(column=column, value=bad), self.assertRaises(ValueError):
                analyze.prepare(changed)
        with self.assertRaises(ValueError):
            analyze.prepare(self.raw.iloc[1:])

    def test_independent_decimal_totals(self):
        # No pandas aggregation, SQL views or pre-computed estimates in this control.
        volume, td, three_v, three_td = D("0"), D("0"), D("0"), D("0")
        with analyze.SOURCE.open(encoding="utf-8") as stream:
            for row in csv.DictReader(stream):
                v = D(row["total_volume_in_mn"].replace(",", ""))
                t = v * D(row["td_percent"].rstrip("%")) / 100
                volume += v
                td += t
                if row["upi_remitter_banks"] in {"State Bank of India", "Bank Of India",
                                                  "India Post Payments Bank Ltd.",
                                                  "India Post Payments Bank Limited"}:
                    three_v += v
                    three_td += t
        self.assertEqual(volume, D("239166.66"))
        self.assertEqual(td, D("953.945899"))
        self.assertEqual(three_td, D("471.418346"))
        full = self.results["sensitivity"].set_index("scope").loc["All observations"]
        self.assertAlmostEqual(full.technical_rate, float(td/volume), places=12)
        self.assertAlmostEqual(full.top3_technical_share, float(three_td/td), places=12)
        self.assertAlmostEqual(full.top3_volume_share, float(three_v/volume), places=12)

    def test_rankings_and_coverage(self):
        leaders = self.results["leaderboard"]
        self.assertEqual(list(leaders.head(3).member),
                         ["State Bank of India", "Bank of India", "India Post Payments Bank Limited"])
        self.assertTrue(leaders.technical_m.is_monotonic_decreasing)
        self.assertAlmostEqual(leaders.cumulative_technical_share.iloc[-1], 1)
        fixed = self.results["sensitivity"].set_index("scope").loc["Present all year"]
        self.assertEqual(fixed.members, 44)
        self.assertAlmostEqual(fixed.top3_technical_share, 0.5236523221, places=9)

    def test_changes_reconcile_for_every_member_and_month(self):
        analyze.reconcile(self.results)
        mc = self.results["member_change"]
        residual = mc.change_m - mc.rate_effect_m - mc.volume_effect_m - mc.membership_effect_m
        self.assertLess(residual.abs().max(), 1e-10)
        self.assertEqual(len(self.results["bridge"]), 11)
        aug = self.results["bridge"].set_index("period").loc["2025-08-01"]
        self.assertEqual(aug.matched, 49)
        self.assertAlmostEqual(aug.change_m, 25.480891)
        self.assertAlmostEqual(aug.rate_effect_m, 24.059778)

    def test_dashboard_embeds_all_records(self):
        html = (analyze.ROOT / "index.html").read_text(encoding="utf-8")
        payload = json.loads(html.split('type="application/json">')[1].split('</script>')[0])
        self.assertEqual(len(payload['rows']), 600)
        self.assertEqual(len(payload['bridge']), 11)
        self.assertAlmostEqual(sum(x[2]*x[5] for x in payload['rows']), 953.945899)
        self.assertNotIn('__UPI_DATA__', html)

    def test_excel_totals_and_monthly_results(self):
        file = analyze.ROOT / 'outputs' / 'UPI-Analysis.xlsx'
        with ZipFile(file) as book:
            review = ET.fromstring(book.read('xl/worksheets/sheet1.xml'))
            cells = {x.get('r'): x for x in review.findall('.//{*}c')}
            def result(address):
                self.assertIsNotNone(cells[address].find('{*}f'))
                return float(cells[address].findtext('{*}v'))
            self.assertAlmostEqual(result("G11"), 0.4941772343, places=9)
            self.assertAlmostEqual(result("D12"), 239166.66)
            for row, data in enumerate(self.results["monthly"].itertuples(), 19):
                self.assertAlmostEqual(result(f"D{row}"), data.volume_m)
                self.assertAlmostEqual(result(f"E{row}"), data.technical_m)
                self.assertAlmostEqual(result(f"F{row}"), data.technical_rate)


if __name__ == "__main__":
    unittest.main()
