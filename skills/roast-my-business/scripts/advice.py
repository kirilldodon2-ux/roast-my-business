"""Picks the three things worth doing next.

Each rule looks at one kind of problem and says how much money is at stake.
The three largest are printed, one of each kind, so the page never repeats
itself. The numbers in the text always come from the same results as the page.
"""
import math

from words import count, day, listing, variant


def reason(product):
    """Which single thing, if it went away, would turn this loss into a profit?"""
    if product.earned >= 0:
        return None
    causes = {"refunds": product.refunds, "discounts": product.discounts,
              "postage": product.postage - product.delivery_paid}
    enough = {name: size for name, size in causes.items() if product.earned + size > 0}
    return max(enough, key=enough.get) if enough else "price"


def break_even(product):
    """How much the price has to go up so that a loss ends, if discounts, refunds and tax stay the same share of it."""
    if product.earned >= 0 or product.sales <= 0 or not product.units:
        return None
    return math.ceil(-product.earned / product.units * product.full_price / product.sales)


def three_things(result, money):
    rules = [losing_product, running_out, costly_code, missing_cost, postage_gap, heavy_ads, best_seller, waiting_orders]
    found = [advice for rule in rules if (advice := rule(result, money))]
    return [(title, text) for _, title, text in sorted(found, key=lambda a: -a[0])[:3]]


def losing_product(result, money):
    losing = [p for p in result["products"] if p.cost_known and p.earned < 0 and p.units]
    if not losing:
        return None
    worst = min(losing, key=lambda p: p.earned)
    stake = -sum(p.earned for p in losing)
    loss, cause = money.round(-worst.earned), reason(worst)
    each, more = -round(worst.earned / worst.units), break_even(worst)
    if cause == "refunds":
        title = f"Find out why the {worst.name} comes back"
        text = (f"{money.round(worst.refunds)} of its {money.round(worst.sales + worst.refunds)} in sales was refunded, and it lost "
                f"{loss}. Check the packing and the photos. If that does not help, stop selling it.")
    elif cause == "discounts":
        title = f"Leave the {worst.name} out of discounts"
        text = (f"It lost {loss}, and discounts took {money.round(worst.discounts)}. At full price it would have "
                f"made money.")
    elif cause == "postage":
        title = f"Do not post the {worst.name} on its own"
        text = (f"It lost {loss} because posting it costs more than it brings in. Sell it as an add-on or in a set"
                + (f", or raise the price by about {money.full(more)}." if more else "."))
    else:
        title = f"Raise the price of the {worst.name}"
        text = (f"It lost {loss}: {money.full(each)} on each one sold. The price is too close to what it costs you. "
                + (f"With the same discounts and refunds it has to go up by about {money.full(more)} just to break even." if more else "Raise it or stop selling it."))
    return stake, title, text


def running_out(result, money):
    earning = {p.name: p.earned / p.units for p in result["products"] if p.units and p.earned > 0 and p.cost_known}
    soon = [row for row in result["stock"] if row["days"] <= 21 and row["product"] in earning]
    if not soon:
        return None
    soon.sort(key=lambda row: -row["per_week"] * earning[row["product"]])
    stake = sum(4 * row["per_week"] * earning[row["product"]] for row in soon)
    first = min(soon[:2], key=lambda row: row["days"])
    names = listing(variant(row["name"]) for row in soon[:2])
    weekly = round(sum(row["per_week"] * earning[row["product"]] for row in soon[:2]))
    when = "is already sold out" if first["days"] == 0 else f"will be gone around {day(first['date'])}" if first["date"] else f"lasts {count(first['days'], 'day')}"
    text = (f"At the pace of the last {result['stock_days']} days, {variant(first['name'])} {when}. "
            f"{'Together they earn' if len(soon) > 1 else 'It earns'} about {money.round(weekly)} a week.")
    return stake, f"Reorder {names}", text


def costly_code(result, money):
    codes = {code: entry for code, entry in result["codes"].items() if code}
    plain = result["codes"].get("")
    if not codes or not plain or plain[1] <= 0:
        return None
    usual = plain[2] / plain[1]
    worst, stake = None, 0
    for code, (orders, income, earned, _) in codes.items():
        gap = income * usual - earned
        if orders >= 5 and income > 0 and earned / income < usual / 2 and gap > stake:
            worst, stake = code, gap
    if not worst:
        return None
    orders, income, earned, _ = codes[worst]
    kept = f"kept {money.out_of_each(earned, income)}" if earned > 0 else f"lost {money.round(-earned)}"
    text = (f"The {count(orders, 'order')} with this code {kept} before ads. Orders without a code kept "
            f"{money.out_of_each(plain[2], plain[1])}. Next time offer less, or leave out the thin-margin products.")
    return stake, f"Make the {worst} discount smaller", text


def missing_cost(result, money):
    unknown = result["no_cost"]
    if not unknown:
        return None
    sales = sum(p.sales for p in unknown)
    known = sum(p.sales for p in result["products"] if p.cost_known)
    stake = sales * (result["goods_cost"] / known if known > 0 else 1)
    names = listing([p.name for p in unknown[:2]] + ([f"{len(unknown) - 2} more"] if len(unknown) > 2 else []))
    text = (f"{money.round(sales)} of sales has no cost behind it, so nobody can say if it made money. "
            f"Fill in “Cost per item” in Shopify and run this page again.")
    return stake, f"Write down what {names} {'costs' if len(unknown) == 1 else 'cost'} you", text


def postage_gap(result, money):
    if result["postage"] is None:
        return None
    gap = result["postage"] - result["delivery_paid"]
    if gap <= 0 or gap < result["money_in"] * 0.12:
        return None
    each = gap // max(result["shipped_orders"], 1)
    text = (f"Customers paid {money.round(result['delivery_paid'])} for delivery and it cost you {money.round(result['postage'])}. "
            f"The gap is {money.full(each)} an order. A higher free-delivery limit would close part of it.")
    return gap / 4, "Charge a little more for delivery", text


def heavy_ads(result, money):
    ads = result["ads"]
    if not ads or ads * 10 < result["before_shared"] * 4:
        return None
    text = (f"Before ads the shop earned {money.round(result['before_shared'])}. Ads took {money.round(ads)} of it. "
            f"Pause the weakest campaign for two weeks and see if orders fall.")
    return ads / 5, "Test spending less on ads", text


def best_seller(result, money):
    best = next(iter(result["products"]), None)
    if not best or best.earned <= 0 or not best.cost_known:
        return None
    text = (f"It earned {money.round(best.earned)}, more than any other product, {money.full(round(best.earned / best.units))} on each "
            f"one sold. Put it first on the home page and in the next email.")
    return best.earned / 50, f"Show the {best.name} first", text


def waiting_orders(result, money):
    if not result["waiting_total"]:
        return None
    text = (f"{count(result['waiting'], 'order')} worth {money.round(result['waiting_total'])} "
            f"{'is' if result['waiting'] == 1 else 'are'} still unpaid and not counted here. A short reminder is often enough.")
    return result["waiting_total"] / 4, "Ask for the unpaid orders", text
