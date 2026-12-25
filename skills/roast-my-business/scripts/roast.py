"""Checks the demon's text and builds the roast: one HTML file, nothing loaded from outside.

    python3 roast.py roast/roast.json --facts roast/facts.json --seen roast/seen.json --out roast/roast.html

Without an orders file, leave --facts out and give --shop NAME: the demon then
judges only the shop window and the posts. For a blog without a shop give --blog NAME.
A trader's facts.json comes from count_trades.py and is recognised by itself.

The check comes first. Every joke names the findings it stands on, and every
number in it must be in those findings. If one is not, no page is written.
How roast.json and seen.json look is described in references/roast-json.md.
"""
import argparse
import base64
import json
import re
import struct
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEVELS = {1: "Be gentle", 2: "Roast me", 3: "Punish me"}
PARTS = {"numbers": "", "window": "Your shop window", "posts": "Your posts"}
NOT_A_REPORT = "This is not bookkeeping, tax advice or an audit."
ASKED_FOR = "The insults are for fun, and you asked for them."
# What the fixed words on the page are for each kind of owner.
KINDS = {
    "shop": {"parts": PARTS, "labels": {}, "calm": "No jokes, no demon.",
             "footer": f"Every number here comes from the shop\u2019s own files, bills and pages. {ASKED_FOR} {NOT_A_REPORT}"},
    "blog": {"parts": PARTS | {"window": "Your front page"}, "labels": {}, "calm": "No jokes, no demon.",
             "footer": f"Every number here comes from the blog\u2019s own pages and files. {ASKED_FOR}"},
    "trader": {"parts": PARTS, "labels": {"fees": "Your apps"}, "calm": "No jokes, no demon, and nobody will tell you to win it back.",
               "footer": f"Every number here comes from your own list of trades. {ASKED_FOR} The demon counts what you already did. He never says what to buy, sell or "
                         "hold, and he does not know what happens next. Nobody does. If this is money you need, put the page away and talk to somebody you trust."},
}
LABELS = {"money_in": "Sales", "products": "Products", "postage": "Postage", "fees": "Fees", "ads": "Ads", "refunds": "Refunds",
          "discounts": "Discounts", "before_ads": "Before ads", "earned": "You", "traded": "Traded", "won": "Won", "lost": "Lost"}
LONGEST = {"headline": 70, "lede": 260, "shown": 34, "true": 16, "fact": 330, "ask": 130, "name": 20, "text": 330, "note": 200}

