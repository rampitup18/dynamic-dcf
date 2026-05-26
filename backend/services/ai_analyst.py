import json
import os
from datetime import datetime
from typing import List, Optional

import httpx

from models.schemas import AIAssumptions, AssumptionWithSource, HistoricalYear

FMP_STABLE = "https://financialmodelingprep.com/stable"
RISK_FREE_RATE = 0.045
EQUITY_RISK_PREMIUM = 0.055

# SEC requires a descriptive User-Agent
_EDGAR_HEADERS = {
    "User-Agent": "DynamicDCF research@dynamicdcf.com",
    "Accept-Encoding": "gzip, deflate",
}

# Sectors where DCF is unreliable — warn the user
SECTOR_WARNINGS = {
    "financial services": (
        "Banks and insurance companies require a Dividend Discount Model or Excess Returns "
        "model. DCF is unreliable here because 'debt' (deposits) is an operational input, "
        "not just capital structure — Free Cash Flow to the Firm becomes meaningless."
    ),
    "banking": (
        "Banks require DDM or Excess Returns model. Interest income is revenue, "
        "not a financing cost, so the standard FCF calculation is structurally wrong."
    ),
    "insurance": (
        "Insurance companies require DDM or Excess Returns model. Claims liabilities "
        "make working capital and FCF projections unreliable."
    ),
    "real estate": (
        "REITs should be valued on Price/FFO (Funds From Operations). Depreciation "
        "is a large non-cash charge that severely depresses reported earnings "
        "and distorts a DCF."
    ),
}


def get_sector_warning(sector: str) -> Optional[str]:
    s = sector.lower()
    for key, warning in SECTOR_WARNINGS.items():
        if key in s:
            return warning
    return None


# ── SEC EDGAR helpers ──────────────────────────────────────────────────────────

async def _get_sec_cik(ticker: str) -> Optional[str]:
    try:
        async with httpx.AsyncClient(headers=_EDGAR_HEADERS, timeout=15) as client:
            resp = await client.get("https://www.sec.gov/files/company_tickers.json")
            data = resp.json()
        for entry in data.values():
            if entry.get("ticker", "").upper() == ticker.upper():
                return str(entry["cik_str"]).zfill(10)
    except Exception:
        pass
    return None


async def _get_latest_10k(cik: str) -> Optional[tuple]:
    try:
        url = f"https://data.sec.gov/submissions/CIK{cik}.json"
        async with httpx.AsyncClient(headers=_EDGAR_HEADERS, timeout=15) as client:
            resp = await client.get(url)
            data = resp.json()
        recent = data.get("filings", {}).get("recent", {})
        for form, accession, doc in zip(
            recent.get("form", []),
            recent.get("accessionNumber", []),
            recent.get("primaryDocument", []),
        ):
            if form == "10-K":
                return accession, doc
    except Exception:
        pass
    return None


async def fetch_mda_from_edgar(ticker: str) -> Optional[str]:
    """Fetch MD&A section (Item 7) from the latest 10-K on SEC EDGAR. Free, no key needed."""
    try:
        cik = await _get_sec_cik(ticker)
        if not cik:
            return None

        filing = await _get_latest_10k(cik)
        if not filing:
            return None

        accession, primary_doc = filing
        acc_clean = accession.replace("-", "")
        cik_int = str(int(cik))
        url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_clean}/{primary_doc}"

        async with httpx.AsyncClient(headers=_EDGAR_HEADERS, timeout=45) as client:
            resp = await client.get(url)
            # Limit to 8MB to avoid OOM on large filings
            html = resp.content[:8_000_000].decode("utf-8", errors="replace")

        from bs4 import BeautifulSoup
        # html.parser handles both HTML and XHTML without warnings
        text = BeautifulSoup(html, "html.parser").get_text(separator=" ", strip=True)
        upper = text.upper()

        # Find start of MD&A (Item 7)
        idx = -1
        for pattern in ["ITEM 7.", "ITEM 7 .", "ITEM 7."]:
            i = upper.find(pattern)
            if i > 0:
                idx = i
                break
        if idx < 0:
            return None

        # Find end of MD&A (Item 8)
        end_idx = len(text)
        for pattern in ["ITEM 8.", "ITEM 8 ."]:
            ei = upper.find(pattern, idx + 300)
            if ei > 0:
                end_idx = min(end_idx, ei)
                break

        return text[idx:end_idx][:12_000]

    except Exception:
        return None


async def fetch_earnings_transcript(ticker: str) -> Optional[str]:
    """Fetch the most recent earnings call transcript via FMP. Requires FMP key."""
    api_key = os.getenv("FMP_API_KEY")
    if not api_key:
        return None

    current_year = datetime.now().year
    async with httpx.AsyncClient(timeout=15) as client:
        for year in [current_year, current_year - 1]:
            for quarter in [4, 3, 2, 1]:
                try:
                    url = (
                        f"{FMP_STABLE}/earning-call-transcript"
                        f"?symbol={ticker}&quarter={quarter}&year={year}&apikey={api_key}"
                    )
                    resp = await client.get(url)
                    data = resp.json()
                    if data and isinstance(data, list) and data[0].get("content"):
                        return data[0]["content"][:8_000]
                except Exception:
                    continue
    return None


