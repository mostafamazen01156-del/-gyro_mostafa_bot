"""Safe Python ports of selected Altify calculator utilities.

Upstream: https://github.com/Altify-Developing/Altify-Developing-Main
The original website calculator is adapted here with input validation and
standard right-triangle formulas. No network calls or external credentials.
"""
from __future__ import annotations

import math

YOUTUBE_RATES = {
    "online": ("Make Money Online", 0.01385),
    "finance": ("Finance", 0.01235),
    "other": ("Other", 0.00755),
    "cooking": ("Cooking", 0.00720),
    "tech": ("Tech", 0.00650),
}


def _positive_number(value: str | int | float, field: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field} لازم يكون رقم صحيح.") from None
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{field} لازم يكون أكبر من صفر.")
    return number


def triangle_results(opposite: str | float, hypotenuse: str | float,
                     adjacent: str | float) -> dict[str, float]:
    """Calculate sin, cos and tan from the three sides of a right triangle."""
    o = _positive_number(opposite, "Opposite")
    h = _positive_number(hypotenuse, "Hypotenuse")
    a = _positive_number(adjacent, "Adjacent")
    tolerance = max(h, o, a) * 1e-9
    if h + tolerance < max(o, a):
        raise ValueError("Hypotenuse لازم يكون أطول ضلع.")
    if abs((o * o + a * a) - h * h) > max(h * h, 1.0) * 1e-4:
        raise ValueError("الأضلاع لازم تحقق قاعدة فيثاغورس.")
    return {"sin": o / h, "cos": a / h, "tan": o / a}


def youtube_estimate(views: str | int | float, target_money: str | int | float,
                     category: str = "other") -> dict[str, float | str]:
    """Estimate revenue and required views using the upstream category rates."""
    v = _positive_number(views, "Views")
    money = _positive_number(target_money, "Money")
    key = (category or "other").strip().lower()
    if key not in YOUTUBE_RATES:
        raise ValueError("الفئة غير معروفة. اختار: online, finance, other, cooking, tech.")
    label, rate = YOUTUBE_RATES[key]
    return {
        "category": label,
        "rate": rate,
        "estimated_revenue": v * rate,
        "views_needed": money / rate,
    }
