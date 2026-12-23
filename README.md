# Continuous Technology Risk Monitoring

**Which control failures need management attention this week?** This working prototype compares two weekly snapshots across privileged access, patch remediation and cloud storage. A reviewer can trace each alert to an observation, check whether an exception still applies and export a follow-up list for the accountable teams.

[Open the live dashboard](https://justinrlew.github.io/continuous-technology-risk/) · [Watch the 36-second walkthrough](https://justinrlew.github.io/continuous-technology-risk/walkthrough.mp4) · [View the automated checks](https://github.com/JustinRLew/continuous-technology-risk/actions)

![Control register and expired exception](https://justinrlew.github.io/continuous-technology-risk/overview.png)

## The decision for the risk committee

On December 16, **five of nine checks failed** in the synthetic portfolio. One failure had valid risk acceptance. A separate access review lacked current evidence. That gives the second line **four uncovered failures and one evidence gap** to follow up on. Three earlier failures now have passing evidence.

My first question for Identity would be whether the dependency upgrade for `auth-api` actually happened. The issue has been open 29 days, and approval EX-42 ended yesterday. I would ask for a verified fix or a new risk decision before taking it off the agenda.

| Try this in the dashboard | What the evidence tells you |
| --- | --- |
| Select **Needs action**, then **gateway** | The same issue aged from 10 to 17 days. It crossed the sample 14-day limit without a configuration change. |
| Choose **ops-admin** | The last check failed. A missing observation leaves the outcome unknown. |
| Click **Export review** | The JSON contains the five visible records with owners, observations, approvals and next actions. |
| Filter to **Accepted** | EX-57 covers clearing through December 20. The technical result remains a failure. |
| Filter to **Versioning** | Checkov evaluates two Terraform resources against the same policy. Compare ledger with archive. |

![Storage versioning evidence from Checkov](https://justinrlew.github.io/continuous-technology-risk/versioning.png)

## How it works

```mermaid
flowchart TD
  A[Snapshot and exception records] --> C[Python control evaluation]
  B[Terraform fixture] --> D[Checkov CKV_AWS_21]
  D --> C
  C --> E[SQLite totals and JSON evidence]
  E --> F[Interactive register and filtered export]
```

- [sample.json](sample.json) holds one row per asset and control. Each row contains asset, owner, control, previous value and current value. MFA uses booleans. Patch uses an open date or `fixed`. A null observation means missing evidence.
- [monitor.py](monitor.py) joins current versioning results by resource name from [archive.tf](fixtures/archive.tf). The prior values are supplied baselines. The scanner runs in reporting mode because one fixture deliberately fails. Missing expected observations surface as unknown. Scanner execution errors stop the build.
- An exception must match asset, control and owner, include an approver and reason, and cover the review date including both endpoints. Overlapping active approvals stop evaluation. The dashboard keeps exception status separate from the measured outcome.
- [GitHub Actions](.github/workflows/monitor.yml) runs [unit tests](test_monitor.py) on Python 3.11 through 3.13. A browser test checks the expected fixture results, filters, export and mobile width, then regenerates the screenshots and captioned video. Main branch builds publish to Pages. Pull requests run checks only.

## Run locally

Use Python 3.12 from the repository root on macOS or Linux.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install checkov==3.4.15
python -m unittest -v
python monitor.py
python -m http.server 8000 --bind 127.0.0.1 --directory site
```

Open [localhost](http://127.0.0.1:8000/). To test expiry locally, change the second snapshot date to 2026-12-21, rerun the build and refresh. Clearing moves from Accepted to Expired and the action queue grows to six. Restore the sample before running the browser checks.

## Scope and limits

This is a reproducible simulation with fixed dates, fictional owners and illustrative thresholds. Each push to main or manual main run rebuilds the report. There is no scheduled collection, cloud connection, infrastructure deployment, ticket creation or live model call. The review queue is the alert channel. The sample assumes one current patch issue per asset and relies on supplied approval records.

A production design would need a private evidence store, authenticated read-only collectors, inventory reconciliation, verified approval history and escalation routing. Keep real evidence out of this public repository and its Pages output.
