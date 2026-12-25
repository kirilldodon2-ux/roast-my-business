"""Turns the counted trades into findings: plain sentences the demon may use.

Only what the owner already did. Never what to buy, sell or keep, never what a
price will do, and nothing that sounds like a call to win money back.
An average is called an average. "Every time" is written only when it is true
for every single trade.
"""
from collections import Counter
from statistics import median

from facts import Finding
from words import Money, count, day, listing, period

NIGHT = range(0, 5)
FEW = 10            # fewer trades than this say nothing about a habit


def lasted(hours):
    """'40 minutes', '30 hours', '8 days'"""
    if hours < 1:
        return count(max(round(hours * 60), 1), "minute")
    return count(round(hours), "hour") if hours < 36 else count(round(hours / 24), "day")


def clock_time(when):
    return f"{when.hour}:{when.minute:02}"


def amount_text(value):
    """Coins and shares: whole when large, four digits when small."""
    number = float(value)
    return f"{round(number):,}" if number >= 100 or number == int(number) else f"{number:.4g}"


def needs_care(r, money):
    """True when the losses are large. Then somebody asks a plain question before anybody jokes.
    Large is 1,000 dollars or about as much, or a quarter of the most money that was ever in open trades.
    What a loss in another currency or in a coin means is not known here, so any loss counts."""
    lost = -r["earned"]
    return lost > 0 and (r["currency"] not in ("USD", "EUR", "GBP", "CAD", "AUD", "CHF") or lost >= 1000 * 10 ** money.decimals or lost * 4 >= r["most_at_once"])


def make_facts(r, name, notes):
    money = Money(r["currency"])
    found = [finding for rule in RULES for finding in rule(r, money)]
    found.sort(key=lambda finding: -finding.stake)
    trades, length = r["trades"], (r["end"] - r["start"]).days + 1
    basics = Finding(money, "basics", "all trades")
    basics.add(f"{count(len(trades), 'finished trade')} in {count(length, 'day')}, {count(length // 7, 'full week')}: {period(r['start'], r['end'])}. "
               "One trade is one purchase, followed until it was sold or the market ended.")
    basics.add(f"{basics.amount(r['bought'])} went in and {basics.amount(r['got_back'])} came back, {basics.amount(r['bought'] + r['got_back'])} pushed back and forth.")
    result = f"{'made' if r['earned'] >= 0 else 'lost'} {basics.amount(abs(r['earned']))}"
    each = basics.amount(abs(round(r["earned"] / len(trades))))
    if r["fees"] is None:
        basics.add(f"The trades {result} before fees, on average {each} a trade. The file does not show the fees, so the true result is lower. Say so when you use it.")
    else:
        basics.add(f"Fees were {basics.amount(r['fees'])}. After them the trades {result}, on average {each} a trade.")
    basics.add(f"{count(len(r['won']), 'trade')} made money, {count(len(r['lost']), 'trade')} did not.")
    if not r["clock"]:
        basics.add("The file has days but no hours, so say nothing about nights or about how long a trade was kept.")
    elif not r["hours_known"]:
        basics.add("The owner's time zone was not given, so say nothing about nights or hours.")
    care = needs_care(r, money)
    if care:
        basics.add("The losses are large. Ask one plain question first, not as the demon: is this money you can live without?")
    amounts = {"traded": r["bought"] + r["got_back"], "fees": r["fees"], "won": r["won_money"], "lost": r["lost_money"], "earned": r["earned"]}
    return {
        "kind": "trader", "shop": name, "currency": r["currency"], "period": period(r["start"], r["end"]),
        "how_sure": "at most" if r["fees"] is None else "known", "care": care,
        "amounts": {key: {"cents": value, "text": money.round(value)} for key, value in amounts.items() if value is not None},
        "basics": basics.plain(), "findings": [finding.plain() for finding in found], "notes": notes,
    }


# ------------------------------------------------------------------ the rules

def fees_against_result(r, money):
    if not r["fees"] or r["fees"] <= 0 or r["earned"] > r["fees"] * 4:
        return
    f = Finding(money, "fees", "what the trading places took", r["fees"])
    f.shown, f.true = f"{money.round(r['bought'] + r['got_back'])} traded", f"{f.amount(r['fees'])} fees"
    f.add(f"The places where the trades were made took {f.amount(r['fees'])} in fees. The owner "
          f"{'kept' if r['earned'] >= 0 else 'lost'} {f.amount(abs(r['earned']))}.")
    before = r["earned"] + r["fees"]
    if before > 0:
        f.add(f"Before fees the trades were {f.amount(before)} up. Fees took {money.out_of_each(r['fees'], before)} of it." if r["fees"] <= before
              else f"Before fees the trades were {f.amount(before)} up. The fees were larger than that.")
    f.ask = "whether the owner ever looked at the fees of a month"
    yield f


