# Development runbook

[Overview](../README.md) · [Architecture](architecture.md) · [Replay results](evidence/replay-validation.md)

## Local checks

From the repository root, use Git and Python 3.12 or later. These checks run without Databricks credentials or the input archive.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
.venv/bin/python tests/check_repository.py
.venv/bin/python -m pytest -q
```

The repository check covers the file inventory, notebook outputs and documentation links. The unit tests load the Silver decision functions from the notebook and supply rows at the output of the join. Spark joins and Delta writes require the workspace run below.

## Workspace requirements

The recorded runs used Databricks Free Edition, serverless jobs and CLI 1.33.0 on Ubuntu. The development identity needs access to the input volume, the output catalog and the workspace job.

The original `fl001.zip` is a separate dependency. The `eligible/` and `blocked/` directories each contain `payment_events.jsonl`, `merchant_history.csv` and `settlements.csv`. Registration checks the exact bytes of each file. Recreating the CSVs from the report will fail those checks.

[databricks.yml](../databricks.yml) defines the default landing path. To use another volume, set `BUNDLE_VAR_landing_file` to its full path ending in `/fl001.zip` before planning and deploying.

## Deploy from the CLI

Use the intended workspace profile in place of `FL002`. Skip login if the profile is already authenticated.

```bash
databricks auth login --profile FL002
databricks current-user me -p FL002
databricks bundle validate --strict -t dev -p FL002
databricks bundle plan -t dev -p FL002
```

A fresh deployment should create one [job](../resources/financial_lakehouse_002_end_to_end.job.yml) and one [schema](../resources/fl002_output.schema.yml). Investigate unexpected updates or deletions before deploying.

```bash
databricks bundle deploy -t dev -p FL002
databricks bundle summary -t dev -p FL002
databricks bundle plan -t dev -p FL002
```

Confirm that the schema ends in `fl002_bundle_dev` and the plan reports two unchanged resources. Deployment can upload notebook changes without changing the job or schema. It does not start the job.

## Run and compare

Each execution starts serverless compute and can write Delta tables. Keep other writers idle.

```bash
databricks bundle run -t dev -p FL002 financial_lakehouse_002_end_to_end
```

1. Record the run ID privately. In SQL Editor, select the catalog and development schema from the bundle summary.
2. Run the [verification SQL](../sql/verify_replay.sql) one statement at a time. Capture the Bronze counts, task events, decisions, Gold totals and latest Gold history entry.
3. Run the same command again with the same inputs. Compare the two run IDs. Expect two additional decisions, the same four Gold payments and the same Gold version and timestamp.

Raw history can identify the user and workspace. Keep it outside source control.

## GitHub Actions

The [workflow](../.github/workflows/repository-checks.yml) runs repository checks and unit tests on pushes to `main` or `ci/**` and pull requests targeting `main`. The public repository needs no credentials for those checks. The recorded development deployment used a separate repository.

The manual workflow targets an existing development job and schema. In a deployment repository, configure `DATABRICKS_HOST`, a read-only `DATABRICKS_TOKEN` and a separate short-lived `DATABRICKS_DEPLOY_TOKEN` for the same workspace identity. Restrict workflow edits and access to credentials.

| Request on main | Input | Effect |
|---|---|---|
| Check the deployment identity | `verify_deploy_token=true`, empty `deploy_sha` | Calls the identity endpoint and skips bundle commands. |
| Preview | Both inputs at their defaults | Validates the bundle, checks the plan and looks for active runs. |
| Redeploy | Verification off, `deploy_sha` set to the reviewed 40-character commit | Checks that the revision is current, deploys and verifies the plan again. |

Review the preview and the source changes before redeployment. Both resource plans must show two unchanged resources. The workflow rejects deployment reruns and stops on an active job. A failure after deployment starts requires inspection of the summary and plan. There is no automatic rollback.

## Recovery

| Symptom | First check |
|---|---|
| Registration fails | Confirm the archive path and all six source fingerprints. |
| Bronze cannot find a receipt | Compare the registration and Bronze run IDs and batch identity. |
| Settlement is HELD | Inspect one-sided payments, amount mismatches and quarantined events. HELD is expected for the blocked case. |
| Approval is stale | Reconcile against the current Silver versions before publishing. |
| Existing Gold rows conflict | Preserve the table and compare payment keys, amounts and approval lineage before retrying. |
