# How a payment reaches Gold

[Project overview](../README.md) · [Runbook](runbook.md) · [Observed results](evidence/replay-validation.md)

## Data flow and publication decision

The arrows below show data dependencies. The six job tasks execute in sequence. The approval and hold branches represent data outcomes within that sequence.

```mermaid
flowchart TD
    A["Six files in two scenarios"] --> B["Register file identities"]
    B --> C["Bronze source records"]
    B --> T["Manifest and task events"]
    T --> C
    C --> P["Payment decisions"]
    C --> M["Merchant history"]
    P --> L["Settled payments with dated merchant keys"]
    M --> L
    C --> S["Processor settlements"]
    L --> R["Full outer reconciliation"]
    S --> R
    P --> Q["Quarantine evidence"]
    R --> D{"Matched, balanced and clear of quarantine?"}
    Q --> D
    D -->|No| H["Record HELD and reasons"]
    D -->|Yes| V["Record APPROVED and verify pinned versions"]
    V --> G["Publish or verify existing Gold facts"]
```

## Three identities that matter

| Identity | Meaning | Replay behavior |
|---|---|---|
| Job run | One invocation of the workflow | Changes on a fresh run. Audit entries record both invocations. |
| Batch and input | Content identity derived from the registered source files | Remains stable when the same files are processed again. |
| Gold release | Approved scope, rule and Silver snapshots for the batch | An identical release reuses verified facts and preserves the original approval lineage. |

The notebook parameter `fl_run_id` carries the job run ID. The merchant step uses the dated dimension and scoped payment rows. A run ID alone cannot establish whether a payment is new.

## Five decisions that protect the result

1. **Separate delivery order from payment version.** D010 carries an older version of P002 than D009. Taking the last arrival would reduce the amount from ₹3,500 to ₹3,000. The highest accepted source version determines current state.
2. **Resolve the merchant at payment time.** For M001 the Retail interval ends on 1 July 2026, when Wholesale begins. A half-open interval includes its start and excludes its end. A June payment keeps Retail. The join must yield exactly one dated match per settled payment.
3. **Compare both sides.** A full outer join preserves ledger-only and processor-only payments. The signed difference is ledger less processor. An independent test uses P002 and P003 with opposite ₹100 errors. The signed sum is zero and the sum of absolute differences is ₹200.
4. **Recheck authorization.** The publisher reads recorded Silver versions, reconstructs evidence and checks the decision. An inconsistent snapshot or approval stops publication. A valid HELD decision keeps the blocked data out of Gold while allowing the job to succeed.
5. **Verify before reusing a release.** An empty Gold target receives the approved facts. An existing release must match the expected facts and authorization. A partial or conflicting target stops processing. An identical replay skips the insert.

## Table inventory

All ten tables live in the configured output catalog and schema.

| Table | Unit of observation |
|---|---|
| `fl002_batches` | Registered input for a scenario in a batch |
| `fl002_task_events` | Lifecycle event for a task attempt |
| `fl002_bronze` | Source file and record position within an input |
| `fl002_silver_payment_deliveries` | Delivery and classification, including quarantine |
| `fl002_silver_merchant_history` | Dated merchant version within an input |
| `fl002_silver_settled_payments` | Current settled payment with merchant version |
| `fl002_silver_processor_settlements` | Processor settlement within an input |
| `fl002_silver_reconciliation` | Payment comparison including one-sided records |
| `fl002_decisions` | Decision by ingestion run, batch, scenario, input, rule and snapshots |
| `fl002_gold_payment_facts` | Approved settled payment within the release and input scope |

## Failure boundaries

Each Delta table commits separately. A task can fail after one write and before its completion event. Recovery verifies existing rows before filling an empty target. Keep a single publisher active and investigate mismatches before retrying. Limiting concurrent job runs leaves other jobs and manual writers outside that control. Some checks collect small, bounded fixtures on the driver. Larger inputs would require distributed comparisons.
