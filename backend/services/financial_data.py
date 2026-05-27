import asyncio
import os
from typing import List

import httpx

from models.schemas import CompanyProfile, HistoricalYear

# FMP migrated off /api/v3 in August 2025 — stable/ is the new base
FMP_STABLE = "https://financialmodelingprep.com/stable"

# ── Mock data (Apple FY2021-2023, used when no FMP key is configured) ──────────

_MOCK_PROFILE = {
    "name": "Apple Inc.",
    "sector": "Technology",
    "industry": "Consumer Electronics",
    "description": (
        "Apple Inc. designs, manufactures, and markets smartphones, personal computers, "
        "tablets, wearables, and accessories worldwide."
    ),
    "current_price": 195.89,
    "market_cap": 3_020_000_000_000,
    "shares_outstanding": 15_441_000_000,
    "diluted_shares": 16_215_963_000,
    "beta": 1.24,
    "currency": "USD",
}

_MOCK_HISTORICAL = [
    {
        "year": 2021, "revenue": 365_817_000_000, "ebit": 108_949_000_000,
        "net_income": 94_680_000_000, "da": 11_284_000_000, "capex": 11_085_000_000,
        "total_debt": 136_522_000_000, "cash": 62_639_000_000, "tax_rate": 0.133,
        "interest_expense": 2_645_000_000, "minority_interest": 0.0, "preferred_equity": 0.0,
    },
    {
        "year": 2022, "revenue": 394_328_000_000, "ebit": 119_437_000_000,
        "net_income": 99_803_000_000, "da": 11_104_000_000, "capex": 10_708_000_000,
        "total_debt": 120_069_000_000, "cash": 48_304_000_000, "tax_rate": 0.162,
        "interest_expense": 2_830_000_000, "minority_interest": 0.0, "preferred_equity": 0.0,
    },
    {
        "year": 2023, "revenue": 383_285_000_000, "ebit": 114_301_000_000,
        "net_income": 96_995_000_000, "da": 11_519_000_000, "capex": 10_959_000_000,
        "total_debt": 109_615_000_000, "cash": 61_555_000_000, "tax_rate": 0.147,
        "interest_expense": 3_933_000_000, "minority_interest": 0.0, "preferred_equity": 0.0,
    },
]


# ── Live API helpers ───────────────────────────────────────────────────────────

def _q(ticker: str, api_key: str, extra: str = "") -> str:
    """Build a stable-API query string."""
    return f"?symbol={ticker}&apikey={api_key}{extra}"


# ── Profile ────────────────────────────────────────────────────────────────────

async def fetch_company_profile(ticker: str) -> CompanyProfile:
    api_key = os.getenv("FMP_API_KEY")
    if not api_key:
        return CompanyProfile(ticker=ticker, **_MOCK_PROFILE)

    async with httpx.AsyncClient(timeout=15) as client:
        # Fetch profile + latest income statement together to get diluted shares
        prof_resp, inc_resp = await asyncio.gather(
            client.get(f"{FMP_STABLE}/profile{_q(ticker, api_key)}"),
            client.get(f"{FMP_STABLE}/income-statement{_q(ticker, api_key, '&limit=1')}"),
        )

    if prof_resp.status_code == 402:
        raise ValueError(f"{ticker} requires a premium FMP plan — upgrade at financialmodelingprep.com/pricing")
    if prof_resp.status_code != 200 or not prof_resp.json():
        raise ValueError(f"Ticker not found: {ticker}")

    p = prof_resp.json()[0]
    inc = inc_resp.json()[0] if inc_resp.status_code == 200 and inc_resp.json() else {}

    market_cap = float(p.get("marketCap", 0))
    price = float(p.get("price", 0))

    # Diluted shares from income statement; fall back to market cap / price
    diluted = float(inc.get("weightedAverageShsOutDil", 0))
    if diluted == 0 and price > 0:
        diluted = market_cap / price

    return CompanyProfile(
        ticker=p.get("symbol", ticker),
        name=p.get("companyName", ticker),
        sector=p.get("sector", "Unknown"),
        industry=p.get("industry", "Unknown"),
        description=p.get("description", ""),
        current_price=price,
        market_cap=market_cap,
        shares_outstanding=diluted,
        diluted_shares=diluted,
        beta=float(p.get("beta", 1.0)),
        currency=p.get("currency", "USD"),
    )


