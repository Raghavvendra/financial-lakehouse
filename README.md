# Financial Lakehouse 002

**Payment settlement reconciliation and controlled publication on Databricks**

A processor can pay ₹100 too little on one payment and ₹100 too much on another. The totals agree, yet both payments need investigation. This project reconciles synthetic INR settlements at payment level, records a decision for each scenario and publishes only approved facts.

[Architecture](docs/architecture.md) · [Deployment runbook](docs/runbook.md) · [Replay evidence](docs/evidence/replay-validation.md) · [Verification SQL](sql/verify_replay.sql)

## What happened on replay?

Three sequential runs of the six-task Databricks Free Edition job processed the same synthetic batch. Each run recorded two settlement decisions. Across all three runs, Gold retained **four distinct payments totaling ₹12,000** in a single release. The latest Delta commit stayed at version 1 with the same timestamp.

| Scenario | Internal ledger | Processor | Absolute difference on matched pairs | Decision | Published rows |
|---|---:|---:|---:|---|---:|
| Eligible | ₹12,000 | ₹12,000 | ₹0 | APPROVED | 4 |
| Blocked | ₹12,000 | ₹11,200 | ₹200 | HELD | 0 |

The two scenarios share payment IDs. They are independent test cases and their amounts must stay separate. The blocked case also has missing payments and a quarantined event. A separate two-payment test isolates the offsetting errors.

## How to verify the result

- **Review the decision rule.** The [nine local test cases](tests/test_reconciliation.py) include offsetting errors, missing payment IDs, quarantine and a one-paisa mismatch.
- **Trace the deployment.** The [GitHub Actions workflow](.github/workflows/repository-checks.yml) runs the repository checks and tests. Development deployment requires a manual request with the reviewed commit SHA. The workflow checks the resource plan before and after deployment.
- **Check the financial outcome.** After deployment, a separate manual job run added two decisions and left Gold unchanged. Compare the [recorded results](docs/evidence/replay-validation.md) with the [verification queries](sql/verify_replay.sql).

## Follow one payment through the job

| Task | Decision or check |
|---|---|
| [Register inputs](src/FL002_01_Register.ipynb) | Verify the six source files and establish a stable batch identity. |
| [Load Bronze](src/FL002_02_Bronze.ipynb) | Check the registration receipt and retain 33 source records with lineage. |
| [Classify payments](src/silver/FL002_17_Silver_Payments.ipynb) | Distinguish redeliveries, invalid events and current source versions. |
| [Resolve merchants](src/silver/FL002_18_Silver_Merchant_SCD2.ipynb) | Assign the merchant category in effect on the payment date. |
| [Reconcile settlements](src/silver/FL002_19_Silver_Settlement_Reconciliation.ipynb) | Account for unmatched keys on both sides and record the Silver versions behind each decision. |
| [Publish Gold](src/gold/FL002_20_Gold_Publication.ipynb) | Recheck approval against pinned snapshots and verify any existing release before writing. |

The implementation uses PySpark, Spark SQL, Delta Lake, Unity Catalog and a Databricks Declarative Automation Bundle. The [job definition](resources/financial_lakehouse_002_end_to_end.job.yml) controls execution order. The [schema resource](resources/fl002_output.schema.yml) isolates development tables.

## Start locally

From the repository root, use Python 3.10 or later and Git to inspect the source without contacting Databricks.

```bash
python3 tests/check_repository.py
```

The [runbook](docs/runbook.md) covers authentication, deployment and a repeatable replay check. Running the notebooks requires the original six-file synthetic archive in an accessible volume. This repository excludes raw data, workspace state and private run exports.

## Scope

This job handles one registered batch with two scenarios, integer paise, one currency and at most one processor settlement per payment per scenario. It assumes a single writer. The replay evidence covers three sequential executions of that batch. Concurrent publication, split settlements and automatic correction of prior releases require separate designs.

## Test settlement decisions

Run the following commands from the repository root on Ubuntu with Python 3.12+ and venv available.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
.venv/bin/python -m pytest -v tests/test_reconciliation.py
```

The [decision tests](tests/test_reconciliation.py) load the Python functions from the Silver reconciliation notebook using the Python syntax tree. They supply synthetic rows in paise at the output boundary of the full outer join. One case holds two opposite ₹100 errors even though the totals match. Another case catches different payment IDs with equal amounts. The workflow runs these tests after the repository check.

These unit tests cover the approval decision and its recorded reasons. The Spark join, upstream validation, Delta writes and Gold publication require a separate integration run.
