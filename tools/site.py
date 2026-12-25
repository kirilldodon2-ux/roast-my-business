"""The live example pages: python3 tools/site.py <folder>. The folder goes to the gh-pages branch.
It copies the finished examples and adds what a public page needs: a link preview and a way back here."""
import shutil
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "skills/roast-my-business/examples"
SITE = "https://kirilldodon2-ux.github.io/roast-my-business/"
REPO = "https://github.com/kirilldodon2-ux/roast-my-business"
PAGES = (
    ("roast.html", "index.html", "link-roast.png", "Roast My Business: a finished roast",
     "An AI demon billionaire reads the numbers of an invented shop and tells it what hurts.",
     '<a href="mercy.html">Say mercy</a> and he leaves. <a href="trader.html">See what he did to a trader</a>. '
     '<a href="full-name.mp4">Hear his full name</a>, all seventy words.'),
    ("mercy.html", "mercy.html", "link-mercy.png", "Mercy: what the shop earned",
     "The same invented shop and the same numbers as the roast, told calmly.",
     'Claude, an AI, invented this shop and all its numbers. <a href="./">Bring the demon back</a>.'),
    ("trader/roast.html", "trader.html", "link-trader.png", "Roast My Business: a roasted trader",
     "An AI demon billionaire reads 127 trades of an invented trader. He counts what was done and never says what to buy.",
     '<a href="trader-mercy.html">Say mercy</a> and he leaves. <a href="./">See what he did to a shop</a>.'),
    ("trader/mercy.html", "trader-mercy.html", "link-trader-mercy.png", "Mercy: what the trades made",
     "The same invented trader and the same numbers as the roast, told calmly.",
     'Claude, an AI, invented this trader, the coins, the markets and all the numbers. <a href="trader.html">Bring the demon back</a>.'),
)


def page(source, name, picture, title, text, links):
    html = (EXAMPLES / source).read_text(encoding="utf-8")
    url = SITE + ("" if name == "index.html" else name)
    head = "\n".join(
        [f'<meta name="description" content="{escape(text)}">', f'<link rel="canonical" href="{url}">',
         '<link rel="icon" href="icon.svg" type="image/svg+xml">', '<meta name="twitter:card" content="summary_large_image">']
        + [f'<meta property="og:{key}" content="{escape(value)}">' for key, value in (
            ("type", "website"), ("site_name", "Roast My Business"), ("title", title), ("description", text), ("url", url),
            ("image", SITE + picture), ("image:width", "1280"), ("image:height", "640"))])
    end = ('<p style="margin-top:2.5rem;font-size:1.25rem;color:#111">An example made with an agent skill. '
           f'{links} <a href="{REPO}">Get your own roast</a>.</p>\n')
    assert html.count("</title>") == 1 and html.count("</body>") == 1
    return html.replace("</title>", "</title>\n" + head).replace("</body>", end + "</body>")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for one in PAGES:
        (out / one[1]).write_text(page(*one), encoding="utf-8")
        shutil.copy(ROOT / "media" / one[2], out)
    shutil.copy(ROOT / "media/full-name.mp4", out)
    shutil.copy(ROOT / "skills/roast-my-business/assets/icon.svg", out)
    (out / ".nojekyll").touch()
    print(*sorted(p.name for p in out.iterdir() if p.name != ".git"))


if __name__ == "__main__":
    main()
