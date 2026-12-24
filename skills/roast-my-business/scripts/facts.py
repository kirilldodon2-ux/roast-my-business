"""Turns the count into findings: plain sentences the demon may use.

Every finding has an id. In the roast each joke names the ids it stands on,
and roast.py refuses a joke with a number that its findings do not contain.
Nothing here is funny on purpose. The jokes are written by the agent.
"""
from collections import defaultdict
from datetime import date, timedelta

from advice import break_even, reason
from mercy import how_sure
from words import Money, count, day, listing, period, variant


class Finding:
    """Collects sentences and remembers both ways to write each amount."""

    def __init__(self, money, name, about, stake=0):
        self.money, self.name, self.about, self.stake = money, name, about, stake
        self.shown = self.true = self.ask = ""
        self.say, self.numbers = [], []

    def amount(self, cents):
        self.numbers += [self.money.full(cents), self.money.round(cents)]
        return self.money.round(cents)

    def add(self, sentence):
        self.say.append(sentence)

    def plain(self):
        return {"id": self.name, "about": self.about, "at_stake": self.money.round(round(self.stake)), "shown": self.shown,
                "true": self.true, "say": self.say, "ask_about": self.ask, "numbers": sorted(set(self.numbers))}


def by_week(result):
    """[(Monday, orders, money in, earned before ads)] for the whole weeks of the period."""
    weeks = defaultdict(lambda: [0, 0, 0])
    for when, (income, earned, orders) in result["days"].items():
        week = weeks[when - timedelta(days=when.weekday())]
        week[0] += orders
        week[1] += income
        week[2] += earned
    return [(monday, *values) for monday, values in sorted(weeks.items())
            if monday >= result["start"] and monday + timedelta(days=6) <= result["end"]]


def make_facts(result, shop, notes):
    money = Money(result["currency"])
    found = [finding for rule in RULES for finding in rule(result, money)]
    found.sort(key=lambda finding: -finding.stake)
    length = (result["end"] - result["start"]).days + 1 if result["start"] else 0
    amounts = {"money_in": result["money_in"], "products": result["goods_cost"], "postage": result["postage"], "fees": result["fees"],
               "ads": result["ads"], "refunds": result["refunds"], "discounts": result["discounts"],
               "before_ads": result["before_shared"], "earned": result["earned"]}
    basics = Finding(money, "basics", "the whole shop")
    if length:
        basics.add(f"The file covers {period(result['start'], result['end'])}: {count(length, 'day')}, {count(length // 7, 'full week')}.")
        if length >= 14:
            basics.add(f"That is {basics.amount(round(result['earned'] * 7 / length))} earned in an average week.")
    basics.add(f"{count(result['orders'], 'paid order')}, {count(result['shipped_orders'], 'parcel')} posted, {count(result['units'], 'item')} sold.")
    basics.add(f"{basics.amount(result['money_in'])} came in and {basics.amount(result['earned'])} was earned.")
    not_given = [label for key, label in (("postage", "postage"), ("fees", "payment fees"), ("ads", "ads")) if result[key] is None]
    if not_given:
        basics.add(f"Not given, so not taken off: {listing(not_given)}.")
    if result["postage"] is None and result["delivery_paid"] > 0:
        basics.add(f"Customers paid {basics.amount(result['delivery_paid'])} for delivery. It is inside the earned figure, but in no product, because the postage is not given.")
    if result["ads"]:
        basics.add(f"Ads cost {basics.amount(result['ads'])}.")
    trust = how_sure(result)
    if trust != "known":
        basics.add("Some costs are missing, so the true earned figure is lower. Say so when you use it." if trust == "at most"
                   else "No product has a cost, so what was earned is not known. Do not claim a profit.")
    return {
        "shop": shop, "currency": result["currency"], "period": period(result["start"], result["end"]) if result["start"] else "",
        "how_sure": trust,
        "amounts": {key: {"cents": value, "text": money.round(value)} for key, value in amounts.items() if value is not None},
        "basics": basics.plain(), "findings": [finding.plain() for finding in found], "notes": notes,
    }


# ------------------------------------------------------------------ the rules

