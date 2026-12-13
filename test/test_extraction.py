"""Validate extractions in data/extractions against data/ground_truth.

Run as tests:   pytest test
Run as report:  python test/test_extraction.py [company ...]

Scoring: every (field, period) pair with a non-null ground-truth value is one
check. It passes when the extracted value is within REL_TOL of the truth.
Ground-truth nulls are unlabeled, so they are excluded from the score.
"""
import json
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TRUTH_DIR = ROOT / "data" / "ground_truth"
EXTRACT_DIR = ROOT / "data" / "extractions"
PERIODS = ("current", "prior")

REL_TOL = 0.005       # 0.5% relative tolerance
MIN_ACCURACY = 0.80   # per-company pass threshold


@dataclass
class Check:
    field: str
    period: str
    expected: float | None
    actual: float | None
    status: str  # ok | wrong | missing | unlabeled


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def value_of(doc: dict, field: str, period: str) -> float | None:
    """doc['fields'][field][period]['value'], or None if absent."""
    return ((doc.get("fields", {}).get(field) or {}).get(period) or {}).get("value")


def has_schema(doc: dict) -> bool:
    """True for the current/prior schema, False for the legacy flat one."""
    return isinstance(doc.get("fields"), dict)


def is_match(expected: float, actual: float) -> bool:
    return abs(actual - expected) <= REL_TOL * abs(expected)


def compare(truth: dict, extracted: dict) -> list[Check]:
    checks = []
    for field in truth["fields"]:
        for period in PERIODS:
            exp = value_of(truth, field, period)
            act = value_of(extracted, field, period)
            if exp is None:
                status = "unlabeled" if act is not None else "ok"
            elif act is None:
                status = "missing"
            else:
                status = "ok" if is_match(exp, act) else "wrong"
            checks.append(Check(field, period, exp, act, status))
    return checks


def accuracy(checks: list[Check]) -> float:
    scored = [c for c in checks if c.expected is not None]
    return sum(c.status == "ok" for c in scored) / len(scored) if scored else 1.0


def companies() -> list[str]:
    return sorted(p.stem for p in EXTRACT_DIR.glob("*.json") if not p.name.endswith(".metadata.json")
                  and (TRUTH_DIR / p.name).exists())


def report(company: str) -> float:
    truth = load(TRUTH_DIR / f"{company}.json")
    extracted = load(EXTRACT_DIR / f"{company}.json")
    if not has_schema(extracted):
        print(f"\n== {company}: legacy flat schema, re-run src/extract.py ==")
        return 0.0
    checks = compare(truth, extracted)
    scored = [c for c in checks if c.expected is not None]
    print(f"\n== {company}: {sum(c.status == 'ok' for c in scored)}/{len(scored)} "
          f"correct ({accuracy(checks):.0%}) ==")
    for c in checks:
        if c.status != "ok":
            print(f"  {c.status:9} {c.field}.{c.period}: expected={c.expected} actual={c.actual}")
    for period in PERIODS:
        p = [c for c in scored if c.period == period]
        print(f"  {period}: {sum(c.status == 'ok' for c in p)}/{len(p)}")
    return accuracy(checks)


# ---------------------------------------------------------------- pytest

try:
    import pytest
except ImportError:  # report mode works without pytest
    pytest = None

if pytest is not None:
    @pytest.fixture(params=companies() or [pytest.param(None, marks=pytest.mark.skip("no extractions"))])
    def docs(request):
        truth = load(TRUTH_DIR / f"{request.param}.json")
        extracted = load(EXTRACT_DIR / f"{request.param}.json")
        if not has_schema(extracted):
            pytest.skip(f"{request.param}: legacy flat extraction, re-run src/extract.py")
        return truth, extracted


    def test_same_schema(docs):
        """Extraction has the same field/period structure as ground truth."""
        truth, extracted = docs
        assert set(extracted["fields"]) == set(truth["fields"])
        for field in truth["fields"]:
            assert set(extracted["fields"][field]) >= set(PERIODS), field
        assert extracted.get("unit") == truth.get("unit")


    def test_accuracy(docs):
        truth, extracted = docs
        report(truth["company_id"])  # printed with `pytest -s`
        checks = compare(truth, extracted)
        failures = [f"{c.field}.{c.period}: expected={c.expected} actual={c.actual} ({c.status})"
                    for c in checks if c.status in ("wrong", "missing")]
        acc = accuracy(checks)
        assert acc >= MIN_ACCURACY, f"accuracy {acc:.0%} < {MIN_ACCURACY:.0%}:\n" + "\n".join(failures)



if __name__ == "__main__":
    names = sys.argv[1:] or companies()
    scores = [report(n) for n in names]
    if scores:
        print(f"\nMean accuracy: {sum(scores) / len(scores):.0%}")
