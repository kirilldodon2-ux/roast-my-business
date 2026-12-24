"""Run with: python3 -m unittest discover tests"""
import csv
import json
import random
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal

from shop import SKILL, costs_file, order, orders_file, text_file

from advice import break_even
from earnings import Costs, work_out
from facts import make_facts
from mercy import build
from read_export import ReportError, money, read_orders, read_products
from second_count import second_count

EXAMPLES = SKILL / "examples"
CARD = dict(fee_percent=Decimal("2.9"), fee_fixed=30)


def run(orders_path, products_path=None, **costs):
    orders, notes = read_orders(orders_path)
    items = read_products(products_path, "USD") if products_path else []
    result = work_out(orders, items, Costs(**costs))
    page = build(result, "Test Shop", notes)
    assert "@example.com" not in page
    return result, notes, page


class ByHand(unittest.TestCase):
    """Ten orders worked out on paper. Every figure below was added up by hand first."""

    def test_the_paper_shop(self):
        path = orders_file(
            # 20 + 5 - 8 goods - 5 postage - 1.03 fee = 10.97
            order("#1", [("Mug", 2, 10)], 25, Shipping=5),
            # tax on top: 45 - 20 - 5 - 1.87 = 18.13
            order("#2", [("Pan", 1, 50)], 54, Subtotal=45, Discount_Amount=5, Discount_Code="TEN", Taxes=9),
            # tax inside, the mug came back: 41.67 - 24 - 5 - 2.04 = 10.63
            order("#3", [("Pan", 1, 50), ("Mug", 1, 10)], 60, Taxes=10, Refunded_Amount=10, Financial_Status="partially_refunded"),
            # no cost for tea: 18 + 5 - 5 - 0.97 = 17.03
            order("#4", [("Tea", 3, 6)], 23, Shipping=5),
            # all of it went back: 0 - 20 - 5 - 1.90 = -26.90
            order("#5", [("Pan", 1, 50)], 55, Shipping=5, Refunded_Amount=55, Financial_Status="refunded"),
            # cancelled after payment: only the fee is left, -0.59
            order("#6", [("Mug", 1, 10)], 10, Refunded_Amount=10, Financial_Status="refunded", Cancelled_at="2026-10-06"),
            order("#7", [("Pan", 1, 50)], 50, Payment_Method="(for testing) Bogus Gateway"),
            order("#8", [("Pan", 1, 50)], 50, Financial_Status="pending"),
            order("#9", [("Pan", 1, 50)], 50, Currency="EUR"),
            # a 3.00 refund that fits no product is spread: 57 - 24 - 5 - 2.04 = 25.96
            order("#10", [("Pan", 1, 50), ("Mug", 1, 10)], 60, Refunded_Amount=3, Financial_Status="partially_refunded"))
        r, _, page = run(path, costs_file(Mug="4.00", Pan="20.00"), postage_per_order=500, ads=2000, **CARD)
        self.assertEqual(r["money_in"], 19167)
        self.assertEqual(r["goods_cost"], 9600)
        self.assertEqual(r["postage"], 3000)
        self.assertEqual(r["fees"], 1044)
        self.assertEqual(r["before_shared"], 5523)
        self.assertEqual(r["earned"], 3523)
        self.assertEqual(r["tax_collected"], 900 + 833)
        products = {p.name: p for p in r["products"]}
        self.assertEqual((products["Mug"].sales, products["Mug"].cost), (2950, 1600))
        self.assertEqual((products["Pan"].sales, products["Pan"].cost), (13417, 8000))
        self.assertFalse(products["Tea"].cost_known)
        self.assertEqual((r["orders"], r["tests"], r["cancelled"], r["waiting"], r["foreign"]), (6, 1, 1, 1, {"EUR": 1}))
        self.assertIn("at most", page)  # tea is a tenth of the sales, so the headline must not sound final


