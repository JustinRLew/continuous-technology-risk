"""Build a point-in-time control register from synthetic evidence."""
import json
import shutil
import sqlite3
import subprocess
from datetime import date
from pathlib import Path

PATCH_LIMIT = 14
ACTIONS = {
    "MFA": "Confirm the access change with Identity and request fresh enrollment evidence.",
    "Patch": "Request a remediation date and verify the fix against the next inventory.",
    "Versioning": "Return the configuration to Platform for correction and rerun Checkov.",
}


def scan():
    result = subprocess.run([
        "checkov", "-d", "fixtures", "--framework", "terraform",
        "--check", "CKV_AWS_21", "--skip-download", "--soft-fail", "-o", "json"
    ], check=True, capture_output=True, text=True)
    report = json.loads(result.stdout)["results"]
    if report.get("parsing_errors") or report.get("skipped_checks"):
        raise ValueError("Incomplete Terraform evidence")
    observations = {}
    for status in ("passed", "failed"):
        for item in report[status + "_checks"]:
            resource = item["resource"]
            if item["check_id"] != "CKV_AWS_21" or resource in observations:
                raise ValueError("Unexpected or duplicate scan result")
            observations[resource] = status == "passed"
    return observations


def evaluate(control, value, day):
    if value is None:
        return "Unknown", "No observation"
    if control == "Patch":
        if value == "fixed":
            return "Pass", "Fix recorded"
        age = (day - date.fromisoformat(value)).days
        if age < 0:
            raise ValueError("Issue opened after snapshot")
        return ("Fail" if age > PATCH_LIMIT else "Pass",
                f"{age} days open / {PATCH_LIMIT} allowed")
    if type(value) is not bool or control not in ACTIONS:
        raise ValueError("Invalid control observation")
    return ("Pass", "Enabled") if value else ("Fail", "Disabled")


def exception(records, asset, control, owner, day):
    matches = []
    for r in records:
        if (r["asset"], r["control"], r["owner"]) != (asset, control, owner):
            continue
        start, end = map(date.fromisoformat, (r["start"], r["end"]))
        if end < start:
            raise ValueError("Inverted exception window")
        if start <= day and r["approved_by"].strip() and r["reason"].strip():
            matches.append(r)
    active = [r for r in matches if date.fromisoformat(r["end"]) >= day]
    if len(active) > 1:
        raise ValueError("Ambiguous approval")
    if active:
        return "Accepted", active[0]
    if matches:
        return "Expired", max(matches, key=lambda r: r["end"])
    return "None", None


def build(data, observations):
    before, now = map(date.fromisoformat, data["dates"])
    if before >= now or not data["inventory"]:
        raise ValueError("Expected ordered snapshots and an inventory")
    rows, seen = [], set()
    for i, (asset, owner, control, old, new) in enumerate(data["inventory"]):
        key = (asset, control)
        if key in seen or control not in ACTIONS or not asset.strip() or not owner.strip():
            raise ValueError("Invalid inventory key or owner")
        seen.add(key)
        source = f"sample.json / inventory[{i}]"
        if control == "Versioning":
            if new != "checkov":
                raise ValueError("Expected scanner reference")
            new = observations.get("aws_s3_bucket." + asset)
            source = f"fixtures/archive.tf / aws_s3_bucket.{asset} / CKV_AWS_21"
        prior, previous = evaluate(control, old, before)
        current, evidence = evaluate(control, new, now)
        scope, approval = exception(data["exceptions"], asset, control, owner, now)
        if current == "Unknown":
            state, action = "Missing", "Restore the evidence feed and retest before closing the finding."
        elif current == "Pass":
            state = "Resolved" if prior == "Fail" else "Passing"
            action = "Retain the observation and verify it again next cycle."
        elif scope == "Accepted":
            state, action = scope, "Verify compensating controls and follow up before expiry."
        else:
            state = scope if scope == "Expired" else {"Pass":"New", "Fail":"Open", "Unknown":"Detected"}[prior]
            action = ACTIONS[control]
        rows.append(dict(asset=asset, owner=owner, control=control, prior=prior,
                         previous=previous, current=current, evidence=evidence,
                         state=state, approval=approval, action=action, source=source))
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE results (state TEXT, outcome TEXT)")
        db.executemany("INSERT INTO results VALUES (:state,:current)", rows)
        totals = db.execute("""
          SELECT count(*), sum(outcome='Fail'), sum(state='Accepted'),
                 sum(outcome='Unknown'), sum(state='Resolved')
          FROM results
        """).fetchone()
    count, failed, accepted, missing, resolved = totals
    return dict(dates=data["dates"], rows=rows, count=count, failed=failed,
                accepted=accepted, missing=missing, resolved=resolved,
                attention=failed-accepted+missing)


if __name__ == "__main__":
    report = build(json.loads(Path("sample.json").read_text()), scan())
    site = Path("site")
    site.mkdir(exist_ok=True)
    for name in ("sample.json", "index.html", "fixtures/archive.tf"):
        shutil.copy(name, site)
    (site / "report.json").write_text(json.dumps(report, indent=2))
