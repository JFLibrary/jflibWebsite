#!/usr/bin/env python3
"""Builds jflib.org into _site/ with the Python standard library only.

    python build.py                                        # the pages alone, for working on them
    python build.py --docs DIR --gallery DIR               # what the workflow publishes
    python build.py --check ...                            # build, then check the result

--docs is the output of `python build_rs.py site` in JFLib, --gallery its build/web/showcase (the
Feature Gallery) with the scalar and SIMD variants. --preview keeps search engines away and shows the preview note;
without it robots.txt is open and points to sitemap.xml with every page in its own language.

Languages: English pages are src/pages/*.html and go to the root. A translation is
src/i18n/LANG/PAGE.html in the same format and goes to LANG/PAGE.html; a page without one is
built there in English with a note. src/i18n/strings.json translates the layout ({{t:English}})
and the texts of site.js.

Examples: examples.html shows the code of src/examples/CHAPTER.md in the parts, chapters and order of
the features page of its language. A feature and its example name each other by the English title;
every heading of the features page links to its example.

News: news/SLUG.md is a post, built to news/SLUG.html and listed by news.html, newest first. Fields
title, date (YYYY-MM-DD), summary and, when wanted, tag, then a line --- and Markdown (read_markdown
says which). Links and pictures are written from the site's root: features.html, img/NAME.png. A
translation is news/LANG/SLUG.md; without one the post is shown in English with the note.
"""
import argparse
import hashlib
import html
import json
import os
import re
import shutil
import struct
import sys
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
VOID = frozenset("area base br col embed hr img input link meta source track wbr use".split())
ROBOTS_OPEN = "User-agent: *\nAllow: /\n\nSitemap: https://jflib.org/sitemap.xml\n"
ROBOTS_CLOSED = "User-agent: *\nDisallow: /\n"
SITE_URL = "https://jflib.org/"
LANGS = (("en", "English"), ("de", "Deutsch"), ("fr", "Français"), ("it", "Italiano"), ("es", "Español"))
JS_KEYS = ("Feature Gallery", "Running in your browser as WebAssembly", "Close", "Feature Gallery, running live",
           "The gallery could not be loaded here. This is what it looks like:", "A picture of the Feature Gallery.",
           "Picture viewer", "Previous picture", "Next picture", "Zoom out", "Zoom in", "Fit to the screen", "Fit",
           "Enlarge: ", "Line {n} of {m}", "Pause", "Play", "Copied", "In its own tab")
NAV = ("features", "gallery", "examples", "apps", "compare", "news")
# chapters of the features page that a page of the gallery shows (apps/showcase/src/pages.rs in JFLib)
TRY = {"widgets": "buttons", "data": "data-grid", "editors": "rich-text", "rendering": "paint", "styles": "styles", "text": "typography",
       "languages": "languages", "a11y": "accessibility", "images": "effects"}
# pages that moved: the old address leads to the new one
MOVED = {"roadmap.html": "news.html", "news/index.html": "news.html"}


class SiteError(Exception):
    pass


def page_parts(path):
    head, sep, body = path.read_text(encoding="utf-8").partition("\n---\n")
    if not sep:
        raise SiteError(f"{path.name}: the page starts with its fields and a line ---")
    fields = dict(line.split(": ", 1) for line in head.splitlines())
    return fields, body


def app_action(app, t):
    if app.get("link"):
        # an app without a page of its own links to its repository
        label = "On GitHub" if app["link"].startswith("https://github.com/") else "Product page"
        return '<a class="btn" href="%s">%s</a>' % (html.escape(app["link"], quote=True), html.escape(t(label)))
    return None


def apps_in(apps, lang):
    """apps.json with the texts of src/i18n/LANG/apps.json: {name: {text, alt, note}}."""
    path = SRC / "i18n" / lang / "apps.json"
    if lang == "en" or not path.is_file():
        return apps
    own = json.loads(path.read_text(encoding="utf-8"))
    for name in own:
        if name not in {a["name"] for a in apps}:
            raise SiteError(f"src/i18n/{lang}/apps.json: no app {name!r} in apps.json")
    return [dict(a, **own.get(a["name"], {})) for a in apps]


def apps_rail(apps, t):
    rows = []
    for a in apps:
        action = app_action(a, t) or '<span class="soon">%s</span>' % html.escape(t("Product page coming soon"))
        rows.append('      <article class="app"><img src="img/%s" width="%d" height="%d" loading="lazy" alt="%s"><h3>%s</h3>'
                    '<p class="soft">%s</p>%s</article>' % (
                        a["image"], a["width"], a["height"], html.escape(a["alt"], quote=True),
                        html.escape(a["name"]), html.escape(a["text"]), action))
    return "\n".join(rows)


