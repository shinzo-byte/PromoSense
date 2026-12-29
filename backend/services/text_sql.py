"""Generate and strictly validate SELECT queries against aggregate MySQL views."""

import json
import re

import sqlglot
from sqlglot import exp

from backend.services.llm import complete
from src.database import mysql_engine


VIEWS = {
    "v_weekly_sales": "week_no, line_count, baskets, quantity_raw, recorded_sales, discounted_sales, estimated_customer_paid",
    "v_weekly_category_sales": "week_no, category, line_count, baskets, recorded_sales",
    "v_campaign_summary": "campaign, description, start_day, end_day, assigned_households, redemption_events",
}
FUNCTIONS = {"SUM", "AVG", "MIN", "MAX", "COUNT", "ROUND", "NULLIF", "COALESCE", "LOWER", "UPPER", "ABS"}


def validate_sql(value, row_limit=100):
    if len(value) > 5000:
        raise ValueError("Query exceeds the size limit")
    statements = sqlglot.parse(value, read="mysql")
    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise ValueError("Only one SELECT is allowed")
    query = statements[0]
    if query.find(exp.Subquery, exp.With, exp.Into, exp.Lock, exp.Union, exp.Command, exp.Join,
                  exp.Placeholder, exp.SessionParameter, exp.Parameter, exp.Var):
        raise ValueError("Nested queries, joins, output targets, locks and placeholders are disabled")
    tables = list(query.find_all(exp.Table))
    if len(tables) != 1 or any(table.name.lower() not in VIEWS or table.db or table.catalog for table in tables):
        raise ValueError("Use exactly one approved aggregate view")
    if any(not isinstance(function, (exp.If,)) and function.sql_name().upper() not in FUNCTIONS
           for function in query.find_all(exp.Func)):
        raise ValueError("Function is not allowed")
    approved = set(VIEWS[tables[0].name.lower()].split(", "))
    aliases = {projection.alias for projection in query.expressions if projection.alias}
    if any(column.name.lower() not in approved | aliases for column in query.find_all(exp.Column)):
        raise ValueError("Column is not approved")
    previous = query.args.get("limit")
    limit = row_limit
    if previous:
        amount = previous.expression
        if not isinstance(amount, exp.Literal) or not amount.is_int or int(amount.this) < 1:
            raise ValueError("Use a positive integer limit")
        limit = min(limit, int(amount.this))
    query = query.limit(limit, copy=False)
    return query.sql(dialect="mysql", comments=False)


def matching_template(question):
    normalized = " ".join(question.lower().split())
    number = re.search(r"\b(?:top|highest)\s+(\d{1,2}|five|ten)\b",normalized)
    limit = 10
    if number:
        token = number.group(1)
        limit = max(1,int(token)) if token.isdigit() else {"five":5,"ten":10}[token]
    if ("week" in normalized and ("highest" in normalized or "top" in normalized) and "sales" in normalized):
        return f"SELECT week_no, recorded_sales FROM v_weekly_sales ORDER BY recorded_sales DESC, week_no LIMIT {limit}"
    if ("campaign" in normalized and "redemption" in normalized and ("most" in normalized or "top" in normalized)):
        return f"SELECT campaign, redemption_events FROM v_campaign_summary ORDER BY redemption_events DESC, campaign LIMIT {limit}"
    if ("total" in normalized and "sales" in normalized and not re.search(
        r"\b(week|month|campaign|category|product|store|discount)\b",normalized
    )):
        return "SELECT SUM(recorded_sales) AS sales FROM v_weekly_sales"
    return None


def generate(question, *, use_templates=True):
    template = matching_template(question) if use_templates else None
    if template:
        return validate_sql(template)
    message = [
        {"role":"system","content":"Translate the retail question into one MySQL SELECT on one approved aggregate view. Use the literal view and column names supplied; do not qualify the view with a database name. Honor the requested count. Use relative dataset weeks. Return only JSON with a 'sql' string, empty if unsupported."},
        {"role":"user","content":json.dumps({"question":question,"views":VIEWS})},
    ]
    response = json.loads(complete(message, structured=True, max_tokens=230))
    if not isinstance(response.get("sql"), str) or not response["sql"].strip():
        raise ValueError("No supported query was generated")
    return validate_sql(response["sql"])


def run_sql(value, engine=None):
    safe = validate_sql(value)
    engine = engine or mysql_engine(read_only=True)
    with engine.connect() as connection:
        connection.exec_driver_sql("SET SESSION MAX_EXECUTION_TIME=9000")
        connection.exec_driver_sql("START TRANSACTION READ ONLY")
        result = connection.exec_driver_sql(safe)
        columns = list(result.keys())
        return {"sql": safe, "columns": columns, "rows": [dict(row) for row in result.mappings()]}
