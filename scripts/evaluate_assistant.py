#!/usr/bin/env python3
"""Evaluate labeled retrieval, planning, and optional generated SQL execution."""

import argparse
import json
import statistics
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.agents.assistant import plan
from backend.services.text_sql import generate, run_sql
from rag.index import INDEX, evidence_for_question, load_index, retrieve
from src.utils import atomic_write_json


def check(case, sql_enabled):
    question = case["question"]
    row = {"question": question, "kind": case["kind"]}
    started = perf_counter()
    if case["kind"] in {"retrieval","insufficient","ambiguous"}:
        found = retrieve(question, 5) if case["kind"]=="retrieval" else evidence_for_question(question,5)
        row["retrieved"] = len(found)
        if "expected_source" in case:
            source = case["expected_source"]
            section = case["expected_section"].casefold()
            correct = [i for i, hit in enumerate(found,1) if hit["source"]==source and
                       hit["section"].casefold().startswith(section)]
            _, metadata = load_index(INDEX)
            gold_count = sum(item["source"]==source and item["section"].casefold().startswith(section) for item in metadata)
            row.update(precision_at_5=len(correct)/5, recall_at_5=len(correct)/max(1,gold_count),
                       reciprocal_rank=1/correct[0] if correct else 0.0, hit=bool(correct))
        else:
            row["abstained_by_evidence_gate"] = not bool(found)
    if "tool" in case or "tools" in case:
        actual = plan({"question":question})["planned"]
        expected = case.get("tools",[case.get("tool")])
        row["tools_correct"] = set(expected).issubset(actual)
        row["planned"] = actual
    if sql_enabled and "manual_sql" in case:
        normalize = lambda rows: [list(map(str,i.values())) for i in rows]
        row["sql_valid"] = row["sql_executed"] = row["result_match"] = False
        try:
            candidate = generate(question)
            row["sql_valid"] = True
            result = run_sql(candidate)
            row["sql_executed"] = True
            expected = run_sql(case["manual_sql"])
            row["result_match"] = normalize(result["rows"]) == normalize(expected["rows"])
            row["generated_sql"] = candidate
        except Exception as error:
            row["error_type"] = type(error).__name__
        row["model_only_sql_valid"] = row["model_only_sql_executed"] = row["model_only_result_match"] = False
        try:
            generated = generate(question,use_templates=False)
            row["model_only_sql_valid"] = True
            raw_model = run_sql(generated)
            row["model_only_sql_executed"] = True
            row["model_only_result_match"] = normalize(raw_model["rows"]) == normalize(expected["rows"])
        except Exception as error:
            row["model_only_error_type"] = type(error).__name__
    row["seconds"] = round(perf_counter()-started,4)
    return row


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-sql",action="store_true")
    args=parser.parse_args()
    questions=json.loads((ROOT/"evaluation"/"business_questions.json").read_text())
    results=[check(case,args.live_sql) for case in questions]
    summary={"questions":len(results)}
    for key in (
        "precision_at_5","recall_at_5","reciprocal_rank","hit","tools_correct",
        "abstained_by_evidence_gate","sql_valid","sql_executed","result_match","seconds",
        "model_only_sql_valid","model_only_sql_executed","model_only_result_match",
    ):
        values=[float(item[key]) for item in results if key in item]
        if values:
            summary[key]=statistics.mean(values)
            summary[key+"_cases"]=len(values)
    atomic_write_json(ROOT/"reports"/"assistant_evaluation.json",{"summary":summary,"cases":results})
    print(summary)
