"""Transparent, user-supplied promotion scenarios."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Scenario:
    expected_units_without_promo: float
    regular_price: float
    unit_cost: float
    elasticity: float
    campaign_cost: float
    budget: float
    max_supported_discount: float

    def __post_init__(self):
        if not all(isfinite(value) for value in self.__dict__.values()):
            raise ValueError("Simulation inputs must be finite")
        if self.expected_units_without_promo <= 0 or self.regular_price <= 0:
            raise ValueError("Expected demand and regular price must be positive")
        if min(self.unit_cost, self.campaign_cost, self.budget) < 0 or self.elasticity > 0:
            raise ValueError("Use nonnegative costs and budget, and a nonpositive assumed elasticity")
        if not 0 <= self.max_supported_discount <= .30:
            raise ValueError("Supported discount must be between 0% and 30%")


def simulate(inputs):
    baseline = inputs.expected_units_without_promo * (inputs.regular_price - inputs.unit_cost)
    rows = []
    for discount in (0,.05,.10,.15,.20,.25,.30):
        price = inputs.regular_price * (1-discount)
        units = inputs.expected_units_without_promo * (price / inputs.regular_price) ** inputs.elasticity
        expense = inputs.campaign_cost if discount else 0
        investment = expense + (inputs.regular_price - price)*units
        revenue = price*units
        profit = (price - inputs.unit_cost)*units-expense
        increment = profit-baseline
        rows.append({
            "discount": discount, "expected_units": units, "revenue": revenue, "profit": profit,
            "incremental_profit": increment, "promo_investment": investment,
            "roi": increment/investment if investment else None,
            "break_even_units": (baseline+expense)/(price-inputs.unit_cost) if price>inputs.unit_cost else None,
            "within_budget": investment <= inputs.budget,
            "within_supported_range": discount <= inputs.max_supported_discount,
        })
    feasible = [row for row in rows if row["within_budget"] and row["within_supported_range"]]
    best = max(feasible, key=lambda row: row["profit"], default=None)
    return {"simulation": True, "assumptions": dict(inputs.__dict__), "scenarios": rows,
            "best_under_assumptions": best, "historical_roi": None}