# ── Assumption derivation ──────────────────────────────────────────────────────

def _derive_from_historical(
    historical: List[HistoricalYear],
    beta: float,
    market_cap: float = 0.0,
    total_debt: float = 0.0,
) -> dict:
    revenues = [h.revenue for h in historical]
    ebit_margins = [h.ebit_margin for h in historical]
    tax_rates = [h.tax_rate for h in historical]
    da_pcts = [h.da / h.revenue for h in historical if h.revenue > 0]
    capex_pcts = [h.capex / h.revenue for h in historical if h.revenue > 0]

    n = len(revenues)
    cagr = (revenues[-1] / revenues[0]) ** (1 / (n - 1)) - 1 if n >= 2 else 0.05
    cagr = max(0.0, min(cagr, 0.40))

    avg_ebit = sum(ebit_margins) / len(ebit_margins)
    avg_tax = sum(tax_rates) / len(tax_rates)
    avg_da = sum(da_pcts) / len(da_pcts) if da_pcts else 0.030
    avg_capex = sum(capex_pcts) / len(capex_pcts) if capex_pcts else 0.030

    # Real WACC using actual capital structure
    cost_of_equity = RISK_FREE_RATE + beta * EQUITY_RISK_PREMIUM
    total_capital = market_cap + total_debt
    if total_capital > 0 and total_debt > 0:
        eq_w = market_cap / total_capital
        d_w = total_debt / total_capital
        interest_expenses = [h.interest_expense for h in historical if h.interest_expense > 0]
        avg_int = sum(interest_expenses) / len(interest_expenses) if interest_expenses else 0
        cod = min(max(avg_int / total_debt, 0.02), 0.15) if total_debt > 0 else 0.04
        wacc = eq_w * cost_of_equity + d_w * cod * (1 - avg_tax)
        wacc_source = (
            f"WACC: Rf={RISK_FREE_RATE*100:.1f}%, β={beta:.2f}, ERP={EQUITY_RISK_PREMIUM*100:.1f}% → "
            f"CoE={cost_of_equity*100:.1f}%; CoD={cod*100:.1f}%; "
            f"weights {eq_w*100:.0f}%/{d_w*100:.0f}% (equity/debt)."
        )
    else:
        wacc = cost_of_equity * 0.95
        wacc_source = (
            f"WACC approximated at {wacc*100:.1f}% (market cap data unavailable; "
            f"CoE={cost_of_equity*100:.1f}% from CAPM)."
        )

    return {
        "revenue_growth_rate": {
            "value": round(cagr, 4),
            "source_text": f"3-year revenue CAGR of {cagr*100:.1f}% from historical financials.",
            "confidence": "high",
            "is_ai_suggested": False,
        },
        "ebit_margin": {
            "value": round(avg_ebit, 4),
            "source_text": f"3-year average EBIT margin of {avg_ebit*100:.1f}%.",
            "confidence": "high",
            "is_ai_suggested": False,
        },
        "tax_rate": {
            "value": round(avg_tax, 4),
            "source_text": f"3-year average effective tax rate of {avg_tax*100:.1f}%.",
            "confidence": "high",
            "is_ai_suggested": False,
        },
        "da_pct_revenue": {
            "value": round(avg_da, 4),
            "source_text": f"D&A averaged {avg_da*100:.1f}% of revenue over 3 years.",
            "confidence": "high",
            "is_ai_suggested": False,
        },
        "capex_pct_revenue": {
            "value": round(avg_capex, 4),
            "source_text": f"CapEx averaged {avg_capex*100:.1f}% of revenue over 3 years.",
            "confidence": "high",
            "is_ai_suggested": False,
        },
        "nwc_pct_revenue": {
            "value": 0.020,
            "source_text": "NWC estimated at 2% of revenue. For accuracy, derive from balance sheet: (currentAssets − cash) − (currentLiabilities − shortTermDebt).",
            "confidence": "low",
            "is_ai_suggested": False,
        },
        "wacc": {
            "value": round(wacc, 4),
            "source_text": wacc_source,
            "confidence": "medium",
            "is_ai_suggested": False,
        },
        "terminal_growth_rate": {
            "value": 0.025,
            "source_text": "Terminal growth of 2.5% anchored to long-run nominal GDP growth.",
            "confidence": "medium",
            "is_ai_suggested": False,
        },
    }


def _format_historical(historical: List[HistoricalYear]) -> str:
    return "\n".join(
        f"  {h.year}: Revenue=${h.revenue/1e9:.1f}B | EBIT margin={h.ebit_margin*100:.1f}% | "
        f"Tax={h.tax_rate*100:.1f}% | D&A/Rev={h.da/h.revenue*100:.1f}% | "
        f"CapEx/Rev={h.capex/h.revenue*100:.1f}% | Interest=${h.interest_expense/1e9:.2f}B"
        for h in historical
    )


# ── Main entry point ───────────────────────────────────────────────────────────