def without_the_best(r, money):
    best, rest = r["best"], r["earned"] - r["best"].net
    if len(r["trades"]) < FEW or best.net <= 0 or not (r["earned"] > 0 > rest or 0 < r["earned"] < best.net * 2):
        return
    f = Finding(money, "one_trade", "the result without the best trade", max(-rest, best.net))
    f.shown, f.true = f"Up {money.round(r['earned'])}", f.amount(rest)
    clock = f" at {clock_time(best.opened)}" if r["hours_known"] else ""
    f.add(f"One trade in {best.market}, bought on {best.opened:%A}, {day(best.opened)}{clock}, made {f.amount(best.net)}.")
    f.add(f"Without it the other {len(r['trades']) - 1:,} trades {'made' if rest >= 0 else 'lost'} {f.amount(abs(rest))}.")
    again = len(r["markets"][best.market]) - 1
    if again:
        f.add(f"There were {count(again, 'other trade')} in {best.market}.")
    f.ask = "what was different about that one"
    yield f


def patience(r, money):
    won, lost = r["won_hours"], r["lost_hours"]
    if len(r["won"]) < FEW or len(r["lost"]) < FEW or won is None or lost is None or lost < won * 2:
        return
    f = Finding(money, "held", "how long winners and losers were kept", r["lost_money"] / 3)
    f.shown, f.true = f"{len(r['won']):,} winners", lasted(won)
    f.add(f"The {len(r['won']):,} trades that made money were usually kept {lasted(won)} (the middle one of them).")
    f.add(f"The {len(r['lost']):,} trades that lost money were usually kept {lasted(lost)}.")
    f.ask = "how the owner decides that a trade is over"
    yield f


def at_night(r, money):
    if not r["hours_known"]:
        return
    night = [t for t in r["trades"] if t.opened.hour in NIGHT]
    if len(night) < FEW or len(night) == len(r["trades"]):
        return
    result, day_result = sum(t.net for t in night), r["earned"] - sum(t.net for t in night)
    if result >= 0 or result / len(night) >= day_result / (len(r["trades"]) - len(night)):
        return
    f = Finding(money, "night", "trades opened between midnight and 5:00", -result)
    f.shown, f.true = f"{len(night):,} trades after midnight", f.amount(result)
    f.add(f"{len(night):,} trades were opened between midnight and 5:00. Together they lost {f.amount(-result)}, on average {f.amount(-round(result / len(night)))} a trade.")
    f.add(f"{count(sum(t.net > 0 for t in night), 'of them', 'of them')} made money, so never say every time.")
    f.add(f"The {count(len(r['trades']) - len(night), 'trade')} opened at other hours {'made' if day_result >= 0 else 'lost'} {f.amount(abs(day_result))}.")
    f.ask = "what time the phone goes away"
    yield f


def the_same_again(r, money):
    rows = []
    for market, trades in r["markets"].items():
        good, result = sum(t.net > 0 for t in trades), sum(t.net for t in trades)
        if len(trades) >= 5 and good * 5 <= len(trades) and result < 0:
            rows.append((result, market, trades, good))
    for result, market, trades, good in sorted(rows, key=lambda row: row[0])[:3]:
        f = Finding(money, f"again_{market}", f"the same mistake in {market}", -result)
        f.shown, f.true = f"{market}, {len(trades)} times", count(good, "win")
        f.add(f"{market} was bought {len(trades)} times. {good} of these trades made money. Together they lost {f.amount(-result)}.")
        f.add("Every one of them lost money." if not good else "Not every one of them lost money.")
        f.ask = "what was new the last time"
        yield f