def apps_list(apps, t):
    rows = []
    for i, a in enumerate(apps):
        text = a["text"] + (" " + a["note"] if a.get("note") else "")
        chips = "".join("<span>%s</span>" % html.escape(t(p) if p == "Browser" else p) for p in a["platforms"])
        action = app_action(a, t) or '<span class="soon-btn">%s</span>' % html.escape(t("Product page coming soon"))
        rows.append('  <article class="ap%s">\n    <div class="ap-pic"><img src="img/%s" width="%d" height="%d"%s alt="%s"></div>\n'
                    '    <div>\n      <h2>%s</h2>\n      <p>%s</p>\n'
                    '      <div class="chips platforms" aria-label="%s">%s</div>\n      %s\n    </div>\n  </article>' % (
                        " flip" if i % 2 else "", a["image"], a["width"], a["height"],
                        ' loading="lazy"' if i else "", html.escape(a["alt"], quote=True),
                        html.escape(a["name"]), html.escape(text), html.escape(t("Platforms"), quote=True), chips, action))
    return "\n\n".join(rows)


def contact_line(config, preview):
    mail = config.get("contact_email")
    if mail:
        return '<a href="mailto:%s">%s</a>' % (html.escape(mail, quote=True), html.escape(mail))
    if not preview:
        raise SiteError("site.json: the legal notice needs contact_email before the preview note goes away")
    return "<em>still to be added</em>"


RUST_KEYWORDS = ("as async await box break const continue crate dyn else enum extern false fn for if impl in let loop match mod move "
                 "mut pub ref return self static struct super trait true type unsafe use where while").split()
PRIMITIVES = "bool char f32 f64 i8 i16 i32 i64 i128 isize str u8 u16 u32 u64 u128 usize"
# class -> pattern, per language of a code block; the first one that fits a place wins
COLORS = {
    "rust": (("d", r"//[^\n]*"), ("s", r'\bb?r#"[\s\S]*?"#|\bb?"(?:[^"\\]|\\.)*"|"(?:[^"\\]|\\.)*"|\bb?\'(?:[^\'\\\n]|\\.)\''),
             ("t", r"#!?\[[^\]\n]*\]"), ("k", r"\b(?:%s)\b" % "|".join(RUST_KEYWORDS)),
             ("a", r"\b(?:%s|[A-Z][A-Za-z0-9]*[a-z][A-Za-z0-9]*)\b" % PRIMITIVES.replace(" ", "|"))),
    "wgsl": (("d", r"//[^\n]*"), ("t", r"@\w+"), ("k", r"\b(?:fn|var|let|const|struct|return|if|else|for|override)\b")),
    "sh": (("d", r"^#[^\n]*|(?<=\s)#[^\n]*"), ("s", r'"[^"\n]*"'), ("k", r"^(?:cargo|cd|git|rustup|export)\b|(?<= )cargo\b")),
    "powershell": (("d", r"^#[^\n]*|(?<=\s)#[^\n]*"), ("s", r'"[^"\n]*"'), ("k", r"^cargo\b")),
    "toml": (("d", r"^#[^\n]*|(?<=\s)#[^\n]*"), ("s", r'"[^"\n]*"'), ("t", r"^\[[^\]\n]*\]"), ("k", r"^[\w-]+(?= ?=)")),
    "ini": (("d", r"^#[^\n]*"), ("t", r"^\[[^\]\n]*\]"), ("k", r"^[\w.-]+(?= ?=)")),
    "permissions": (("d", r"^#[^\n]*|(?<=\s)#[^\n]*"), ("s", r'"[^"\n]*"'), ("k", r"^(?:ask )?[a-z]+(?:\.[a-z]+)?\b")),
    "uis": (("d", r"^#[^\n]*"), ("s", r'"[^"\n]*"'), ("k", r"^[a-z_]+\b")),
    "text": (("d", r"^#[^\n]*"),),
}


def colored(code, lang):
    """The code as HTML with the classes of .panel in site.css."""
    parts = COLORS[lang]
    pattern = re.compile("|".join("(%s)" % p for _, p in parts), re.M)
    out, at = [], 0
    for m in pattern.finditer(code):
        out += [html.escape(code[at:m.start()], quote=False),
                '<span class="%s">%s</span>' % (parts[m.lastindex - 1][0], html.escape(m.group(0), quote=False))]
        at = m.end()
    return "".join(out) + html.escape(code[at:], quote=False)


def plain(markup):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", "", markup))).strip()