# ── Historical financials ──────────────────────────────────────────────────────

async def fetch_historical_financials(ticker: str) -> List[HistoricalYear]:
    api_key = os.getenv("FMP_API_KEY")
    if not api_key:
        result = []
        for d in _MOCK_HISTORICAL:
            fcf = d["ebit"] * (1 - d["tax_rate"]) + d["da"] - d["capex"]
            result.append(HistoricalYear(
                year=d["year"], revenue=d["revenue"], ebit=d["ebit"],
                ebit_margin=d["ebit"] / d["revenue"], net_income=d["net_income"],
                da=d["da"], capex=d["capex"], free_cash_flow=fcf,
                total_debt=d["total_debt"], cash=d["cash"], tax_rate=d["tax_rate"],
                interest_expense=d["interest_expense"],
                minority_interest=d["minority_interest"],
                preferred_equity=d["preferred_equity"],
            ))
        return result

    async with httpx.AsyncClient(timeout=15) as client:
        inc_resp, bs_resp, cf_resp = await asyncio.gather(
            client.get(f"{FMP_STABLE}/income-statement{_q(ticker, api_key, '&limit=3')}"),
            client.get(f"{FMP_STABLE}/balance-sheet-statement{_q(ticker, api_key, '&limit=3')}"),
            client.get(f"{FMP_STABLE}/cash-flow-statement{_q(ticker, api_key, '&limit=3')}"),
        )

    income = inc_resp.json() if inc_resp.status_code == 200 else []
    balance = bs_resp.json() if bs_resp.status_code == 200 else []
    cashflow = cf_resp.json() if cf_resp.status_code == 200 else []

    if inc_resp.status_code == 402:
        raise ValueError(f"{ticker} requires a premium FMP plan — upgrade at financialmodelingprep.com/pricing")
    if not income:
        raise ValueError(f"No financial data returned for {ticker}")

    result = []
    for i in range(min(3, len(income))):
        inc = income[i]
        bs = balance[i] if i < len(balance) else {}
        cf = cashflow[i] if i < len(cashflow) else {}

        revenue = float(inc.get("revenue", 0))
        # New stable API includes `ebit` directly
        ebit = float(inc.get("ebit", inc.get("operatingIncome", 0)))
        pretax = float(inc.get("incomeBeforeTax", 1)) or 1
        tax_expense = float(inc.get("incomeTaxExpense", 0))
        tax_rate = max(0.0, min(tax_expense / pretax, 0.50))

        da = float(cf.get("depreciationAndAmortization", inc.get("depreciationAndAmortization", 0)))
        capex = abs(float(cf.get("capitalExpenditure", 0)))
        net_income = float(inc.get("netIncome", 0))
        interest_expense = abs(float(inc.get("interestExpense", 0)))

        total_debt = float(bs.get("totalDebt", 0))
        cash = float(bs.get("cashAndCashEquivalents", 0))
        minority_interest = float(bs.get("minorityInterest", 0))
        preferred_equity = float(bs.get("preferredStock", 0))

        fcf = ebit * (1 - tax_rate) + da - capex

        # fiscalYear replaces calendarYear in the stable API
        year = int(inc.get("fiscalYear", inc.get("calendarYear", 2023)))

        result.append(HistoricalYear(
            year=year, revenue=revenue, ebit=ebit,
            ebit_margin=ebit / revenue if revenue else 0,
            net_income=net_income, da=da, capex=capex, free_cash_flow=fcf,
            total_debt=total_debt, cash=cash, tax_rate=tax_rate,
            interest_expense=interest_expense,
            minority_interest=minority_interest,
            preferred_equity=preferred_equity,
        ))

    return sorted(result, key=lambda x: x.year)