def nobody_came_back(r, money):
    people = r["people"]
    length = (r["end"] - r["start"]).days + 1 if r["start"] else 0
    if people["known"] < 20 or length < 28 or people["back"] * 10 > people["known"]:
        return
    f = Finding(money, "came_back", "customers who bought once", max(r["ads"] or 0, r["earned"]) / 2)
    f.shown, f.true = f"{people['known']:,} customers", f"{people['back']:,} came back"
    f.add(f"{count(people['known'], 'different person', 'different people')} bought in these {length} days. {people['back']:,} of them bought again.")
    f.add("Somebody who bought before this period looks like a new customer in the file.")
    if r["ads"]:
        f.add(f"Ads cost {f.amount(round(r['ads'] / r['orders']))} for each order.")
    if people["may_email"] is not None:
        f.add(f"{people['may_email']:,} of them agreed to get emails.")
    f.ask = "what the shop does after the first order to bring people back"
    yield f


def people_come_back(r, money):
    people = r["people"]
    if people["known"] < 20 or people["back"] * 4 < people["known"]:
        return
    f = Finding(money, "loyal", "something good: customers who return")
    f.shown, f.true = f"{people['known']:,} customers", f"{people['back']:,} came back"
    f.add(f"{people['back']:,} of {people['known']:,} customers bought more than once in this period.")
    f.ask = "what those people like, and whether the owner ever asked them"
    yield f


def ads_eat_it(r, money):
    if not r["ads"] or r["before_shared"] <= 0 or r["ads"] * 10 < r["before_shared"] * 4:
        return
    f = Finding(money, "ads", "ads against what the owner keeps", r["ads"])
    f.shown, f.true = f"{money.round(r['money_in'])} in sales", f"{f.amount(r['earned'])} kept"
    paid = ["products"] + [label for key, label in (("postage", "postage"), ("fees", "fees")) if r[key] is not None]
    f.add(f"After {listing(paid)} {f.amount(r['before_shared'])} was left. Ads took {f.amount(r['ads'])}, "
          f"{money.out_of_each(r['ads'], r['before_shared'])} of it.")
    if r["other"]:
        f.add(f"{listing(label for label, _ in r['other'])} took {f.amount(sum(amount for _, amount in r['other']))} more.")
    f.add(f"The owner kept {f.amount(r['earned'])}.")
    f.ask = "which customers would have come without ads, and how the owner knows"
    yield f


def busy_and_poor(r, money):
    weeks = by_week(r) if r["start"] else []
    if len(weeks) < 5:
        return
    busiest = max(weeks, key=lambda week: week[1])
    place = sorted(week[3] for week in weeks).index(busiest[3]) + 1
    if place * 3 > len(weeks):
        return
    usual = sum(week[3] for week in weeks) / len(weeks)
    f = Finding(money, "busiest_week", "the busiest week", usual - busiest[3])
    f.shown, f.true = "Your busiest week", f.amount(busiest[3])
    f.add(f"The week of {day(busiest[0])} had {count(busiest[1], 'order')}, more than any other, and brought in {f.amount(busiest[2])}.")
    where = "the least" if place == 1 else f"number {place} from the bottom"
    f.add(f"It left {f.amount(busiest[3])} before ads, {where} of all {len(weeks)} weeks. An average week left {f.amount(round(usual))}.")
    f.ask = "whose idea that week was and what it was for"
    yield f


def expensive_code(r, money):
    plain = r["codes"].get("")
    if not plain or plain[1] <= 0:
        return
    usual = plain[2] / plain[1]
    for code, (orders, income, earned, taken) in r["codes"].items():
        if code and orders >= 5 and income > 0 and earned / income < usual * .7:
            f = Finding(money, f"code_{code}", f"the discount code {code}", income * usual - earned)
            f.shown = f"{count(orders, 'order')} with {code}"
            kept = f"kept {money.out_of_each(earned, income)}" if earned > 0 else f"lost {f.amount(-earned)}"
            f.true = money.out_of_each(earned, income).split(" of ")[0] if earned > 0 else f.amount(earned)
            f.add(f"{count(orders, 'order')} with the code {code} {kept} before ads. The code took {f.amount(taken)} off the price.")
            f.add(f"Orders without a code kept {money.out_of_each(plain[2], plain[1])}.")
            f.ask = "what the discount was supposed to bring"
            yield f


def comes_back_broken(r, money):
    for p in r["products"]:
        sold_for = p.sales + p.refunds
        if p.units >= 10 and sold_for > 0 and p.refunds * 5 >= sold_for:
            f = Finding(money, f"refunds_{p.name}", f"refunds of the {p.name}", p.refunds)
            f.shown, f.true = f"{p.units:,} sold: {p.name}", money.out_of_each(p.refunds, sold_for).split(" of ")[0]
            f.add(f"{p.units:,} pieces of the {p.name} were sold. {f.amount(p.refunds)} of the {f.amount(sold_for)} they brought in was "
                  f"refunded, {money.out_of_each(p.refunds, sold_for)}.")
            if p.cost_known:
                f.add(f"After everything the {p.name} {'earned' if p.earned >= 0 else 'lost'} {f.amount(abs(p.earned))} before ads.")
            f.add("The file does not say why people wanted their money back.")
            f.ask = "what is wrong with it"
            yield f


