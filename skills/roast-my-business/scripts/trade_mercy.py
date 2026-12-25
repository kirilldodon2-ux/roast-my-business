"""Writes the calm page for a trader, the one that comes after "mercy".

The same numbers, no jokes and no judgement. It does not say what to do next:
not what to buy, sell or keep, and never that a loss could be won back.
"""
from datetime import timedelta
from html import escape
from pathlib import Path

from mercy import MOST_PRODUCTS, bar, percent, periods, row
from trade_facts import NIGHT, amount_text, lasted
from words import Money, count, listing, period


def build(r, name, notes):
    money = Money(r["currency"])
    css = (Path(__file__).parent / "mercy.css").read_text(encoding="utf-8")
    css = css.replace('"SHOP"', '"' + "".join(c for c in name if c not in '"\\<>\n') + '"')
    parts = [head(r, name, money), statement(r, money), markets(r, money), over_time(r, money), habits(r, money), open_trades(r, money), kind_words(),
             how(r, money, notes)]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#ffffff">
<title>{escape(name)}: what the trades made</title>
<style>
{css}</style>
</head>
<body>
{"".join(parts)}</body>
</html>
"""


def head(r, name, money):
    earned = r["earned"]
    verb, kind = ("made", "") if earned >= 0 else ("lost", ' class="minus"')
    title = f"{count(len(r['trades']), 'trade')} {verb} <em{kind}>{money.round(abs(earned))}</em>{' after fees' if r['fees'] is not None else ' before fees'}."
    lede = f"{money.round(r['bought'])} went in and {money.round(r['got_back'])} came back."
    if r["fees"] is None:
        lede += " The file does not show the fees, so the true result is lower."
    elif r["fees"]:
        lede += f" Fees took {money.round(r['fees'])}."
    lede += f" {count(len(r['won']), 'trade')} made money and {count(len(r['lost']), 'trade')} did not."
    return f"""<header>
<p class="mast"><b>{escape(name)}</b><span>{period(r['start'], r['end'])}</span></p>
<h1>{title}</h1>
<p class="lede">{lede}</p>
</header>
"""


def statement(r, money):
    lines = [("Trades that closed higher", r["won_money"], "have up"), ("Trades that closed lower", -r["lost_money"], ""), ("Fees", None if r["fees"] is None else -r["fees"], "")]
    level, reach = 0, [0]
    for _, amount, _ in lines:
        level += amount or 0
        reach.append(level)
    scale, rows, level = (min(reach), max(reach)), [], 0
    for label, amount, kind in lines:
        if amount is None:
            rows.append(row(label, "not in the file", "", unknown=True))
            continue
        rows.append(row(label, money.full(amount), bar(level, level + amount, scale, kind)))
        level += amount
    earned = r["earned"]
    rows.append(row("Made" if earned >= 0 else "Lost", money.full(earned), bar(0, earned, scale, "have" if earned >= 0 else "loss"), "total last", minus=earned < 0))
    return f"""<section>
<h2>Where the money went</h2>
<div class="sum">
{"".join(rows)}</div>
</section>
"""


def markets(r, money):
    rows = sorted(((sum(t.net for t in ts), market, ts) for market, ts in r["markets"].items()), key=lambda item: -item[0])
    folded = []
    if len(rows) > MOST_PRODUCTS + 2:
        half = MOST_PRODUCTS // 2
        rows, folded = rows[:half] + rows[-half:], rows[half:-half]
    lines = [(market, ts, net) for net, market, ts in rows]
    if folded:
        lines.insert(MOST_PRODUCTS // 2, (f"{len(folded)} other markets", [t for _, _, ts in folded for t in ts], sum(net for net, _, _ in folded)))
    scale = (min(0, *(net for _, _, net in lines), 0), max(0, *(net for _, _, net in lines), 0))
    zero = percent(-scale[0], scale[1] - scale[0])
    html = []
    for market, ts, net in lines:
        good, kind = sum(t.net > 0 for t in ts), "have" if net >= 0 else "loss"
        html.append(f'<tr><td>{escape(market)}<span class="small">{count(len(ts), "trade")}, {good} made money</span></td><td class="num wide">{len(ts):,}</td>'
                    f'<td class="num wide">{good:,}</td><td class="num wide">{money.round(sum(t.stake for t in ts))}</td>'
                    f'<td class="num earned{" minus" if net < 0 else ""}">{money.round(net)}</td>'
                    f'<td class="plot"><div class="track axis" style="--zero:{zero}">{bar(0, net, scale, kind)}</div></td></tr>\n')
    return f"""<section class="sheet">
