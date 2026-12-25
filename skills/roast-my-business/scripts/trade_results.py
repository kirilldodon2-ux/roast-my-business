"""Counts the trades. One trade is one purchase, followed until all of it is sold or the market has ended.

What was bought first is sold first. Fees of both sides are taken off. Every
trade is rounded to the cent once, and all totals are sums of those trades,
so the lines on the page add up. No opinion and no forecast lives here.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from fractions import Fraction
from statistics import median

from read_export import ReportError
from read_trades import one_purchase_each

DUST = Fraction(1, 100)     # a rest below one hundredth of a purchase is a rounding leftover, not a position


@dataclass
class Trade:
    market: str
    opened: datetime
    hours: float | None      # None when nobody knows when the market ended
    amount: Fraction
    price_in: Fraction
    price_out: Fraction
    settled: bool            # the market ended, nobody sold
    stake: int               # what was paid, before fees, in cents
    fees: int | None
    net: int                 # what was left after getting the money back and paying the fees


def cents(value, unit):
    """To the nearest cent, half a cent away from zero."""
    value *= unit
    whole = (2 * abs(value.numerator) + value.denominator) // (2 * value.denominator)
    return -whole if value < 0 else whole


class Lot:
    def __init__(self, fill):
        self.fill, self.left, self.back, self.fees = fill, fill.amount, Fraction(0), Fraction(0)
        self.time, self.timed, self.settled, self.known = Fraction(0), Fraction(0), False, fill.fee is not None

    def close(self, amount, price, fee, when, settled):
        self.left -= amount
        self.back += amount * price
        self.settled = settled
        if fee is None:
            self.known = False
        else:
            self.fees += fee
        if when is not None:
            self.time += Fraction((when - self.fill.time).total_seconds()) * amount
            self.timed += amount

    def trade(self, unit):
        fill, sold = self.fill, self.fill.amount - self.left
        share = Fraction(1) if self.left <= fill.amount * DUST else sold / fill.amount
        fees = self.fees + fill.fee * share if self.known else None
        stake = fill.amount * share * fill.price
        return Trade(fill.market, fill.time, float(self.time / self.timed) / 3600 if self.timed else None, sold, fill.price, self.back / sold,
                     self.settled, cents(stake, unit), None if fees is None else cents(fees, unit), cents(self.back - stake - (fees or 0), unit))


def match(fills, ended, unit):
    """Returns (closed trades, open lots, {market: [amount, money] sold without a purchase in the file})."""
    held, closed, unmatched = defaultdict(list), [], defaultdict(lambda: [Fraction(0), Fraction(0)])
    lots = []
    for fill in fills:
        if fill.action == "buy":
            lot = Lot(fill)
            held[fill.market].append(lot)
            lots.append(lot)
            continue
        rest = fill.amount
        for lot in held[fill.market]:
            if rest <= 0:
                break
            part = min(rest, lot.left)
            if part <= 0:
                continue
            fee = None if fill.fee is None and fill.action == "sell" else (fill.fee or 0) * part / fill.amount
            lot.close(part, fill.price, fee, fill.time, fill.action == "settled")
            rest -= part
        if rest > fill.amount * DUST:
            unmatched[fill.market][0] += rest
            unmatched[fill.market][1] += rest * fill.price
    for market, price in ended.items():
        waiting = [lot for lot in held.get(market, []) if lot.left > lot.fill.amount * DUST]
        if not waiting:
            raise ReportError(f"--ended: nothing is open in '{market}'. Write the market exactly as in the list of open trades.")
        for lot in waiting:
            lot.close(lot.left, price, Fraction(0), None, True)
    for lot in lots:
        if lot.fill.amount - lot.left > lot.fill.amount * DUST:
            closed.append(lot.trade(unit))
    return closed, [lot for lot in lots if lot.left > lot.fill.amount * DUST], unmatched


def span(trades):
    known = [trade.hours for trade in trades if trade.hours is not None]
    return median(known) if known else None


def work_out(fills, currency, decimals, zone=None, start=None, end=None, ended=None):
    """zone: the owner's own time zone. Without it, or without zones in the file, no hour of the day is judged."""
    aware = fills[0].time.tzinfo is not None
    # A file with days but no hours puts everything at 0:00. That is not a night, it is a missing clock.
    clock = sum(fill.time.hour == fill.time.minute == fill.time.second == 0 for fill in fills) * 20 <= len(fills)
    zone = zone if clock else None
    if zone:
        for fill in fills:
            fill.time = (fill.time if aware else fill.time.replace(tzinfo=timezone.utc)).astimezone(zone)
    unit = 10 ** decimals
    fills = one_purchase_each(fills)
    closed, still_open, unmatched = match(fills, ended or {}, unit)
    if not clock:
        for trade in closed:
            trade.hours = None
    if not closed:
        raise ReportError("No trade in the file is finished, so there is nothing to count yet.")
    first, last = min(fill.time for fill in fills).date(), max(fill.time for fill in fills).date()
    if start and start > first or end and end < last:
        raise ReportError(f"The trades run from {first} to {last}. --from and --to can only make that period longer, never cut it.")
    start, end = start or first, end or last

    markets = defaultdict(list)
    for trade in closed:
        markets[trade.market].append(trade)
    won, lost = [t for t in closed if t.net > 0], [t for t in closed if t.net <= 0]
    fees = None if any(t.fees is None for t in closed) else sum(t.fees for t in closed)
    return {
        "currency": currency, "start": start, "end": end, "trades": closed, "won": won, "lost": lost, "markets": dict(markets),
        "won_money": sum(t.net + (t.fees or 0) for t in closed if t.net + (t.fees or 0) > 0),
        "lost_money": -sum(t.net + (t.fees or 0) for t in closed if t.net + (t.fees or 0) < 0),
        "fees": fees, "earned": sum(t.net for t in closed), "bought": sum(t.stake for t in closed),
        "got_back": sum(t.stake + t.net + (t.fees or 0) for t in closed),
        "best": max(closed, key=lambda t: t.net), "worst": min(closed, key=lambda t: t.net), "biggest": max(closed, key=lambda t: t.stake),
        "won_hours": span(won), "lost_hours": span(lost), "clock": clock, "hours_known": clock and (bool(zone) or not aware), "zone": str(zone) if zone else None,
        "open": [(lot.fill.market, lot.left, cents(lot.left * lot.fill.price, unit)) for lot in still_open],
        "unmatched": [(market, amount, cents(money, unit)) for market, (amount, money) in unmatched.items()],
        "most_at_once": most_at_once(fills, unit), "decimals": decimals,
    }


def most_at_once(fills, unit):
    """The most money that was in open trades at the same moment. It shows how big a loss is for this owner."""
    held, inside, most = defaultdict(list), Fraction(0), Fraction(0)
    for fill in fills:
        if fill.action == "buy":
            held[fill.market].append([fill.amount, fill.price])
            inside += fill.amount * fill.price
            most = max(most, inside)
            continue
        rest = fill.amount
        while rest > 0 and held[fill.market]:
            lot = held[fill.market][0]
            part = min(rest, lot[0])
            inside -= part * lot[1]
            lot[0] -= part
            rest -= part
            if not lot[0]:
                held[fill.market].pop(0)
    return cents(most, unit)
