"""Reads the owner's own trades and turns every file into the same plain list.

Known without questions: our own small table (time, market, action, amount,
price, fee), the trades export of Kraken, and the activity rows of Polymarket
saved as JSON. Any other file needs columns.json, where the agent writes down
which column is which, after asking the owner. Nothing is guessed.

Nothing here asks for a wallet, a key or a password, and nothing goes online.
"""
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from pathlib import Path

from read_export import ReportError, read_table

ACTIONS = ("buy", "sell", "settled")
OWN = {"time", "market", "action", "amount", "price"}
KRAKEN = {"txid", "ordertxid", "pair", "time", "type", "price", "cost", "fee", "vol"}
POLYMARKET = {"type", "side", "size", "price", "timestamp", "title", "outcome"}
FIELDS = {"time", "market", "action", "amount", "price", "total", "fee", "currency", "order", "outcome"}
SETTINGS = {"words", "ignore", "price_in_cents", "time_format"}
DOLLARS = {"USDC", "USDT", "USDC.E", "USD"}  # counted as dollars, and the page says so
QUOTES = ("USDT", "USDC", "USD", "EUR", "GBP", "CAD", "AUD", "CHF", "JPY")


@dataclass
class Fill:
    time: datetime          # with a time zone when the file names one
    market: str
    action: str             # buy, sell or settled
    amount: Fraction        # coins, shares or contracts
    price: Fraction         # for one of them
    fee: Fraction | None    # None when the file does not say
    currency: str = ""
    order: str = ""         # fills of one order are one purchase


class UnknownFile(ReportError):
    """The file can be read, but nobody has said yet what its columns mean."""


# ---------------------------------------------------------------- one cell

def number(text, where):
    """'1,234.5' -> 1234.5, exactly. Refuses what could be read two ways."""
    clean = re.sub(r"[\s$\u20ac\u00a3\u00a2%]", "", str(text)).replace("\u2212", "-")
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", clean) and not re.fullmatch(r"-?0,\d{3}", clean):
        if clean.count(",") == 1 and "." not in clean:
            raise ReportError(f"{where}: '{text}' can be read two ways. Write it like 1234.50.")
        clean = clean.replace(",", "")
    if not re.fullmatch(r"-?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d{1,3})?", clean):
        raise ReportError(f"{where}: '{text}' is not a number.")
    return Fraction(clean)


def moment(value, where, pattern=None):
    text = str(value).strip()
    try:
        if pattern:
            return datetime.strptime(text, pattern)
        if re.fullmatch(r"\d{10}(\.\d+)?|\d{13}|\d{16}", text):  # seconds, thousandths or millionths since 1970
            return datetime.fromtimestamp(int(text[:10]), timezone.utc)
        if re.match(r"\d{4}-\d\d-\d\d", text):
            text = re.sub(r"\s*(?:UTC|Z)$", "+00:00", text)
            text = re.sub(r"([.,]\d+)", "", text)            # parts of a second do not matter here
            text = re.sub(r"([+-]\d\d)(\d\d)$", r"\1:\2", text)
            return datetime.fromisoformat(text)
    except ValueError:
        pass
    raise ReportError(f"{where}: the time '{value}' cannot be read. Ask how the date is written and give 'time_format' in columns.json, "
                      f"such as %m/%d/%Y %H:%M.")


# --------------------------------------------------------------- the files

def own_table(rows, name):
    for n, row in rows:
        where, action = f"{name}, row {n}", row["action"].lower()
        if action not in ACTIONS:
            raise ReportError(f"{where}: the action '{row['action']}' must be buy, sell or settled.")
        yield Fill(moment(row["time"], where), row["market"], action, number(row["amount"], where), number(row["price"], where),
                   number(row["fee"], where) if row.get("fee") else None, row.get("currency", "").upper(), row.get("order", ""))


def kraken(rows, name, notes):
    """The columns are explained by Kraken: times are UTC, the fee is not inside the cost."""
    margin = 0
    for n, row in rows:
        where = f"{name}, row {n}"
        if row.get("margin") and number(row["margin"], where) or "closing" in row.get("misc", ""):
            margin += 1
            continue
        if row["type"].lower() not in ("buy", "sell"):
            raise ReportError(f"{where}: the type '{row['type']}' is neither buy nor sell.")
        pair = row["pair"].upper()
        quote = pair.rpartition("/")[2] if "/" in pair else next((q for q in QUOTES if pair.endswith(q)), "")
        yield Fill(moment(row["time"], where).replace(tzinfo=timezone.utc), pair, row["type"].lower(), number(row["vol"], where),
                   number(row["price"], where), number(row["fee"], where) if row["fee"] else None, quote or "?", row["ordertxid"])
    if margin:
        notes.append(f"{margin} margin trades are in the file. They are not counted: borrowed money needs another way of counting.")