def read_examples():
    """src/examples/CHAPTER.md -> {chapter: {English feature title: (key, [(language, code)])}}; key None: {-}."""
    chapters = {}
    for path in sorted((SRC / "examples").glob("*.md")):
        name = f"src/examples/{path.name}"
        own = chapters[path.stem] = {}
        for block in re.split(r"(?m)^(?=## )", path.read_text(encoding="utf-8")):
            if not block.strip():
                continue
            head = re.match(r"## (.+?) \{(?:#([a-z0-9-]+)|-)\}\n", block)
            if not head:
                raise SiteError(f"{name}: expected '## Feature title {{#key}}': {block.splitlines()[0]!r}")
            title, key = head.group(1), head.group(2)
            codes = re.findall(r"(?ms)^```(\w+)\n(.*?)^```$", block)
            if title in own or key and key in (k for k, _ in own.values()):
                raise SiteError(f"{name}: twice: {title}")
            if bool(key) != bool(codes):
                raise SiteError(f"{name}: {title}: a key with code, or {{-}} and no code")
            for lang, _ in codes:
                if lang not in COLORS:
                    raise SiteError(f"{name}: {title}: no colours for a block {lang!r}, see COLORS in build.py")
            own[title] = (key, codes)
    return chapters


ARTICLE = re.compile(r'<article class="ch[^"]*" id="([a-z0-9-]+)">(.*?)</article>', re.S)
FEATURE = re.compile(r"<dt>(.*?)</dt><dd([^>]*)>(.*?)</dd>", re.S)


def feature_keys(english, examples):
    """The example key (or None) of every feature in the order of the features page: {chapter: [key]}.
    Features and examples must name each other: a title changed on one side only stops the build."""
    keys, problems = {}, []
    for chapter, body in ARTICLE.findall(english):
        own = dict(examples.get(chapter, {}))
        keys[chapter] = []
        for dt, _, _ in FEATURE.findall(body):
            title = plain(dt)
            if title not in own:
                problems.append(f"src/examples/{chapter}.md: no example for the feature {title!r} ('## {title} {{-}}' when there is none)")
            keys[chapter].append(own.pop(title, (None, None))[0])
        problems += [f"src/examples/{chapter}.md: no feature {title!r} in this chapter of features.html" for title in own]
    problems += [f"src/examples/{chapter}.md: no chapter {chapter!r} in features.html" for chapter in examples if chapter not in keys]
    if problems:
        raise SiteError("the examples do not fit the features page:\n  " + "\n  ".join(problems))
    return keys


def examples_body(features, examples, keys, where):
    """The examples in the parts, chapters and order of a features page, with its texts."""
    codes = {(chapter, key): blocks for chapter, own in examples.items() for key, blocks in own.values() if key}
    out = []
    for m in re.finditer(r'(<section class="part band[^>]*>.*?</section>)|' + ARTICLE.pattern, features, re.S):
        if m.group(1):
            out.append(("</div>\n\n" if out else "") + m.group(1) + '\n<div class="wrap">')
            continue
        chapter, body = m.group(2), m.group(3)
        head = re.search(r'(?m)^ *(<div class="ch-head">.*</div></div>)$', body)
        rows = FEATURE.findall(body)
        if not head or chapter not in keys or len(rows) != len(keys[chapter]):
            raise SiteError(f"{where}: chapter {chapter!r} has not the features of the English page")
        out.append(f'  <article class="ch" id="{chapter}">\n    {head.group(1)}\n    <div class="exs">')
        for key, (dt, attrs, dd) in zip(keys[chapter], rows):
            if key:
                code = "\n".join('<pre class="panel">%s</pre>' % colored(text.rstrip("\n"), lang) for lang, text in codes[chapter, key])
                out.append(f'      <section class="exi" id="{chapter}-{key}"><div><h4>{dt}</h4><p{attrs}>{dd}</p></div><div class="exi-code">\n{code}\n</div></section>')
        out.append("    </div>\n  </article>")
    return "\n".join(out) + "\n</div>"


def examples_page(body, path, examples, keys, hello):
    """The placeholders of examples.html; path: the features page of the same language."""
    _, features = page_parts(path)
    toc = re.search(r'(?s)<ul class="toc".*?</ul>', features).group(0)
    return (body.replace("{{features-toc}}", toc)
                .replace("{{hello-code}}", hello)
                .replace("{{examples}}", examples_body(features, examples, keys, path.relative_to(ROOT).as_posix())))


def link_features(body, keys, hint, live):
    """The features page with every chapter and feature heading linked to its code, in a new tab, and
    a button on the chapters of TRY that opens the gallery at its page."""
    def link(anchor, text):
        return f'<a href="examples.html#{anchor}" target="_blank" rel="noopener" title="{html.escape(hint, quote=True)}">{text}</a>'

    def chapter(m):
        name, own = m.group(1), iter(keys[m.group(1)])

        def feature(d):
            key = next(own)
            return "<dt>%s</dt>" % (link(f"{name}-{key}", d.group(1)) if key else d.group(1))
        text = re.sub(r"<h3>(.*?)</h3>", lambda h: "<h3>%s</h3>" % link(name, h.group(1)), m.group(0), count=1)
        if name in TRY:
            button = f'<button class="btn live" type="button" data-demo="{TRY[name]}">{html.escape(live)}</button>'
            text = re.sub(r'(?m)^( *<div class="ch-head">.*)</div>$', lambda h: h.group(1) + button + "</div>", text, count=1)
        return re.sub(r"<dt>(.*?)</dt>", feature, text)
    return ARTICLE.sub(chapter, body)


