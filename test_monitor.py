import json
import unittest
from datetime import date
from pathlib import Path

from monitor import build, evaluate, exception


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path("sample.json").read_text())
        self.scan = {"aws_s3_bucket.archive": True, "aws_s3_bucket.ledger": False}

    def report(self):
        return build(self.data, self.scan)

    def state(self, asset):
        return next(r["state"] for r in self.report()["rows"] if r["asset"] == asset)

    def test_reconciliation(self):
        report = self.report()
        self.assertEqual([report[k] for k in ("count","failed","accepted","missing","resolved","attention")],
                         [9,5,1,1,3,5])

    def test_age_boundary(self):
        self.assertEqual(evaluate("Patch","2026-12-02",date(2026,12,16))[0],"Pass")
        self.assertEqual(self.state("gateway"),"New")

    def test_missing_evidence_does_not_close(self):
        self.assertEqual(self.state("ops-admin"),"Missing")
        self.scan.clear()
        self.assertEqual(self.state("archive"),"Missing")

    def test_expiry_inclusive(self):
        args = (self.data["exceptions"],"auth-api","Patch","Identity")
        self.assertEqual(exception(*args,date(2026,12,15))[0],"Accepted")
        self.assertEqual(self.state("auth-api"),"Expired")

    def test_scope(self):
        for key in ("control","owner","asset","approved_by","reason"):
            with self.subTest(key=key):
                approval = self.data["exceptions"][1]
                original = approval[key]
                approval[key] = ""
                self.assertEqual(self.state("clearing"),"Open")
                approval[key] = original

    def test_future_approval(self):
        self.data["exceptions"][1]["start"] = "2026-12-17"
        self.assertEqual(self.state("clearing"),"Open")

    def test_ambiguous_approval(self):
        self.data["exceptions"].append(self.data["exceptions"][1])
        with self.assertRaises(ValueError):
            self.report()

    def test_duplicate_asset_control(self):
        self.data["inventory"].append(self.data["inventory"][0])
        with self.assertRaises(ValueError):
            self.report()

    def test_invalid_dates(self):
        self.data["dates"].reverse()
        with self.assertRaises(ValueError):
            self.report()

    def test_strict_booleans(self):
        with self.assertRaises(ValueError):
            evaluate("MFA","false",date.today())

    def test_future_issue(self):
        with self.assertRaises(ValueError):
            evaluate("Patch","2026-12-17",date(2026,12,16))

    def test_fix_and_regression(self):
        self.assertEqual(self.state("archive"),"Resolved")
        self.assertEqual(self.state("ledger"),"New")
