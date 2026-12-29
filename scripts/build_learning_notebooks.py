#!/usr/bin/env python3
"""Create the Phase 4–24 result notebooks from runnable analysis artifacts."""

from pathlib import Path
from textwrap import dedent

import nbformat as nb
import yaml

import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from src.optimization import Scenario, simulate
from src.utils import atomic_write_json


NOTEBOOKS = [
    ("03_exploratory_data_analysis", "Exploratory data analysis",
     "Find where recorded retail activity is concentrated and check the relative study time coverage.",
     "Use line-grain transactions to count distinct baskets. A monthly chart would require calendar dates. High basket line counts are retained, and the distribution chart limits the plotted tail for readability.",
     ["weekly_sales.csv","category_sales.csv","weekly_cohort_retention.csv"], ["weekly_sales","category_sales","cohort_retention"]),
    ("04_customer_segmentation","Customer segmentation",
     "Group households with similar observed behavior for targeted marketing tests.",
     "Recency counts days since the last basket. Frequency counts distinct baskets. Monetary value sums receipts. StandardScaler gives each feature comparable scale before distance-based clustering. Compare K-means silhouette, hierarchical clustering, and DBSCAN. DBSCAN labels can include noise.",
     ["segmentation_comparison.csv","segmentation_profiles.csv"], ["customer_correlation"]),
    ("05_promotion_effectiveness","Promotion effectiveness and statistics",
     "Compare campaign-window daily sales with nearby pre- and post-periods for the same assigned households and mapped products.",
     "A lift of 0.2 means observed daily receipts were 20% above the pre-period average. A paired t-test operates on household differences. A bootstrap resamples households to measure descriptive uncertainty. Positive lift can coexist with a post-period drop. The comparison assumes no causal counterfactual.",
     ["promotion_windows.csv","retail_statistical_checks.json"], []),
    ("06_stockpiling_analysis","Customer stockpiling",
     "Measure evidence of unusually large purchases and longer subsequent gaps.",
     "A quantity ratio of 1.5 means a purchase is 50% larger than the household's prior mean for that product. A gap ratio of 1.5 means the next interval is 50% longer than its prior mean. Raising the threshold changes precision of the behavior screen and the number reviewed. This excludes right-censored gaps.",
     ["stockpiling_sensitivity.csv","retail_statistical_checks.json"], ["stockpiling_scatter"]),
    ("07_product_cannibalization","Product switching and affinity",
     "Identify observed product and manufacturer transitions and form substitution hypotheses.",
     "The analysis keeps one primary product per household–category purchase-day. An association rule's support is the share of baskets containing both products, confidence is the conditional share, and lift divides confidence by the consequent's prevalence. Cross-price coefficients are observational. Neither switching nor co-occurrence identifies causal portfolio loss.",
     ["switching_by_category.csv","portfolio_pair_screen.csv","basket_rules_apriori.csv","basket_rules_fpgrowth.csv"], ["switching_matrix"]),
    ("08_feature_engineering","Point-in-time features",
     "Prepare only information available at the intended prediction time.",
     "Shift weekly features before rolling them. For example, week 25's four-week rolling mean uses weeks 21–24. Purge earlier partitions whose labels extend past the next prediction boundary. Fit scaling and imputation on training inputs.",
     ["model_evaluation.json","rolling_model_cross_validation.json"], []),
    ("09_machine_learning","Machine learning and evaluation",
     "Compare models on four time-separated tasks and preserve deployed preprocessing.",
     "Logistic regression is an interpretable probability baseline. Trees capture nonlinear splits. Ensembles fit richer interactions. Class weights matter for rare outcomes, and test PR-AUC and Brier answer different questions. For regression, MAE is the average absolute error in the output's units. WAPE divides total absolute error by total actual magnitude.",
     ["model_evaluation.json","forecast_vs_actual.csv","rolling_model_cross_validation.json"], []),
    ("10_deep_learning","PyTorch experiments",
     "Train a dense campaign-redemption model, recurrent return models, and product embeddings from real retail data.",
     "The ANN learns weights and biases using BCE with logits and Adam. Dropout regularizes activations. LSTM and GRU accept tensors shaped [batch, visits, features] and use gates to carry sequence context. Training saves the best validation state and logs loss. A product embedding stores 32 learned dimensions and uses cosine similarity for neighbors.",
     ["deep_learning_evaluation.json"], []),
    ("11_model_explainability","SHAP explanations",
     "Inspect how a fitted redemption forest uses its inputs and how one score is assembled.",
     "SHAP distributes the difference between a prediction and an expected model output across inputs. Average absolute contributions describe typical feature impact. Signed contributions explain the model score at a single reference example.",
     ["shap_summary.json"], ["redemption_shap_global","redemption_shap_dependence","redemption_shap_example"]),
    ("12_marketing_optimization","Promotion simulation",
     "Compare candidate discounts given documented financial and demand assumptions.",
     "Profit is scenario revenue less assumed unit and campaign costs. Incremental profit subtracts the no-promotion scenario. Break-even volume is the quantity required to match baseline profit. The example input values are illustrative because historical unit cost and campaign spend are unavailable.",
     ["discount_simulation_example.json"], []),
    ("13_rag_implementation","FAISS retrieval",
     "Retrieve approved dataset interpretation and model evidence using MiniLM embeddings.",
     "An embedding describes text as a numeric vector. With normalized embeddings, inner product is cosine similarity. Overlapping chunks preserve context at boundaries. Recall@5 measures how much expected evidence the first five results recover. A high result similarity score does not guarantee a supported answer.",
     ["assistant_evaluation.json","retrieval_chunk_comparison.json"], []),
    ("14_llm_integration","LLM, text-to-SQL and tool evaluation",
     "Convert supported questions into read-only aggregate SQL and inspect the agent's planned tools.",
     "Ollama or Gemini returns structured output. Treat generated SQL as untrusted. SQLGlot checks the statement against an allowlist, and a read-only MySQL account limits database access. Bounded tools return precomputed numerical evidence and source excerpts.",
     ["assistant_evaluation.json","mysql_load_summary.json"], []),
    ("15_business_recommendations","Executive recommendations",
     "Review findings, limits, and the additional evidence needed for decisions.",
     "Prioritize campaigns with an observed follow-up decline for controlled repeat testing. Use manufacturer-switch observations to identify product pairs for review. Before allocating real budget, collect unit cost, campaign expenses, and verified treatment exposure.",
     ["business_report.md","model_comparison.md"], []),
]


