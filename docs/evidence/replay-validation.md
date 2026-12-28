# Settlement replay results

[Overview](../../README.md) · [Verification SQL](../../sql/verify_replay.sql) · [Runbook](../runbook.md)

I ran the same synthetic batch three times in one Databricks Free Edition development schema. The first two runs used the initial deployment. For the third, I redeployed the bundle through GitHub Actions in the development repository and started the job separately.

## Results after each execution

| Measure | Initial run | Replay | Replay after redeployment |
|---|---:|---:|---:|
| Bronze rows, eligible / blocked | 16 / 17 | 16 / 17 | 16 / 17 |
| Cumulative decisions | 2 | 4 | 6 |
| Eligible Gold payments | 4 | 4 | 4 |
| Blocked Gold payments | 0 | 0 | 0 |
| Gold amount | ₹12,000 | ₹12,000 | ₹12,000 |
| Latest Gold Delta version | 1 | 1 | 1 |

Each run added one APPROVED decision and one HELD decision. Registration and Bronze ingestion each logged one STARTED and one SUCCEEDED event per run. After the third execution, Gold contained four distinct payment IDs and one release.

## Why the blocked case was held

| Scenario | Ledger | Processor | Net gap across all payments | Absolute gap on matched payments |
|---|---:|---:|---:|---:|
| Eligible | ₹12,000 | ₹12,000 | ₹0 | ₹0 |
| Blocked | ₹12,000 | ₹11,200 | ₹800 | ₹200 |

In the blocked case, P002 and P003 differed by +₹100 and −₹100. Their signed differences cancel. The **₹200** measures the two mismatches in absolute terms.

P005 appeared only in the ledger and P008 only in the processor feed. These one-sided payments account for the **₹800** net gap. The delivery table also retained quarantined event E008. The two gap measures answer different questions and cannot be added to estimate a loss.

## Gold table history

Matching counts alone could hide a rewrite. I compared the latest history entry after each execution.

| Delta version | Timestamp (UTC) | Operation | Result |
|---:|---|---|---|
| 0 | 2026-12-24 10:56:31.278 | CREATE TABLE | Created the table |
| 1 | 2026-12-24 10:56:41.817 | WRITE | Wrote four rows in one file |

Both replays left the same version 1 timestamp in place. No new Gold commit appeared. The redeployment on 27 December (IST) also reported the job and schema unchanged in both resource plans.

These results cover sequential replay of one registered batch. Bronze counts establish stable volume only. The experiment did not test concurrent writers, new batches, retroactive corrections or throughput.