def polymarket(rows, name, notes):
    """Rows of the public activity feed. It has no fees in it and says nothing when a market ends at zero."""
    other = {}
    for n, row in enumerate(rows, 1):
        where = f"{name}, entry {n}"
        if row.get("type") != "TRADE" or row.get("is_combo"):
            kind = "COMBO" if row.get("is_combo") else str(row.get("type"))
            other[kind] = other.get(kind, 0) + 1
            continue
        if str(row["side"]).upper() not in ("BUY", "SELL"):
            raise ReportError(f"{where}: the side '{row['side']}' is neither BUY nor SELL.")
        yield Fill(moment(row["timestamp"], where), f"{row['title']} ({row['outcome']})", str(row["side"]).lower(),
                   number(row["size"], where), number(row["price"], where), None, "USD", str(row.get("transaction_hash") or ""))
    if other:
        listed = ", ".join(f"{count} {kind}" for kind, count in sorted(other.items()))
        notes.append(f"Entries that are not plain trades were left out: {listed}. Ask how those markets ended and give it with --ended.")


def mapped(rows, name, columns):
    """A file the agent explained in columns.json."""
    if unknown := set(columns) - FIELDS - SETTINGS:
        raise ReportError(f"columns.json: '{sorted(unknown)[0]}' is not known. Possible: {', '.join(sorted(FIELDS | SETTINGS))}.")
    missing = [f for f in ("time", "market", "action", "amount") if f not in columns]
    if missing or not {"price", "total"} & set(columns):
        raise ReportError(f"columns.json: say which column holds {', '.join(missing) or 'the price or the total'}.")
    names = {field: str(columns[field]).strip().lower() for field in FIELDS & set(columns)}
    for field, column in names.items():
        if column not in rows[0][1]:
            raise ReportError(f"columns.json: {name} has no column '{columns[field]}' for {field}.")
    words = {}
    for action, listed in (columns.get("words") or {a: [a] for a in ACTIONS}).items():
        if action not in ACTIONS:
            raise ReportError(f"columns.json: 'words' explains buy, sell and settled, not '{action}'.")
        words |= {str(word).strip().lower(): action for word in ([listed] if isinstance(listed, str) else listed)}
    ignored = {str(word).strip().lower() for word in columns.get("ignore", [])}
    for n, row in rows:
        where, said = f"{name}, row {n}", row[names["action"]].lower()
        if said in ignored:
            continue
        if said not in words:
            raise ReportError(f"{where}: nobody explained '{row[names['action']]}'. Ask the owner, then add it to 'words' or to 'ignore' in columns.json.")
        amount = abs(number(row[names["amount"]], where))
        if "price" in names:
            price = number(row[names["price"]], where) / (100 if columns.get("price_in_cents") else 1)
        elif amount:
            price = abs(number(row[names["total"]], where)) / amount
        else:
            price = Fraction(0)
        fee = abs(number(row[names["fee"]], where)) if names.get("fee") and row[names["fee"]] else None
        market = row[names["market"]] + (f" ({row[names['outcome']]})" if names.get("outcome") and row[names["outcome"]] else "")
        yield Fill(moment(row[names["time"]], where, columns.get("time_format")), market, words[said], amount, price, fee,
                   row[names["currency"]].upper() if "currency" in names else "", row[names["order"]] if "order" in names else "")


def explain(rows, name, spelling):
    """What the agent shows the owner when it has to ask."""
    lines = []
    for column in rows[0][1]:
        values = [row[column] for _, row in rows if row[column]]
        kinds = sorted(set(values))
        if any("@" in value for value in values[:50]):
            continue
        if any(re.search(r"[0-9A-Za-z]{30,}", value) for value in values[:50]):
            lines.append(f"  {spelling[column]}: long codes, such as an address. Not shown")
            continue
        lines.append(f"  {spelling[column]}: " + (", ".join(kinds) if len(kinds) <= 6 else f"for example {values[0]}"))
    return UnknownFile(f"I do not know the file {name}. Its columns:\n" + "\n".join(lines) + "\nAsk the owner which column is the time, the market, "
                       "buy or sell, the amount, the price and the fee, and in which time zone the times are. Do not guess. Write the answers "
                       "into columns.json as shown in references/trades.md and run this again with --columns.")


