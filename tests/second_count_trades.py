"""Counts the trades a second time, in another way, to check the first count.

It shares no code with the skill. The purchases of a market are laid end to end
on a line, the sales on a second line under it. Where a piece of one lies over a
piece of the other, they belong together. No list is walked and nothing is "left".
"""
import csv
from collections import defaultdict
from datetime import datetime
from fractions import Fraction as F


def cent(value):
    whole = int(abs(value) * 100 + F(1, 2))
    return -whole if value < 0 else whole


def second_count(path):
    """Returns {'net', 'fees', 'bought', 'back', 'won', 'lost', 'nights', 'cash', 'trades', 'hours'}; every purchase in the file must be closed."""
    with open(path, newline="", encoding="utf-8") as handle:
        rows = sorted(csv.DictReader(handle), key=lambda row: row["time"])
    lines, cash = defaultdict(lambda: {"in": [], "out": []}), F(0)
    for row in rows:
        side = lines[row["market"]]["in" if row["action"] == "buy" else "out"]
        begin = side[-1][1] if side else F(0)
        amount, price, fee = F(row["amount"]), F(row["price"]), F(row["fee"] or 0)
        side.append((begin, begin + amount, price, fee, datetime.fromisoformat(row["time"])))
        cash += (-1 if row["action"] == "buy" else 1) * amount * price - fee
    trades = []
    for market, line in lines.items():
        for a, b, price, fee, opened in line["in"]:
            pieces = [(min(b, d) - max(a, c), out, cost, (d - c), closed) for c, d, out, cost, closed in line["out"] if min(b, d) > max(a, c)]
            assert sum(piece[0] for piece in pieces) == b - a, f"{market} is not closed"
            back = sum(size * out for size, out, _, _, _ in pieces)
            costs = fee + sum(cost * size / whole for size, _, cost, whole, _ in pieces)
            seconds = sum(size * F((closed - opened).total_seconds()) for size, _, _, _, closed in pieces) / (b - a)
            trades.append({"market": market, "opened": opened, "hours": float(seconds / 3600), "bought": cent((b - a) * price), "fees": cent(costs), "back": back,
                           "net": cent(back - (b - a) * price - costs)})
    return {"trades": trades, "cash": cash, "net": sum(t["net"] for t in trades), "fees": sum(t["fees"] for t in trades), "bought": sum(t["bought"] for t in trades),
            "won": sum(t["net"] > 0 for t in trades), "lost": sum(t["net"] <= 0 for t in trades),
            "nights": sum(t["net"] for t in trades if t["opened"].hour < 5), "hours": [t["hours"] for t in trades]}