class Twice(unittest.TestCase):
    """The same shop counted by two programs that share no code."""

    def test_example_shop(self):
        from fractions import Fraction
        path, products = SKILL / "examples/orders_export.csv", SKILL / "examples/products_export.csv"
        with open(products, newline="", encoding="utf-8") as handle:
            costs = {row["SKU"]: row["Cost per item"] for row in csv.DictReader(handle)}
        r, _, _ = run(path, products, postage_total=741200, ads=1140000, other=[("Packaging", 61000)], **CARD)
        money_in, tax, earned, spread = second_count(path, costs, Fraction("2.9"), 30, 0, 1140000 + 61000 + 741200, "GFT-050")
        self.assertLessEqual(abs(r["money_in"] - money_in), spread)
        self.assertLessEqual(abs(r["earned"] - earned), spread)
        self.assertEqual(r["money_in"] + r["tax_collected"], money_in + tax)
        self.assertEqual(r["earned"] + r["tax_collected"], earned + tax)
        self.assertEqual(r["earned"], 652084)

    def test_three_hundred_random_shops(self):
        from fractions import Fraction
        dice = random.Random(20261224)
        for shop in range(300):
            names = [f"P{i}" for i in range(dice.randint(1, 6))]
            price = {n: dice.randint(100, 9000) for n in names}
            costs = {n: f"{dice.randint(0, price[n]) / 100:.2f}" for n in names if dice.random() < .85}
            inside, rate, blocks = dice.random() < .5, dice.choice([0, 8, 19, 20]), []
            for number in range(dice.randint(1, 25)):
                lines = [(n, dice.randint(1, 4), price[n] / 100) for n in dice.sample(names, dice.randint(1, min(3, len(names))))]
                full = sum(q * price[n] for n, q, _ in lines)
                discount = dice.choice([0, 0, full // 10, full // 3, full])
                subtotal, shipping = full - discount, dice.choice([0, 0, 495, 1200])
                tax = (subtotal + shipping) * rate // (100 + rate) if inside else subtotal * rate // 100
                total = subtotal + shipping + (0 if inside else tax)
                back = dice.choice([0, 0, 0, 0, total, dice.randint(0, total)])
                date = datetime(2026, 9, 1, 9) + timedelta(days=dice.randint(0, 80))
                blocks.append(order(f"#{number}", lines, f"{total / 100:.2f}", Subtotal=f"{subtotal / 100:.2f}",
                                    Shipping=f"{shipping / 100:.2f}", Taxes=f"{tax / 100:.2f}", Discount_Amount=f"{discount / 100:.2f}",
                                    Refunded_Amount=f"{back / 100:.2f}", Created_at=date.strftime("%Y-%m-%d %H:%M:%S +0200"),
                                    Financial_Status="partially_refunded" if back else "paid",
                                    Cancelled_at="2026-12-01" if dice.random() < .05 else ""))
            path = orders_file(*blocks, name="random.csv")
            if all(b[0]["Cancelled at"] for b in blocks):
                continue
            with self.subTest(shop=shop):
                r, _, _ = run(path, costs_file("random-costs.csv", **costs) if costs else None, postage_per_order=450, ads=1000, **CARD)
                money_in, tax, earned, spread = second_count(path, costs, Fraction("2.9"), 30, 450, 1000)
                # A refund that fits no product is split between goods and tax, and the split can move one cent.
                # Together the two must agree exactly.
                self.assertEqual(r["money_in"] + r["tax_collected"], money_in + tax)
                self.assertEqual(r["earned"] + r["tax_collected"], earned + tax)
                self.assertLessEqual(abs(r["money_in"] - money_in), spread, "money in")
                self.assertLessEqual(abs(r["tax_collected"] - tax), spread, "tax")
                self.assertLessEqual(abs(r["earned"] - earned), spread, "earned")
                self.assertEqual(sum(p.earned for p in r["products"]) - r["loose_fees"], r["before_shared"])
                self.assertEqual(sum(day[1] for day in r["days"].values()), r["before_shared"])


class OddFiles(unittest.TestCase):

    def stops(self, words, path, products=None):
        with self.assertRaises(ReportError) as problem:
            run(path, products)
        self.assertIn(words, str(problem.exception))

    def test_files_that_must_be_refused(self):
        self.stops("not a CSV", text_file("a.csv", "PK\x03\x04rest"))
        self.stops("empty", text_file("b.csv", "  \n"))
        self.stops("does not look like", text_file("c.csv", "Name,Total\n#1,5\n"))
        self.stops("two ways", orders_file(order("#1", [("Mug", 1, "1,234")], 1234)))
        self.stops("two ways", orders_file(order("#1", [("Mug", 1, "1.234")], 1234)))
        self.stops("not an amount", orders_file(order("#1", [("Mug", 1, "ten")], 10)))
        self.stops("below zero", orders_file(order("#1", [("Mug", -1, 10)], 10)))
        self.stops("not found", SKILL / "nowhere.csv")
        self.stops("no real orders", orders_file(order("#1", [("Mug", 1, 10)], 10, Tags="test")))
        self.stops("Cost", orders_file(order("#1", [("Mug", 1, 10)], 10)), text_file("d.csv", "SKU,Price\nMug,3\n"))

    def test_other_ways_to_write_a_csv(self):
        plain = orders_file(order("#1", [("Mug", 1, 10), ("Pan", 1, 20)], 30))
        text = plain.read_text(encoding="utf-8")
        short = "\n".join(line.rstrip(",") for line in text.splitlines()) + "\n"
        for name, path in {"sep line": text_file("e.csv", "sep=,\r\n" + text), "utf-16": text_file("f.csv", text, "utf-16"),
                           "short rows": text_file("g.csv", short), "bom": text_file("h.csv", "\ufeff" + text),
                           "semicolons": orders_file(order("#1", [("Mug", 1, "10,00"), ("Pan", 1, "20,00")], "30,00", Subtotal="30,00"),
                                                     name="i.csv", delimiter=";")}.items():
            with self.subTest(name):
                self.assertEqual(run(path)[0]["money_in"], 3000)

    def test_a_note_with_commas_quotes_and_line_breaks(self):
        path = orders_file(order("#1", [("Mug, \"big\"\nblue", 1, 10)], 10))
        self.assertEqual(run(path)[0]["products"][0].name, "Mug, \"big\"\nblue")

    def test_the_same_order_twice_and_two_orders_with_one_name(self):
        one = order("#1", [("Mug", 1, 10)], 10)
        self.assertEqual(run(orders_file(one, one))[0]["orders"], 1)
        self.assertEqual(run(orders_file(one, order("#1", [("Pan", 1, 20)], 20, Id="77")), **CARD)[0]["money_in"], 3000)

    def test_refund_without_an_amount(self):
        r, notes, _ = run(orders_file(order("#1", [("Mug", 1, 10)], 10, Financial_Status="refunded", Refunded_Amount=""),
                                      order("#2", [("Mug", 1, 10)], 10)))
        self.assertEqual(r["money_in"], 1000)
        self.assertTrue(any("no refunded amount" in note for note in notes))

    def test_order_without_products(self):
        r, notes, _ = run(orders_file(order("#1", [("", "", "")], 40, Subtotal=40), order("#2", [("Mug", 1, 10)], 10)))
        self.assertEqual(r["money_in"], 5000)
        self.assertEqual(len(notes), 1)

    def test_only_gift_cards(self):
        products = text_file("gift.csv", "Title,URL handle,SKU,Cost per item,Gift card\nCard,card,Card,,TRUE\n")
        r, _, page = run(orders_file(order("#1", [("Card", 1, 50)], 55, Shipping=5)), products, postage_per_order=300, **CARD)
        self.assertEqual((r["gift_cards"], r["money_in"]), (5000, 500))
        self.assertEqual(r["earned"], 500 - 300 - 190)

    def test_gift_card_next_to_a_mug(self):
        products = text_file("gift.csv", "Title,URL handle,SKU,Cost per item,Gift card\nCard,card,Card,,TRUE\nMug,mug,Mug,4,FALSE\n")
        r, _, _ = run(orders_file(order("#1", [("Card", 1, 50), ("Mug", 1, 10)], 65, Shipping=5)), products)
        self.assertEqual((r["gift_cards"], r["money_in"], r["earned"]), (5000, 1500, 1100))

    def test_who_pays_card_fees(self):
        def fees(method, **costs):
            return run(orders_file(order("#1", [("Mug", 1, 10)], 10, Payment_Method=method)), **(costs or CARD))[0]["fees"]
        self.assertEqual(fees("Cash App Pay"), 59)
        self.assertEqual(fees("Cash on Delivery (COD)"), 0)
        self.assertEqual(fees("Gift Card + Shopify Payments"), 59)
        self.assertEqual(fees("Cash", fees_total=700), 700)  # a total the owner gave is never lost

    def test_nothing_is_known_about_costs(self):
        page = run(orders_file(order("#1", [("Mug", 1, 10)], 10)))[2]
        self.assertIn("not known yet", page)

    def test_delivery_money_does_not_hide_a_product_sold_below_cost(self):
        r, _, page = run(orders_file(order("#1", [("Needles", 2, 9.5)], 29, Shipping=10)), costs_file(Needles="11.00"))
        self.assertEqual((r["earned"], r["products"][0].earned), (2900 - 2200, 1900 - 2200))
        self.assertEqual(sum(day[1] for day in r["days"].values()), r["before_shared"])
        self.assertIn("earned at most", page)
        found = {f["id"]: f for f in make_facts(r, "Test Shop", [])["findings"]}
        self.assertEqual(found["loss_Needles"]["true"], "\u2212$1.50")
        self.assertIn("no_postage", found)

    def test_a_run_out_date_needs_the_day_of_the_products_file(self):
        orders = orders_file(order("#1", [("Yarn - Rust", 7, 10)], 70, Created_at="2026-11-01 10:00:00 +0200"),
                             order("#2", [("Yarn - Rust", 21, 10)], 210, Created_at="2026-11-28 10:00:00 +0200"))
        products = text_file("stock.csv", "Title,SKU,Option1 name,Option1 value,Cost per item,Inventory quantity\n"
                             "Yarn,Yarn - Rust,Colour,Rust,4,5\nYarn,Yarn - Moss,Colour,Moss,4,60\nLoom,Loom,Title,Default Title,90,3\n")
        def stock(day):
            found, _ = read_orders(orders)
            r = work_out(found, read_products(products, "USD"), Costs(), stock_date=day)
            facts = {f["id"]: f for f in make_facts(r, "Test Shop", [])["findings"]}
            return next(f for name, f in facts.items() if name.startswith("stock_")), build(r, "Test Shop", [])
        finding, page = stock(None)
        self.assertIn("lasts 5 days", " ".join(finding["say"]))
        self.assertNotIn("Christmas", " ".join(finding["say"]))
        finding, page = stock(date(2026, 12, 24))
        self.assertIn("29 December", " ".join(finding["say"]))
        self.assertIn("29 December", page)
        # the money is of the whole yarn, so the rust one may not be called the best earner while 60 others are there
        self.assertEqual((finding["shown"], finding["true"]), ("Yarn, Rust", "5 left"))
        self.assertIn("60 left", " ".join(finding["say"]))
        self.assertIn("Not sold once in this period", page)
        self.assertIn("Loom (3 in stock)", page)

    def test_the_break_even_price_really_breaks_even(self):
        def earned(price):
            r = run(orders_file(order("#1", [("Needles", 10, price)], round(price * 9, 2), Discount_Code="TEN", Discount_Amount=price)), costs_file(Needles="8.90"))[0]
            return r["products"][0]
        loss = earned(9.5)
        more = break_even(loss) / 100
        self.assertLess(loss.earned, 0)
        self.assertGreaterEqual(earned(9.5 + more).earned, -5)
        self.assertLess(earned(9.5 + more - .1).earned, 0)

    def test_no_sentence_names_a_cost_that_was_not_given(self):
        r = run(orders_file(order("#1", [("Mug", 10, 10)], 100)), costs_file(Mug="2"), ads=5000)[0]
        say = next(f for f in make_facts(r, "Test Shop", [])["findings"] if f["id"] == "ads")["say"]
        self.assertIn("After products $80", say[0])

    def test_every_amount_of_a_finding_is_in_its_sentences(self):
        for finding in json.loads((EXAMPLES / "facts.json").read_text(encoding="utf-8"))["findings"]:
            text = " ".join([*finding["say"], finding["shown"], finding["true"]])
            for number in finding["numbers"]:
                if "." not in number:
                    self.assertIn(number.lstrip("\u2212"), text, finding["id"])

    def test_one_sku_with_two_costs_is_unknown(self):
        r = run(orders_file(order("#1", [("Mug", 1, 10)], 10)), text_file("two.csv", "SKU,Cost\nMug,3\nMug,4\n"))[0]
        self.assertFalse(r["products"][0].cost_known)

    def test_people(self):
        path = orders_file(order("#1", [("Mug", 1, 10)], 10, Email="A@example.com", Accepts_Marketing="yes"),
                           order("#2", [("Mug", 1, 10)], 10, Email="a@example.com"), order("#3", [("Mug", 1, 10)], 10, Email=""),
                           order("#4", [("Mug", 1, 10)], 10))
        self.assertEqual(run(path)[0]["people"], {"known": 2, "back": 1, "may_email": 1, "unknown_orders": 1})

    def test_amounts(self):
        for text, value in {"1,234.50": 123450, "1.234,50": 123450, "$12": 1200, "(5.00)": -500, "-5": -500, "0.125": 13, "": 0,
                            "1.234.567": 123456700, "1,234,567": 123456700}.items():
            self.assertEqual(money(text, 2, "x"), value, text)
        self.assertEqual(money("1500", 0, "x"), 1500)


if __name__ == "__main__":
    unittest.main()
