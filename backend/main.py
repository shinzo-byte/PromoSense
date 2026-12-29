"""PromoSense analytics and prediction API."""

import logging
import os
import secrets
from collections import defaultdict, deque
from math import isfinite
from time import monotonic
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.services.reporting import report


app = FastAPI(title="PromoSense", version="0.1.0")
app.add_middleware(CORSMiddleware,
    allow_origins=[item for item in os.getenv("ALLOWED_ORIGINS","http://localhost:5173,http://127.0.0.1:5173").split(",") if item],
    allow_methods=["GET","POST","OPTIONS"], allow_headers=["Content-Type","X-API-Key"])
calls = defaultdict(deque)
log = logging.getLogger(__name__)


@app.middleware("http")
async def access(request: Request, call_next):
    if request.url.path != "/health" and request.method != "OPTIONS":
        key = os.getenv("PROMOSENSE_API_KEY")
        supplied = request.headers.get("X-API-Key","")
        if key and not secrets.compare_digest(key.encode(), supplied.encode()):
            return JSONResponse({"detail":"Invalid API key."},status_code=401)
        address = request.client.host if request.client else "unknown"
        now = monotonic()
        if len(calls)>4000:
            for host, items in list(calls.items()):
                if not items or now-items[-1]>60:
                    del calls[host]
            if len(calls)>4000 and address not in calls:
                return JSONResponse({"detail":"Rate limit reached."},status_code=429)
        queue = calls[address]
        while queue and now-queue[0]>60:
            queue.popleft()
        if len(queue)>=90:
            return JSONResponse({"detail":"Rate limit reached."},status_code=429)
        queue.append(now)
    return await call_next(request)


class BusinessQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=3, max_length=1000)
    history: list[str] = Field(default_factory=list, max_length=8)
    features: dict[str,float] = Field(default_factory=dict,max_length=40)
    assumptions: dict[str,float] = Field(default_factory=dict,max_length=7)

    @field_validator("history")
    @classmethod
    def check_history(cls, values):
        if any(len(value)>1000 for value in values):
            raise ValueError("Limit each history message to 1,000 characters")
        return values


class FeatureInput(BaseModel):
    features: dict[str,float] = Field(max_length=40)

    @field_validator("features")
    @classmethod
    def check_finite(cls, values):
        if not all(isfinite(value) for value in values.values()):
            raise ValueError("Features must be finite numbers")
        return values


class SimulationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_units_without_promo: float = Field(gt=0, allow_inf_nan=False)
    regular_price: float = Field(gt=0, allow_inf_nan=False)
    unit_cost: float = Field(ge=0, allow_inf_nan=False)
    elasticity: float = Field(le=0, ge=-10, allow_inf_nan=False)
    campaign_cost: float = Field(ge=0, allow_inf_nan=False)
    budget: float = Field(ge=0, allow_inf_nan=False)
    max_supported_discount: float = Field(ge=0, le=.30, allow_inf_nan=False)


@app.get("/health")
def health():
    return {"status":"ok","service":"PromoSense"}


@app.get("/analytics/overview")
def overview():
    return report("analytics_overview.json")


ANALYTICS = {
    "weekly":"weekly_sales.csv", "products":"product_sales.csv", "categories":"category_sales.csv",
    "promotions":"promotion_windows.csv", "customers":"segmentation_profiles.csv",
    "stockpiling":"stockpiling_sensitivity.csv","cannibalization":"switching_by_category.csv",
    "models":"model_evaluation.json", "deep-learning":"deep_learning_evaluation.json",
    "forecast":"forecast_vs_actual.csv", "explanations":"shap_summary.json",
}


@app.get("/analytics/{dataset}")
def analytics(dataset: str, limit:int=Query(100,ge=1,le=1000)):
    if dataset not in ANALYTICS:
        raise HTTPException(404,"Unknown analytics report")
    result = report(ANALYTICS[dataset])
    return result[:limit] if isinstance(result,list) else result


@app.post("/predict/{task}")
def prediction(task: Literal["redemption","sales","switching","next-purchase","segmentation"], body: FeatureInput):
    from src.prediction import predict, predict_segment
    try:
        if task == "segmentation":
            return predict_segment(body.features)
        return predict(task.replace("-","_"),body.features)
    except FileNotFoundError:
        raise HTTPException(503,"Train the requested model locally before running inference.")
    except ValueError as error:
        raise HTTPException(422,str(error))


@app.post("/simulation/discount")
def simulator(body: SimulationInput):
    from src.optimization import Scenario, simulate
    return simulate(Scenario(**body.model_dump()))


@app.post("/rag/query")
def rag_query(body: BusinessQuestion):
    from backend.services.llm import grounded_answer
    from rag.index import evidence_for_question
    try:
        passages = evidence_for_question(body.question)
    except OSError:
        raise HTTPException(503,"Build the evidence index first.")
    result = grounded_answer(body.question,passages)
    return {"supported":bool(result["sources"]), **result}


@app.post("/analytics/query")
def query(body: BusinessQuestion):
    from backend.services.llm import ProviderUnavailable
    from backend.services.text_sql import generate, run_sql
    try:
        return run_sql(generate(body.question))
    except (ProviderUnavailable, ValueError):
        raise HTTPException(422,"The question could not be converted into an approved read-only query.")
    except Exception:
        log.exception("Read-only query failed")
        raise HTTPException(503,"MySQL query is temporarily unavailable.")


@app.post("/chat")
def chat(body: BusinessQuestion):
    from backend.agents.assistant import assistant
    return assistant.invoke(body.model_dump(),config={"recursion_limit":8})


@app.post("/chat/stream")
def chat_stream(body: BusinessQuestion):
    import json
    from backend.agents.assistant import assistant
    from fastapi.encoders import jsonable_encoder
    def events():
        for update in assistant.stream(body.model_dump(),config={"recursion_limit":8},stream_mode="updates"):
            yield "data: " + json.dumps(jsonable_encoder(update)) + "\n\n"
    return StreamingResponse(events(),media_type="text/event-stream")


@app.post("/reports/generate")
def generate_report():
    summary = overview()
    markdown = "\n".join(["# PromoSense aggregate report", "", *[
        f"- {name.replace('_',' ').title()} — {value}" for name,value in summary.items()
    ]])
    return {"markdown":markdown,"source":"reports/analytics_overview.json"}
