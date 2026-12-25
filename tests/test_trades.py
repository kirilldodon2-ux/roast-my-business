"""The trader: counted by hand, counted twice, and never advised."""
import copy
import csv
import json
import random
import re
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

from shop import FOLDER, SKILL, text_file
from second_count_trades import second_count
from test_roast import quiet

import count_trades
import roast
from read_export import DECIMALS, ReportError
from read_trades import UnknownFile, moment, number, read_trades
from trade_facts import make_facts
from trade_mercy import build
from trade_results import work_out

EXAMPLE = SKILL / "examples" / "trader"
HEAD = "time,market,action,amount,price,fee,currency\n"


def counted(text, name="trades.csv", columns=None, zone=None, currency=None, **more):
    fills, money, notes = read_trades([text_file(name, text)], columns, currency)
    result = work_out(fills, money, 2, zone, **more)
    return result, notes


def finding(facts, name):
    return next((f for f in facts["findings"] if f["id"] == name), None)


class ByHand(unittest.TestCase):

    def test_a_small_trader(self):
        """10 at $5 (fee $1), 10 at $6 (fee $2). Then 15 sold at $8 (fee $3): 10 of the first, 5 of the second.
        First trade: 80 - 50 - 1 - 2 = 27. Second, the sold half: 40 - 30 - 1 - 1 = 8. Five are still open and cost $30."""
        r, notes = counted(HEAD + "2026-10-01 10:00:00,MOP,buy,10,5,1,USD\n2026-10-02 10:00:00,MOP,buy,10,6,2,USD\n2026-10-03 10:00:00,MOP,sell,15,8,3,USD\n")
        self.assertEqual([t.net for t in r["trades"]], [2700, 800])
        self.assertEqual([t.fees for t in r["trades"]], [300, 200])
        self.assertEqual([t.hours for t in r["trades"]], [48, 24])
        self.assertEqual((r["earned"], r["fees"], r["bought"], r["got_back"], r["most_at_once"]), (3500, 500, 8000, 12000, 11000))
        self.assertEqual(r["open"], [("MOP", 5, 3000)])
        self.assertEqual(notes, [])

    def test_a_market_that_ends(self):
        r, _ = counted(HEAD + "2026-10-01 10:00:00,Rain?,buy,100,0.9,0,USD\n2026-10-01 11:00:00,Snow?,buy,50,0.4,0,USD\n"
                              "2026-10-02 10:00:00,Rain?,settled,100,0,,USD\n2026-10-02 10:00:00,Snow?,settled,50,1,,USD\n")
        self.assertEqual({t.market: t.net for t in r["trades"]}, {"Rain?": -9000, "Snow?": 3000})
        sure = finding(make_facts(r, "T", []), "sure")
        self.assertEqual((sure["shown"], sure["true"]), ("90% sure", "$0"))
        self.assertIn("they would have made $10.00", " ".join(sure["say"]))

    def test_ended_but_still_open_in_the_file(self):
        text = HEAD + "2026-10-01 10:00:00,Rain?,buy,100,0.9,0,USD\n2026-10-01 10:00:00,MOP,buy,1,5,0,USD\n2026-10-02 10:00:00,MOP,sell,1,6,0,USD\n"
        self.assertEqual(counted(text)[0]["earned"], 100)
        r, _ = counted(text, ended={"Rain?": number("0", "")})
        self.assertEqual((r["earned"], r["open"]), (-8900, []))
        self.assertIsNone(next(t for t in r["trades"] if t.market == "Rain?").hours)
        self.assertRaises(ReportError, counted, text, ended={"Hail?": number("0", "")})