def hello_code():
    """The Hello JFLib program of the start page."""
    _, body = page_parts(SRC / "pages" / "index.html")
    found = re.search(r'(?s)<code id="rust-sample">(.*?)</code>', body)
    if not found:
        raise SiteError("src/pages/index.html: no <code id=\"rust-sample\">, the examples page shows it too")
    return colored(html.unescape(found.group(1)), "rust")


def translator(strings, lang):
    table = strings.get(lang, {})

    def t(key):
        if lang != "en" and key not in table:
            raise SiteError(f"src/i18n/strings.json: {lang} has no text for {key!r}")
        return table.get(key, key)
    return t


def map_links(text, one):
    """The text with every relative link run through one(url)."""
    def attr(m):
        name, value = m.group(1), m.group(2)
        if name == "srcset":
            value = ", ".join(" ".join([one(part.split()[0])] + part.split()[1:]) for part in value.split(","))
        else:
            value = one(value)
        return f'{name}="{value}"'
    return re.sub(r'\b(href|src|srcset)="([^"]*)"', attr, text)


# the pages of the docs that JFLib builds in another language too, to docs/LANG/
DOCS_TRANSLATED = {"de": ("docs/index.html", "docs/GUIDE.html")}


def localize_links(text, lang):
    """A page in LANG/ keeps its links to other pages, so they stay in its language, and leads to the
    docs in its language where there are any; everything else (pictures, fonts, styles, the other
    docs, gallery) lies one folder up."""
    def one(url):
        if re.match(r"[a-z][a-z0-9+.-]*:|#|/|\.\./", url):
            return url
        path = url.split("#")[0].split("?")[0]
        if path.endswith(".html") and ("/" not in path or path.startswith("news/")):
            return url
        if path in DOCS_TRANSLATED.get(lang, ()):
            url = url.replace("docs/", f"docs/{lang}/", 1)
        return "../" + url
    return map_links(text, one)


def deeper_links(text):
    """The links of a page that lies one folder deeper than it was written for (a post in news/)."""
    return map_links(text, lambda url: url if re.match(r"[a-z][a-z0-9+.-]*:|#|/", url) else "../" + url)


def inline(text):
    """`code`, **bold**, *italic* and [links](url) of a line of Markdown."""
    codes = []

    def keep(m):
        codes.append("<code>%s</code>" % html.escape(m.group(1), quote=False))
        return "\x00%d\x00" % (len(codes) - 1)      # out of the way until the rest is done
    text = html.escape(re.sub(r"`([^`]+)`", keep, text), quote=True)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])", r"<em>\1</em>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], text)


def picture_size(path):
    head = path.read_bytes()[:24] if path.is_file() else b""
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", head[16:24])
    if head[:4] == b"GIF8":
        return struct.unpack("<HH", head[6:10])
    raise SiteError(f"{path.name}: a picture of the news is a PNG or GIF in src/img/")


def read_markdown(text, where):
    """Paragraphs, ## and ### headings, lists (- or 1.), ``` code, pictures on a line of their own
    (![alt](img/name.png "caption")), and inline()."""
    out = []
    fences = re.split(r"(?ms)^```\w*\n(.*?)^```$\n?", text)
    if len(re.findall(r"(?m)^```", text)) != len(fences) - 1:
        raise SiteError(f"{where}: a ``` block is not closed")
    for i, part in enumerate(fences):
        if i % 2:
            out.append('<pre class="panel">%s</pre>' % html.escape(part.rstrip("\n"), quote=False))
            continue
        for block in re.split(r"\n\s*\n", part.strip("\n")):
            if not block.strip():
                continue
            head = re.fullmatch(r"(#{2,3}) (.+)", block)
            pic = re.fullmatch(r'!\[([^\]]*)\]\((img/[^)\s]+)(?: "([^"]*)")?\)', block)
            items = re.split(r"(?m)^(?:- |\d+\. )", block)
            if head:
                out.append("<h%d>%s</h%d>" % (len(head.group(1)), inline(head.group(2)), len(head.group(1))))
            elif pic:
                w, h = picture_size(SRC / pic.group(2))
                note = "<figcaption>%s</figcaption>" % inline(pic.group(3)) if pic.group(3) else ""
                out.append('<figure><img src="%s" width="%d" height="%d" loading="lazy" alt="%s">%s</figure>' % (
                    pic.group(2), w, h, html.escape(pic.group(1), quote=True), note))
            elif len(items) > 1 and not items[0]:
                tag = "ul" if block.startswith("- ") else "ol"
                out.append("<%s>%s</%s>" % (tag, "".join("<li>%s</li>" % inline(" ".join(x.split())) for x in items[1:]), tag))
            elif re.match(r"#|```|\||!\[|<", block):
                raise SiteError(f"{where}: not supported in the news: {block.splitlines()[0]!r}")
            else:
                out.append("<p>%s</p>" % inline(" ".join(block.split())))
    return "\n".join(out)