async def get_ai_assumptions(
    ticker: str,
    historical: List[HistoricalYear],
    sector: str,
    beta: float,
    market_cap: float = 0.0,
    total_debt: float = 0.0,
) -> AIAssumptions:
    data_sources: List[str] = []
    api_key = os.getenv("ANTHROPIC_API_KEY")

    # Fetch EDGAR 10-K (free, always attempt)
    mda_text = await fetch_mda_from_edgar(ticker)
    if mda_text:
        data_sources.append(f"10-K MD&A ({len(mda_text):,} chars from SEC EDGAR)")

    # Fetch earnings transcript (needs FMP key)
    transcript = await fetch_earnings_transcript(ticker)
    if transcript:
        data_sources.append(f"Earnings call transcript ({len(transcript):,} chars)")

    if not api_key:
        # Derive from historical data; note which documents were found but not analyzed
        base = _derive_from_historical(historical, beta, market_cap, total_debt)
        if data_sources:
            note = f" (Documents found [{', '.join(data_sources)}] but not analyzed — add Anthropic key to enable AI extraction.)"
            for key in base:
                base[key]["source_text"] += note
        return AIAssumptions(
            **{k: AssumptionWithSource(**v) for k, v in base.items()},
            data_sources=data_sources,
        )

    # ── Full AI analysis with Claude ──────────────────────────────────────────
    import anthropic

    historical_summary = _format_historical(historical)
    cost_of_equity = RISK_FREE_RATE + beta * EQUITY_RISK_PREMIUM
    total_capital = market_cap + total_debt
    eq_w = market_cap / total_capital if total_capital > 0 else 0.9

    documents_section = ""
    if mda_text:
        documents_section += f"\n\n=== 10-K MD&A (SEC EDGAR) ===\n{mda_text}"
    if transcript:
        documents_section += f"\n\n=== EARNINGS CALL TRANSCRIPT ===\n{transcript}"
    if not documents_section:
        documents_section = "\n\n(No documents fetched — base assumptions on historical data only.)"

    prompt = f"""You are a senior investment banker building a DCF model for {ticker} ({sector} sector).

HISTORICAL FINANCIALS (3 years):
{historical_summary}

CAPITAL STRUCTURE & WACC INPUTS:
  Market cap: ${market_cap/1e9:.1f}B | Total debt: ${total_debt/1e9:.1f}B
  Equity weight: {eq_w*100:.0f}% | Beta: {beta:.2f}
  Risk-free rate: {RISK_FREE_RATE*100:.1f}% | ERP: {EQUITY_RISK_PREMIUM*100:.1f}%
  Cost of equity (CAPM): {cost_of_equity*100:.1f}%

COMPANY DOCUMENTS:{documents_section}

INSTRUCTIONS:
1. For each assumption, search the documents above for forward-looking guidance.
2. If you find a relevant quote, use it as source_text (verbatim short excerpt + context).
3. If no document guidance exists for an assumption, derive it from historical trends.
4. Set confidence = "high" only when the document contains explicit guidance.
5. Set confidence = "medium" for historical derivations with stable trends.
6. Set confidence = "low" for estimates with high uncertainty or volatile history.

Return ONLY a JSON object with these exact keys:
{{
  "revenue_growth_rate": {{"value": <decimal e.g. 0.08>, "source_text": "<quote or derivation>", "confidence": "<high|medium|low>"}},
  "ebit_margin":         {{"value": <decimal>, "source_text": "...", "confidence": "..."}},
  "tax_rate":            {{"value": <decimal>, "source_text": "...", "confidence": "..."}},
  "da_pct_revenue":      {{"value": <decimal>, "source_text": "...", "confidence": "..."}},
  "capex_pct_revenue":   {{"value": <decimal>, "source_text": "...", "confidence": "..."}},
  "nwc_pct_revenue":     {{"value": <decimal>, "source_text": "...", "confidence": "..."}},
  "wacc":                {{"value": <decimal>, "source_text": "<full WACC calc breakdown>", "confidence": "..."}},
  "terminal_growth_rate":{{"value": <decimal>, "source_text": "...", "confidence": "..."}}
}}"""

    try:
        client = anthropic.Anthropic(api_key=api_key)
        message = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1500,
            messages=[{"role": "user", "content": prompt}],
        )
        text = message.content[0].text
        start, end = text.find("{"), text.rfind("}") + 1
        raw = json.loads(text[start:end])
        assumptions_dict = {k: AssumptionWithSource(is_ai_suggested=True, **v) for k, v in raw.items()}
        return AIAssumptions(**assumptions_dict, data_sources=data_sources)
    except Exception as exc:
        # Claude unavailable (no credits, bad key, etc.) — fall back to historical derivation
        fallback = _derive_from_historical(historical, beta, market_cap, total_debt)
        note = f" (AI analysis failed: {exc}. Using historical derivation.)"
        for k in fallback:
            fallback[k]["source_text"] += note
        return AIAssumptions(
            **{k: AssumptionWithSource(**v) for k, v in fallback.items()},
            data_sources=data_sources,
        )
