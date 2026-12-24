"""Writes the calm page, the one the owner gets after saying "mercy":
one HTML file with nothing to load from outside.

No JavaScript, no web fonts, no images. Every bar is a plain HTML element,
so the page opens anywhere, can be mailed as a file and prints sharply.
"""
from datetime import timedelta
from html import escape
from pathlib import Path

from advice import reason, three_things
from words import MONTHS, Money, count, day, listing, period, variant

MOST_PRODUCTS = 14


def percent(part, whole):
    return f"{max(part, 0) / whole * 100:.3f}%" if whole else "0%"


def bar(start, end, scale, kind=""):
    """A bar between two amounts on a scale that begins at scale[0]."""
    low, high = min(start, end), max(start, end)
    size = scale[1] - scale[0]
    return f'<i class="{kind}" style="left:{percent(low - scale[0], size)};width:{percent(high - low, size)}"></i>'


def build(result, shop, notes):
    money = Money(result["currency"])
    parts = [head(result, shop, money), statement(result, money), things(result, money), goods(result, money),
             weeks(result, money), stock(result, money), how(result, money, notes)]
    css = (Path(__file__).parent / "mercy.css").read_text(encoding="utf-8")
    # The shop's name goes into the footer of the printed sheets.
    css = css.replace('"SHOP"', '"' + "".join(c for c in shop if c not in '"\\<>\n') + '"')
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#ffffff">
<title>{escape(shop)}: what the shop earned</title>
<style>
{css}</style>
</head>
<body>
{"".join(parts)}</body>
</html>
"""


# --------------------------------------------------------- top of the sheet

def costs_named(result):
    """Splits the costs into those that were given and those that were not."""
    given, not_given = ["products"], []
    for key, label in (("postage", "postage"), ("fees", "payment fees"), ("ads", "ads")):
        (given if result[key] is not None else not_given).append(label)
    given += [label.lower() for label, _ in result["other"]]
    return given, not_given


def how_sure(result):
    """'nothing' without any product cost. 'at most' when the postage or the
    fees are missing, or a twentieth of the sales has no cost behind it.
    Otherwise 'known'."""
    if not any(p.cost_known for p in result["products"]):
        return "nothing"
    if result["fees"] is None or result["postage"] is None and result["shipped_orders"]:
        return "at most"
    unknown = sum(max(p.sales, 0) for p in result["no_cost"])
    return "at most" if unknown * 20 >= sum(max(p.sales, 0) for p in result["products"]) and unknown else "known"


def head(result, shop, money):
    earned, income = result["earned"], result["money_in"]
    given, not_given = costs_named(result)
    verb = "earned" if earned >= 0 else "lost"
    title = f"The shop took in {money.round(income)} and {verb} " + (
        f"<em>{money.round(earned)}</em>." if earned >= 0 else f'<em class="minus">{money.round(-earned)}</em>.')
    # A figure with a large hole in it must not look like a final one.
    trust = how_sure(result)
    if trust == "nothing":
        title = f"The shop took in <em>{money.round(income)}</em>. What it earned is not known yet."
        lede = f"None of the products has a cost on file. {money.round(earned)} is left before paying for the products themselves."
    elif trust == "at most" and earned > 0:
        title = title.replace(f" {verb} ", f" {verb} at most ")
        lede = f"That is {money.out_of_each(earned, income)} that came in, after paying for {listing(given)}."
    elif earned > 0:
        lede = f"That is {money.out_of_each(earned, income)} that came in, after paying for {listing(given)}."
    else:
        if trust == "at most":
            title = title.replace(f" {verb} ", f" {verb} at least ")
        lede = f"What came in did not cover {listing(given)}."
    if not_given:
        lede += f" The cost of {listing(not_given)} was not given, so it is not taken off here."
    unknown = result["no_cost"] if trust != "nothing" else []
    if unknown:
        units = sum(p.units for p in unknown)
        if len(unknown) == 1:
            lede += (f" The {escape(unknown[0].name)} has no cost on file, so the true figure is lower by whatever "
                     f"you paid for {count(units, 'piece')}.")
        else:
            lede += (f" {len(unknown)} products have no cost on file, so the true figure is lower by whatever "
                     f"you paid for {count(units, 'piece')}.")
    dates = period(result["start"], result["end"]) if result["start"] else "All orders in the file"
    return f"""<header>