def read_news():
    """news/SLUG.md and its translations: [{slug, date, en: (fields, body), de: ...}], newest first."""
    posts = []
    for path in sorted((ROOT / "news").glob("*.md")):
        post = {"slug": path.stem}
        for lang, _ in LANGS:
            own = path if lang == "en" else path.parent / lang / path.name
            if not own.is_file():
                continue
            where = own.relative_to(ROOT).as_posix()
            fields, body = page_parts(own)
            missing = {"title", "date", "summary"} - set(fields)
            if missing:
                raise SiteError(f"{where}: the fields {', '.join(sorted(missing))} are missing")
            try:
                fields["date"] = date.fromisoformat(fields["date"])
            except ValueError:
                raise SiteError(f"{where}: date: {fields['date']!r} is not YYYY-MM-DD") from None
            post[lang] = (fields, read_markdown(body, where))
        post["date"] = post["en"][0]["date"]
        posts.append(post)
    for lang, _ in LANGS[1:]:
        for path in (ROOT / "news" / lang).glob("*.md"):
            if path.stem not in {x["slug"] for x in posts}:
                raise SiteError(f"news/{lang}/{path.name}: there is no English post of that name")
    version = lambda x: [int(n) if n.isdigit() else 0 for n in re.split(r"\D+", x["slug"])]
    return sorted(posts, key=lambda x: (x["date"], version(x)), reverse=True)


def news_meta(fields, t):
    day = fields["date"]
    when = t("@date").format(d=day.day, m=t("@months").split()[day.month - 1], y=day.year)
    tag = '<span class="pill">%s</span>' % html.escape(fields["tag"]) if fields.get("tag") else ""
    return '<time datetime="%s">%s</time>%s' % (day.isoformat(), when, tag)


def news_list(posts, lang, t):
    rows = []
    for post in posts:
        fields, _ = post.get(lang, post["en"])
        url, foreign = "news/%s.html" % post["slug"], "" if lang in post else ' lang="en"'
        rows.append('  <article class="news-item"><div class="news-meta">%s</div><div%s><h2><a href="%s">%s</a></h2><p>%s</p></div></article>' % (
            news_meta(fields, t), foreign, url, html.escape(fields["title"]), inline(fields["summary"])))
    return "\n".join(rows)


def news_page(post, lang, t):
    """(the fields of the page, its body) of a post"""
    fields, body = post.get(lang, post["en"])
    return ({"title": fields["title"] + " – JFLib News", "nav": "news", "description": re.sub(r"[`*]", "", fields["summary"])},
            '<section class="page-hero post-hero">\n  <div class="wrap"><div class="article"><div class="news-meta">%s</div><h1>%s</h1></div></div>\n</section>\n'
            '<div class="wrap"><article class="article post">\n%s\n<p class="more"><a href="news.html">{{t:All news}}</a></p>\n</article></div>' % (
                news_meta(fields, t), html.escape(fields["title"]), body))


def moved_page(target):
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><title>JFLib</title><meta name="robots" content="noindex">'
            '<meta http-equiv="refresh" content="0; url=%s"></head><body><p><a href="%s">This page has moved.</a></p></body></html>\n' % (target, target))


def lang_menu(page, lang, base, done):
    rows = []
    for code, name in LANGS:
        href = base + ("" if code == "en" else code + "/") + page
        here = ' aria-current="true"' if code == lang else ""
        rows.append(f'<li><a href="{href}" hreflang="{code}" lang="{code}" data-lang="{code}"{here}>{name}</a></li>')
    label = dict(LANGS)[lang]
    return ('<details class="lang"><summary aria-label="{{t:Language}}: %s"><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#i-globe"/></svg>'
            '<span>%s</span></summary><ul>%s</ul></details>' % (label, lang.upper(), "".join(rows)))