def sold_at_a_loss(r, money):
    for p in r["products"]:
        if not p.cost_known or not p.units:
            continue
        why = reason(p)
        if why in (None, "refunds"):
            continue
        f = Finding(money, f"loss_{p.name}", f"the {p.name} loses money", -p.earned)
        f.shown, f.true = f"{p.units:,} sold: {p.name}", f.amount(round(p.earned / p.units))
        f.add(f"{p.units:,} pieces of the {p.name} were sold and lost {f.amount(-p.earned)} together, {f.amount(-round(p.earned / p.units))} "
              f"on each one, before ads.")
        f.add(f"One brings in {f.amount(round(p.sales / p.units))} on average, after discounts and refunds and without tax. It costs {f.amount(round(p.cost / p.units))} to buy.")
        if r["tax_included"]:
            f.add("The prices in the shop include tax, and tax is not the shop's money.")
        if why == "discounts":
            f.add(f"Discounts took {f.amount(p.discounts)}. Without them it would have earned money.")
        elif why == "postage":
            f.add(f"Posting it cost {f.amount(p.postage - p.delivery_paid)} more than customers paid for delivery.")
        else:
            f.add("The price is too close to the cost, or below it.")
        if raise_by := break_even(p):
            f.add(f"With the same discounts and refunds the price would have to go up by about {f.amount(raise_by)} to break even.")
        f.ask = "raise the price, sell it only in a set, or stop"
        yield f


def free_delivery(r, money):
    if r["postage"] is None:
        return
    gap = r["postage"] - r["delivery_paid"]
    if gap <= 0 or gap * 100 < r["money_in"] * 5:
        return
    f = Finding(money, "delivery", "who pays for delivery", gap)
    f.shown, f.true = "Free delivery" if r["free_delivery"] else "Cheap delivery", f.amount(gap)
    f.add(f"Posting {count(r['shipped_orders'], 'order')} cost {f.amount(r['postage'])}. Customers paid {f.amount(r['delivery_paid'])} of it, the shop "
          f"paid the other {f.amount(gap)}.")
    f.add(f"{count(r['free_delivery'], 'order')} went out with free delivery.")
    if r["earned"] > 0:
        f.add(f"What the shop paid for delivery is {round(gap / r['earned'] * 100)}% of what it earned.")
    f.ask = "from what order size free delivery makes sense"
    yield f


def postage_not_given(r, money):
    if r["postage"] is not None or not r["shipped_orders"]:
        return
    f = Finding(money, "no_postage", "the postage bill is missing", r["money_in"] * .02)
    f.shown, f.true = f"{count(r['shipped_orders'], 'parcel')} posted", "Postage: ?"
    f.add(f"{count(r['shipped_orders'], 'parcel')} were posted and nobody said what that cost.")
    f.add(f"Customers paid {f.amount(r['delivery_paid'])} for delivery. {count(r['free_delivery'], 'order')} went out with free delivery.")
    f.ask = "what it costs to post one parcel"
    yield f


def nobody_knows_the_cost(r, money):
    unknown = r["no_cost"]
    if not unknown:
        return
    sales = sum(p.sales for p in unknown)
    f = Finding(money, "no_cost", "products without a cost", sales / 2)
    units = sum(p.units for p in unknown)
    f.shown, f.true = f"{units:,} sold: {unknown[0].name}" if len(unknown) == 1 else f"{len(unknown)} products", "Cost: ?"
    f.add(f"{listing([p.name for p in unknown[:3]] + ([f'{len(unknown) - 3} more'] if len(unknown) > 3 else []))}: {count(units, 'piece')} sold for "
          f"{f.amount(sales)} and no cost on file, so nobody can say if they earn anything.")
    f.ask = "what one piece costs to buy"
    yield f