<p class="mast"><b>{escape(shop)}</b><span>{dates}</span></p>
<h1>{title}</h1>
<p class="lede">{lede}</p>
</header>
"""


# ------------------------------------------------------------ the statement

def statement(result, money):
    income = [("Sales at full price", result["full_price"]), ("Discounts", -result["discounts"])]
    if result["tax_inside"]:
        income.append(("Tax inside the prices", -result["tax_inside"]))
    if result["delivery_paid"]:
        income.append(("Delivery paid by customers", result["delivery_paid"]))
    if result["extra"]:
        income.append(("Tips and other charges", result["extra"]))
    income.append(("Refunds", -result["refunds"]))
    spent = [("Products", result["goods_cost"]), ("Postage", result["postage"]), ("Payment fees", result["fees"]),
             ("Ads", result["ads"])] + list(result["other"])

    # Walk down the list once to find how far the bars reach on both sides.
    level, reach = 0, [0]
    for _, amount in income:
        level += amount
        reach.append(level)
    for _, amount in spent:
        level -= amount or 0
        reach.append(level)
    scale = (min(reach), max(reach))

    rows, level = [], 0
    for label, amount in income:
        rows.append(row(label, money.full(amount), bar(level, level + amount, scale, "have up" if amount > 0 else "")))
        level += amount
    rows.append(row("Money in", money.full(level), bar(0, level, scale, "have"), "total"))
    for label, amount in spent:
        if amount is None:
            rows.append(row(label, "not given", passing(level, scale), unknown=True))
            continue
        rows.append(row(label, money.full(-amount), bar(level, level - amount, scale)))
        level -= amount
        if label == "Products" and result["no_cost"]:
            names = result["no_cost"][0].name if len(result["no_cost"]) == 1 else count(len(result["no_cost"]), "product")
            rows.append(row(f"Cost of {names}", "unknown", passing(level, scale), unknown=True))
    earned = result["earned"]
    rows.append(row("Earned" if earned >= 0 else "Lost", money.full(earned),
                    bar(0, earned, scale, "have" if earned >= 0 else "loss"), "total last", minus=earned < 0))
    return f"""<section>
<h2>Where the money went</h2>
<div class="sum">
{"".join(rows)}</div>
</section>
"""


def passing(level, scale):
    """The thin thread that runs past a row without a bar."""
    return f'<i class="thru" style="left:{percent(level - scale[0], scale[1] - scale[0])}"></i>'


def row(label, amount, track, kind="", unknown=False, minus=False):
    style = " unknown" if unknown else " minus" if minus else ""
    return (f'<div class="sum-row {kind}"><span{" class=unknown" if unknown else ""}>{escape(label)}</span>'
            f'<span class="num{style}">{amount}</span><span class="track">{track}</span></div>\n')


# ------------------------------------------------------------- three things

def things(result, money):
    found = three_things(result, money)
    if not found:
        return ""
    items = "".join(f"<li><div><h3>{escape(title)}</h3><p>{escape(text)}</p></div></li>\n" for title, text in found)
    return f"""<section>
<h2>{("One thing", "Two things", "Three things")[len(found) - 1]} to do next</h2>
<ol class="three">
{items}</ol>
</section>
"""


# ----------------------------------------------------------------- products

def goods(result, money):
    if not result["products"]:
        return ""
    known = [p for p in result["products"] if p.cost_known]
    winning, losing = [p for p in known if p.earned >= 0], [p for p in known if p.earned < 0]
    rest = []
    if len(known) + len(result["no_cost"]) > MOST_PRODUCTS + 2:
        room = max(MOST_PRODUCTS - min(len(losing), 6), 4)
        rest = winning[room:] + losing[:-6 or None]
        winning, losing = winning[:room], losing[-6:]
    shown = winning + losing + result["no_cost"][:4]
    scale = (min(0, *(p.earned for p in shown)), max(0, *(p.earned for p in shown)))
    zero = percent(-scale[0], scale[1] - scale[0])

    rows = [product_row(p, scale, zero, money) for p in winning]
    if rest:
        rows.append(product_row(folded(rest), scale, zero, money, plain=True))
    rows += [product_row(p, scale, zero, money) for p in losing]
    rows += [product_row(p, scale, zero, money) for p in result["no_cost"][:4]]
    if len(result["no_cost"]) > 4:
        more = folded(result["no_cost"][4:])
        more.cost_known = False
        rows.append(product_row(more, (scale[0], max(scale[1], more.earned)), zero, money))

    best = known[:3]
    total = sum(p.earned for p in result["products"] if p.cost_known and p.earned > 0)
    intro = ""
    if len(known) > 4 and total:
        intro = (f"{listing(escape(p.name) for p in best)} brought {round(sum(p.earned for p in best) / total * 100)}% "
                 f"of the profit. ")
    shared = [label for label, key in (("postage", "postage"), ("payment fees", "fees")) if result[key] is not None]
    intro += f"From each product its own cost{' and its share of ' + listing(shared) if shared else ''} is taken off. Ads are not split."
    if result["postage"] is None and result["delivery_paid"] > 0:
        intro += " The money customers paid for delivery is left out here, because the postage was not given."
    return f"""<section class="sheet">
