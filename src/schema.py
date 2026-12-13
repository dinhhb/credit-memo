from pydantic import BaseModel, Field, create_model

# Field name -> description. Order matches data/ground_truth/*.json.
FIELD_DESCRIPTIONS: dict[str, str] = {
    # Income statement (flows for the fiscal year)
    "revenue": "Total net revenue / net sales",
    "operating_income": "Operating income (operating profit)",
    "depreciation_amortization": "Depreciation and amortization expense",
    "interest_expense": "Interest expense",
    "net_income": "Net income (net earnings)",
    # Balance sheet (balances at fiscal year end)
    "total_assets": "Total assets",
    "current_assets": "Total current assets",
    "current_liabilities": "Total current liabilities",
    "inventories": "Inventories",
    "trade_receivables": "Trade / accounts receivable, net",
    "cash": "Cash and cash equivalents",
    "total_equity": "Total shareholders' equity",
    # Debt
    "short_term_debt": "Short-term borrowings / notes payable",
    "current_portion_ltd": "Current portion of long-term debt",
    "long_term_debt": "Long-term debt, excluding current portion",
}

FIELD_NAMES = list(FIELD_DESCRIPTIONS)


class PeriodValue(BaseModel):
    value: float | None = Field(
        None,
        description=(
            "Amount in full currency units (NOT thousands/millions): multiply by the "
            "scale stated in the document, e.g. '$13,161 million' -> 13161000000. "
            "Null if not reported."
        ),
    )


class FieldValues(BaseModel):
    current: PeriodValue = Field(
        default_factory=PeriodValue, description="Value for the current fiscal year"
    )
    prior: PeriodValue = Field(
        default_factory=PeriodValue, description="Value for the prior fiscal year"
    )


# One FieldValues per financial field, built from FIELD_DESCRIPTIONS.
Fields = create_model(
    "Fields",
    **{
        name: (FieldValues, Field(default_factory=FieldValues, description=desc))
        for name, desc in FIELD_DESCRIPTIONS.items()
    },
)


class FinancialFields(BaseModel):
    """Same shape as data/ground_truth/<company>.json (minus pages/company_id/language)."""

    fiscal_year: int | None = Field(
        None, description="Current fiscal year of the report, e.g. 2025"
    )
    unit: str | None = Field(None, description="Reporting currency, e.g. USD, VND")
    fields: Fields = Field(default_factory=Fields)