def read_file(path, columns, notes):
    path = Path(path)
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            raise ReportError(f"File not found: {path}") from None
        except (json.JSONDecodeError, UnicodeDecodeError) as problem:
            raise ReportError(f"{path.name} is not valid JSON: {problem}") from None
        rows = data if isinstance(data, list) else next((v for v in data.values() if isinstance(v, list)), []) if isinstance(data, dict) else []
        trades = [row for row in rows if isinstance(row, dict) and row.get("type") == "TRADE"]
        if not trades or not all(POLYMARKET <= set(row) for row in trades):
            raise ReportError(f"{path.name}: only the activity rows of Polymarket can be read from JSON. Export a CSV instead.")
        return list(polymarket(rows, path.name, notes))
    spelling = {}
    rows = read_table(path, spelling)
    header = set(rows[0][1])
    mine = columns.get(path.name, columns if "time" in columns else None) if columns else None
    if mine:
        return list(mapped(rows, path.name, mine))
    if KRAKEN <= header:
        return list(kraken(rows, path.name, notes))
    if OWN <= header:
        return list(own_table(rows, path.name))
    raise explain(rows, path.name, spelling)


# ------------------------------------------------------------ all together

def read_trades(paths, columns=None, currency=None):
    """Returns (fills in order, currency, notes)."""
    notes, fills = [], []
    for path in paths:
        part = read_file(path, columns, notes)
        if len(part) > 1 and _clock(part[0].time) > _clock(part[-1].time):  # newest first
            part.reverse()
        fills += part
    if not fills:
        raise ReportError("There are no trades in the file.")
    zones = {fill.time.tzinfo is None for fill in fills}
    if len(zones) > 1:
        raise ReportError("Some times have a time zone and some do not. Ask the owner which zone the others are in.")
    for fill in fills:
        if not fill.market.strip():
            raise ReportError(f"A trade on {fill.time:%Y-%m-%d %H:%M} has no market.")
        if fill.amount <= 0 or fill.price < 0:
            raise ReportError(f"A trade in {fill.market} on {fill.time:%Y-%m-%d %H:%M} has an amount or a price that makes no sense.")
    stable = {fill.currency for fill in fills} & (DOLLARS - {"USD"})
    if stable:
        notes.append(f"One {' and one '.join(sorted(stable))} is counted as one dollar.")
    for fill in fills:
        fill.currency = "USD" if fill.currency in DOLLARS else fill.currency
    named = [fill.currency for fill in fills if fill.currency and fill.currency != "?"]
    wanted = (currency or (max(sorted(set(named)), key=named.count) if named else "USD")).upper()
    kept = [fill for fill in fills if fill.currency in (wanted, "")]
    if len(kept) < len(fills):
        others = sorted({fill.currency if fill.currency != "?" else "another coin" for fill in fills} - {wanted, ""})
        notes.append(f"{len(fills) - len(kept)} trades paid in {', '.join(others)} were left out. Different currencies are never added together.")
    if not kept:
        raise ReportError(f"There are no trades in {wanted}.")
    if not named and not currency:
        notes.append("The file does not name its currency. Dollars were assumed. If that is wrong, use --currency.")
    kept.sort(key=lambda fill: _clock(fill.time))
    return kept, wanted, notes


def _clock(time):
    return time if time.tzinfo is None else time.astimezone(timezone.utc).replace(tzinfo=None)


def one_purchase_each(fills):
    """Pieces of one order become one purchase: the same order number, or the very same second."""
    joined = []
    last = {}
    for fill in fills:
        before = last.get((fill.market, fill.action))
        same = before and (fill.order == before.order if fill.order or before.order else fill.time == before.time)
        if same and _clock(fill.time) - _clock(before.time) < timedelta(days=1):
            total = before.amount + fill.amount
            before.price = (before.price * before.amount + fill.price * fill.amount) / total
            before.fee = None if before.fee is None or fill.fee is None else before.fee + fill.fee
            before.amount = total
            continue
        copy = Fill(**vars(fill))
        joined.append(copy)
        last[(fill.market, fill.action)] = copy
    return joined