# Words of eleven and more count as numbers too. Small ones ("three buttons") are part of normal speech.
WORDS = {word: n for n, word in enumerate("eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), 11)}
WORDS |= {word: n * 10 for n, word in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
WORDS |= {"hundred": 100, "thousand": 1000, "million": 1000000}
ONES = {word: n for n, word in enumerate("one two three four five six seven eight nine".split(), 1)}
CLAIMS = r"\b(twice|double|triple|half|third|quarters?|most|least|best|worst|first|last|never|always|nobody|none|no one|every|only|all)\b"
# A trader never gets advice, a forecast or a push to win it back, not even as a joke.
NO_ADVICE = (
    r"\b(?:win|make|earn|get)\s+(?:it|that|this|them|your money|the money|everything)\s+(?:all\s+)?back\b", r"\bdouble\s+(?:down|up|it|your)\b", r"\bleverage\w*\b",
    r"\ball[- ]in\b", r"\b(?:bigger|larger|smaller)\s+(?:bet|trade|position|stake)s?\b", r"\bto the moon\b", r"\btake\s+(?:your\s+)?profits?\b", r"\bstop[- ]loss",
    r"\bcut\s+(?:your|the)\s+losses\b", r"\blet\s+(?:your|the)\s+winners\b", r"\b(?:should|must|better|now|go|please|always|never|time to|try to)\s+(?:buy|sell|hold|short|bet)\b",
    r"\b(?:buy|sell|hold|short)\s+(?:more|less|now|it|this|that|them|early|earlier|later|the dip|everything|nothing)\b",
    r"\b(?:will|going to|about to)\s+(?:go|rise|fall|drop|pump|dump|crash|recover|come back)\b")
STRONG = r"\b(bastards?|shit\w*|fuck\w*|damn(?!ed)|coward\w*|idiot\w*|arse\w*|ass|crap)\b"


class Refused(Exception):
    pass


# ---------------------------------------------------------------- the check

def numbers_in(text):
    """'$1,661 of 75, thirteen weeks' -> {'1661', '75', '13'}"""
    found = set()
    for token in re.findall(r"\d[\d,]*(?:\.\d+)?", text):
        whole, _, rest = token.replace(",", "").partition(".")
        rest = rest.rstrip("0")
        found.add((whole.lstrip("0") or "0") + ("." + rest if rest else ""))
    for word, one in re.findall(r"\b(" + "|".join(WORDS) + r")(?:-(" + "|".join(ONES) + r"))?\b", text.lower()):
        found.add(str(WORDS[word] + ONES.get(one, 0)))
    return found


class Checker:
    def __init__(self, facts, seen, folder):
        self.problems, self.by_hand, self.folder = [], [], folder
        self.trader = facts.get("kind") == "trader"
        self.known = {"basics": facts["basics"]}
        self.parts = {}
        for finding in facts["findings"]:
            self.known[finding["id"]] = finding
            self.parts[finding["id"]] = "numbers"
        for entry in seen:
            name, source = entry.get("id"), str(entry.get("source", ""))
            if not name or name in self.known:
                self.problems.append(f"seen.json: the id '{name}' is missing or used twice.")
                continue
            if entry.get("part") not in ("window", "posts"):
                self.problems.append(f"seen.json, {name}: 'part' must be window or posts.")
            if not entry.get("saw"):
                self.problems.append(f"seen.json, {name}: write down what was seen.")
            if not source.startswith(("https://", "http://")) and not (folder / source).is_file():
                self.problems.append(f"seen.json, {name}: the picture '{source}' is not there. Only write about what was looked at.")
            self.known[name] = {"say": [entry.get("saw", "")], "numbers": [], "shown": "", "true": ""}
            self.parts[name] = entry.get("part")

    def text(self, where, holder, key, ids, level, needed=True):
        value = holder.get(key)
        if not isinstance(value, str) or not value.strip():
            if needed:
                self.problems.append(f"{where}: '{key}' is missing.")
            return
        if len(value) > LONGEST[key]:
            self.problems.append(f"{where}: '{key}' has {len(value)} characters, at most {LONGEST[key]} fit.")
        if re.search(r"[\w.+-]+@[\w-]+\.\w+", value):
            self.problems.append(f"{where}: there is an email address in '{key}'.")
        if level < 3 and (word := re.search(STRONG, value, re.I)):
            self.problems.append(f"{where}: '{word[0]}' is only for level 3.")
        if self.trader:
            for rule in NO_ADVICE:
                if said := re.search(rule, value, re.I):
                    self.problems.append(f"{where}: '{said[0]}' in '{key}' sounds like advice, a forecast or a call to win it back. A trader never gets that, not even as a joke.")
            if re.search(r"\b0x[0-9a-fA-F]{6,}|\b[1-9A-HJ-NP-Za-km-z]{32,}\b", value):
                self.problems.append(f"{where}: there is a wallet address or a key in '{key}'.")
        allowed = set()
        for name in ["basics", *ids]:
            finding = self.known.get(name)
            if finding:
                allowed |= numbers_in(" ".join([*finding["say"], *finding["numbers"], finding["shown"], finding["true"]]))
        for number in sorted(numbers_in(value) - allowed):
            self.problems.append(f"{where}: the number {number} in '{key}' is not in {', '.join(ids) or 'the basics'}.")
        if claims := sorted({word.lower() for word in re.findall(CLAIMS, value, re.I)}):
            self.by_hand.append(f"{where}, {key}: {', '.join(claims)}")

    def ids(self, where, holder):
        ids = holder.get("from")
        if not isinstance(ids, list) or not ids:
            self.problems.append(f"{where}: 'from' must name at least one finding.")
            return []
        for name in ids:
            if name not in self.known:
                self.problems.append(f"{where}: there is no finding '{name}'.")
        return ids


def check(roast, facts, seen, folder):
    """Returns (problems, claims to check by hand)."""
    c = Checker(facts, seen, folder)
    level = roast.get("level")
    if level not in LEVELS:
        c.problems.append("'level' must be 1, 2 or 3, and the owner chooses it.")
        level = 1
    if facts.get("care") and roast.get("can_afford") is not True:
        c.problems.append("The losses are large. First ask plainly, not as the demon, whether this is money the owner can live without. Only a clear yes becomes "
                          "'can_afford': true in roast.json. Any other answer: no roast, give mercy.html and stay kind.")
    ids = c.ids("headline", roast)
    c.text("headline", roast, "headline", ids, level)
    c.text("lede", roast, "lede", ids, level)
    bars = roast.get("bars", [])
    if not isinstance(bars, list) or len(bars) not in (0, 2, 3):
        c.problems.append("'bars' is a list of two or three names, or empty.")
        bars = []
    for name in bars:
        if name not in facts["amounts"]:
            c.problems.append(f"bars: '{name}' is not one of {', '.join(facts['amounts'])}.")
        elif facts["amounts"][name]["cents"] < 0:
            c.problems.append(f"bars: '{name}' is below zero and cannot be drawn as a bar.")
    items = roast.get("items") or []
    if not 3 <= len(items) <= 9:
        c.problems.append(f"There are {len(items)} questions. Between 3 and 9 make a good roast.")
    for i, item in enumerate(items, 1):
        where = f"question {i}"
        ids = c.ids(where, item)
        for key in ("shown", "true", "fact", "ask"):
            c.text(where, item, key, ids, level)
        if "?" not in item.get("ask", ""):
            c.problems.append(f"{where}: 'ask' has no question in it.")
        if item.get("picture"):
            check_picture(c, where, item["picture"])
    ideas = roast.get("ideas") or []
    if len(ideas) > 3:
        c.problems.append("At most three mad ideas.")
    for i, idea in enumerate(ideas, 1):
        ids = c.ids(f"idea {i}", idea)
        c.text(f"idea {i}", idea, "name", ids, level)
        c.text(f"idea {i}", idea, "text", ids, level)
    right = roast.get("right") or {}
    c.text("right", right, "text", c.ids("right", right), level)
    c.text("note", roast, "note", [], level, needed=False)
    return c.problems, c.by_hand


def side_by_side(roast, facts, seen):
    """Every joke next to its facts, for the one check a script cannot do: does it mean the same?"""
    say = {finding["id"]: finding["say"] for finding in [facts["basics"] | {"id": "basics"}, *facts["findings"]]}
    say |= {entry["id"]: [entry["saw"]] for entry in seen}
    parts = [("headline", roast, ("headline", "lede"))]
    parts += [(f"question {i}", item, ("shown", "true", "fact", "ask")) for i, item in enumerate(roast["items"], 1)]
    parts += [(f"idea {i}", idea, ("name", "text")) for i, idea in enumerate(roast.get("ideas") or [], 1)]
    parts.append(("right", roast["right"], ("text",)))
    for where, holder, keys in parts:
        yield f"\n[{where}] " + " / ".join(holder[key] for key in keys)
        for name in holder["from"]:
            yield from (f"    {name}: {sentence}" for sentence in say[name])


def check_picture(c, where, picture):
    path = c.folder / str(picture.get("file", ""))
    if not path.is_file():
        c.problems.append(f"{where}: the picture '{picture.get('file')}' is not there.")
        return
    if not picture_size(path):
        c.problems.append(f"{where}: '{path.name}' is not a PNG or JPEG picture.")
    if not picture.get("alt"):
        c.problems.append(f"{where}: describe the picture in 'alt'.")
    for key in ("crop", "mark"):
        box = picture.get(key)
        if box is None:
            continue
        if not (isinstance(box, list) and len(box) == 4 and all(isinstance(n, (int, float)) and 0 <= n <= 1 for n in box)
                and box[2] > 0 and box[3] > 0 and box[0] + box[2] <= 1.001 and box[1] + box[3] <= 1.001):
            c.problems.append(f"{where}: '{key}' must be [left, top, width, height], each a part of the picture from 0 to 1.")


def picture_size(path):
    """(width, height) of a PNG or JPEG, read from its first bytes."""
    data = path.read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    if data[:2] != b"\xff\xd8":
        return None
    at = 2
    while at + 9 < len(data) and data[at] == 0xFF:
        if 0xC0 <= data[at + 1] <= 0xCF and data[at + 1] not in (0xC4, 0xC8, 0xCC):
            height, width = struct.unpack(">HH", data[at + 5:at + 9])
            return width, height
        at += 2 + struct.unpack(">H", data[at + 2:at + 4])[0]
    return None


# ----------------------------------------------------------------- the page

# Pen marks: uneven strokes, stretched over the thing they mark.
PEN = {
    "loop": '<path d="M88 12C62 0 20 4 7 30c-12 28 14 57 49 61 33 4 46-22 42-49C94 18 68 5 34 9 12 13-2 32 1 56c4 28 34 42 62 39 25-3 39-20 38-42"/>',
    "cross": '<path d="M0 66C30 59 64 53 100 43"/><path d="M4 80C40 68 70 63 97 58"/>',
    "under": '<path d="M1 90c30-5 62-6 99-4C70 90 36 93 8 99c30-3 58-4 82-1-22 1-40 4-58 9"/>',
    "box": '<path d="M4 8C34 4 66 3 98 6c1 29 0 57-2 86C64 95 33 96 2 93 1 64 1 36 5 2c30 0 62 1 90 0 3 30 3 60 2 95"/>',
    "wave": '<path d="M0 92c7-10 12-10 17-1s11 9 17-1 12-9 17 1 11 9 17-1 12-8 17 0 9 6 14-1"/>'
            '<path d="M3 102c7-9 12-9 17-1s11 8 17-1 12-8 17 1 11 8 17-1 11-7 16 0"/>',
}
TURN = ["loop", "under", "box", "wave"]


def marked(text, mark):
    return (f'<span class="mark {mark}">{escape(text)}<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">'
            f'{PEN[mark]}</svg></span>')


def two_lines(text):
    """The question stays on its own line, the sting after it is kept together."""
    question, mark, sting = text.partition("? ")
    return f"<span>{escape(question)}?</span> <span>{escape(sting)}</span>" if mark else escape(text)


def figure(picture, folder):
    path = folder / picture["file"]
    width, height = picture_size(path)
    left, top, w, h = picture.get("crop") or [0, 0, 1, 1]
    kind = "png" if path.read_bytes()[:4] == b"\x89PNG" else "jpeg"
    data = base64.b64encode(path.read_bytes()).decode()
    pen = ""
    if picture.get("mark"):
        x, y, mw, mh = picture["mark"]
        pen = (f'<svg class="pen" style="left:{(x - left) / w:.2%};top:{(y - top) / h:.2%};width:{mw / w:.2%};height:{mh / h:.2%}" '
               f'viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">{PEN["loop"]}</svg>')
    return (f'<div class="shot" style="aspect-ratio:{width * w:.0f}/{height * h:.0f}"><div class="cut"><img alt="{escape(picture["alt"])}" '
            f'src="data:image/{kind};base64,{data}" style="width:{1 / w:.2%};left:{-left / w:.2%};top:{-top / h:.2%}"></div>{pen}</div>')


def rough_width(text):
    """About how wide a text is in Times New Roman, in units of its own size."""
    return sum(.9 if c in "MWmw%@" else .28 if c in " .,:;!'|ijlt" else .69 if c.isupper() else .5 for c in text)


def question(item, mark, folder, pictures):
    # the answer and the pen around it must stay in their own column on a wide screen
    size = min(4.75, 23 / rough_width(item["true"]))
    shot = figure(item["picture"], folder) if pictures and item.get("picture") else ""
    smaller = f' style="--n:{size:.2f}rem"' if size < 4.75 else ""
    return (f'<li><div class="x"><p class="shown">{marked(item["shown"], "cross")}</p><p class="n"{smaller}>{marked(item["true"], mark)}</p>{shot}</div>'
            f'<div class="says"><p>{escape(item["fact"])}</p><p class="ask">{two_lines(item["ask"])}</p></div></li>\n')


def build(roast, facts, seen, folder, pictures=True):
    kind = facts.get("kind", "shop")
    words = KINDS[kind]
    headings, labels = words["parts"], LABELS | words["labels"]
    parts = {finding["id"]: "numbers" for finding in facts["findings"]} | {entry["id"]: entry["part"] for entry in seen}
    groups = {part: [] for part in PARTS}
    for i, item in enumerate(roast["items"]):
        part = next((parts[name] for name in item["from"] if parts.get(name, "numbers") != "numbers"), "numbers")
        groups[part].append(question(item, TURN[i % len(TURN)], folder, pictures))
    body = "".join(f'<section class="part">{f"<h2>{headings[part]}</h2>" if headings[part] else ""}<ol>\n{"".join(rows)}</ol></section>\n'
                   for part, rows in groups.items() if rows)

    amounts = [(labels[name], facts["amounts"][name]) for name in roast.get("bars", [])]
    sure = {"at most": "You, at most"}.get(facts.get("how_sure"), "You")  # a figure with costs missing must not look final
    widest = max((rough_width(sure if label == "You" else label) for label, _ in amounts), default=0) * 1.5
    room = f' style="--label:{widest:.1f}rem"' if widest > 4 else ""
    longest = max((amount["cents"] for _, amount in amounts), default=0) or 1
    bars = "".join(f'<div class="who"><span>{sure if label == "You" else label}</span><span class="line"><i class="{"you" if label == "You" else ""}" '
                   f'style="width:{amount["cents"] / longest:.2%}"></i></span><b>{marked(amount["text"], "loop") if label == "You" else amount["text"]}</b></div>\n'
                   for label, amount in amounts)
    ideas = "".join(f'<li><p class="idea">{escape(idea["name"])}</p><div class="says"><p>{escape(idea["text"])}</p></div></li>\n'
                    for idea in roast.get("ideas") or [])
    if ideas:
        many = ("One mad idea", "Two mad ideas", "Three mad ideas")[len(roast["ideas"]) - 1]
        ideas = f'<section class="mad"><h2>{many}</h2>\n<p>Nobody gets hurt and nothing is illegal. I am a demon, not an idiot.</p>\n<ol>\n{ideas}</ol></section>\n'
    unseen = [name for name, part in ((headings["window"].replace("Your", "your"), "window"), ("your last nine posts", "posts")) if part not in parts.values()]
    if kind == "trader":
        unseen = []
    if kind == "shop" and not facts["findings"]:
        unseen.insert(0, "your orders and what your products cost you")
    pictures_next = (f'<section class="side"><h2>Next time, bring {"numbers" if kind == "shop" and not facts["findings"] else "pictures"}</h2>\n<p>Show me {" and ".join(unseen)}. '
                     f'I am already disappointed, but I like to be sure.</p></section>\n') if unseen else ""
    answers = list(ONES)[len(roast["items"]) - 1]
    demon = (HERE.parent / "assets" / "demon.svg").read_text(encoding="utf-8")
    shop = escape(facts["shop"])
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#ffffff">
<title>Roast My Business: {shop}</title>
<style>
{(HERE / "roast.css").read_text(encoding="utf-8")}</style>
</head>
<body>
<header>
<p class="mast"><b>Roast My Business</b><span>{shop}{", " + facts["period"] if facts["period"] else ""}</span></p>
<div class="stage"><h1>{escape(roast["headline"])}</h1>{demon}</div>
{f'<div class="bars"{room}>{bars}</div>' if bars else ""}
<p class="lede">{escape(roast["lede"])}</p>
<p class="soft">A roast and a report from your AI demon billionaire. Level: {LEVELS[roast["level"]].lower()}.</p>
</header>
{body}{ideas}<section class="side"><h2>One thing you did right</h2>
<p>{escape(roast["right"]["text"])}</p></section>
{pictures_next}<section class="side"><h2>The safe word is “mercy”</h2>
<p>Say it and you get the same {"numbers" if facts["findings"] else "findings"} again in a calm, boring voice. {words["calm"]} Until then you owe me {answers} answers, and I never forget one.</p>
<p class="sign"><span></span>Sign here. Blood is traditional. Ink will do.</p></section>
<footer>{words["footer"]}{" " + escape(roast["note"]) if roast.get("note") else ""}</footer>
</body>
</html>
"""


def load(path, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise Refused(f"{what} not found: {path}") from None
    except json.JSONDecodeError as problem:
        raise Refused(f"{path} is not valid JSON: {problem}") from None


def main(argv=None):
    parser = argparse.ArgumentParser(description="Checks the demon's text and builds the roast page.")
    parser.add_argument("roast", help="roast.json, written by the agent")
    parser.add_argument("--facts", help="facts.json, written by count.py")
    parser.add_argument("--shop", help="name of the shop, when there is no facts.json")
    parser.add_argument("--blog", help="name of the blog, when there is no shop and no facts.json")
    parser.add_argument("--seen", help="seen.json, what the agent saw in the shop window and the posts")
    parser.add_argument("--out", default="roast.html", help="where to write the page")
    parser.add_argument("--no-pictures", action="store_true", help="leave the pictures out of the page")
    args = parser.parse_args(argv)
    try:
        roast = load(args.roast, "The roast")
        if not args.facts and not ((args.shop or args.blog) and args.seen):
            raise Refused("give --facts, or --shop (or --blog) and --seen when there is no orders file.")
        facts = load(args.facts, "The facts") if args.facts else {
            "kind": "shop" if args.shop else "blog", "shop": args.shop or args.blog, "period": "", "amounts": {}, "findings": [], "basics": {"say": [], "numbers": [], "shown": "", "true": ""}}
        seen = load(args.seen, "The notes")["seen"] if args.seen else []
        folder = Path(args.seen or args.roast).resolve().parent
        problems, by_hand = check(roast, facts, seen, folder)
        if problems:
            raise Refused("the text does not hold up.\n" + "\n".join(f"- {problem}" for problem in problems))
        Path(args.out).write_text(build(roast, facts, seen, folder, not args.no_pictures), encoding="utf-8")
    except Refused as problem:
        print(f"No page: {problem}", file=sys.stderr)
        return 1
    print(f"Page written: {args.out}")
    if any(item.get("picture", {}).get("crop") for item in roast["items"]) and not args.no_pictures:
        print("Careful: 'crop' only hides. The whole picture is inside the page. If it shows a stranger's name or face, cut the picture first.")
    print("\nThe numbers are checked, the meaning is not. Read every joke next to its facts:")
    print("\n".join(side_by_side(roast, facts, seen)))
    if by_hand:
        print("\nLook twice at these words:")
        print("\n".join(f"- {claim}" for claim in by_hand))
    return 0


if __name__ == "__main__":
    sys.exit(main())