# the gallery's page: without the host's service bar; while the program loads, its status in the middle.
# loader.js sets data-compute once the program runs
GALLERY_STYLE = """<style>
#hostbar{display:none!important}
#boot{position:fixed;inset:0;z-index:9;display:grid;place-content:center;justify-items:center;gap:18px;margin:0;color:#1B1B1B;background:#F3F3F3;font:15px system-ui,sans-serif;transition:opacity .25s .1s}
.dark #boot{color:#F1F2F6;background:#202020}
#boot svg{width:84px;height:28px}
#boot svg>*{animation:boot 1.2s infinite ease-in-out}
#boot svg>:nth-child(2){animation-delay:.15s}
#boot svg>:nth-child(3){animation-delay:.3s}
@keyframes boot{0%,60%,100%{opacity:.3}30%{opacity:1}}
@media (prefers-reduced-motion:reduce){#boot svg>*{animation:none}}
body[data-compute] #boot{opacity:0;pointer-events:none}
</style>"""
GALLERY_BOOT = """<div id="boot"><svg viewBox="0 0 84 28" aria-hidden="true"><rect y="2" width="24" height="24" rx="5" fill="#00A2E8"/><circle cx="42" cy="14" r="12" fill="#22B14C"/><polygon points="70,1 73.2,10 83,10.4 75.3,16.4 78,26 70,20.4 62,26 64.7,16.4 57,10.4 66.8,10" fill="#FF7F27"/></svg><span>Loading the gallery…</span></div>
<script>
(function () {
  var dark = new URLSearchParams(location.search).get("theme");
  document.documentElement.classList.toggle("dark", dark ? dark === "dark" : matchMedia("(prefers-color-scheme: dark)").matches);
  // what the host reports before the program runs: only a failure is of interest
  addEventListener("unhandledrejection", fail);
  addEventListener("error", fail);
  function fail() { if (!document.body.dataset.compute) document.querySelector("#boot span").textContent = "The gallery could not be started in this browser."; }
})();
</script>"""


def gallery_copy(src, out):
    """The browser host in the website's dress, and without the threaded variant, which needs
    server headers that GitHub Pages cannot send."""
    variants = json.loads((src / "variants.json").read_text(encoding="utf-8"))
    variants.pop("threads", None)
    if "simd" not in variants or "scalar" not in variants:
        raise SiteError("--gallery: needs the scalar and SIMD builds of the gallery")
    shutil.copytree(src, out, ignore=shutil.ignore_patterns("*.threads.wasm"))
    (out / "variants.json").write_text(json.dumps(variants), encoding="utf-8")
    page = (out / "index.html").read_text(encoding="utf-8")
    link = '<link rel="stylesheet" href="host.css">'
    script = '<script type="module" src="loader.js"></script>'
    if link not in page or script not in page or "<title>showcase</title>" not in page:
        raise SiteError("--gallery: not JFLib's build/web/showcase, or its index.html has changed (then adapt gallery_copy() in build.py)")
    page = page.replace(link, link + '\n<link rel="icon" href="../favicon.svg" type="image/svg+xml">\n' + GALLERY_STYLE)
    page = page.replace(script, GALLERY_BOOT + "\n" + script)
    page = page.replace("<title>showcase</title>", "<title>Feature Gallery – JFLib</title>")
    (out / "index.html").write_text(page, encoding="utf-8")


def page_url(lang, name):
    """The address search engines should know a page by: its folder for index.html."""
    return SITE_URL + ("" if lang == "en" else lang + "/") + ("" if name == "index.html" else name)


