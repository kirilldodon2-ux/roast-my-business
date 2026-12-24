"""The check behind the jokes: no number, no joke."""
import contextlib
import copy
import io
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from shop import SKILL

import count
import roast

EXAMPLES = SKILL / "examples"
ROAST = json.loads((EXAMPLES / "roast.json").read_text(encoding="utf-8"))
FACTS = json.loads((EXAMPLES / "facts.json").read_text(encoding="utf-8"))
SEEN = json.loads((EXAMPLES / "seen.json").read_text(encoding="utf-8"))["seen"]


def problems(change=lambda r: None, facts=FACTS, seen=SEEN):
    text = copy.deepcopy(ROAST)
    change(text)
    return "\n".join(roast.check(text, facts, seen, EXAMPLES)[0])


def quiet(program, *words):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = program.main([str(word) for word in words])
    return code, out.getvalue() + err.getvalue()


class Check(unittest.TestCase):

    def test_the_example_holds_up(self):
        self.assertEqual(problems(), "")

    def test_an_invented_number_is_refused(self):
        for text in ("You lost $9,999 here.", "All of 640 people.", "Seventeen times.", "Forty-two of them.", "Two hundred times.", "It is 58%."):
            with self.subTest(text):
                self.assertIn("is not in", problems(lambda r: r["items"][0].update(fact=text)))

    def test_a_true_number_from_another_finding_is_refused(self):
        self.assertIn("5031", problems(lambda r: r["items"][0].update(fact="Delivery cost you $5,031.")))

    def test_ways_to_write_the_same_number(self):
        self.assertEqual(roast.numbers_in("$1,661.00 or 1661"), {"1661"})
        self.assertEqual(roast.numbers_in("−$1.45, thirteen, twenty-one, 07"), {"1.45", "13", "21", "7"})
        self.assertEqual(roast.numbers_in("three buttons, one box"), set())

    def test_other_things_it_refuses(self):
        cases = {
            "only for level 3": lambda r: r.update(level=2),
            "the owner chooses": lambda r: r.pop("level"),
            "email address": lambda r: r["items"][0].update(fact="Write to anna@example.com"),
            "no finding": lambda r: r["items"][0].update({"from": ["gossip"]}),
            "at least one finding": lambda r: r["items"][0].pop("from"),
            "no question": lambda r: r["items"][0].update(ask="Think about it."),
            "At most three": lambda r: r["ideas"].append(r["ideas"][0]),
            "Between 3 and 9": lambda r: r.update(items=r["items"][:2]),
            "at most 70 fit": lambda r: r.update(headline="No " * 40),
            "'text' is missing": lambda r: r.pop("right"),
            "is not there": lambda r: r["items"][5]["picture"].update(file="pictures/nothing.jpg"),
            "from 0 to 1": lambda r: r["items"][5]["picture"].update(mark=[0.9, 0.9, 0.5, 0.5]),
            "not one of": lambda r: r.update(bars=["ads", "love"]),
            "two or three names": lambda r: r.update(bars=["ads"]),
        }
        for words, change in cases.items():
            with self.subTest(words):
                self.assertIn(words, problems(change))

    def test_what_was_not_looked_at_cannot_be_judged(self):
        seen = copy.deepcopy(SEEN)
        seen[0]["source"] = "pictures/i-never-opened-this.jpg"
        self.assertIn("Only write about what was looked at", problems(seen=seen))


