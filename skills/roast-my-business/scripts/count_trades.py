"""Counts the owner's own trades. Run with --help to see every option.

    python3 count_trades.py trades.csv --name "Captain Conviction" --out roast

Writes two files into the folder: facts.json, what the demon may joke about,
and mercy.html, the calm page. Prints the facts, so nobody has to open the JSON.
Works with files only: it goes nowhere online and wants no wallet, key or password.
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

from count import show
from read_export import DECIMALS, ReportError
from read_trades import number, read_trades
from trade_facts import make_facts
from trade_mercy import build
from trade_results import work_out


def options():
    parser = argparse.ArgumentParser(description="Turns a file of the owner's own trades into facts the demon can use.")
    parser.add_argument("files", nargs="+", help="trades as CSV, several files are fine")
    parser.add_argument("--name", default="The trader", help="name printed at the top")
    parser.add_argument("--out", default="roast", help="folder for the results")
    parser.add_argument("--columns", help="columns.json: which column is which, after asking the owner")
    parser.add_argument("--currency", help="count trades paid in this currency (default: the most common one)")
    parser.add_argument("--zone", help="the owner's time zone, such as Europe/Berlin. Times without a zone are then read as UTC")
    parser.add_argument("--from", dest="start", type=date.fromisoformat, help="first day the file covers, if it is before the first trade")
    parser.add_argument("--to", dest="end", type=date.fromisoformat, help="last day the file covers, if it is after the last trade")
    parser.add_argument("--ended", action="append", default=[], metavar="MARKET=PRICE",
                        help="a market that has ended and is still open in the file: 0 for lost, 1 for won. Can be repeated")
    return parser


def main(argv=None):
    args = options().parse_args(argv)
    try:
        columns = None
        if args.columns:
            try:
                columns = json.loads(Path(args.columns).read_text(encoding="utf-8-sig"))
            except FileNotFoundError:
                raise ReportError(f"File not found: {args.columns}") from None
            except json.JSONDecodeError as problem:
                raise ReportError(f"{args.columns} is not valid JSON: {problem}") from None
        zone = None
        if args.zone:
            from zoneinfo import ZoneInfo
            try:
                zone = ZoneInfo(args.zone)
            except Exception:
                raise ReportError(f"--zone: the time zone '{args.zone}' is not known on this computer. Write it like Europe/Berlin.") from None
        ended = {}
        for text in args.ended:
            market, sign, price = text.rpartition("=")
            if not sign:
                raise ReportError(f"--ended: '{text}' should look like \"Will it rain? (Yes)=0\".")
            ended[market] = number(price, "--ended")
            if not 0 <= ended[market] <= 1:
                raise ReportError("--ended: a market ends between 0 and 1.")
        fills, currency, notes = read_trades(args.files, columns, args.currency)
        result = work_out(fills, currency, DECIMALS.get(currency, 2), zone, args.start, args.end, ended)
        folder = Path(args.out)
        folder.mkdir(parents=True, exist_ok=True)
        facts = make_facts(result, args.name, notes)
        (folder / "facts.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        (folder / "mercy.html").write_text(build(result, args.name, notes), encoding="utf-8")
    except ReportError as problem:
        print(f"Stopped: {problem}", file=sys.stderr)
        return 1
    show(facts, folder)
    if result["open"]:
        print("Still open in the file. Ask the owner which of these have ended, then count again with --ended \"MARKET=0\":")
        for market in dict.fromkeys(market for market, _, _ in result["open"]):
            print(f"  {market}")
    if facts["care"]:
        print("CARE: the losses are large. Before any joke ask plainly whether this is money the owner can live without. roast.py waits for that answer.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
