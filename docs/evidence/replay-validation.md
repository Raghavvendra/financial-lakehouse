# Replay validation of the financial lakehouse

**24 December 2026 · Databricks Free Edition · Development deployment**

Two successful runs of the six-task job processed the same synthetic archive. The second run added two decisions, preserved the approved payment set and produced no new Gold commit.

[Reproduction steps](../runbook.md) · [Verification SQL](../../sql/verify_replay.sql) · [Design](../architecture.md)

## What changed?

The deployment created one job and one development schema. A follow-up plan reported both resources unchanged. The comparison below uses the SQL results captured after each run in that schema.

| Measure | First run | After replay |
|---|---:|---:|
| Bronze records, eligible | 16 | 16 |
| Bronze records, blocked | 17 | 17 |
| Cumulative decisions | 2 | 4 |
| Gold facts, eligible | 4 | 4 |
| Gold facts, blocked | 0 | 0 |
| Gold amount | ₹12,000 | ₹12,000 |
| Latest Gold Delta version | 1 | 1 |

The second query of Gold also counted four distinct payment IDs and one release. Across the two distinct job runs, the event query returned eight groups. Each run had one STARTED and one SUCCEEDED event for each of the registration and Bronze tasks. These events make each ingestion attempt visible even when published data stays unchanged.

## Why was one scenario held?

Both runs produced the same decisions. All calculations use integer paise. The amounts below are displayed in rupees.

| Scenario | Ledger | Processor | Ledger less processor | Sum of absolute matched differences | Decision |
|---|---:|---:|---:|---:|---|
| Eligible | ₹12,000 | ₹12,000 | ₹0 | ₹0 | APPROVED |
| Blocked | ₹12,000 | ₹11,200 | ₹800 | ₹200 | HELD |

The ₹800 gap compares all ledger records with all processor records. The ₹200 measures disagreement only where the same payment exists on both sides. In the blocked test data, the ₹100 differences on P002 and P003 cancel in a signed total. P005 appears only in the ledger and P008 only on the processor side. The invalid event E008 adds a quarantine exception. The two measures answer different questions and should never be added together.

## How do we know Gold avoided a rewrite?

Matching counts and totals alone could hide a rewrite. The development table history showed these commits through the replay check.

| Version | Operation | Time in UTC | Result |
|---|---|---|---|
| 0 | CREATE TABLE | 10:56:31.278 | Created the table |
| 1 | WRITE | 10:56:41.817 | Wrote four rows in one file |

The latest history entry was identical in both captures. No new version appeared between the captures. The original manual job's Gold table also retained its prior version 1 entry from 23 December, acting as a separate control.

## Replay after a GitHub Actions deployment

**27 December 2026 (IST) · Development**

GitHub Actions deployed commit `9194757` after all nine reconciliation tests passed. The job and schema were unchanged in both the pre-deployment and post-deployment plans. A separate manual execution then replayed the same synthetic archive in the development schema.

| Measure | Before execution | After execution |
|---|---:|---:|
| Distinct runs in the decisions table | 2 | 3 |
| Cumulative settlement decisions | 4 | 6 |
| Bronze rows, eligible / blocked | 16 / 17 | 16 / 17 |
| Gold rows / distinct payment IDs | 4 / 4 | 4 / 4 |
| Blocked rows in Gold | 0 | 0 |
| Published amount | ₹12,000 | ₹12,000 |
| Latest Gold Delta version | 1 | 1 |

The third run added one APPROVED decision and one HELD decision. The blocked scenario again showed an ₹800 net gap and ₹200 in absolute differences across matched payments. Each of the three runs recorded exactly one STARTED event and one SUCCEEDED event for each of the registration and Bronze tasks.

Gold still contained a single release. Both history captures showed the same latest WRITE at 10:56:41.817 UTC on 24 December 2026. No new Gold commit appeared during this replay.

## Limits of the evidence

This experiment covers sequential replay of one fixed batch. Bronze counts alone cannot establish row equality. The control checks only the original Gold table. Concurrent writes, other input batches, late corrections and throughput remain separate tests.

The original two runs preceded local cleanup of saved widgets and Markdown. The cleanup check reported unchanged code cells and YAML. Raw history exports and execution identifiers remain outside the repository.
