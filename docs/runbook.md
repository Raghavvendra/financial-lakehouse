# Deploy and verify the development job

[Overview](../README.md) · [Architecture](architecture.md) · [Replay evidence](evidence/replay-validation.md)

## 1. Check the source and input

Run the commands from the directory containing [databricks.yml](../databricks.yml). The recorded deployment used Databricks CLI 1.33.0 on Ubuntu. The local review uses Python 3.10+ and Git.

```bash
python3 tests/check_repository.py
databricks version
```

The job needs a Unity Catalog volume containing the registered `fl001.zip`. Each folder, `eligible/` and `blocked/`, contains `payment_events.jsonl`, `merchant_history.csv` and `settlements.csv`. Registration checks original file fingerprints. Recreating a CSV from displayed rows can change its bytes. The archive is a separate input dependency.

Use an identity with access to the volume, development catalog, workspace files and serverless jobs. Choose a local profile name. The examples use `FL002`. Skip login if the intended profile already works.

```bash
databricks auth login --profile FL002
databricks current-user me -p FL002
```

Review the identity locally. Keep credentials and command output outside Git. The dev target supplies the landing path and output catalog. To use a different input location, set `BUNDLE_VAR_landing_file` to a valid volume path ending in `/fl001.zip` before validation, planning and deployment. Check that the same registered bytes are available there.

## 2. Review the plan

```bash
databricks bundle validate --strict -t dev -p FL002
databricks bundle plan -t dev -p FL002
```

A fresh deployment should propose one job and one development schema. The task dependencies and notebook parameters are in the [job YAML](../resources/financial_lakehouse_002_end_to_end.job.yml). Check the output name and lifecycle settings in the [schema definition](../resources/fl002_output.schema.yml). Investigate unexpected updates or deletions before continuing. Keep the existing manually created job independent.

## 3. Deploy and confirm the target

Deployment writes workspace files and manages the job and schema. Job execution is a separate step.

```bash
databricks bundle deploy -t dev -p FL002
databricks bundle summary -t dev -p FL002
databricks bundle plan -t dev -p FL002
```

Check the resolved job and schema. The schema should end in `fl002_bundle_dev`. The original experiment reported two unchanged resources after deployment. A clean plan alone cannot establish data correctness.

### Controlled dev redeployment from GitHub Actions

Use this path only after the development job and schema already exist. Keep local deployments and job runs idle during this check. Use the existing workspace and bundle owner for both credentials.

- `DATABRICKS_HOST` identifies the dev workspace.
- `DATABRICKS_TOKEN` stays read-only for the identity check and preview.
- `DATABRICKS_DEPLOY_TOKEN` is a separate short-lived credential. The deployment step receives it after the commit check and uses it for the plan, active-run check, deployment and verification. Missing credentials stop the step.

For this two-resource baseline, start with write access to `workspace` and `bundle-deployments` plus read access to `jobs` and `unity-catalog`. Verify the effective scopes. If deployment fails, inspect the operation before granting anything else. Repository secrets can be referenced by other workflows. Restrict who can edit workflows and prefer a protected environment where available.

1. Review the commit on `main`, including changes under `src/`. From the repository root, run `gh workflow run repository-checks.yml --ref main -f deploy_sha=''` for a preview. Confirm that the run used the reviewed commit, passed the tests and reported two unchanged resources.
2. To authorize a dev redeployment, open **Actions → Repository checks → Run workflow**, choose `main` and paste the full 40-character SHA from that preview into `deploy_sha`. Leaving the field blank always selects preview. This is an operator confirmation. It does not require a second reviewer.
3. Verify that the same run reports both deployment completion and a successful post-deployment resource check. The workflow checks the job and schema before and after deployment. A clean resource plan can still accompany notebook uploads. The workflow never starts the financial job.

The workflow serializes dev checks and rejects deployment reruns, a stale commit at the revision check, and any unexpected resource count. The CLI checks for active runs during deployment. A later change outside this workflow can still race the checks. If deployment starts and a subsequent step fails, inspect the bundle summary and plan locally before starting a fresh dispatch. There is no automatic rollback.

## 4. Run twice and compare

The following command starts serverless compute and can write Delta tables. Use it once, capture the baseline, then repeat it with the same inputs and configuration.

```bash
databricks bundle run -t dev -p FL002 financial_lakehouse_002_end_to_end
```

1. Record the job run ID privately. Select the development catalog and schema from the bundle summary in SQL Editor.
2. Execute [the read-only checks](../sql/verify_replay.sql) one statement at a time. Verify the selected schema before reading any tables. Retain the baseline counts, decisions and latest Gold history entry.
3. If an independent original Gold table exists, capture its latest history entry as a control. Keep it separate from the development results.
4. Execute the same job again. Compare the two run IDs and both sets of results. A fresh run should add two decision rows. The approved payment set, amount and Gold version should stay unchanged.
5. Inspect any new commit or missing audit entry before concluding that replay was safe. Compare with the [recorded experiment](evidence/replay-validation.md).

## Recovery

| Observation | Next check |
|---|---|
| Registration rejects the input | Compare the volume path and the exact six source files with the registered fingerprints. |
| Bronze cannot find a successful receipt | Check the run ID passed to both tasks and the registration event for that batch. |
| A reconciliation decision is HELD | Examine unmatched keys, amount discrepancies and quarantine evidence. The blocked case is expected to be held. |
| The publisher reports stale evidence | Inspect the recorded and current Silver versions. Reconcile the new snapshot before publishing. |
| A rerun finds partial or conflicting facts | Stop and preserve the history. Compare the planned scope with stored keys, amounts and approval lineage. |
