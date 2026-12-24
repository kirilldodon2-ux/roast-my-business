"""Counts the shop. Run with --help to see every option.

    python3 count.py orders_export.csv products_export.csv --shop "My Shop" --out roast

Writes two files into the folder: facts.json, what the demon may joke about,
and mercy.html, the calm page. Prints the facts, so nobody has to open the JSON.
"""
import argparse
import json
import sys
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from earnings import Costs, work_out
from facts import make_facts
from mercy import build
from read_export import DECIMALS, ReportError, money, read_orders, read_products


def options():
    parser = argparse.ArgumentParser(description="Turns a Shopify orders export into facts the demon can use.")
    parser.add_argument("orders", help="orders export (CSV)")
    parser.add_argument("products", nargs="?", help="products export (CSV) or a small CSV with SKU and Cost")
    parser.add_argument("--shop", default="The shop", help="name printed at the top")
    parser.add_argument("--out", default="roast", help="folder for the results")
    parser.add_argument("--currency", help="count orders in this currency (default: the most common one)")
    parser.add_argument("--from", dest="start", type=date.fromisoformat, help="first day, 2026-09-01")
    parser.add_argument("--to", dest="end", type=date.fromisoformat, help="last day, 2026-11-30")
    parser.add_argument("--stock-date", type=date.fromisoformat, help="day the products file was exported, 2026-12-01")
    parser.add_argument("--postage", help="what posting all orders cost you")
    parser.add_argument("--postage-per-order", help="or: what posting one order costs you")
    parser.add_argument("--fees", help="all payment fees for the period")
    parser.add_argument("--fee-rate", help="or: the rate, such as 2.9+0.30")
    parser.add_argument("--ads", help="what you spent on ads")
    parser.add_argument("--other", action="append", default=[], metavar="NAME=AMOUNT", help="any other cost; can be repeated")
    parser.add_argument("--refunded-goods-resold", action="store_true", help="refunded goods go back on the shelf")
    return parser


def read_costs(args, currency):
    decimals = DECIMALS.get(currency, 2)

    def amount(text, name):
        return None if text is None else money(text, decimals, name)

    costs = Costs(postage_total=amount(args.postage, "--postage"), ads=amount(args.ads, "--ads"),
                  postage_per_order=amount(args.postage_per_order, "--postage-per-order"),
                  fees_total=amount(args.fees, "--fees"), refunded_goods_resold=args.refunded_goods_resold)
    if args.fee_rate:
        percent, _, fixed = args.fee_rate.replace("%", "").partition("+")
        try:
            costs.fee_percent = Decimal(percent.strip())
        except InvalidOperation:
            raise ReportError(f"--fee-rate: '{args.fee_rate}' should look like 2.9+0.30.") from None
        costs.fee_fixed = amount(fixed, "--fee-rate") or 0
    for text in args.other:
        name, sign, value = text.rpartition("=")
        if not sign:
            raise ReportError(f"--other: '{text}' should look like Packaging=610.")
        costs.other.append((name.strip(), amount(value, "--other")))
    return costs


def show(facts, folder):
    print(f"{facts['shop']}, {facts['period']}\n")
    for finding in [facts["basics"]] + facts["findings"]:
        print(f"[{finding['id']}] {finding['about']}" + (f" (about {finding['at_stake']} at stake)" if finding["id"] not in ("basics", "right", "loyal") else ""))
        for sentence in finding["say"]:
            print(f"  {sentence}")
        if finding["shown"]:
            print(f"  Shows: {finding['shown']} -> really: {finding['true']}\n  Ask about: {finding['ask_about']}")
        print()
    for note in facts["notes"]:
        print(f"Note about the file: {note}")
    print(f"Written: {folder / 'facts.json'} and {folder / 'mercy.html'}")


def main(argv=None):
    args = options().parse_args(argv)
    try:
        orders, notes = read_orders(args.orders)
        real = [o.currency for o in orders if not o.test] or [o.currency for o in orders]
        currency = (args.currency or max(sorted(set(real)), key=real.count)).upper()
        items = read_products(args.products, currency) if args.products else []
        result = work_out(orders, items, read_costs(args, currency), currency, args.start, args.end, args.stock_date)
        folder = Path(args.out)
        folder.mkdir(parents=True, exist_ok=True)
        facts = make_facts(result, args.shop, notes)
        (folder / "facts.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        (folder / "mercy.html").write_text(build(result, args.shop, notes), encoding="utf-8")
    except ReportError as problem:
        print(f"Stopped: {problem}", file=sys.stderr)
        return 1
    show(facts, folder)
    return 0


if __name__ == "__main__":
    sys.exit(main())
