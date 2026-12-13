# Compute 9 standard credit ratios
"""Usage: python src/compute_CR.py data/extractions/{company_id}.json

Reads extracted financial fields and writes the 9 credit ratios for the
current and prior year to data/credit_ratio/{company_id}.json.
A ratio that cannot be computed (missing input or zero denominator) is null,
and so is its `healthy` flag.
"""
import json
import operator
import sys
from pathlib import Path

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "credit_ratio"


def _div(num, den):
    """num / den, or None if either is missing or den is zero."""
    if num is None or den is None or den == 0:
        return None
    return num / den


def _sum(*values):
    """Sum of values, or None if any is missing."""
    if any(v is None for v in values):
        return None
    return sum(values)


def _sub(a, b):
    if a is None or b is None:
        return None
    return a - b


# ---- derived inputs -------------------------------------------------------

def total_debt(f):
    # Total Debt = short_term_debt + current_portion_ltd + long_term_debt
    return _sum(f["short_term_debt"], f["current_portion_ltd"], f["long_term_debt"])


def total_debt_service(f):
    # Total Debt Service = interest_expense + current_portion_ltd
    # (interest plus principal falling due within the year)
    return _sum(f["interest_expense"], f["current_portion_ltd"])


def ebit(f):
    # EBIT = operating_income
    return f["operating_income"]


def ebitda(f):
    # EBITDA = operating_income + depreciation_amortization
    return _sum(f["operating_income"], f["depreciation_amortization"])


# ---- ratios ---------------------------------------------------------------

def dscr(f):
    # DSCR = Net Operating Income / Total Debt Service
    return _div(f["operating_income"], total_debt_service(f))


def debt_to_ebitda(f):
    # Total Debt to EBITDA = Total Debt / EBITDA
    return _div(total_debt(f), ebitda(f))


def current_ratio(f):
    # Current Ratio = Current Assets / Current Liabilities
    return _div(f["current_assets"], f["current_liabilities"])


def quick_ratio(f):
    # Quick Ratio = (Current Assets - Inventory) / Current Liabilities
    return _div(_sub(f["current_assets"], f["inventories"]), f["current_liabilities"])


def net_income_margin(f):
    # Net Income Margin = (Net Income / Sales) x 100   [percent]
    r = _div(f["net_income"], f["revenue"])
    return None if r is None else r * 100


def interest_coverage(f):
    # Interest Coverage = EBIT / Interest Expense
    return _div(ebit(f), f["interest_expense"])


def leverage_ratio(f):
    # Leverage Ratio = Total Debt / Total Assets
    return _div(total_debt(f), f["total_assets"])


def working_capital(f):
    # Working Capital = Current Assets - Current Liabilities
    return _sub(f["current_assets"], f["current_liabilities"])


def days_sales_outstanding(f):
    # DSO = (Accounts Receivable / Total Credit Sales) x 365
    # Total credit sales approximated by total revenue.
    r = _div(f["trade_receivables"], f["revenue"])
    return None if r is None else r * 365


# name -> (function, healthy comparison, threshold, threshold description)
RATIOS = {
    "dscr": (dscr, operator.ge, 1.25, ">= 1.25"),
    "total_debt_to_ebitda": (debt_to_ebitda, operator.le, 2.0, "<= 2.0"),
    "current_ratio": (current_ratio, operator.ge, 2.0, ">= 2.0"),
    "quick_ratio": (quick_ratio, operator.ge, 1.0, ">= 1.0"),
    "net_income_margin_pct": (net_income_margin, operator.ge, 10.0, ">= 10%"),
    "interest_coverage": (interest_coverage, operator.ge, 3.0, ">= 3.0"),
    "leverage_ratio": (leverage_ratio, operator.le, 0.3, "<= 0.3"),
    "working_capital": (working_capital, operator.gt, 0, "positive"),
    "days_sales_outstanding": (days_sales_outstanding, operator.le, 45, "<= 45 days"),
}


def compute_period(fields, period):
    f = {name: (data.get(period) or {}).get("value") for name, data in fields.items()}
    # make sure every expected key exists even if the extraction omitted it
    for key in ("revenue", "operating_income", "depreciation_amortization",
                "interest_expense", "net_income", "total_assets", "current_assets",
                "current_liabilities", "inventories", "trade_receivables",
                "short_term_debt", "current_portion_ltd", "long_term_debt"):
        f.setdefault(key, None)

    out = {}
    for name, (fn, cmp, threshold, desc) in RATIOS.items():
        value = fn(f)
        out[name] = {
            "value": value,
            "threshold": desc,
            "healthy": None if value is None else bool(cmp(value, threshold)),
        }
    return out


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python src/compute_CR.py <extraction.json>")

    src = Path(sys.argv[1])
    data = json.loads(src.read_text())
    company = data.get("company_id") or src.stem

    result = {
        "company_id": company,
        "fiscal_year": data.get("fiscal_year"),
        "unit": data.get("unit"),
        "ratios": {
            "current": compute_period(data["fields"], "current"),
            "prior": compute_period(data["fields"], "prior"),
        },
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUT_DIR / f"{company}.json"
    out_path.write_text(json.dumps(result, indent=4) + "\n")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
