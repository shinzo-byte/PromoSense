#!/usr/bin/env python3
"""Compare two chunk settings against identical labeled retrieval cases."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from rag.index import build_index,retrieve
from src.utils import atomic_write_json


if __name__=="__main__":
    cases=[case for case in json.loads((ROOT/"evaluation"/"business_questions.json").read_text()) if case["kind"]=="retrieval"]
    comparison=[]
    for size,overlap in ((110,24),(70,14)):
        with TemporaryDirectory(prefix="promosense-retrieval-") as location:
            path=Path(location)
            documents=build_index(path,size=size,overlap=overlap)
            scores=[]
            started=perf_counter()
            for case in cases:
                retrieved=retrieve(case["question"],k=5,path=path)
                rank=next((i for i,hit in enumerate(retrieved,1) if hit["source"]==case["expected_source"] and
                           hit["section"].casefold().startswith(case["expected_section"].casefold())),0)
                scores.append(1/rank if rank else 0)
            comparison.append({"chunk_words":size,"overlap_words":overlap,"indexed_chunks":documents,
                               "questions":len(scores),"hit_at_5":sum(score>0 for score in scores)/len(scores),
                               "mrr":sum(scores)/len(scores),"mean_seconds":(perf_counter()-started)/len(cases)})
    atomic_write_json(ROOT/"reports"/"retrieval_chunk_comparison.json",{"settings":comparison})