class Page(unittest.TestCase):

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="roast-page-"))
        self.addCleanup(shutil.rmtree, self.folder)

    def test_the_example_can_be_made_again(self):
        out = self.folder / "roast"
        code, _ = quiet(count, EXAMPLES / "orders_export.csv", EXAMPLES / "products_export.csv", "--stock-date", "2026-11-29", "--shop", "Ostrel & Fenn", "--postage", 7412,
                        "--fee-rate", "2.9+0.30", "--ads", 11400, "--other", "Packaging=610", "--out", out)
        self.assertEqual(code, 0)
        for name in ("facts.json", "mercy.html"):
            self.assertEqual((out / name).read_text(encoding="utf-8"), (EXAMPLES / name).read_text(encoding="utf-8"), name)
        page = self.folder / "roast.html"
        code, _ = quiet(roast, EXAMPLES / "roast.json", "--facts", out / "facts.json", "--seen", EXAMPLES / "seen.json", "--out", page)
        self.assertEqual(code, 0)
        self.assertEqual(page.read_text(encoding="utf-8"), (EXAMPLES / "roast.html").read_text(encoding="utf-8"))

    def test_pages_load_nothing_and_hold_no_customers(self):
        emails = set(re.findall(r"[\w.+-]+@[\w.-]+", (EXAMPLES / "orders_export.csv").read_text(encoding="utf-8")))
        self.assertGreater(len(emails), 600)
        for name in ("roast.html", "mercy.html", "facts.json"):
            text = (EXAMPLES / name).read_text(encoding="utf-8")
            self.assertFalse(re.search(r"<script|<link|<iframe|@import|url\(|(?:src|href)=\"(?!#|data:image/)", text), name)
            self.assertNotIn("@example", text)
            self.assertFalse([email for email in emails if email in text])

    def test_a_long_answer_stays_in_its_column(self):
        for text in ("0 came back", "\u20ac1,034 at most", "It is December", "WWWWWWWWWWWWWWWW"):
            row = roast.question({"shown": "x", "true": text, "fact": "x", "ask": "x?"}, "loop", self.folder, False)
            size = float((re.search(r"--n:([\d.]+)rem", row) or [0, 4.75])[1])
            self.assertLessEqual(size * roast.rough_width(text), 23.1, text)

    def test_a_bad_joke_leaves_no_page(self):
        text = copy.deepcopy(ROAST)
        text["items"][0]["fact"] = "You lost $1,000,000."
        path = self.folder / "roast.json"
        path.write_text(json.dumps(text), encoding="utf-8")
        shutil.copytree(EXAMPLES / "pictures", self.folder / "pictures")
        shutil.copy(EXAMPLES / "seen.json", self.folder)
        page = self.folder / "roast.html"
        code, said = quiet(roast, path, "--facts", EXAMPLES / "facts.json", "--seen", self.folder / "seen.json", "--out", page)
        self.assertEqual((code, page.exists()), (1, False))
        self.assertIn("1000000", said)

    def test_only_the_window_and_the_posts(self):
        text = {"level": 2, "from": ["first_screen"], "headline": "Nobody knows what you sell.", "lede": "I looked. Then I looked again.", "bars": [],
                "items": [{"from": [name], "shown": "Your page", "true": "Hm", "fact": "It says nothing.", "ask": "What do you sell?"}
                          for name in ("first_screen", "sale_posts", "bread_post")],
                "right": {"from": ["bread_post"], "text": "The bread. 1,204 likes. More bread."}}
        path = self.folder / "only.json"
        path.write_text(json.dumps(text), encoding="utf-8")
        page = self.folder / "only.html"
        code, said = quiet(roast, path, "--shop", "A & <B>", "--seen", EXAMPLES / "seen.json", "--out", page)
        self.assertEqual(code, 0, said)
        html = page.read_text(encoding="utf-8")
        self.assertIn("A &amp; &lt;B&gt;", html)
        self.assertIn("Next time, bring numbers", html)
        self.assertNotIn("Three mad ideas", html)
        self.assertEqual(quiet(roast, path, "--out", page)[0], 1)

    def test_broken_json_is_explained(self):
        path = self.folder / "broken.json"
        path.write_text("{oops", encoding="utf-8")
        self.assertIn("not valid JSON", quiet(roast, path, "--facts", EXAMPLES / "facts.json")[1])


if __name__ == "__main__":
    unittest.main()