def read_code(sources, figures):
    body=dedent("""
        from pathlib import Path
        import json
        import pandas as pd
        from IPython.display import Image, Markdown, display

        parents = [Path.cwd(), *Path.cwd().parents, Path("/content/PromoSense")]
        root = next(p for p in parents if (p / "reports" / "analytics_overview.json").exists())
    """)
    body+=f"\nsources = {sources!r}\nfigures = {figures!r}\n"
    body+=dedent("""
        for name in sources:
            path = root / "reports" / name
            display(Markdown(f"### {name.replace('_', ' ')}"))
            if path.suffix == ".csv":
                table = pd.read_csv(path)
                print(f"{len(table):,} result rows")
                display(table.head(8))
            elif path.suffix == ".md":
                display(Markdown(path.read_text()))
            else:
                results = json.loads(path.read_text())
                if "summary" in results:
                    display(pd.Series(results["summary"]).to_frame("result"))
                elif "scenarios" in results:
                    display(pd.DataFrame(results["scenarios"]))
                else:
                    for key, value in results.items():
                        if isinstance(value, dict) and "comparison" in value:
                            display(Markdown(f"**{key} · {value['selected']}**"))
                            display(pd.DataFrame([{"model": item["model"], **item["test"]}
                                                  for item in value["comparison"]]))
                        elif isinstance(value, dict) and "test" in value:
                            display(pd.Series(value["test"], name=key).to_frame())
                        else:
                            print(key, str(value)[:620])
        for figure in figures:
            display(Image(filename=str(root / "reports" / "figures" / f"{figure}.png"), width=620))
    """)
    return body.strip()


if __name__ == "__main__":
    config=yaml.safe_load((ROOT/"configs"/"financial_assumptions.yaml").read_text())
    atomic_write_json(ROOT/"reports"/"discount_simulation_example.json",simulate(Scenario(**config["simulation_example"])))
    for stem,title,business,method,sources,figures in NOTEBOOKS:
        filename=stem+".ipynb"
        colab=f"https://colab.research.google.com/github/shinzo-byte/PromoSense/blob/main/notebooks/{filename}"
        markdown=f"# PromoSense · {title}\n\n[Open in Colab]({colab})\n\n{business}\n\n## Method\n\n{method}\n\n## Inputs and outputs\n\nRun the related pipeline command in the repository README to recreate the input reports. This notebook opens the measured, aggregate outputs and links the interpretation to those values. In a fresh Colab session, clone the repository before running the cells."
        book=nb.v4.new_notebook(metadata={"kernelspec":{"name":"python3","display_name":"Python 3","language":"python"}},
            cells=[nb.v4.new_markdown_cell(markdown),nb.v4.new_code_cell(read_code(sources,figures))])
        nb.write(book,ROOT/"notebooks"/filename)
