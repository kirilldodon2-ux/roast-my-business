"""Counts the shop a second time, in another way, to check the first count.

It shares no code with the skill. It never looks at single products: it goes
from the money that was paid down to what is left, with exact fractions.
"""
import csv
from collections import defaultdict
from fractions import Fraction as F


def cents(value):
    """Half a cent goes up."""
    return (2 * value.numerator + value.denominator) // (2 * value.denominator)


def number(text):
    return F(text.strip() or "0")


def second_count(orders_path, costs, rate, fixed, postage_each, shared, gift="no such thing"):
    """Returns (money in, tax kept, earned, refunds that had to be spread), in cents."""
    with open(orders_path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    orders = defaultdict(list)
    for row in rows:
        orders[row["Name"]].append(row)

    money_in = tax_kept = earned = F(0)
    spread = 0
    for lines in orders.values():
        head = next(row for row in lines if row["Total"])
        if "ogus" in head["Payment Method"] or head["Financial Status"] not in ("paid", "refunded", "partially_refunded"):
            continue
        total, tax, back = (number(head[key]) * 100 for key in ("Total", "Taxes", "Refunded Amount"))
        fee = cents(total * rate / 100) + fixed if total else 0
        if head["Cancelled at"]:
            earned -= fee
            continue
        subtotal, shipping = number(head["Subtotal"]) * 100, number(head["Shipping"]) * 100
        inside = tax and subtotal + shipping == total
        taxable = subtotal + (shipping if inside else 0)
        full = sum(number(row["Lineitem price"]) * 100 * int(row["Lineitem quantity"]) for row in lines)

        # How much of the refund was tax?
        if back == total:
            tax_back = tax
        elif back:
            options = set()
            for i, row in enumerate(lines):
                worth = number(row["Lineitem price"]) * 100 * subtotal / full if full else 0
                for units in range(1, int(row["Lineitem quantity"]) + 1):
                    part = tax * worth * units / taxable if taxable else 0
                    if inside and abs(worth * units - back) <= F(3, 2):
                        options.add((i, part))
                    elif not inside and abs(worth * units + part - back) <= F(3, 2):
                        options.add((i, part))
                    elif not inside and abs(worth * units - back) <= F(3, 2):
                        options.add((i, F(0)))
            if len({i for i, _ in options}) == 1:
                tax_back = max(part for _, part in options)
            else:
                tax_back = back * tax / total
                spread += 1
        else:
            tax_back = F(0)
        held = sum(number(row["Lineitem price"]) * 100 * int(row["Lineitem quantity"]) for row in lines if row["Lineitem sku"] == gift)
        kept = total - held - back - (tax - cents(F(tax_back)))
        money_in += kept
        tax_kept += tax - cents(F(tax_back))
        goods = sum(cents(number(costs.get(row["Lineitem sku"]) or "0") * 100) * int(row["Lineitem quantity"]) for row in lines)
        earned += kept - goods - fee - postage_each
    return int(money_in), int(tax_kept), int(earned) - shared, spread