<h2>Which products feed the shop</h2>
<p class="intro">{intro}</p>
<table class="goods">
<thead><tr><th>Product</th><th class="wide">Sold</th><th class="wide">Sales</th><th class="wide">Earned on each</th><th>Earned</th><th class="plot"></th></tr></thead>
<tbody>
{"".join(rows)}</tbody>
</table>
</section>
"""


def folded(products):
    """Puts the long tail of a big catalogue into one line."""
    total = type(products[0])(f"{len(products)} other products")
    for product in products:
        for name in ("units", "full_price", "discounts", "tax_inside", "refunds", "delivery_paid", "extra", "cost", "postage", "fees"):
            setattr(total, name, getattr(total, name) + getattr(product, name))
    return total


def product_row(product, scale, zero, money, plain=False):
    p, why = product, ""
    each = money.full(round(p.earned / p.units)) if p.units else ""
    earned, kind = money.round(p.earned), "have" if p.earned >= 0 else "loss"
    if not p.cost_known:
        each, kind = "unknown", "open"
        why = f"No cost on file. {earned} is what is left before paying for the {count(p.units, 'piece')} themselves."
        earned = "unknown"
    elif p.earned < 0 and not plain:
        why = {"refunds": f"Lost to refunds: {money.round(p.refunds)} went back to customers.",
               "discounts": f"Lost to discounts: they took {money.round(p.discounts)}.",
               "postage": f"Lost to postage: it cost {money.round(p.postage - p.delivery_paid)} more than customers paid for delivery.",
               "price": f"Sold for {money.full(p.sales // p.units)} on average and costs {money.full(p.cost // p.units)} before postage and fees.",
               }[reason(p)]
    style = " minus" if kind == "loss" else " unknown" if kind == "open" else ""
    small = f"{p.units:,} sold, {money.round(p.sales)} in sales"
    html = (f'<tr><td>{escape(p.name)}<span class="small">{small}</span></td><td class="num wide">{p.units:,}</td>'
            f'<td class="num wide">{money.round(p.sales)}</td><td class="num wide{style}">{each}</td>'
            f'<td class="num earned{style}">{earned}</td>'
            f'<td class="plot"><div class="track axis" style="--zero:{zero}">{bar(0, p.earned, scale, kind)}</div></td></tr>\n')
    if why:
        html += f'<tr class="why"><td colspan="6">{escape(why)}</td></tr>\n'
    return html


# -------------------------------------------------------------------- weeks

def periods(days, start, end):
    """Days for a short file, weeks for a season, months for a year."""
    length = (end - start).days + 1
    cells, date = [], start
    while date <= end:
        if length <= 21:
            stop, label = date, f"{day(date)}"
        elif length <= 200:
            stop, label = date + timedelta(days=6 - date.weekday()), f"Week of {day(date)}"
        else:
            stop, label = (date.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1), date.strftime("%B %Y")
        inside = [value for d, value in days.items() if date <= d <= stop]
        cells.append((date, label, sum(v[0] for v in inside), sum(v[1] for v in inside)))
        date = stop + timedelta(days=1)
    return cells, "day" if length <= 21 else "week" if length <= 200 else "month"


def weeks(result, money):
    if not result["days"] or result["start"] == result["end"]:
        return ""
    cells, unit = periods(result["days"], result["start"], result["end"])
    if len(cells) < 3:
        return ""
    top, bottom = max(c[2] for c in cells), min(0, *(c[3] for c in cells))
    step = nice_step((top - bottom) / 4)
    high = -(-top // step) * step
    low = -(-(-bottom) // step) * -step if bottom < 0 else 0
    size = high - low

    ticks, value = [], low
    while value <= high:
        at = percent(value - low, size)
        ticks.append(f'<hr style="bottom:{at}"{" class=zero" if value == 0 else ""}>'
                     f'<span class="tick" style="bottom:{at}">{money.short(value)}</span>')
        value += step

    columns, dates, month = [], [], None
    for date, label, income, earned in cells:
        base = -low
        if earned >= 0:
            pieces = (f'<i style="bottom:calc({percent(base + earned, size)} + 2px);height:calc({percent(income - earned, size)} - 2px)"></i>'
                      f'<i class="have" style="bottom:{percent(base, size)};height:{percent(earned, size)}"></i>')
        else:
            pieces = (f'<i style="bottom:{percent(base, size)};height:{percent(income, size)}"></i>'
                      f'<i class="loss" style="bottom:{percent(base + earned, size)};height:{percent(-earned, size)}"></i>')
        verb = "earned" if earned >= 0 else "lost"
        text = f"{label}: {money.round(income)} came in, {money.round(abs(earned))} {verb}"
        columns.append(f'<span class="wk" tabindex="0" aria-label="{text}"><span class="read">{text}</span>'
                       f'<span class="bar">{pieces}</span></span>')
        name = str(date.day) if unit == "day" else MONTHS[date.month - 1]
        if name != month:
            # A month with a single column has no room for its name.
            alone = unit == "week" and (date + timedelta(days=7)).month != date.month
            dates.append(f"<span><b>{'' if alone else name if unit != 'month' else name[:3]}</b></span>")
        else:
            dates.append("<span></span>")
        month = name

    busiest, best = max(cells, key=lambda c: c[2]), max(cells, key=lambda c: c[3])
    if busiest[0] == best[0]:
        intro = f"The busiest {unit} was also the best one: {lower(busiest[1])} brought {money.round(busiest[2])} and earned {money.round(busiest[3])}."
    else:
        verb = "earned" if busiest[3] >= 0 else "lost"
        intro = (f"Busy is not the same as good. The {lower(busiest[1])} brought the most money, {money.round(busiest[2])}, and {verb} "
                 f"{money.round(abs(busiest[3]))}. The {lower(best[1])} brought {money.round(best[2])} and earned {money.round(best[3])}.")
    if result["ads"] is not None or result["other"]:
        intro += " Ads and other shared costs are not split by date."
    spent = listing(["products"] + [label for label, key in (("postage", "postage"), ("fees", "fees")) if result[key] is not None])
    lost = '<span class="lost">Lost</span>' if bottom < 0 else ""
    table = "".join(f'<tr><td>{c[1]}</td><td class="num">{money.full(c[2])}</td><td class="num{" minus" if c[3] < 0 else ""}">{money.full(c[3])}</td></tr>'
                    for c in cells)
    return f"""<section>