def so_sure(r, money):
    """A market that ends at 1 or at 0: bought nearly certain, ended at nothing."""
    gone = [t for t in r["trades"] if t.settled and t.price_out == 0 and 0 < t.price_in < 1]
    sure = [t for t in gone if t.price_in * 100 >= 80]
    if sure:
        t = max(sure, key=lambda t: (t.stake, t.price_in))
        percent = round(t.price_in * 100)
        f = Finding(money, "sure", "the most expensive certainty", t.stake)
        f.shown, f.true = f"{percent}% sure", f"{money.symbol}0"
        clock = f" at {clock_time(t.opened)}" if r["hours_known"] else ""
        could = round((1 - t.price_in) * t.stake / t.price_in)
        f.add(f"{amount_text(t.amount)} shares of \u201c{t.market}\u201d were bought on {day(t.opened)}{clock} at {percent} cents each, {f.amount(t.stake)} together.")
        f.add(f"Had it come true, they would have made {f.amount(could)}. The market ended at 0.")
        if len(sure) > 1:
            f.add(f"{len(sure)} trades bought at 80 cents or more ended at 0.")
        f.ask = "where the certainty came from"
        yield f
    if len(gone) >= 5:
        f = Finding(money, "to_zero", "markets that ended at nothing", sum(t.stake for t in gone) / 2)
        f.shown, f.true = f"{len(gone):,} purchases", f"{money.symbol}0"
        f.add(f"{len(gone):,} purchases ended at 0. They cost {f.amount(sum(t.stake for t in gone))} together.")
        f.ask = "what these had in common"
        yield f


def one_big_loss(r, money):
    t = r["worst"]
    if len(r["trades"]) < 5 or t.net >= 0 or -t.net * 5 < r["lost_money"] or t.settled:
        return
    f = Finding(money, "worst", "the most expensive trade", -t.net)
    f.shown, f.true = f"{t.market}, once", f.amount(t.net)
    f.add(f"One trade in {t.market}, bought on {day(t.opened)} for {f.amount(t.stake)}, lost {f.amount(-t.net)}. "
          f"That is {round(-t.net / r['lost_money'] * 100)}% of everything the losing trades lost.")
    f.ask = "when the owner knew"
    yield f


def not_finished(r, money):
    if not r["open"]:
        return
    f = Finding(money, "open", "trades that are not finished", sum(paid for _, _, paid in r["open"]) / 3)
    paid = sum(paid for _, _, paid in r["open"])
    f.shown, f.true = count(len(r["open"]), "open trade"), "Not counted"
    names = list(dict.fromkeys(market for market, _, _ in r["open"]))
    f.add(f"{count(len(r['open']), 'purchase')} for {f.amount(paid)} were not sold by the end of the file: "
          f"{listing(names[:3] + ([f'{len(names) - 3} more'] if len(names) > 3 else []))}. They are in no other figure.")
    f.add("The file does not say what they are worth now or whether the market has ended. Do not guess.")
    f.ask = "whether these are still open or were forgotten"
    yield f


def something_right(r, money):
    """There is always one. It praises what happened and advises nothing."""
    trades = r["trades"]
    f = Finding(money, "right", "the thing the owner did right")
    usual, biggest = median(t.stake for t in trades), r["biggest"].stake
    good = [(sum(t.net for t in ts), market, ts) for market, ts in r["markets"].items() if len(ts) >= 5]
    if len(trades) >= 20 and biggest <= usual * 3:
        f.shown, f.true = f"{len(trades):,} trades", f"{money.round(biggest)} at most"
        f.add(f"Not one of the {len(trades):,} trades was bigger than {f.amount(biggest)}. The usual one was {f.amount(round(usual))}.")
    elif good and max(good)[0] > 0:
        result, market, ts = max(good, key=lambda row: row[0])
        f.shown, f.true = market, f.amount(result)
        f.add(f"{len(ts)} trades in {market} made {f.amount(result)} together. {sum(t.net > 0 for t in ts)} of them made money.")
    elif r["earned"] > 0:
        f.shown, f.true = f"{len(trades):,} trades", f.amount(r["earned"])
        f.add(f"The trades made {f.amount(r['earned'])}{' after fees' if r['fees'] is not None else ' before fees'}.")
    else:
        places = Counter(t.market for t in trades)
        f.shown, f.true = "The file", count(len(trades), "trade")
        f.add(f"The owner exported {count(len(trades), 'trade')} in {count(len(places), 'market')} and asked for the truth about them. Most people never look.")
    f.ask = "nothing. Let it stand"
    yield f


RULES = [fees_against_result, without_the_best, patience, at_night, the_same_again, so_sure, one_big_loss, not_finished, something_right]
