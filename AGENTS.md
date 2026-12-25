# Roast My Business, notes for agents

**Using it:** read [skills/roast-my-business/SKILL.md](skills/roast-my-business/SKILL.md) and follow it. It is plain Markdown, so it works without skill or plugin support.

**Changing this repository:**

- `skills/roast-my-business/` is what people install. Keep it self-contained: no relative links to files outside it.
- Python standard library only. No build step, nothing to download, no connection to the internet.
- Run `python3 -m unittest discover tests` after every change. `tests/second_count.py` counts the shop again and `tests/second_count_trades.py` the trader, without sharing code with the skill. Keep it that way.
- The example pages are made by the scripts and a test compares them. After a change, make them again with the commands in the README.
- The live pages at https://kirilldodon2-ux.github.io/roast-my-business/ are the `gh-pages` branch. `python3 tools/site.py <folder>` makes them from the examples. Make them again when an example changes.
- A trader never gets advice, a forecast or a call to win money back, and is never asked for a key, a password or a wallet. `NO_ADVICE` in `scripts/roast.py` and the CARE question guard this. Do not loosen them. A place is only called readable in the README when its official page describes the file.
- The approved look: white page, Times New Roman, red pen, the demon out of currency signs. Do not change his face.
- The version lives in `SKILL.md`, `.claude-plugin/` and `.codex-plugin/`. Change all of them together.