def build(out, docs, gallery, preview):
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    layout = (SRC / "layout.html").read_text(encoding="utf-8")
    # a stamp per version, so a browser holding an older style or script loads the new one
    for name in ("site.css", "site.js"):
        stamp = hashlib.sha256((SRC / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:10]
        layout = layout.replace(f'"{name}"', f'"{name}?v={stamp}"')
    apps = json.loads((ROOT / "apps.json").read_text(encoding="utf-8"))
    config = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
    strings = json.loads((SRC / "i18n" / "strings.json").read_text(encoding="utf-8"))
    robots = '<meta name="robots" content="noindex">\n' if preview else ""
    pages = sorted((SRC / "pages").glob("*.html"))
    translated = {code: {p.name for p in (SRC / "i18n" / code).glob("*.html")} for code, _ in LANGS[1:]}
    urls = []
    posts = read_news()
    examples = read_examples()
    example_keys = feature_keys(page_parts(SRC / "pages" / "features.html")[1], examples)
    hello = hello_code()
    for code in translated:
        for name in translated[code]:
            if not (SRC / "pages" / name).is_file():
                raise SiteError(f"src/i18n/{code}/{name}: there is no English page of that name")
    for lang, _ in LANGS:
        t = translator(strings, lang)
        base = "" if lang == "en" else "../"
        folder = out if lang == "en" else out / lang
        (folder / "news").mkdir(parents=True, exist_ok=True)
        note = '<span class="draft">%s</span>\n    ' % html.escape(t("@preview")) if preview else ""
        licence = t("@licence").format(
            mit='<a href="https://github.com/JFLibrary/JFLib/blob/main/LICENSE-MIT">%s</a>' % html.escape(t("MIT License")),
            apache='<a href="https://github.com/JFLibrary/JFLib/blob/main/LICENSE-APACHE">%s</a>' % html.escape(t("Apache License 2.0")))
        def emit(name, fields, body, own, done):
            """Puts a page into the layout; done: the languages it exists in."""
            up = "../" * name.count("/")            # a post lies one folder deeper
            # an English copy in a language folder stays out of search results, the page itself is there
            alternates = '<link rel="canonical" href="%s">\n' % page_url(lang, name) if own else ""
            if len(done) > 1:
                alternates += "".join('<link rel="alternate" hreflang="%s" href="%s">\n' % (c, page_url(c, name)) for c in done)
                alternates += '<link rel="alternate" hreflang="x-default" href="%s">\n' % page_url("en", name)
            if own:
                urls.append(page_url(lang, name))
            js = {k: t(k) for k in JS_KEYS} if lang != "en" else {}
            if lang == "en":
                hints = {c: [strings[c]["@hint"], strings[c]["@hint-go"], up + c + "/" + name, strings[c]["Close"]] for c in done[1:]}
                if hints:
                    js["hints"] = hints
            text = layout
            for nav in NAV:
                text = text.replace("{{current-%s}}" % nav, ' aria-current="page"' if fields.get("nav") == nav else "")
            untranslated = "" if own else '<p class="untranslated"><span class="wrap">%s</span></p>\n' % html.escape(t("@untranslated"))
            text = (text.replace("{{lang-menu}}", lang_menu(name, lang, base, done))
                        .replace("{{title}}", html.escape(fields["title"]))
                        .replace("{{description}}", html.escape(fields["description"], quote=True))
                        .replace("{{robots}}", robots if own else '<meta name="robots" content="noindex">\n')
                        .replace("{{alternates}}", alternates)
                        .replace("{{lang}}", lang if own else "en")
                        .replace("{{base}}", up + base)
                        .replace("{{licence}}", licence)
                        .replace("{{preview-note}}", note)
                        .replace("{{untranslated}}", untranslated)
                        .replace("{{js-strings}}", '<script type="application/json" id="strings">%s</script>\n' % json.dumps(js, ensure_ascii=False).replace("</", "<\\/"))
                        .replace("{{main}}", body.rstrip("\n")))
            text = re.sub(r"\{\{t:([^}]*)\}\}", lambda m: html.escape(t(m.group(1)), quote=True), text)
            if lang != "en":
                text = localize_links(text, lang)
            if up:
                text = deeper_links(text)
            (folder / name).write_text(text, encoding="utf-8", newline="\n")

        for path in pages:
            own = lang == "en" or path.name in translated[lang]
            source = path if lang == "en" or not own else SRC / "i18n" / lang / path.name
            fields, body = page_parts(source)
            body = (body.replace("{{apps-rail}}", apps_rail(apps_in(apps, lang) if own else apps, t))
                        .replace("{{apps-list}}", apps_list(apps_in(apps, lang) if own else apps, t))
                        .replace("{{news-list}}", news_list(posts, lang if own else "en", t))
                        .replace("{{contact}}", contact_line(config, preview)))
            if path.name == "features.html":
                body = link_features(body, example_keys, t("Example code, in a new tab"), t("Try it live"))
            if path.name == "examples.html":
                features = SRC / "i18n" / lang / "features.html" if own and lang != "en" else SRC / "pages" / "features.html"
                body = examples_page(body, features, examples, example_keys, hello)
            done = ["en"] + [c for c, _ in LANGS[1:] if path.name in translated[c]]
            emit(path.name, fields, body, own, done)
        for post in posts:
            fields, body = news_page(post, lang, t)
            emit("news/%s.html" % post["slug"], fields, body, lang in post, [c for c, _ in LANGS if c in post])
        for name, target in MOVED.items():
            (folder / name).write_text(moved_page("../" * name.count("/") + target), encoding="utf-8", newline="\n")
    for name in ("site.css", "site.js", "favicon.svg"):
        shutil.copyfile(SRC / name, out / name)
    shutil.copytree(SRC / "img", out / "img")
    shutil.copytree(SRC / "fonts", out / "fonts")
    (out / "robots.txt").write_text(ROBOTS_CLOSED if preview else ROBOTS_OPEN, encoding="utf-8", newline="\n")
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                     '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                     + "".join("  <url><loc>%s</loc></url>\n" % html.escape(u) for u in urls)
                                     + "</urlset>\n", encoding="utf-8", newline="\n")
    if docs:
        shutil.copytree(docs, out / "docs", ignore=shutil.ignore_patterns(".jflib-site"))
    if gallery:
        gallery_copy(gallery, out / "gallery")


