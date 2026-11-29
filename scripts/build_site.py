"""Build the project website into site/: one page from the README.

The README is the study, so the page is the README's question, its findings
tables and its limits, in the study's own look. Links to files the site does not
publish (docs, results, scripts, src, tests) are pointed at GitHub instead, so
nothing on the page 404s. Run with `python scripts/build_site.py`; GitHub
Actions runs the same script on every push to main.
"""

import html
from pathlib import Path

import mistune

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
REPO_URL = "https://github.com/ai-with-md/quietlywrong"
SITE_URL = "https://ai-with-md.github.io/quietlywrong/"
PROFILE_URL = "https://github.com/ai-with-md"

# Folders the site does not publish. A link into one goes to GitHub instead.
UNPUBLISHED = ("docs/", "results/", "scripts/", "src/", "tests/", "plans/")

CSS = """
:root {
  color-scheme: dark;
  --bg: #0b0b0f; --surface: #111116; --line: #24232b;
  --ink: #f4f1ea; --ink-2: #b9b5c2; --muted: #85818f; --lime: #d4ff3f; --coral: #f0563f;
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--bg); color: var(--ink); line-height: 1.6;
  font-family: "Avenir Next", Avenir, "Segoe UI", system-ui, -apple-system, sans-serif; }
a { color: var(--ink); text-decoration-color: var(--lime); text-underline-offset: 3px; }
a:hover { color: var(--lime); }
.wrap { max-width: 940px; margin: 0 auto; padding: 0 20px 96px; }
header.top { display: flex; justify-content: space-between; align-items: center;
  padding: 22px 0; color: var(--muted); font-size: 15px; font-weight: 600; }
header.top a { text-decoration: none; }
.hero { padding: 56px 0 8px; }
.eyebrow { color: var(--lime); font-weight: 700; letter-spacing: .02em; font-size: 15px; margin: 0 0 14px; }
h1 { font-size: clamp(30px, 4.4vw, 42px); line-height: 1.16; letter-spacing: -.01em; margin: 0 0 18px; }
.lede { color: var(--ink-2); font-size: 19px; margin: 0 0 22px; }
.lede strong { color: var(--ink); }
h2 { font-size: 24px; margin: 48px 0 12px; padding-top: 18px; border-top: 1px solid var(--line); }
h3 { font-size: 19px; margin: 28px 0 8px; }
p, li { color: var(--ink-2); }
strong { color: var(--ink); }
table { width: 100%; border-collapse: collapse; margin: 18px 0 8px; font-size: 15.5px; }
th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--line); vertical-align: top; }
th { color: var(--muted); font-weight: 600; }
td:first-child { color: var(--ink-2); }
code { font-family: "SF Mono", Menlo, Consolas, monospace; font-size: 14px;
  background: var(--surface); border: 1px solid var(--line); border-radius: 5px; padding: 2px 5px; }
pre { background: var(--surface); border: 1px solid var(--line); border-radius: 10px;
  padding: 14px 16px; overflow-x: auto; }
pre code { background: none; border: 0; padding: 0; }
blockquote { margin: 18px 0; padding-left: 16px; border-left: 3px solid var(--lime); }
ul, ol { padding-left: 22px; }
footer { margin-top: 56px; padding-top: 18px; border-top: 1px solid var(--line);
  color: var(--muted); font-size: 14px; }
"""

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{TITLE}} | {{SUBTITLE}}</title>
<meta name="description" content="{{DESCRIPTION}}">
<link rel="canonical" href="{{CANONICAL}}">
<style>{{CSS}}</style>
</head>
<body>
<div class="wrap">
<header class="top"><a href="index.html">{{TITLE}}</a><a href="{{REPO}}">GitHub</a></header>
<section class="hero">
<p class="eyebrow">Decision-first AI evaluation</p>
<h1>{{QUESTION}}</h1>
{{LEDE}}
</section>
{{BODY}}
<footer>Code MIT. Spider is by Yu et al., 2018, licensed CC BY-SA 4.0.
<a href="{{PROFILE}}">More work on GitHub</a>.</footer>
</div>
</body>
</html>
"""


def readme_parts(readme: str):
    """The question, the paragraphs under it, and the rest of the README."""
    body = readme.split("\n", 1)[1]
    intro, _, rest = body.partition("\n## ")
    paragraphs = [p.strip() for p in intro.split("\n\n") if p.strip()]
    question = paragraphs[0].strip("*").strip()
    return question, "\n\n".join(paragraphs[1:]), "## " + rest


def to_github(rendered: str) -> str:
    """Send links to files the site does not publish to GitHub."""
    for folder in UNPUBLISHED:
        rendered = rendered.replace(f'href="{folder}', f'href="{REPO_URL}/blob/main/{folder}')
    return rendered


def main() -> None:
    readme = (ROOT / "README.md").read_text()
    question, lede, rest = readme_parts(readme)
    page = PAGE
    for key, value in {
        "TITLE": "quietlywrong",
        "SUBTITLE": "a text-to-SQL study",
        "DESCRIPTION": html.escape(question, quote=True),
        "CANONICAL": SITE_URL,
        "REPO": REPO_URL,
        "PROFILE": PROFILE_URL,
        "CSS": CSS,
        "QUESTION": html.escape(question),
        "LEDE": mistune.html(lede),
        "BODY": to_github(mistune.html(rest)),
    }.items():
        page = page.replace("{{%s}}" % key, value)

    SITE.mkdir(exist_ok=True)
    (SITE / "index.html").write_text(page)
    (SITE / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url><loc>{SITE_URL}</loc></url>\n</urlset>\n"
    )
    print(f"Built the index page and the sitemap in {SITE.name}/")


if __name__ == "__main__":
    main()
