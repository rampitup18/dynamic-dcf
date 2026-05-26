import asyncio
import os

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from models.schemas import (
    AnalysisResponse,
    DCFAssumptions,
    RecalculateRequest,
    RecalculateResponse,
)
from services.ai_analyst import get_ai_assumptions, get_sector_warning
from services.dcf_engine import calculate_dcf
from services.financial_data import fetch_company_profile, fetch_historical_financials

load_dotenv()

app = FastAPI(title="Dynamic DCF API", version="1.0.0")

# In production set CORS_ORIGINS="https://your-app.vercel.app" in the Render env vars.
# Default allows all origins so the app works out of the box before the domain is known.
_raw_origins = os.getenv("CORS_ORIGINS", "")
_cors_origins = [o.strip() for o in _raw_origins.split(",") if o.strip()] or ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "fmp_configured": bool(os.getenv("FMP_API_KEY")),
        "anthropic_configured": bool(os.getenv("ANTHROPIC_API_KEY")),
        "mode": "live" if os.getenv("FMP_API_KEY") else "demo",
    }


@app.post("/api/analyze/{ticker}", response_model=AnalysisResponse)
async def analyze(ticker: str):
    ticker = ticker.upper().strip()

    try:
        profile, historical = await asyncio.gather(
            fetch_company_profile(ticker),
            fetch_historical_financials(ticker),
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if not historical:
        raise HTTPException(status_code=404, detail=f"No historical data for {ticker}")

    latest = historical[-1]

    ai_assumptions = await get_ai_assumptions(
        ticker=ticker,
        historical=historical,
        sector=profile.sector,
        beta=profile.beta,
        market_cap=profile.market_cap,
        total_debt=latest.total_debt,
    )

    assumptions = DCFAssumptions(
        revenue_growth_rate=ai_assumptions.revenue_growth_rate.value,
        ebit_margin=ai_assumptions.ebit_margin.value,
        tax_rate=ai_assumptions.tax_rate.value,
        da_pct_revenue=ai_assumptions.da_pct_revenue.value,
        capex_pct_revenue=ai_assumptions.capex_pct_revenue.value,
        nwc_pct_revenue=ai_assumptions.nwc_pct_revenue.value,
        wacc=ai_assumptions.wacc.value,
        terminal_growth_rate=ai_assumptions.terminal_growth_rate.value,
    )

    result = calculate_dcf(
        base_revenue=latest.revenue,
        base_nwc=latest.revenue * assumptions.nwc_pct_revenue,
        assumptions=assumptions,
        shares_outstanding=profile.diluted_shares,
        net_debt=latest.total_debt - latest.cash,
        minority_interest=latest.minority_interest,
        preferred_equity=latest.preferred_equity,
        current_price=profile.current_price,
        base_calendar_year=latest.year,
    )

    return AnalysisResponse(
        company=profile,
        historical=historical,
        ai_assumptions=ai_assumptions,
        assumptions=assumptions,
        result=result,
        sector_warning=get_sector_warning(profile.sector),
    )


@app.post("/api/recalculate", response_model=RecalculateResponse)
async def recalculate(req: RecalculateRequest):
    result = calculate_dcf(
        base_revenue=req.base_revenue,
        base_nwc=req.base_revenue * req.assumptions.nwc_pct_revenue,
        assumptions=req.assumptions,
        shares_outstanding=req.shares_outstanding,
        net_debt=req.net_debt,
        minority_interest=req.minority_interest,
        preferred_equity=req.preferred_equity,
        current_price=req.current_price,
        base_calendar_year=req.base_calendar_year,
    )
    return RecalculateResponse(result=result)