<h2>Market by market</h2>
<p class="intro">{"After fees." if r["fees"] is not None else "Before fees, because the file does not show them."} The largest result comes first.</p>
<table class="goods">
<thead><tr><th>Market</th><th class="wide">Trades</th><th class="wide">Made money</th><th class="wide">Put in</th><th>Result</th><th class="plot"></th></tr></thead>
<tbody>
{"".join(html)}</tbody>
</table>
</section>
"""


def over_time(r, money):
    """By the day a trade was opened, as a plain table."""
    days = {}
    for t in r["trades"]:
        before = days.get(t.opened.date(), (0, 0))
        days[t.opened.date()] = (before[0] + 1, before[1] + t.net)
    cells, unit = periods(days, r["start"], r["end"])
    if len(cells) < 3:
        return ""
    lines = "".join(f'<tr><td>{label}</td><td class="num">{number:,}</td><td class="num{" minus" if net < 0 else ""}">{money.round(net) if number else ""}</td></tr>' for _, label, number, net in cells)
    return f"""<section>
<h2>{unit.capitalize()} by {unit}</h2>
<p class="intro">A trade is counted in the {unit} in which it was opened.</p>
<table class="plain"><tr><th>{unit.capitalize()}</th><th>Trades</th><th>Result</th></tr>{lines}</table>
</section>
"""


def habits(r, money):
    lines = []
    best, rest = r["best"], r["earned"] - r["best"].net
    if best.net > 0 and len(r["trades"]) > 1:
        lines.append(f"The best trade, in {best.market}, made {money.round(best.net)}. The other {len(r['trades']) - 1:,} together {'made' if rest >= 0 else 'lost'} {money.round(abs(rest))}.")
    if r["won_hours"] is not None and r["lost_hours"] is not None:
        lines.append(f"Trades that made money were usually kept {lasted(r['won_hours'])}, trades that lost money {lasted(r['lost_hours'])}.")
    if r["hours_known"]:
        night = [t for t in r["trades"] if t.opened.hour in NIGHT]
        if night:
            net = sum(t.net for t in night)
            lines.append(f"{count(len(night), 'trade')} {'was' if len(night) == 1 else 'were'} opened between midnight and 5:00. "
                         f"{'It' if len(night) == 1 else 'Together they'} {'made' if net >= 0 else 'lost'} {money.round(abs(net))}.")
    lines.append(f"The largest trade was {money.round(r['biggest'].stake)}. The most money in open trades at the same time was {money.round(r['most_at_once'])}.")
    return f"""<section>
<h2>How the trades were made</h2>
{"".join(f'<p class="intro">{escape(line)}</p>' for line in lines)}
</section>
"""


def open_trades(r, money):
    if not r["open"]:
        return ""
    together = {}
    for market, amount, paid in r["open"]:
        before = together.get(market, (0, 0))
        together[market] = (before[0] + amount, before[1] + paid)
    lines = "".join(f'<tr><td>{escape(market)}</td><td class="num">{amount_text(amount)}</td><td class="num">{money.round(paid)}</td></tr>'
                    for market, (amount, paid) in sorted(together.items(), key=lambda item: -item[1][1])[:20])
    more = f'<p class="intro">And {count(len(together) - 20, "more market", "more markets")}.</p>' if len(together) > 20 else ""
    return f"""<section>
<h2>Not finished</h2>
<p class="intro">Bought and not sold by the end of the file. These are in no figure above, and this page does not know what they are worth now.</p>
<table class="plain"><tr><th>Market</th><th>Amount</th><th>Paid</th></tr>{lines}</table>{more}
</section>
"""


def kind_words():
    return """<section>
<h2>If these numbers are heavy</h2>
<p class="intro">They are about trades, not about you. If this was money you needed, or if stopping has become hard, tell somebody you trust today. Many countries have free and private help lines for debts and for gambling. You do not have to win anything back first.</p>
</section>
"""


def how(r, money, notes):
    text = []

    def add(title, body):
        text.append(f"<p><b>{title}</b> {escape(body)}</p>\n")

    add("Trades.", "One trade is one purchase, followed until all of it was sold or the market ended. Pieces of one order are one purchase. What was bought first is counted as sold first.")
    add("Fees.", "The fees of buying and of selling are taken off each trade." if r["fees"] is not None
        else "At least one trade in the file has no fee, so no fees are taken off anywhere. The true result is lower.")
    if not r["clock"]:
        add("Time.", "The file has days but no hours. So this page says nothing about nights or about how long a trade was kept.")
    elif r["zone"]:
        add("Time.", f"All times were changed to {r['zone']}.")
    elif not r["hours_known"]:
        add("Time.", "The times in the file are not in your own time zone, and it was not given. So this page says nothing about nights.")
    else:
        add("Time.", "The times are used as they stand in the file.")
    if r["unmatched"]:
        names = [f"{market} ({money.round(got)})" for market, _, got in sorted(r["unmatched"], key=lambda item: -item[2])]
        add("Check this.", f"Sold, but never bought in this file: {listing(names[:5] + ([f'{len(names) - 5} more'] if len(names) > 5 else []))}. What it cost is unknown, so it is not counted. "
            "An older file may have the purchases.")
    for note in notes:
        add("File.", note)
    add("What this is.", "A count of trades you already made. It is not investment advice, tax advice or a forecast, and it cannot know what any price will do.")
    add("Privacy.", "This page was made on this computer. Nothing was sent anywhere and no wallet was looked up.")
    return f"""<section>
<h2>How this was counted</h2>
<div class="notes">
{"".join(text)}</div>
</section>
"""
