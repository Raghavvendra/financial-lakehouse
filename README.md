# Payment reconciliation on Databricks

I built this pipeline to reconcile an internal payments ledger with a processor feed. One test case explains why I check individual payments even when the totals agree.

| Payment | Ledger | Processor | Ledger − processor |
|---|---:|---:|---:|
| P002 | ₹3,500 | ₹3,400 | +₹100 |
| P003 | ₹2,000 | ₹2,100 | −₹100 |
| **Total** | **₹5,500** | **₹5,500** | **₹0** |

In this [two-payment test](tests/test_reconciliation.py), the processor paid ₹100 too little on P002 and ₹100 too much on P003. The net gap is zero, but the absolute differences add up to **₹200**. The settlement is held.

## What reached Gold

I ran one synthetic batch three times on Databricks Free Edition. Its two scenarios reuse payment IDs, so I reconcile each scenario separately. The blocked case includes the pair above, two unmatched payments and a quarantined event.

| Scenario | Decision | Published payments | Published amount |
|---|---|---:|---:|
| Eligible | APPROVED | 4 | ₹12,000 |
| Blocked | HELD | 0 | ₹0 |

Each execution recorded two decisions. After the third run, the Gold table still held **one release**. The latest commit was still Delta version 1, with the same timestamp as the first run. See the [replay report](docs/evidence/replay-validation.md) and [verification SQL](sql/verify_replay.sql).

## Implementation

The [six-task job](resources/financial_lakehouse_002_end_to_end.job.yml) runs PySpark and Spark SQL notebooks against Delta tables in Unity Catalog.

- **Bronze** records the input files and preserves the source position of each delivery.
- **Silver** resolves out-of-order payment versions, assigns the merchant category effective on the payment date, and uses a full outer join to retain unmatched payments on either side. Amounts are stored in integer paise.
- **Gold** checks the recorded Silver versions and the approval before writing. On replay it verifies the existing facts and skips the insert.

[Architecture and notebook map](docs/architecture.md) · [Databricks runbook](docs/runbook.md) · [GitHub Actions](.github/workflows/repository-checks.yml)

## Run the decision tests locally

From a local checkout, use Python 3.12+ with `venv`. The nine tests pass synthetic rows directly to the Silver notebook's decision function. They run without Spark, workspace credentials or payment files.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
.venv/bin/python -m pytest -q tests/test_reconciliation.py
```

The full Spark job requires the original six-file archive, which is outside this repository. The recorded runs cover one fixed batch, a single writer and at most one processor settlement per payment. Split settlements, cross-batch corrections and concurrent publication are outside that scope.