<h2>{unit.capitalize()} by {unit}</h2>
<p class="intro">{intro}</p>
<div class="weeks">
<p class="key"><span class="kept">Earned before ads</span><span>Spent on {spent}</span>{lost}</p>
<div class="plot-area">{"".join(ticks)}<div class="cols">{"".join(columns)}</div></div>
<div class="dates" aria-hidden="true">{"".join(dates)}</div>
</div>
<details><summary>The same numbers as a table</summary>
<table class="plain"><tr><th>{unit.capitalize()}</th><th>Came in</th><th>Earned before ads</th></tr>{table}</table></details>
</section>
"""


def lower(label):
    return label[0].lower() + label[1:] if label.startswith("Week") else label


def nice_step(rough):
    """1, 2 or 5 followed by zeros, so the axis reads easily."""
    size = 1
    while size * 10 <= rough:
        size *= 10
    return next(size * factor for factor in (1, 2, 5, 10) if size * factor >= rough)


# -------------------------------------------------------------------- stock

def stock(result, money):
    if not result["has_stock"]:
        return ""
    rows = [r for r in result["stock"] if r["days"] <= 60][:6]
    if not rows:
        return f"""<section>
<h2>What is running out</h2>
<p class="intro">Nothing that sells is likely to run out in the next two months.</p>
{not_sold(result, money)}</section>
"""
    last = max(max(r["days"] for r in rows), 14)
    lines = []
    for r in rows:
        width = percent(r["days"], last)
        when = "sold out" if not r["days"] else day(r["date"]) if r["date"] else count(r["days"], "day")
        pace = f"{r['per_week']:.0f}" if r["per_week"] >= 1.5 else "about 1"
        lines.append(f'<p class="name">{escape(variant(r["name"]))}<small>{max(r["stock"], 0):,} left, {pace} a week</small></p>'
                     f'<div class="line" style="--w:{width}"><span>{when}</span></div>\n')
    pace = f"if it keeps selling as it did in the last {count(result['stock_days'], 'day')} of the orders"
    intro = (f"The day each one will be gone {pace}. Lines start on {day(result['stock_date'])}, when the products file was exported." if result["stock_date"]
             else f"How long each one lasts {pace}. The days start when the products file was exported.")
    return f"""<section>