def nearly_gone(r, money):
    earning = {p.name: (place, p) for place, p in enumerate(r["products"], 1) if p.units and p.earned > 0 and p.cost_known}
    soon = [row for row in r["stock"] if row["days"] <= 21 and row["product"] in earning]
    for row in sorted(soon, key=lambda row: earning[row["product"]][0])[:2]:
        place, p = earning[row["product"]]
        f = Finding(money, f"stock_{row['name']}", f"stock of the {variant(row['name'])}", 4 * row["per_week"] * p.earned / p.units)
        # the money belongs to the whole product, so one colour of it may not carry the title while the others are on the shelf
        f.shown = variant(row["name"]) if row["others"] or place > 5 else "Your best earner" if place == 1 else f"Your number {place} earner"
        f.true = f"{max(row['stock'], 0)} left"
        pace = f"about {round(row['per_week'])} a week" if row["per_week"] >= 1.5 else "about 1 a week"
        f.add(f"{variant(row['name'])}: {max(row['stock'], 0)} left, {pace} sold in the last {r['stock_days']} days.")
        f.add(f"The {p.name} earned {f.amount(p.earned)} before ads, number {place} of all products.")
        if row["others"]:
            f.add(f"That is all kinds of it together. The other kinds have {row['others']:,} left.")
        if row["days"] and not row["date"]:
            f.add(f"At this pace it lasts {count(row['days'], 'day')} from the day the products file was exported. That day was not given, so name no date.")
        elif row["days"]:
            f.add(f"At this pace the last one goes around {day(row['date'])}.")
            christmas = date(row["date"].year, 12, 25)
            if row["date"] < christmas and (christmas - r["stock_date"]).days <= 60:
                f.add(f"Christmas is {(christmas - row['date']).days} days after that.")
            f.add(f"Counted from {day(r['stock_date'])}, the day the products file was exported. Compare it with today.")
        f.add("The file does not say whether more is already on its way.")
        f.ask = "whether the reorder is placed"
        yield f


def asleep(r, money):
    if not r["asleep"] or not r["products"]:
        return
    worth = sum(stock * (cost or 0) for _, stock, cost in r["asleep"])
    pieces = sum(stock for _, stock, _ in r["asleep"])
    f = Finding(money, "asleep", "stock that never sells", worth / 3)
    f.shown, f.true = f"{count(pieces, 'piece')} in stock", "0 sold"
    names = [variant(name) for name, _, _ in sorted(r["asleep"], key=lambda row: -row[1] * (row[2] or 0))]
    f.add(f"{count(len(names), 'product')} in stock did not sell once in this period: "
          f"{listing(names[:3] + ([f'{len(names) - 3} more'] if len(names) > 3 else []))}.")
    if worth:
        f.add(f"{count(pieces, 'piece')} are lying there. They cost {f.amount(worth)} to buy.")
    f.add("The file does not say when they arrived. New stock is not dead stock.")
    f.ask = "why these are still here"
    yield f


def owed(r, money):
    if r["waiting_total"]:
        f = Finding(money, "unpaid", "orders nobody paid for", r["waiting_total"] / 2)
        f.shown, f.true = count(r["waiting"], "order"), "Not paid"
        f.add(f"{count(r['waiting'], 'order')} worth {f.amount(r['waiting_total'])} {'is' if r['waiting'] == 1 else 'are'} waiting for payment. They are not in any other figure.")
        f.ask = "whether anybody sent a reminder"
        yield f
    if r["cancelled_kept"]:
        f = Finding(money, "not_returned", "money kept on cancelled orders", r["cancelled_kept"] * 2)
        f.shown, f.true = "Cancelled orders", f.amount(r["cancelled_kept"])
        f.add(f"{f.amount(r['cancelled_kept'])} was paid on cancelled orders and, by this file, never given back. It is the customers' money.")
        f.ask = "why it was not returned"
        yield f


def best_product(r, money):
    known = [p for p in r["products"] if p.cost_known and p.earned > 0]
    if not known:
        return
    best = known[0]
    f = Finding(money, "right", "the thing the owner did right")
    f.shown, f.true = best.name, f.amount(best.earned)
    f.add(f"The {best.name} earned {f.amount(best.earned)} before ads, more than any other product, {f.amount(round(best.earned / best.units))} on each one.")
    if len(known) > 1:
        times = best.earned / known[1].earned
        f.add(f"The next one, the {known[1].name}, earned {f.amount(known[1].earned)}" + (f", so the best one earned {times:.1f} times as much." if times >= 1.3 else "."))
        share = round(best.earned / sum(p.earned for p in known) * 100)
        f.add(f"It brings {share}% of the profit of all products that earn.")
    f.ask = "why it is not shown first everywhere"
    yield f


RULES = [nobody_came_back, ads_eat_it, busy_and_poor, expensive_code, comes_back_broken, sold_at_a_loss, free_delivery,
         postage_not_given, nobody_knows_the_cost, nearly_gone, asleep, owed, best_product, people_come_back]
