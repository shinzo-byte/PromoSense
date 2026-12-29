"""Bounded LangGraph orchestration over curated PromoSense tools."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from backend.services.llm import ProviderUnavailable, select_sources
from backend.services.reporting import report
from backend.services.text_sql import generate, run_sql
from src.optimization import Scenario, simulate
from src.prediction import predict


TOOLS = {
    "sql": lambda state: run_sql(generate(state["question"])),
    "rag": lambda state: _evidence(state["question"]),
    "segmentation": lambda state: report("segmentation_profiles.csv"),
    "redemption": lambda state: _predict(state, "redemption"),
    "switching": lambda state: _predict(state, "switching"),
    "forecast": lambda state: _predict(state, "sales"),
    "stockpiling": lambda state: report("stockpiling_sensitivity.csv"),
    "deep_learning": lambda state: report("deep_learning_evaluation.json"),
    "simulation": lambda state: simulate(Scenario(**state["assumptions"])),
    "statistics": lambda state: report("promotion_windows.csv")[:15],
    "chart": lambda state: report("weekly_sales.csv"),
    "report": lambda state: report("analytics_overview.json"),
}


class State(TypedDict, total=False):
    question: str
    history: list[str]
    features: dict
    assumptions: dict
    planned: list[str]
    evidence: dict
    errors: dict
    answer: str


def _evidence(question):
    from rag.index import evidence_for_question
    return select_sources(question, evidence_for_question(question))


def _predict(state, task):
    if not state.get("features"):
        return report("model_evaluation.json")[task]
    return predict(task, state["features"])


def plan(state):
    question = state["question"].lower()
    effective = state["question"]
    if state.get("history") and question in {"what happened then?","what happened next?","and after?"}:
        question += " " + state["history"][-1].lower()
        effective = question
    domains = (
        ("stockpiling", ("stockpil", "bulk buy", "purchase gap")),
        ("statistics", ("promotion", "campaign lift", "p-value")),
        ("switching", ("cannibal", "switch")),
        ("segmentation", ("segment", "rfm", "cluster")),
        ("redemption", ("predict redemption", "redeem probability")),
        ("forecast", ("forecast", "baseline sales")),
        ("deep_learning", ("lstm","gru","neural","embedding experiment")),
        ("chart", ("chart", "trend", "plot")),
        ("sql", ("total sales", "total recorded sales", "revenue", "top category", "sql", "most redemption")),
        ("report", ("overview","report","briefing")),
    )
    selected = [tool for tool, terms in domains if any(term in question for term in terms)]
    if state.get("assumptions"):
        selected.insert(0,"simulation")
    return {"planned": list(dict.fromkeys([*selected,"rag"]))[:4], "question": effective}


def execute(state):
    evidence, errors = {}, {}
    for label in state["planned"]:
        try:
            evidence[label] = TOOLS[label](state)
        except (ValueError, OSError, KeyError, ProviderUnavailable):
            errors[label] = "This tool needs additional input or an available service."
        except Exception:
            errors[label] = "This tool did not return verified results."
    return {"evidence": evidence, "errors": errors}


def summarize(state):
    found = state.get("evidence", {})
    passages = found.get("rag", [])
    if passages:
        first = passages[0]
        answer = f"{first['content']} [{first['source']} · {first['section']}]"
    elif any(name != "rag" for name in found):
        answer = "Verified results are available in the attached tool output."
    else:
        answer = "The approved evidence could not answer this question."
    return {"answer": answer}


builder = StateGraph(State)
for name, fn in (("plan",plan),("execute",execute),("summarize",summarize)):
    builder.add_node(name,fn)
builder.add_edge(START,"plan")
builder.add_edge("plan","execute")
builder.add_edge("execute","summarize")
builder.add_edge("summarize",END)
assistant = builder.compile()