class Twice(unittest.TestCase):

    def compare(self, path, zone=None):
        fills, money, _ = read_trades([path])
        r, other = work_out(fills, money, 2, zone), second_count(path)
        self.assertEqual((r["earned"], r["fees"], r["bought"], len(r["won"]), len(r["lost"])), (other["net"], other["fees"], other["bought"], other["won"], other["lost"]))
        self.assertEqual(sum(t.net for t in r["trades"] if t.opened.hour < 5), other["nights"])
        self.assertAlmostEqual(median(t.hours for t in r["trades"]), median(other["hours"]), places=6)
        self.assertLessEqual(abs(other["cash"] * 100 - r["earned"]), len(r["trades"]) / 2)  # the plain money in and out says the same
        self.assertEqual(r["won_money"] - r["lost_money"] - r["fees"], r["earned"])         # the lines on the calm page add up
        self.assertEqual(r["earned"], sum(t.net for ts in r["markets"].values() for t in ts))
        self.assertFalse(r["open"] or r["unmatched"])
        return r

    def test_the_example(self):
        r = self.compare(EXAMPLE / "trades.csv")
        self.assertEqual((len(r["trades"]), r["fees"], round(r["earned"] / 100)), (127, 133700, 323))

    def test_three_hundred_random_traders(self):
        for seed in range(300):
            dice, rows, clock = random.Random(seed), [], datetime(2026, 9, 1)
            held = {}
            for _ in range(dice.randrange(2, 60)):
                clock += timedelta(minutes=dice.randrange(1, 3000))
                market = dice.choice("ABCDE")
                if held.get(market) and dice.random() < .5:
                    amount = held[market] if dice.random() < .4 else dice.randrange(1, held[market] + 1)
                    held[market] -= amount
                    rows.append([clock, market, "sell", amount])
                else:
                    amount = dice.randrange(1, 500)
                    held[market] = held.get(market, 0) + amount
                    rows.append([clock, market, "buy", amount])
            for market, amount in held.items():
                clock += timedelta(minutes=7)
                if amount:
                    rows.append([clock, market, dice.choice(["sell", "settled"]), amount])
            path = FOLDER / "random-trades.csv"
            with open(path, "w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["time", "market", "action", "amount", "price", "fee"])
                order = rows if seed % 2 else rows[::-1]  # exports begin with the oldest or with the newest
                writer.writerows([when, market, action, amount, round(dice.uniform(.01, 9), 4), round(dice.uniform(0, 3), 2)] for when, market, action, amount in order)
            with self.subTest(seed=seed):
                self.compare(path)


class Files(unittest.TestCase):

    def test_kraken(self):
        """The columns as Kraken's own help page lists them, checked on 25 December 2026."""
        head = '"txid","ordertxid","pair","time","type","ordertype","price","cost","fee","vol","margin","misc","ledgers"\n'
        text = (head + '"T1","O1","XXBTZEUR","2026-10-01 22:30:00.1234","buy","limit","100.0","50.0","0.1","0.5","0.0","",""\n'
                '"T2","O1","XXBTZEUR","2026-10-01 22:31:00.9","buy","limit","110.0","55.0","0.1","0.5","0.0","initiated",""\n'
                '"T3","O2","XXBTZEUR","2026-10-02 10:00:00","sell","market","120.0","120.0","0.2","1.0","0.0","",""\n'
                '"T4","O3","XXBTZEUR","2026-10-02 11:00:00","sell","market","120.0","120.0","0.2","1.0","24.0","",""\n'
                '"T5","O4","ETHXBT","2026-10-02 12:00:00","buy","market","0.03","0.03","0","1.0","0","",""\n')
        r, notes = counted(text, zone=ZoneInfo("Europe/Berlin"))
        self.assertEqual((r["currency"], len(r["trades"]), r["earned"], r["fees"]), ("EUR", 1, 1460, 40))
        self.assertEqual(r["trades"][0].opened.hour, 0)  # 22:30 in UTC is half past midnight in Berlin
        self.assertTrue(any("margin" in note for note in notes) and any("another coin" in note for note in notes))
        self.assertFalse(counted(text)[0]["hours_known"])  # UTC in the file and no zone given: nothing about nights

    def test_polymarket_activity(self):
        """The field names as Polymarket's own documentation lists them, checked on 25 December 2026."""
        def one(kind, side, size, price, when):
            return {"proxy_wallet": "0xabc", "timestamp": when, "condition_id": "0x1", "type": kind, "size": size, "usdc_size": size * price, "transaction_hash": f"0x{when}",
                    "price": price, "token_id": "1", "side": side, "title": "Will it rain?", "outcome": "Yes"}
        rows = [one("TRADE", "BUY", 100, .4, 1790000000), one("TRADE", "SELL", 40, .5, 1790003600), one("REDEEM", "", 60, 0, 1790007200)]
        r, notes = counted(json.dumps({"data": rows}), "activity.json")
        self.assertEqual((r["earned"], r["fees"], r["open"]), (400, None, [("Will it rain? (Yes)", 60, 2400)]))
        self.assertTrue(any("1 REDEEM" in note for note in notes))
        facts = make_facts(r, "T", notes)
        self.assertEqual(facts["how_sure"], "at most")
        self.assertIn("before fees", " ".join(facts["basics"]["say"]))
        self.assertNotIn("0xabc", json.dumps(facts) + build(r, "T", notes))

    def test_a_file_nobody_knows(self):
        text = f"Executed at,Contract,Held,Type,Qty,Price (c),Costs,Mail,Wallet\n10/14/2026 02:47,Rain,YES,Bought,100,92,$1.20,me@example.com,0x{'ab' * 20}\n" \
               "10/15/2026 09:00,Rain,YES,Settlement,100,0,,me@example.com,\n10/16/2026 09:00,,,Deposit,5,,,,\n"
        with self.assertRaises(UnknownFile) as problem:
            counted(text)
        said = str(problem.exception)
        self.assertIn("Type: Bought, Deposit, Settlement", said)
        self.assertNotIn("example.com", said)
        self.assertNotIn("abab", said)
        columns = {"time": "Executed at", "market": "Contract", "outcome": "Held", "action": "Type", "amount": "Qty", "price": "Price (c)", "fee": "Costs", "price_in_cents": True,
                   "time_format": "%m/%d/%Y %H:%M", "words": {"buy": "Bought", "settled": ["Settlement"]}, "ignore": ["Deposit"]}
        r, _ = counted(text, columns=columns)
        self.assertEqual((r["earned"], r["fees"], r["trades"][0].market), (-9320, 120, "Rain (YES)"))
        for change, words in (({"ignore": []}, "nobody explained 'Deposit'"), ({"time_format": None}, "cannot be read"), ({"price": "Preis"}, "no column 'Preis'"),
                              ({"colour": "x"}, "'colour' is not known")):
            with self.assertRaises(ReportError) as problem:
                counted(text, columns=columns | change)
            self.assertIn(words, str(problem.exception))

    def test_what_must_be_refused_or_named(self):
        row = "2026-10-01 10:00:00,MOP,buy,10,5,1,USD\n"
        for bad in ("2026-10-01 10:00:00,MOP,buy,0,5,1,USD\n", "2026-10-01 10:00:00,MOP,short,1,5,1,USD\n", "01/02/2026,MOP,buy,1,5,1,USD\n", '2026-10-01 10:00:00,MOP,buy,"1,234",5,1,USD\n',
                    "2026-10-01 10:00:00,MOP,buy,many,5,1,USD\n", "2026-10-01T10:00:00Z,MOP,buy,1,5,1,USD\n"):
            self.assertRaises(ReportError, counted, HEAD + row + bad)
        self.assertRaises(ReportError, counted, HEAD + row)  # nothing is finished yet
        r, notes = counted(HEAD + row + "2026-10-02 10:00:00,MOP,sell,12,6,1,USD\n2026-10-02 11:00:00,OLD,sell,5,6,1,USD\n2026-10-03 10:00:00,MOP,buy,1,5,1,EUR\n")
        self.assertEqual([(market, float(amount), money) for market, amount, money in r["unmatched"]], [("MOP", 2, 1200), ("OLD", 5, 3000)])
        self.assertTrue(any("EUR" in note for note in notes))
        self.assertIn("never bought in this file", build(r, "T", notes))

    def test_days_without_hours_are_not_nights(self):
        rows = "".join(f"2026-10-{n:02},MOP,buy,10,5,1,USD\n2026-10-{n + 1:02},MOP,sell,10,4,1,USD\n" for n in range(1, 25))
        r, notes = counted(HEAD + rows, zone=ZoneInfo("Europe/Berlin"))
        facts = make_facts(r, "T", notes)
        self.assertFalse(r["hours_known"])
        self.assertIsNone(finding(facts, "night") or finding(facts, "held"))
        self.assertIn("days but no hours", " ".join(facts["basics"]["say"]))
        calm = build(r, "T", notes)
        self.assertIn("days but no hours", calm)
        self.assertNotIn("midnight", calm)
        self.assertNotIn("usually kept", calm)

    def test_trades_paid_in_a_coin(self):
        fills, money, notes = read_trades([text_file("sol.csv", HEAD + "2026-10-01 10:00:00,MOP,buy,1000,0.0021,0.004,SOL\n2026-10-01 12:00:00,MOP,sell,1000,0.0018,0.004,SOL\n")])
        r = work_out(fills, money, DECIMALS[money])
        self.assertEqual((r["currency"], r["earned"]), ("SOL", -308))  # 1.8 - 2.1 - 0.008 = -0.308
        facts = make_facts(r, "T", notes)
        self.assertTrue(facts["care"])  # nobody here knows what a coin is worth
        self.assertIn("SOL\u00a00.308", " ".join(facts["basics"]["say"]))

    def test_numbers_and_times(self):
        for text, value in (("1,234.5", 1234.5), ("$0.92", .92), ("1e-7", 1e-7), ("12,345,678", 12345678), ("\u22125", -5), (".5", .5)):
            self.assertEqual(float(number(text, "")), value)
        for text in ("1,234", "1.234,50", "", "abc", "1 2 x"):
            self.assertRaises(ReportError, number, text, "")
        self.assertEqual(moment("1790000000", "").timestamp(), moment("1790000000123", "").timestamp())
        self.assertEqual(moment("2026-10-01T10:00:00.123+0200", "").utcoffset(), timedelta(hours=2))


class NoAdvice(unittest.TestCase):

    def setUp(self):
        self.text = json.loads((EXAMPLE / "roast.json").read_text(encoding="utf-8"))
        self.facts = json.loads((EXAMPLE / "facts.json").read_text(encoding="utf-8"))
        self.folder = Path(tempfile.mkdtemp(prefix="roast-trader-"))
        self.addCleanup(shutil.rmtree, self.folder)

    def problems(self, where="fact", say=None, facts=None, **top):
        text = copy.deepcopy(self.text) | top
        if say:
            text["items"][0][where] = say
        return "\n".join(roast.check(text, facts or self.facts, [], EXAMPLE)[0])

    def test_the_example_holds_up(self):
        self.assertEqual(self.problems(), "")

    def test_advice_forecasts_and_pushes_are_refused(self):
        for say in ("Now win it back.", "Double down, coward.", "Use leverage like a man.", "Go all in once.", "Next time place a bigger bet.", "You should sell on Fridays.", "Buy more of it.",
                    "It will go up again.", "Hold it until spring.", "Learn to cut your losses.", "To the moon with you.", "Get your money back tonight.", "Never sell a Thursday."):
            self.assertIn("never gets that", self.problems(say=say), say)
        for say in ("You bought it and sold it. Poorer.", "It came back once. You did not.", "Who told you that?"):
            self.assertEqual(self.problems(say=say), "", say)

    def test_no_corner_of_the_page_is_forgotten(self):
        for place in ("headline", "lede", "right", "ideas", "ask", "shown", "true"):
            text = copy.deepcopy(self.text)
            if place in ("headline", "lede"):
                text[place] = "Now win it back."
            elif place == "right":
                text["right"]["text"] = "Now win it back."
            elif place == "ideas":
                text["ideas"][0]["text"] = "Now win it back."
            else:
                text["items"][0][place] = "Win it back"
            self.assertIn("never gets that", "\n".join(roast.check(text, self.facts, [], EXAMPLE)[0]), place)

    def test_the_shop_may_still_be_told_to_sell(self):
        shop = {"kind": "shop", "basics": self.facts["basics"], "findings": self.facts["findings"], "amounts": self.facts["amounts"]}
        self.assertEqual(self.problems(say="Sell it in a set.", facts=shop), "")

    def test_a_wallet_address_is_refused(self):
        self.assertIn("wallet address", self.problems(say="You are 0x12ab34cd56ef7890."))

    def test_large_losses_wait_for_an_answer(self):
        rows = "".join(f"2026-10-{n:02} 10:00:00,MOP,buy,10,50,1,USD\n2026-10-{n:02} 12:00:00,MOP,sell,10,30,1,USD\n" for n in range(1, 13))
        r, notes = counted(HEAD + rows)
        facts = make_facts(r, "T", notes)
        self.assertTrue(facts["care"])
        self.assertFalse(self.facts["care"])
        for answer in (None, False, "yes", 1):
            self.assertIn("Any other answer: no roast", self.problems(facts=facts, can_afford=answer))
        self.assertNotIn("Any other answer", self.problems(facts=facts, can_afford=True))
        path = text_file("large.csv", HEAD + rows)
        self.assertIn("CARE", quiet(count_trades, path, "--out", self.folder)[1])
        self.assertIn("Every one of them lost money.", finding(facts, "again_MOP")["say"])

    def test_every_is_only_said_when_it_is_true(self):
        for path_facts in (self.facts,):
            for f in path_facts["findings"]:
                if "Every one" in " ".join(f["say"]):
                    self.assertIn(" 0 of these trades made money", f["say"][0])
        night = finding(self.facts, "night")
        self.assertIn("on average $112", night["say"][0])
        self.assertIn("11 of them made money", night["say"][1])

    def test_the_example_can_be_made_again(self):
        code, said = quiet(count_trades, EXAMPLE / "trades.csv", "--name", "Captain Conviction", "--from", "2026-09-01", "--to", "2026-11-30", "--out", self.folder)
        self.assertEqual(code, 0, said)
        code, said = quiet(roast, EXAMPLE / "roast.json", "--facts", self.folder / "facts.json", "--out", self.folder / "roast.html")
        self.assertEqual(code, 0, said)
        for name in ("facts.json", "mercy.html", "roast.html"):
            self.assertEqual((self.folder / name).read_text(encoding="utf-8"), (EXAMPLE / name).read_text(encoding="utf-8"), name)

    def test_the_pages(self):
        for name in ("roast.html", "mercy.html"):
            text = (EXAMPLE / name).read_text(encoding="utf-8")
            self.assertFalse(re.search(r"<script|<link|<iframe|@import|url\(|(?:src|href)=\"(?!#|data:image/)", text), name)
        calm = (EXAMPLE / "mercy.html").read_text(encoding="utf-8")
        for word in ("to do next", "idiot", "should", "demon"):
            self.assertNotIn(word, calm)
        self.assertIn("You do not have to win anything back first", calm)
        self.assertIn("invented by Claude, an AI", (EXAMPLE / "roast.html").read_text(encoding="utf-8"))

    def test_every_amount_of_a_finding_is_in_its_sentences(self):
        for f in self.facts["findings"] + [self.facts["basics"]]:
            written = roast.numbers_in(" ".join(f["say"]))
            self.assertTrue(any(roast.numbers_in(n) <= written for n in f["numbers"]) or not f["numbers"], f["id"])


class Blog(unittest.TestCase):

    def test_a_blog_without_a_shop(self):
        folder = Path(tempfile.mkdtemp(prefix="roast-blog-"))
        self.addCleanup(shutil.rmtree, folder)
        (folder / "visits.csv").write_text("post,visits\nBread,900\n", encoding="utf-8")
        seen = [{"id": "gap", "part": "posts", "source": "https://example.com/blog", "saw": "Nine posts. The last one is 143 days old. The page says every week."},
                {"id": "read", "part": "posts", "source": "visits.csv", "saw": "The post about bread was opened 900 times, more than all others together."},
                {"id": "front", "part": "window", "source": "https://example.com/", "saw": "The front page shows 0 post titles on the first screen."}]
        text = {"level": 1, "from": ["gap"], "headline": "Every week, you said. It has been 143 days.", "lede": "I waited.", "bars": [],
                "items": [{"from": [name], "shown": "Your blog", "true": "Hm", "fact": "Quiet here.", "ask": "When is the next one?"} for name in ("gap", "read", "front")],
                "right": {"from": ["read"], "text": "The bread. Opened 900 times."}}
        (folder / "seen.json").write_text(json.dumps({"seen": seen}), encoding="utf-8")
        (folder / "roast.json").write_text(json.dumps(text), encoding="utf-8")
        code, said = quiet(roast, folder / "roast.json", "--blog", "Crumbs", "--seen", folder / "seen.json", "--out", folder / "roast.html")
        self.assertEqual(code, 0, said)
        page = (folder / "roast.html").read_text(encoding="utf-8")
        for words in ("Your front page", "the blog\u2019s own pages"):
            self.assertIn(words, page)
        for words in ("shop window", "your orders", "Next time, bring", "the shop\u2019s"):
            self.assertNotIn(words, page)


if __name__ == "__main__":
    unittest.main()