<h2>What is running out</h2>
<p class="intro">{intro}</p>
<div class="stock">
{"".join(lines)}</div>
{not_sold(result, money)}</section>
"""


def not_sold(result, money):
    """One line about what is in stock and did not sell in the whole period."""
    rows = sorted(result["asleep"], key=lambda row: -row[1] * (row[2] or 0))
    if not rows or not result["products"]:
        return ""
    names = [f"{variant(name)} ({pieces:,} in stock)" for name, pieces, _ in rows[:4]] + ([f"{len(rows) - 4} more"] if len(rows) > 4 else [])
    worth = sum(pieces * (cost or 0) for _, pieces, cost in rows)
    paid = f" They cost {money.round(worth)} to buy." if worth else ""
    return f'<p class="intro">Not sold once in this period: {escape(listing(names))}.{paid} If they only just arrived, that is no reason to worry.</p>\n'


# -------------------------------------------------------------------- notes

def how(result, money, notes):
    r, costs, text = result, result["costs"], []

    def add(title, body):
        text.append(f"<p><b>{title}</b> {escape(body)}</p>\n")

    left_out = []
    if r["tests"]:
        left_out.append(count(r["tests"], "test order"))
    if r["cancelled"]:
        left_out.append(count(r["cancelled"], "cancelled order"))
    if r["waiting"]:
        left_out.append(f"{count(r['waiting'], 'unpaid order')} worth {money.round(r['waiting_total'])}")
    left_out += [f"{count(n, 'order')} in {currency}" for currency, n in r["foreign"].items()]
    add("Orders.", f"{count(r['orders'], 'paid order')} with {count(r['units'], 'item')}."
        + (f" Left out: {listing(left_out)}." if left_out else ""))
    if r["foreign"]:
        add("Currencies.", f"Only {r['currency']} is counted. Amounts in different currencies are never added together.")
    if r["cancelled_kept"]:
        add("Check this.", f"{money.full(r['cancelled_kept'])} was paid on cancelled orders and never refunded. It is not counted as earned.")
    if r["strange"]:
        add("Check this.", f"Orders with an unknown payment status were left out: {listing(r['strange'])}.")
    if r["tax_collected"] or r["tax_inside"]:
        add("Tax.", f"{money.full(r['tax_collected'])} of sales tax was collected. It belongs to the tax office, not to the shop, "
            f"so it is in none of the figures above.")
    if r["gift_cards"]:
        add("Gift cards.", f"{money.full(r['gift_cards'])} of gift cards was sold. That is money you owe in goods, so it is not income yet.")
    if r["refunds"]:
        body = ("A refund is taken off the order it belongs to, on the day of the order. If it matches the price of one product, it is "
                "taken off that product. If not, it is spread over the whole order.")
        if costs.refunded_goods_resold:
            body += " Refunded goods are counted as back on the shelf."
        elif r["resold_value"]:
            body += (f" Refunded goods are counted as lost. If all of them went back on the shelf in good condition, "
                     f"the shop earned {money.round(r['resold_value'])} more.")
        add("Refunds.", body)
    body = "Taken from the products file as it is today. If a supplier changed prices during the period, the page does not know."
    if r["no_cost"]:
        body += f" No cost was found for {listing([p.name for p in r['no_cost'][:6]] + ([str(len(r['no_cost']) - 6) + ' more'] if len(r['no_cost']) > 6 else []))}. It is shown as unknown, never as zero."
    add("Product costs.", body)
    if r["postage"] is not None:
        add("Postage.", f"{money.full(r['postage'])} over {count(r['shipped_orders'], 'posted order')}, the same for every order, then split by the number of items in it.")
    if r["fees"] is not None:
        rule = (f"{costs.fee_percent.normalize():f}% plus {money.full(costs.fee_fixed)} an order. " if costs.fee_percent is not None else "The total you gave. ")
        add("Payment fees.", rule + "Card fees are not returned when an order is refunded or cancelled, so they stay as a cost.")
    if r["not_adding_up"]:
        add("Check this.", f"In {count(len(r['not_adding_up']), 'order')} the columns do not add up to the total: "
            f"{listing(r['not_adding_up'][:5])}. The difference is shown under tips and other charges.")
    if r["over_refunded"]:
        add("Check this.", f"More was refunded than paid on {listing(r['over_refunded'][:5])}. Only the paid amount was taken off.")
    if r["no_date"]:
        add("Dates.", f"{count(r['no_date'], 'order')} had no readable date and is missing from the chart by date, but not from the totals.")
    for note in notes:
        add("File.", note)
    add("What this is.", "A summary to help you decide. It is not bookkeeping, tax advice or an audit. "
        "Compare it with your own books before you act on it.")
    add("Privacy.", "This page was made on this computer. It holds no customer names, emails or addresses.")
    return f"""<section>
<h2>How this was counted</h2>
<div class="notes">
{"".join(text)}</div>
</section>
"""
