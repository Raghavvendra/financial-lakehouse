# From payment delivery to Gold

[Overview](../README.md) · [Runbook](runbook.md) · [Replay results](evidence/replay-validation.md)

The job runs six tasks in sequence. The diagram shows the data each decision depends on. A held settlement is a valid outcome, so a job can succeed while publishing only the approved scenario.

```mermaid
flowchart TD
    A["File manifest and Bronze records"] --> B["Current payment versions"]
    A --> C["Merchant history"]
    A --> D["Processor settlements"]
    B --> E["Settled payments"]
    C --> F["Merchant lookup by payment date"]
    E --> F
    F --> G["Full outer join by payment"]
    D --> G
    B --> H["Quarantined events"]
    G --> I{"Nonempty, fully matched, equal amounts and no quarantine?"}
    H --> I
    I -->|No| J["HELD with reasons"]
    I -->|Yes| K["APPROVED with Silver versions"]
    K --> L["Verify approval and publish or reuse Gold facts"]
```

## Two cases where a total can mislead

**Delivery order.** Delivery D010 arrives after D009 but carries version 1 of P002. D009 carries version 2. Choosing the last arrival would reduce P002 from ₹3,500 to ₹3,000. Silver ranks accepted source versions within each payment before checking settlement status.

**Merchant history.** M001 changed from Retail to Wholesale on 1 July 2026. Joining every payment to the current merchant row would move the ₹5,000 June payment into Wholesale while leaving the total intact. The SCD Type 2 join includes the start date and excludes the end date. Each settled payment must match exactly one source-supplied merchant version.

## Notebook map

| Task | Input check and output |
|---|---|
| [Register inputs](../src/FL002_01_Register.ipynb) | Verify the six file fingerprints. Register each scenario in `fl002_batches` and log the attempt in `fl002_task_events`. |
| [Load Bronze](../src/FL002_02_Bronze.ipynb) | Require a successful registration for the same run. Preserve all 33 records and their source positions in `fl002_bronze`. |
| [Classify payments](../src/silver/FL002_17_Silver_Payments.ipynb) | Store all 19 delivery classifications in `fl002_silver_payment_deliveries`, including redeliveries and quarantined events. |
| [Resolve merchant versions](../src/silver/FL002_18_Silver_Merchant_SCD2.ipynb) | Validate `fl002_silver_merchant_history` and attach a dated merchant key to each row in `fl002_silver_settled_payments`. |
| [Reconcile settlements](../src/silver/FL002_19_Silver_Settlement_Reconciliation.ipynb) | Join the ledger with `fl002_silver_processor_settlements`. Save each comparison in `fl002_silver_reconciliation` and each scenario decision in `fl002_decisions`. |
| [Publish Gold](../src/gold/FL002_20_Gold_Publication.ipynb) | Reconstruct the decision from five recorded Silver versions. Verify or insert approved payments in `fl002_gold_payment_facts`. |

## Why a new run can reuse the same release

The job passes `{{job.run_id}}` to the notebooks as `fl_run_id`. That ID ties the audit records to one execution. File contents determine the input and batch identities, which stay stable across runs. Both scenarios use some of the same payment IDs, so every comparison stays within its batch, scenario and input.

The release depends on the approved scope, rule and Silver versions. Gold retains the original authorization. A replay checks the existing payment rows and their approval lineage before returning `UNCHANGED`. A partial release, conflicting fact or stale approval stops publication.

## Failure boundaries

Each Delta table commits independently. If a task stops between writes, a retry checks the completed table before filling the empty one. An unexpected row stops the retry for investigation.

The job limits its own concurrency to one. Other writers can still change a table between checks. The publisher assumes a single writer and idle upstream tables. Several comparisons collect bounded results on the driver. Larger inputs would require distributed checks.
