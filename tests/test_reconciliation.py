"""Settlement decisions on synthetic, pre-joined payments. Amounts are in paise."""
import ast
import json
from pathlib import Path

import pytest


BOOK = (Path(__file__).resolve().parents[1] / "src" / "silver"
        / "FL002_19_Silver_Settlement_Reconciliation.ipynb")


@pytest.fixture(scope="module")
def decide():
    """Load the notebook's three pure Python definitions without running its Spark cells."""
    cells = json.loads(BOOK.read_text(encoding="utf-8"))["cells"]
    required = {"require", "pack", "decide"}
    functions = {}
    for number, cell in enumerate(cells, 1):
        if cell["cell_type"] != "code":
            continue
        source = "".join(cell["source"])
        if source.lstrip().startswith("%"):
            continue
        for node in ast.parse(source, filename=f"{BOOK.name} cell {number}").body:
            if isinstance(node, ast.FunctionDef) and node.name in required:
                assert node.name not in functions, f"Duplicate definition of {node.name}"
                functions[node.name] = node
    assert functions.keys() == required, f"Missing functions: {required - functions.keys()}"
    definitions = ast.Module(body=list(functions.values()), type_ignores=[])
    namespace = {"json": json}
    exec(compile(definitions, str(BOOK), "exec"), namespace)
    return namespace["decide"]


def line(payment_id, ledger, processor):
    """Build one payment row at the boundary between the join and the decision."""
    return dict(payment_id=payment_id, ledger_minor=ledger, processor_minor=processor,
                gap_minor=(ledger or 0) - (processor or 0))


def test_matching_payments_approved(decide):
    rows = [line("P002", 350_000, 350_000), line("P003", 200_000, 200_000)]
    result = decide(rows, [])
    assert result["decision"] == "APPROVED"
    assert result["ledger_minor"] == result["processor_minor"] == 550_000
    assert result["matched_absolute_minor"] == 0
    assert json.loads(result["reason_json"])["flags"] == []


def test_offsetting_errors_held(decide):
    rows = [line("P002", 350_000, 340_000), line("P003", 200_000, 210_000)]
    result = decide(rows, [])
    reason = json.loads(result["reason_json"])
    assert result["decision"] == "HELD"
    assert result["ledger_minor"] == result["processor_minor"] == 550_000
    assert reason["matched_net_minor"] == reason["overall_net_minor"] == 0
    assert reason["delta_by_payment"] == {"P002": 10_000, "P003": -10_000}
    assert result["matched_absolute_minor"] == 20_000
    assert reason["flags"] == ["AMOUNT_MISMATCH"]


@pytest.mark.parametrize("ledger, processor, key, expected_gap", [
    (1_000, None, "ledger_only", 1_000),
    (None, 1_000, "processor_only", -1_000),
], ids=["missing-processor-payment", "unexpected-processor-payment"])
def test_one_sided_payment_held(decide, ledger, processor, key, expected_gap):
    rows = [line("OK", 500, 500), line("EXCEPTION", ledger, processor)]
    result = decide(rows, [])
    reason = json.loads(result["reason_json"])
    assert result["decision"] == "HELD"
    assert reason[key] == ["EXCEPTION"]
    assert reason["overall_net_minor"] == expected_gap
    assert result["matched_absolute_minor"] == 0
    assert set(reason["flags"]) == {key.upper(), "TOTAL_MISMATCH"}


def test_equal_totals_with_different_payment_ids_held(decide):
    rows = [line("OK", 500, 500), line("A", 1_000, None), line("B", None, 1_000)]
    result = decide(rows, [])
    reason = json.loads(result["reason_json"])
    assert result["decision"] == "HELD"
    assert reason["overall_net_minor"] == 0
    assert result["matched_absolute_minor"] == 0
    assert reason["overall_absolute_minor"] == 2_000
    assert set(reason["flags"]) == {"LEDGER_ONLY", "PROCESSOR_ONLY"}


def test_quarantine_alone_blocks_approval(decide):
    result = decide([line("OK", 500, 500)], ["E008"])
    reason = json.loads(result["reason_json"])
    assert result["decision"] == "HELD"
    assert reason["flags"] == ["QUARANTINE"]
    assert reason["quarantined_events"] == ["E008"]


def test_empty_batch_held(decide):
    result = decide([], [])
    assert result["decision"] == "HELD"
    assert json.loads(result["reason_json"])["flags"] == ["EMPTY_MATCH_SET"]


def test_one_paisa_difference_held(decide):
    result = decide([line("P001", 100_000, 99_999)], [])
    assert result["decision"] == "HELD"
    assert result["matched_absolute_minor"] == 1
    assert set(json.loads(result["reason_json"])["flags"]) == {
        "AMOUNT_MISMATCH", "TOTAL_MISMATCH"
    }


def test_inconsistent_gap_raises(decide):
    row = line("P001", 100, 100)
    row["gap_minor"] = 1
    with pytest.raises(ValueError, match="Totals disagree with line differences"):
        decide([row], [])