class Scan(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.ids, self.links, self.problems = [], set(), [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            if a["id"] in self.ids:
                self.problems.append("id used twice: " + a["id"])
            self.ids.add(a["id"])
        for key in ("href", "src", "srcset"):
            if a.get(key) and not (tag == "use" and a[key].startswith("#")):
                self.links.append((tag, a[key]))
        if tag == "img":
            for need in ("alt", "width", "height"):
                if need not in a:
                    self.problems.append(f"img without {need}: {a.get('src')}")
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self.stack and self.stack[-1] == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack or self.stack[-1] != tag:
            self.problems.append(f"</{tag}> closes {self.stack[-1] if self.stack else 'nothing'} at line {self.getpos()[0]}")
            if tag in self.stack:
                while self.stack.pop() != tag:
                    pass
            return
        self.stack.pop()


def check(out, docs, gallery):
    problems, scans = [], {}
    pages = sorted(p for code, _ in LANGS for d in ("*.html", "news/*.html") for p in (out if code == "en" else out / code).glob(d))
    for p in pages:
        s = Scan()
        text = p.read_text(encoding="utf-8")
        s.feed(text)
        rel = p.relative_to(out).as_posix()
        scans[rel] = s
        problems += [f"{rel}: {m}" for m in s.problems]
        if s.stack:
            problems.append(f"{rel}: never closed: {' '.join(s.stack)}")
        if "{{" in text:
            problems.append(f"{rel}: a placeholder is left: " + re.search(r"\{\{[^}]*\}\}", text).group(0))
        if re.search(r'(?:src|href)="https?://[^"]+\.(?:js|css|woff2?)"', text) or "fonts.googleapis" in text:
            problems.append(f"{rel}: loads a script, style or font from another host")
    used = set()
    links = 0
    for name, s in scans.items():
        for tag, target in s.links:
            if re.match(r"[a-z][a-z0-9+.-]*:", target):
                continue
            links += 1
            path, _, frag = target.partition("#")
            path = path.split("?")[0]
            path = os.path.normpath(os.path.join(os.path.dirname(name), path)).replace("\\", "/") if path else name
            if path.startswith("..") :
                problems.append(f"{name}: link out of the site: {target}")
                continue
            if path.startswith("docs/") and not docs or path.startswith("gallery/") and not gallery:
                continue
            if not (out / path).is_file():
                problems.append(f"{name}: broken link: {target}")
                continue
            used.add(path)
            if frag and path in scans and frag not in scans[path].ids:
                problems.append(f"{name}: no anchor: {target}")
    for js in ("gallery/index.html", "gallery/variants.json", "img/gallery-winui.png"):
        if js.startswith("gallery/") and not gallery:
            continue
        if not (out / js).is_file():
            problems.append("missing: " + js)
    for img in sorted((out / "img").iterdir()):
        if f"img/{img.name}" not in used and img.name not in (out / "site.js").read_text(encoding="utf-8"):
            problems.append("image not used by any page: " + img.name)
    css = (out / "site.css").read_text(encoding="utf-8")
    for font in re.findall(r"url\((fonts/[^)]+)\)", css):
        if not (out / font).is_file():
            problems.append("site.css: missing font: " + font)
    if gallery and (out / "gallery" / "gallery.threads.wasm").exists():
        problems.append("the threaded gallery variant was copied")
    if docs:
        problems += check_docs_links(out)
    return problems, len(pages), links


def check_docs_links(out):
    """The docs check their own links in JFLib; what leads out of docs/ to this site is checked here."""
    problems = []
    base = out / "docs"
    pattern = re.compile(r'(?:href|src)="(\.\./[^"#?]*)|url\((\.\./[^)#?]*)\)')
    for path in sorted(base.rglob("*")):
        if path.suffix not in (".html", ".css"):
            continue
        for match in pattern.finditer(path.read_text(encoding="utf-8")):
            target = match.group(1) or match.group(2)
            full = Path(os.path.normpath(path.parent / target))
            inside = full == base or base in full.parents
            if not inside and not full.is_file():
                problems.append(f"{path.relative_to(out).as_posix()}: broken link out of the docs: {target}")
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description="builds the JFLib website")
    ap.add_argument("--out", default=str(ROOT / "_site"))
    ap.add_argument("--docs", help="output of `python build_rs.py site`")
    ap.add_argument("--gallery", help="build/web/showcase of JFLib")
    ap.add_argument("--preview", action="store_true", help="noindex, robots.txt closed, preview note in the footer")
    ap.add_argument("--check", action="store_true", help="check links, anchors, images and HTML after building")
    a = ap.parse_args(argv)
    out, docs, gallery = Path(a.out).resolve(), a.docs and Path(a.docs).resolve(), a.gallery and Path(a.gallery).resolve()
    try:
        build(out, docs, gallery, a.preview)
    except SiteError as e:
        print("build: " + str(e))
        return 1
    if a.check:
        problems, pages, links = check(out, docs, gallery)
        for p in problems:
            print("check: " + p)
        if problems:
            print(f"check: {len(problems)} problem(s)")
            return 1
        print(f"check: ok ({pages} pages, {links} local links)")
    print(f"built {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
