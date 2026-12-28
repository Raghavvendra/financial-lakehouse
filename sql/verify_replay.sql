-- Select the development catalog and schema in Databricks SQL Editor.
-- Run this statement first. Check for the expected fl002_bundle_dev suffix.
SELECT current_catalog() AS selected_catalog, current_schema() AS selected_schema;

-- Each group should retain the same row count on replay.
SELECT fixture_case, COUNT(*) AS record_count
FROM fl002_bronze
GROUP BY fixture_case
ORDER BY fixture_case;

-- Filter the displayed results to the two recorded job run IDs if other runs exist.
SELECT run_id, task_name, event, COUNT(*) AS event_count
FROM fl002_task_events
WHERE task_name IN ('register_inputs', 'load_bronze')
GROUP BY run_id, task_name, event
ORDER BY run_id, task_name, event;

-- All four amount fields use paise. Compare each scenario independently.
SELECT run_id, fixture_case, decision, ledger_minor, processor_minor,
       ledger_minor - processor_minor AS overall_net_minor, matched_absolute_minor
FROM fl002_decisions
ORDER BY run_id, fixture_case;

-- No scenario filter here. Any blocked rows must remain visible.
SELECT fixture_case, currency, COUNT(*) AS facts,
       COUNT(DISTINCT payment_id) AS distinct_payments,
       COUNT(DISTINCT release_id) AS releases,
       SUM(amount_minor) AS total_minor,
       CAST(SUM(amount_minor) / 100.0 AS DECIMAL(20,2)) AS total_inr
FROM fl002_gold_payment_facts
GROUP BY fixture_case, currency
ORDER BY fixture_case, currency;

-- Compare version, operation, timestamp and write metrics before and after replay.
-- Keep raw history private. It can include user and workspace identifiers.
DESCRIBE HISTORY fl002_gold_payment_facts;
