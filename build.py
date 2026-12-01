#!/usr/bin/env python3
"""The Spice: static site generator.

Reads the JSON in content/ and writes every page of the site next to this file.
Python standard library only.   Usage:  python3 build.py
"""
import html
import json
import math
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content")
ORDER = ["saffron", "cardamom", "cinnamon", "black-pepper", "vanilla", "turmeric"]
FLAVORS = ["sweet", "earthy", "warm", "floral", "smoky", "citrusy", "peppery", "pungent", "bitter", "hot"]
CATEGORIES = ["Seeds", "Bark", "Roots and rhizomes", "Fruits and berries", "Flowers and stigmas",
              "Pods", "Resins and other aromatics"]
CHAPTERS = [("discover", "Discover"), ("land", "The Land"), ("cultivation", "Cultivation"),
            ("craft", "Harvest & Craft"), ("journey", "The Journey"), ("preservation", "Preservation"),
            ("flavor", "The Flavor"), ("food", "The Food"), ("kitchen", "Your Kitchen")]
SITE = "The Spice"
VER = str(int(time.time()))
TAGLINE = "See the flavor. Imagine the aroma. Discover the world."


# ---------------------------------------------------------------- helpers

def e(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def clean(s):
    """House style: no em or en dashes in copy."""
    s = str(s if s is not None else "")
    s = re.sub(r"\s*—\s*", ", ", s)
    s = re.sub(r"(\d)\s*–\s*(\d)", r"\1 to \2", s)
    return s.replace("–", "-")


def t(s):
    """Escaped body text with [n] citations turned into links."""
    out = e(clean(s))
    return re.sub(r"\s*\[(\d+)\]", r'<sup class="cite"><a href="#src-\1" aria-label="Source \1">\1</a></sup>', out)


def plain(s):
    return re.sub(r"\s*\[\d+\]", "", clean(s))


def g(d, path, default=None):
    cur = d
    for key in path.split("."):
        if isinstance(cur, dict) and cur.get(key) is not None:
            cur = cur[key]
        else:
            return default
    return cur


def load(name):
    p = os.path.join(CONTENT, name + ".json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def write(rel, text):
    p = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    print("  wrote", rel)


def paras(items, cls=""):
    c = ' class="%s"' % cls if cls else ""
    return "\n".join("<p%s>%s</p>" % (c, t(p)) for p in (items or []) if p)


CREDITS = []  # every image used, for the credits page


def sized(url, width):
    """Wikimedia thumbnails come in fixed steps; derive a smaller one when we can."""
    if not url:
        return None
    m = re.search(r"/(\d+)px-", url)
    if "/thumb/" in url and m and int(m.group(1)) > width:
        return url.replace("/%spx-" % m.group(1), "/%dpx-" % width)
    return None


def img_tag(im, sizes="100vw", lazy=True, cls=""):
    if not im or not im.get("url"):
        return ""
    url = im["url"].split("?utm")[0]
    small = sized(url, 960)
    m = re.search(r"/(\d+)px-", url)
    big_w = int(m.group(1)) if (m and "/thumb/" in url) else int(im.get("w") or 1600)
    srcset = ' srcset="%s 960w, %s %dw" sizes="%s"' % (e(small), e(url), big_w, sizes) if small else ""
    wh = ""
    if im.get("w") and im.get("h"):
        wh = ' width="%s" height="%s"' % (e(im["w"]), e(im["h"]))
    return '<img src="%s"%s alt="%s"%s%s%s decoding="async">' % (
        e(url), srcset, e(clean(im.get("alt") or im.get("caption") or "")), wh,
        ' loading="lazy"' if lazy else ' fetchpriority="high"', ' class="%s"' % cls if cls else "")


def credit_line(im):
    lic = e(im.get("license") or "")
    who = e(clean(im.get("credit") or "Wikimedia Commons"))
    src = im.get("source")
    inner = "%s%s" % (who, (", " + lic) if lic else "")
    if src:
        return '<a class="credit" href="%s" rel="noopener" target="_blank">Photo: %s</a>' % (e(src), inner)
    return '<span class="credit">Photo: %s</span>' % inner


def credit_text(im):
    """A credit for an image that sits inside a link, where a second link is not allowed."""
    lic = im.get("license") or ""
    return '<span class="credit">Photo: %s%s</span>' % (e(clean(im.get("credit") or "Wikimedia Commons")), (", " + e(lic)) if lic else "")


def figure(im, cls="", sizes="100vw", lazy=True, caption=True, where=""):
    if not im or not im.get("url"):
        return ""
    CREDITS.append((where, im))
    cap = ""
    if caption:
        cap = "<figcaption><span>%s</span> %s</figcaption>" % (e(clean(im.get("caption") or "")), credit_line(im))
    else:
        cap = "<figcaption class=\"credit-only\">%s</figcaption>" % credit_line(im)
    return '<figure class="fig %s" data-reveal>%s%s</figure>' % (cls, img_tag(im, sizes, lazy), cap)


def stamp(kind, slug, title, href):
    """A 'keep in my passport' toggle. Hidden until spice.js confirms it can save on this device."""
    return ('<button type="button" class="stamp" data-stamp="%s:%s" data-title="%s" data-kind="%s" data-href="%s" hidden>'
            'Keep in my passport</button>') % (e(kind.lower()), e(slug), e(clean(title)), e(kind), e(href))


def facts(items, cls=""):
    rows = "".join("<div><dt>%s</dt><dd>%s</dd></div>" % (e(clean(f.get("label"))), t(f.get("value")))
                   for f in (items or []) if f)
    return '<dl class="facts %s">%s</dl>' % (cls, rows) if rows else ""


def status_badge(s):
    s = (s or "documented").lower()
    label = {"documented": "Documented", "interpretation": "Interpretation", "legend": "Legend"}.get(s, s.title())
    return '<span class="status status-%s">%s</span>' % (e(s), label)


def timeline(items):
    rows = []
    for it in items or []:
        st = (it.get("status") or "documented").lower()
        rows.append(
            '<li class="tl-item" data-status="%s" data-reveal><div class="tl-date">%s</div>'
            '<div class="tl-body"><h4>%s</h4><p>%s</p>%s</div></li>'
            % (e(st), e(clean(it.get("date"))), e(clean(it.get("title"))), t(it.get("text")), status_badge(st)))
    key = ('<div class="tl-key" role="group" aria-label="Show timeline entries by kind">'
           '<button type="button" class="on" data-tl="all">All</button>'
           '<button type="button" data-tl="documented">Documented history</button>'
           '<button type="button" data-tl="interpretation">Interpretation</button>'
           '<button type="button" data-tl="legend">Legend</button></div>')
    return '<div class="timeline">%s<ol class="tl">%s</ol><p class="tl-empty" hidden>No entries of this kind for this spice.</p></div>' % (key, "".join(rows))


def flavor_chart(profile, name):
    """A ten spoke flavour wheel, drawn at build time."""
    cx = cy = 210
    R = 150
    n = len(FLAVORS)
    out = ['<svg class="wheel" viewBox="0 0 420 420" role="img" aria-label="Flavor profile of %s: %s">' % (
        e(name), e(", ".join("%s %s of 5" % (k, profile.get(k, 0)) for k in FLAVORS)))]
    for ring in range(1, 6):
        out.append('<circle cx="%d" cy="%d" r="%.1f" class="w-ring"/>' % (cx, cy, R * ring / 5))
    pts = []
    for i, k in enumerate(FLAVORS):
        a = -math.pi / 2 + 2 * math.pi * i / n
        x2, y2 = cx + R * math.cos(a), cy + R * math.sin(a)
        out.append('<line x1="%d" y1="%d" x2="%.1f" y2="%.1f" class="w-spoke"/>' % (cx, cy, x2, y2))
        v = max(0, min(5, float(profile.get(k, 0) or 0)))
        r = R * max(v, 0.15) / 5
        pts.append("%.1f,%.1f" % (cx + r * math.cos(a), cy + r * math.sin(a)))
        lx, ly = cx + (R + 26) * math.cos(a), cy + (R + 26) * math.sin(a) + 4
        anchor = "middle" if abs(math.cos(a)) < 0.3 else ("start" if math.cos(a) > 0 else "end")
        out.append('<text x="%.1f" y="%.1f" text-anchor="%s" class="w-label%s">%s</text>' % (
            lx, ly, anchor, " strong" if v >= 3 else "", k.title()))
    out.append('<polygon points="%s" class="w-shape"/>' % " ".join(pts))
    for p in pts:
        x, y = p.split(",")
        out.append('<circle cx="%s" cy="%s" r="3.2" class="w-dot"/>' % (x, y))
    out.append("</svg>")
    return "".join(out)


# ---------------------------------------------------------------- page shell

NAV = [("index.html#collection", "Spices"), ("map.html", "The Map"), ("library.html", "Library"), ("flavor.html", "Flavor"),
       ("cook.html", "Cook"), ("stories.html", "Stories")]


NAV_DROPS = {}  # filled in main(): {nav href: [(href, label, small note), ...]}


def header_nav(root, page):
    """The main menu. Each heading opens a list of what is inside that part of the site."""
    out = []
    for n, (href, label) in enumerate(NAV):
        here = page == href or (href == "index.html#collection" and page.startswith("spices/"))
        cur = ' aria-current="page"' if here else ""
        drops = NAV_DROPS.get(href) or []
        if not drops:
            out.append('<div class="nav-item"><a class="nav-top" href="%s%s"%s>%s</a></div>' % (root, href, cur, label))
            continue
        links = "".join('<a href="%s%s"><b>%s</b>%s</a>' % (root, h, e(l), "<small>%s</small>" % e(nt) if nt else "")
                        for h, l, nt in drops)
        out.append('<div class="nav-item has-drop"><a class="nav-top" href="%s%s"%s>%s</a>'
                   '<button type="button" class="nav-more" aria-expanded="false" aria-controls="drop-%d" aria-label="Show what is in %s"></button>'
                   '<div class="nav-drop%s" id="drop-%d">%s</div></div>' % (root, href, cur, label, n, label, " wide" if len(drops) > 9 else "", n, links))
    return "".join(out)


def shell(title, desc, body, root="", page="", accent=None, og=None, scripts=(), hero=True, theme=None):
    full = title if title == SITE else "%s | %s" % (title, SITE)
    nav = "".join('<a href="%s%s">%s</a>' % (root, href, label) for href, label in NAV)
    hnav = header_nav(root, page)
    tv = theme_vars(theme)
    style = ' style="%s"' % e(tv) if tv else (' style="--accent:%s"' % e(accent) if accent else "")
    scr = "".join('<script src="%s" defer></script>' % (s if s.startswith("http") else root + s + "?v=" + VER) for s in scripts)
    ogt = '<meta property="og:image" content="%s">' % e(og) if og else ""
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(full)s</title>
<meta name="description" content="%(desc)s">
<meta property="og:title" content="%(full)s">
<meta property="og:description" content="%(desc)s">
<meta property="og:type" content="website">
%(ogt)s
<link rel="icon" href="%(root)sassets/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="preconnect" href="https://upload.wikimedia.org">
<link rel="preconnect" href="https://thumb.wikimedia.org">
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,400;0,500;0,600;1,400;1,500&family=Source+Sans+3:ital,wght@0,400;0,500;0,600;1,400&display=swap" rel="stylesheet">
<link rel="stylesheet" href="%(root)sassets/spice.css?v=%(ver)s">
<script>document.documentElement.className='js'</script>
</head>
<body class="%(bodycls)s"%(style)s>
<a class="skip" href="#main">Skip to content</a>
<header class="site-head" data-head>
  <a class="wordmark" href="%(root)sindex.html" aria-label="The Spice, home"><span>The</span> Spice</a>
  <button class="menu-btn" type="button" aria-expanded="false" aria-controls="site-nav">Menu</button>
  <nav id="site-nav" class="site-nav" aria-label="Main">%(hnav)s</nav>
</header>
<main id="main">
%(body)s
</main>
<footer class="site-foot">
  <div class="foot-grid">
    <div>
      <p class="foot-mark">The Spice</p>
      <p class="foot-line">%(tagline)s</p>
    </div>
    <nav aria-label="Footer">
      <a href="%(root)sindex.html">Home</a>%(nav)s<a href="%(root)sindex.html#passport">Your passport</a><a href="%(root)scredits.html">Sources and credits</a>
    </nav>
    <p class="foot-note">A spice is never just an ingredient. It is a plant, a landscape, a livelihood, a tradition, a history, an aroma and, in the end, a meal shared with others.</p>
  </div>
</footer>
<script src="%(root)sassets/spice.js?v=%(ver)s" defer></script>
%(scr)s
</body>
</html>
""" % dict(full=e(full), desc=e(plain(desc)), ogt=ogt, root=root, nav=nav, hnav=hnav, body=body, style=style,
           tagline=TAGLINE, scr=scr, ver=VER, bodycls=("has-hero " if hero else "no-hero ") + ("p-" + page.replace(".html", "").replace("/", "-") if page else ""))


MAP_SCRIPTS = ("https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js",
               "https://cdn.jsdelivr.net/npm/topojson-client@3.1.0/dist/topojson-client.min.js",
               "assets/data.js", "assets/map.js")


def chapter_head(num, cid, title, kicker=""):
    return ('<header class="ch-head" data-reveal><p class="ch-num"><span>Chapter %02d</span></p>'
            '<h2 id="%s-title">%s</h2>%s</header>') % (
        num, cid, title, '<p class="ch-kicker">%s</p>' % e(clean(kicker)) if kicker else "")


# ---------------------------------------------------------------- the sensory layer

# One atmosphere per spice. The layout system never changes; these tokens change the air in the room.
# parchment = page ground, paper = lighter panels, espresso = the dark rooms, accent = text accent on
# the ground (4.5:1 or better), gold = accent inside the dark rooms, rule = hairlines.
THEMES = {
    "saffron":      {"parchment": "#F6ECD6", "paper": "#FBF4E3", "espresso": "#3A1208", "accent": "#A3320B", "gold": "#E5AC2F", "rule": "#E3D3AE", "stone": "#C9B88F"},
    "cardamom":     {"parchment": "#E9EDE0", "paper": "#F3F5EC", "espresso": "#16291F", "accent": "#2F5A33", "gold": "#B9C77A", "rule": "#CBD3BD", "stone": "#A9B49A"},
    "cinnamon":     {"parchment": "#F2E4D3", "paper": "#F9EFE2", "espresso": "#3B2013", "accent": "#8A4A1E", "gold": "#DDA56B", "rule": "#DEC8AE", "stone": "#C4A887"},
    "black-pepper": {"parchment": "#E8E5DF", "paper": "#F2F0EB", "espresso": "#17171A", "accent": "#5A4632", "gold": "#C9BBA3", "rule": "#CFCAC0", "stone": "#ACA69A"},
    "vanilla":      {"parchment": "#F4EBDD", "paper": "#FAF4EA", "espresso": "#2A1A12", "accent": "#5B3A1E", "gold": "#D8C08F", "rule": "#E0D2BC", "stone": "#C2B198"},
    "turmeric":     {"parchment": "#F7E9C8", "paper": "#FCF3DC", "espresso": "#3D2408", "accent": "#945600", "gold": "#F0B323", "rule": "#E6D3A0", "stone": "#CDB77E"},
}

# The aroma landscape: five families, each with its own ground. A spice may live in two.
FAMILIES = [
    {"key": "warm", "name": "Warm and comforting", "lead": "cinnamon", "theme": "cinnamon",
     "bg": "#4A2414", "fg": "#F6E7D3", "hi": "#E3A86C",
     "line": "Sweet bark, cured pods and dried buds. The smells of baking days and slow braises: rounded, sweet and a little woody.",
     "members": ["cinnamon", "vanilla", "cloves", "nutmeg", "mace", "star-anise"]},
    {"key": "fresh", "name": "Fresh and bright", "lead": "cardamom", "theme": "cardamom",
     "bg": "#1C3A2B", "fg": "#EAF0E0", "hi": "#BFCD82",
     "line": "Cool, green and edged with citrus. They lift a dish the way a squeeze of lemon does, and they fade quickly once ground.",
     "members": ["cardamom", "coriander", "ginger", "sumac"]},
    {"key": "floral", "name": "Floral and delicate", "lead": "saffron", "theme": "saffron",
     "bg": "#F1DFAF", "fg": "#3A1208", "hi": "#A3320B",
     "line": "Quiet aromas that need warmth and a little time to open. A few threads, or one split pod, will perfume a whole pot.",
     "members": ["saffron", "cardamom", "vanilla"]},
    {"key": "earthy", "name": "Earthy and deep", "lead": "turmeric", "theme": "turmeric",
     "bg": "#5A3A0C", "fg": "#FBEFD0", "hi": "#F0B323",
     "line": "Roots and seeds that smell of dry ground and toasted grain. They sit low in a dish and hold everything else together.",
     "members": ["turmeric", "cumin", "fenugreek", "paprika"]},
    {"key": "bold", "name": "Bold and intense", "lead": "black-pepper", "theme": "black-pepper",
     "bg": "#17171A", "fg": "#E8E5DF", "hi": "#CDBFA6",
     "line": "Heat, bite and tingle. These are felt as much as they are smelled, and they wake up everything around them.",
     "members": ["black-pepper", "chili-peppers", "sichuan-pepper", "grains-of-paradise", "mustard-seed", "ginger"]},
]


def theme_for(slug):
    if slug in THEMES:
        return THEMES[slug]
    for f in FAMILIES:
        if slug in f["members"]:
            return THEMES[f["theme"]]
    return None


def theme_vars(th):
    return ";".join("--%s:%s" % (k, v) for k, v in th.items()) if th else ""


def deferred_img(im, sizes="100vw"):
    """An image that the page script loads only when its layer is first shown."""
    if not im or not im.get("url"):
        return ""
    url = im["url"].split("?utm")[0]
    small = sized(url, 960)
    m = re.search(r"/(\d+)px-", url)
    big_w = int(m.group(1)) if (m and "/thumb/" in url) else int(im.get("w") or 1600)
    ss = ' data-srcset="%s 960w, %s %dw" sizes="%s"' % (e(small), e(url), big_w, sizes) if small else ""
    return '<img data-src="%s"%s alt="%s" decoding="async">' % (e(url), ss, e(clean(im.get("alt") or im.get("caption") or "")))


def impression(sn):
    return " ".join("%s." % clean(x).strip().rstrip(".") for x in sn.get("impression") or [])


def sense_block(s, where, home=False):
    """The opening: an extreme close-up, 'Imagine the aroma.', and a vocabulary to explore."""
    sn = s.get("sensory") or {}
    macro = sn.get("macro") or {}
    words = [x for x in sn.get("aroma_words") or [] if x and x.get("word")]
    if not macro.get("url") or not words:
        return None
    CREDITS.append((where, macro))
    name = s["name"]
    def cred(im):
        return "<span>%s</span> %s" % (e(clean(im.get("caption") or "")), credit_line(im))
    layers = ['<div class="sense-layer on" data-layer="-1" data-credit="%s">%s</div>' % (e(cred(macro)), img_tag(macro, "100vw", lazy=False))]
    buttons, says = [], []
    for i, x in enumerate(words):
        im = x.get("image") or {}
        tone = x.get("tone") if re.match(r"^#[0-9A-Fa-f]{6}$", str(x.get("tone") or "")) else "#7A4A1E"
        if im.get("url"):
            CREDITS.append((where, im))
            layers.append('<div class="sense-layer" data-layer="%d" data-credit="%s" style="--tone:%s">%s</div>' % (
                i, e(cred(im)), tone, deferred_img(im)))
        else:
            layers.append('<div class="sense-layer wash" data-layer="%d" style="--tone:%s"></div>' % (i, tone))
        buttons.append('<button type="button" data-word="%d" aria-pressed="false" style="--tone:%s">%s</button>' % (i, tone, e(clean(x["word"]))))
        says.append('<p data-say="%d"><b>%s.</b> %s</p>' % (i, e(clean(x["word"])), t(x.get("explain"))))
    q = clean(sn.get("question") or "What does %s smell like?" % name.lower())
    if home:
        head = ('<p class="ch-num light"><span>The Spice</span> %s</p><h1 id="discover-title">Imagine the aroma.</h1>' % e(name))
        tail = ('<p class="hero-actions"><a class="btn" href="spices/%s.html">Enter %s</a>'
                '<a class="btn ghost" href="#aroma">Explore by aroma</a></p>' % (e(s["slug"]), e(name.lower())))
    else:
        head = ('<p class="ch-num light"><span>Chapter 01</span> Discover</p><h1 id="discover-title">%s</h1>'
                '<p class="hero-bot"><i>%s</i> <span class="dot"></span> %s</p><p class="sense-say">Imagine the aroma.</p>' % (
                    e(name), e(s.get("botanical")), e(clean(s.get("regions_line") or ""))))
        tail = ""
    return """<section class="hero sense%s" id="discover" aria-labelledby="discover-title" data-sense>
  <div class="sense-stage">%s</div>
  <p class="sense-credit" data-sense-credit>%s</p>
  <div class="sense-inner">
    %s
    <p class="sense-imp">%s</p>
    <div class="sense-q">
      <h2>%s</h2>
      <div class="sense-words" role="group" aria-label="Aroma words. Choose one to see and read what it means.">%s</div>
      <div class="sense-says" aria-live="polite"><p class="sense-hint">Choose a word. Each one is a way of noticing.</p>%s</div>
    </div>
    %s
  </div>
</section>""" % (" sense-home" if home else "", "".join(layers), cred(macro), head, e(impression(sn)), e(q),
                 "".join(buttons), "".join(says), tail)


def portrait_block(s, where):
    sn = s.get("sensory") or {}
    p = sn.get("portrait") or {}
    if not p.get("aroma"):
        return ""
    assoc = "".join("<li>%s</li>" % e(clean(a)) for a in p.get("associations") or [])
    return """<section class="portrait wrap" id="portrait" aria-labelledby="portrait-title">
  <div class="portrait-fig">%s</div>
  <div class="portrait-text">
    <p class="eyebrow" data-reveal>The sensory portrait</p>
    <h2 id="portrait-title" data-reveal>%s</h2>
    <dl class="portrait-dl" data-reveal>
      <div><dt>Aroma</dt><dd>%s</dd></div>
      <div><dt>Taste</dt><dd>%s</dd></div>
      <div><dt>Texture</dt><dd>%s</dd></div>
    </dl>
    <div class="assoc" data-reveal><p>It tends to remind people of</p><ul>%s</ul></div>
    <p class="more" data-reveal><a class="link" href="#food">See what it becomes</a></p>
  </div>
</section>""" % (figure(sn.get("texture") or sn.get("macro"), "portrait-img", "(min-width: 900px) 42vw, 100vw", where=where),
                 t(p.get("character")), t(p.get("aroma")), t(p.get("taste")), t(p.get("texture")), assoc)


def life_block(s, where):
    sn = s.get("sensory") or {}
    life = [x for x in sn.get("life") or [] if x and x.get("state")]
    if len(life) < 2:
        return ""
    tabs, panels = [], []
    for i, x in enumerate(life):
        tabs.append('<li><button type="button" data-life-step="%d" aria-pressed="%s"><span>%s</span><b>%s</b><small>%s</small></button></li>' % (
            i, "true" if i == 0 else "false", ["I", "II", "III", "IV", "V", "VI"][i], e(clean(x["state"])), e(clean(x.get("how") or ""))))
        im = x.get("image")
        panels.append('<div class="life-panel%s%s" data-life-panel="%d">%s<div><h4>%s</h4><p>%s</p></div></div>' % (
            " on" if i == 0 else "", "" if (im and im.get("url")) else " no-img", i,
            figure(im, "", "(min-width: 900px) 40vw, 100vw", where=where) if im else "",
            e(clean(x["state"])), t(x.get("text"))))
    return """<div class="life" data-life>
  <h3 class="minor">The life of a spice</h3>
  <p class="life-lede">%s is not one fixed flavor. What you do to it decides what it gives.</p>
  <ol class="life-tabs">%s</ol>
  <div class="life-panels" aria-live="polite">%s</div>
</div>""" % (e(s["name"]), "".join(tabs), "".join(panels))


def aroma_landscape(spices, lib, data):
    by = {d["slug"]: d for d in data}
    sp = {s["slug"]: s for s in spices}
    tabs, panels = [], []
    for n, f in enumerate(FAMILIES):
        lead = sp.get(f["lead"]) or {}
        im = g(lead, "sensory.macro") or lead.get("hero")
        rows, dishes = [], []
        for m in f["members"]:
            d = by.get(m)
            if not d:
                continue
            full = sp.get(m)
            words = impression(full.get("sensory") or {}) if full else ""
            if not words:
                words = ", ".join(k.title() for k in FLAVORS if d["profile"].get(k, 0) >= 3) or d["part"]
            rows.append('<li><a href="%s"><b>%s</b><span>%s</span></a></li>' % (e(d["url"]), e(d["name"]), e(words)))
            if full:
                for q in d["dishes"][:1]:
                    dishes.append('<a href="%s">%s</a>' % (e(q["url"]), e(q["name"])))
        if not rows:
            continue
        tabs.append('<button type="button" data-aroma="%s" aria-pressed="%s">%s</button>' % (f["key"], "true" if n == 0 else "false", e(f["name"])))
        panels.append("""<article class="aroma-panel%s" data-aroma-panel="%s" data-bg="%s" data-fg="%s" data-hi="%s" style="--a-bg:%s;--a-fg:%s;--a-hi:%s">
  %s
  <div class="aroma-text">
    <h3>%s</h3>
    <p class="aroma-line">%s</p>
    <ul class="aroma-spices">%s</ul>
    %s
  </div>
</article>""" % (" on" if n == 0 else "", f["key"], f["bg"], f["fg"], f["hi"], f["bg"], f["fg"], f["hi"],
                 figure(im, "aroma-fig", "(min-width: 900px) 46vw, 100vw", where="home") if im else "",
                 e(f["name"]), e(f["line"]), "".join(rows),
                 '<p class="aroma-dishes"><span>Taste it in</span> %s</p>' % ", ".join(dishes[:3]) if dishes else ""))
    if not panels:
        return ""
    f0 = FAMILIES[0]
    return """<section class="aroma" id="aroma" aria-labelledby="aroma-title" data-aroma-root style="--a-bg:%s;--a-fg:%s;--a-hi:%s">
  <div class="wrap">
    <header class="sec-head"><p class="eyebrow">The aroma landscape</p><h2 id="aroma-title">See the flavor</h2>
    <p>We see a colour, think of an ingredient, remember its smell and imagine its taste. Start from a feeling and see which spices live there.</p></header>
    <div class="aroma-tabs" role="group" aria-label="Aroma families">%s</div>
    <div class="aroma-panels" aria-live="polite">%s</div>
  </div>
</section>""" % (f0["bg"], f0["fg"], f0["hi"], "".join(tabs), "\n".join(panels))


# ---------------------------------------------------------------- spice page

def serves_label(v):
    v = clean(v)
    return v if v.lower().startswith(("makes", "serves")) else "Serves " + v


def recipe_html(r, rid, label, extra=""):
    if not r:
        return ""
    kind = (r.get("kind") or "traditional").lower()
    ings = "".join("<li>%s</li>" % t(i) for i in r.get("ingredients") or [])
    steps = "".join("<li>%s</li>" % t(s) for s in r.get("steps") or [])
    note = '<p class="recipe-note">%s</p>' % t(r["note"]) if r.get("note") else ""
    return """<article class="recipe" id="%s" data-reveal>
  <p class="eyebrow">%s</p>
  <h3>%s</h3>
  <p class="recipe-meta"><span>%s</span><span>%s</span><span>%s</span><span>%s</span></p>
  <p class="recipe-intro">%s</p>
  %s
  <div class="recipe-cols">
    <div><h4>Ingredients</h4><ul class="ingredients">%s</ul></div>
    <div><h4>Method</h4><ol class="method">%s</ol></div>
  </div>
  %s
</article>""" % (rid, label, e(clean(r.get("title"))), e(clean(r.get("origin"))),
                 "Traditional preparation" if kind == "traditional" else "An adaptation",
                 e(serves_label(r.get("serves"))), e(clean(r.get("time"))), t(r.get("intro")), extra, ings, steps, note)


def character_dl(s):
    if g(s, "sensory.portrait.aroma"):
        return '<p class="in-kitchen" data-reveal><span>In the kitchen</span> %s</p>' % t(g(s, "character.culinary", ""))
    char = s.get("character") or {}
    return """<dl class="character" data-reveal>
      <div><dt>Aroma</dt><dd>%s</dd></div>
      <div><dt>Flavor</dt><dd>%s</dd></div>
      <div><dt>In the kitchen</dt><dd>%s</dd></div>
    </dl>""" % (t(char.get("aroma")), t(char.get("flavor")), t(char.get("culinary")))


def spice_page(s, spices, all_names):
    slug, name = s["slug"], s["name"]
    w = "spices/" + slug
    idx = [x["slug"] for x in spices].index(slug)
    nxt = spices[(idx + 1) % len(spices)]
    land, cult, craft, jour = s.get("land") or {}, s.get("cultivation") or {}, s.get("craft") or {}, s.get("journey") or {}
    pres, flav, kit = s.get("preservation") or {}, s.get("flavor") or {}, s.get("kitchen") or {}
    origin = s.get("origin") or {}
    CREDITS.append((w, s.get("hero") or {}))

    chapnav = "".join('<li><a href="#%s"><span>%02d</span>%s</a></li>' % (cid, i + 1, lab)
                      for i, (cid, lab) in enumerate(CHAPTERS))
    char = s.get("character") or {}
    hero = s.get("hero") or {}

    # 01 discover: the sensory opening, or the documentary hero when no sensory content exists
    opening = sense_block(s, w)
    b = [opening] if opening else ["""<section class="hero spice-hero" id="discover" aria-labelledby="discover-title">
  <div class="hero-img">%s</div>
  <div class="hero-text">
    <p class="ch-num light"><span>Chapter 01</span> Discover</p>
    <h1 id="discover-title">%s</h1>
    <p class="hero-bot"><i>%s</i></p>
    <p class="hero-line">%s</p>
  </div>
  <p class="hero-credit">%s</p>
</section>""" % (img_tag(hero, "100vw", lazy=False), e(name), e(s.get("botanical")),
                 e(clean(s.get("regions_line") or s.get("tagline") or "")), credit_line(hero) if hero.get("url") else "")]

    b.append('<nav class="chapters" aria-label="Chapters of this spice" data-chapters><ol>%s</ol></nav>' % chapnav)
    if opening:
        b.append(figure(hero, "bleed first-view", "100vw", where=w))

    cert = (origin.get("certainty") or "established").lower()
    b.append("""<section class="intro wrap">
  <div class="intro-text">
    <p class="tagline" data-reveal>%s</p>
    <div class="lede" data-reveal>%s</div>
    %s
  </div>
  <aside class="intro-plate">
    %s
    <dl class="specimen" data-reveal>
      <div><dt>Botanical name</dt><dd><i>%s</i></dd></div>
      <div><dt>Family</dt><dd>%s</dd></div>
      <div><dt>Part used</dt><dd>%s</dd></div>
      <div><dt>Origin <span class="status status-%s">%s</span></dt><dd>%s<small>%s</small></dd></div>
    </dl>
    %s
  </aside>
</section>""" % (e(clean(s.get("tagline"))), paras(s.get("intro")), character_dl(s), figure(s.get("botanical_plate"), "plate", "(min-width: 900px) 32vw, 90vw", where=w),
                 e(s.get("botanical")), e(s.get("family")), t(s.get("part_used")),
                 "documented" if cert == "established" else "interpretation",
                 "Historically established" if cert == "established" else "Debated",
                 t(origin.get("label")), t(origin.get("note")), stamp("Spice", slug, name, "spices/%s.html" % slug)))

    b.append(portrait_block(s, w))

    # the five stage strip
    b.append("""<nav class="stages wrap" aria-label="The journey of %s" data-reveal>
  <a href="#land"><span>I</span><b>The land</b><i>Where it grows</i></a>
  <a href="#cultivation"><span>II</span><b>The harvest</b><i>How it is raised and gathered</i></a>
  <a href="#craft"><span>III</span><b>The craft</b><i>How it is prepared</i></a>
  <a href="#journey"><span>IV</span><b>The trade</b><i>How it travels</i></a>
  <a href="#food"><span>V</span><b>The kitchen</b><i>How it becomes food</i></a>
</nav>""" % e(name))

    # 02 land
    limgs = [i for i in (land.get("images") or []) if i]
    regions = land.get("regions") or []
    rlist = "".join(
        '<li><button type="button" data-point="%d"><span class="mk mk-%s" aria-hidden="true"></span><b>%s</b><em>%s</em><small>%s</small></button></li>'
        % (i, e(r.get("kind", "modern")), e(clean(r.get("name"))), e(clean(r.get("country"))), t(r.get("note")))
        for i, r in enumerate(regions))
    b.append("""<section class="chapter ch-land" id="land" aria-labelledby="land-title">
  %s
  <div class="wrap">
    %s
    <div class="cols-text-aside">
      <div class="prose">%s</div>
      %s
    </div>
  </div>
  <div class="pair wrap">%s%s</div>
  <div class="wrap mapblock">
    <div class="map-head"><h3>Where %s grows</h3>
      <p class="map-legend"><span><i class="mk mk-origin"></i>Origin</span><span><i class="mk mk-historic"></i>Historic centre</span><span><i class="mk mk-modern"></i>Grown today</span></p></div>
    <div class="map-layout">
      <div class="map" data-map="land" data-slug="%s" role="img" aria-label="Map of the growing regions of %s. The same places are listed beside the map."></div>
      <ol class="region-list">%s</ol>
    </div>
  </div>
</section>""" % (figure(limgs[0], "bleed", "100vw", where=w) if limgs else "",
                 chapter_head(2, "land", "The Land", land.get("place")),
                 paras(land.get("paragraphs")), facts(land.get("facts"), "facts-side"),
                 figure(limgs[1], "pair-a", "(min-width: 900px) 55vw, 100vw", where=w) if len(limgs) > 1 else "",
                 figure(limgs[2], "pair-b", "(min-width: 900px) 36vw, 100vw", where=w) if len(limgs) > 2 else "",
                 e(name.lower()), e(slug), e(name.lower()), rlist))

    # 03 cultivation
    tl = "".join('<li data-reveal><b>%s</b><span>%s</span></li>' % (e(clean(x.get("when"))), t(x.get("what")))
                 for x in cult.get("timeline") or [])
    b.append("""<section class="chapter ch-cult" id="cultivation" aria-labelledby="cultivation-title">
  <div class="wrap split">
    <div class="split-img">%s</div>
    <div class="split-text">
      %s
      <div class="prose">%s</div>
      %s
    </div>
  </div>
  <div class="wrap"><h3 class="minor">The growing year</h3><ol class="growth">%s</ol></div>
</section>""" % (figure(cult.get("image"), "tall", "(min-width: 900px) 42vw, 100vw", where=w),
                 chapter_head(3, "cultivation", "Cultivation"), paras(cult.get("paragraphs")),
                 facts(cult.get("facts")), tl))

    # 04 craft
    steps = "".join('<li data-reveal><span class="step-n">%d</span><h4>%s</h4><p>%s</p></li>' % (
        i + 1, e(clean(x.get("title"))), t(x.get("text"))) for i, x in enumerate(craft.get("steps") or []))
    cimgs = [i for i in (craft.get("images") or []) if i]
    num = craft.get("by_the_numbers") or {}
    numhtml = '<p class="bignum" data-reveal><b>%s</b><span>%s</span></p>' % (e(clean(num.get("figure"))), t(num.get("text"))) if num.get("figure") else ""
    b.append("""<section class="chapter ch-craft dark" id="craft" aria-labelledby="craft-title">
  <div class="wrap">
    %s
    <div class="cols-text-aside">
      <div class="prose">%s</div>
      %s
    </div>
    <div class="craft-grid">
      <div class="craft-imgs">%s%s</div>
      <ol class="steps">%s</ol>
    </div>
  </div>
</section>""" % (chapter_head(4, "craft", "Harvest &amp; Craft"), paras(craft.get("paragraphs")), numhtml,
                 figure(cimgs[0], "", "(min-width: 900px) 45vw, 100vw", where=w) if cimgs else "",
                 figure(cimgs[1], "inset", "(min-width: 900px) 30vw, 100vw", where=w) if len(cimgs) > 1 else "",
                 steps))

    # 05 journey
    routes = jour.get("routes") or []
    rkey = "".join('<li><b>%s</b><span>%s</span><em>%s</em></li>' % (
        e(clean(r.get("name"))), e(clean(r.get("era"))),
        e(clean(", ".join(str(p[2]) for p in r.get("points") or [] if len(p) > 2)))) for r in routes)
    mapj = ""
    if routes:
        mapj = """<div class="mapblock"><div class="map-head"><h3>Routes on record</h3></div>
      <div class="map-layout"><div class="map" data-map="journey" data-slug="%s" role="img" aria-label="Map of documented trade routes for %s. The routes are listed beside the map."></div>
      <ul class="route-list">%s</ul></div></div>""" % (e(slug), e(name.lower()), rkey)
    b.append("""<section class="chapter ch-journey" id="journey" aria-labelledby="journey-title">
  <div class="wrap">
    %s
    <div class="prose center">%s</div>
    %s
    <h3 class="minor">A chronology</h3>
    %s
    <div class="today" data-reveal><h3>The trade today</h3><p>%s</p></div>
  </div>
</section>""" % (chapter_head(5, "journey", "The Journey"), paras(jour.get("paragraphs")), mapj,
                 timeline(jour.get("timeline")), t(jour.get("today"))))

    # 06 preservation
    pimg = pres.get("image")
    b.append("""<section class="chapter ch-pres" id="preservation" aria-labelledby="preservation-title">
  <div class="wrap split rev">
    <div class="split-text">
      %s
      <div class="prose">%s</div>
    </div>
    <div class="split-img">%s%s</div>
  </div>
</section>""" % (chapter_head(6, "preservation", "Packaging &amp; Preservation"), paras(pres.get("paragraphs")),
                 figure(pimg, "", "(min-width: 900px) 42vw, 100vw", where=w) if pimg else "",
                 facts(pres.get("facts"), "facts-box")))

    # 07 flavor
    comps = "".join("<li><b>%s</b><span>%s</span></li>" % (e(clean(c.get("name"))), t(c.get("note")))
                    for c in flav.get("compounds") or [])
    pairs = "".join('<li><b>%s</b><span>%s</span></li>' % (e(clean(p.get("name"))), t(p.get("why")))
                    for p in flav.get("pairings") or [])
    cuis = ", ".join(e(clean(c)) for c in flav.get("cuisines") or [])
    b.append("""<section class="chapter ch-flavor" id="flavor" aria-labelledby="flavor-title">
  <div class="wrap">
    %s
    <div class="flavor-grid">
      <div class="wheel-wrap" data-reveal>%s<p class="wheel-note">How strongly each quality shows when the spice is used as cooks normally use it, from none at the centre to dominant at the rim. Our editors' judgement from tasting notes and the sources below, not a laboratory measurement.</p></div>
      <div>
        <div class="prose">%s</div>
        <h3 class="minor">What you are smelling</h3>
        <ul class="compounds">%s</ul>
        <h3 class="minor">In the pan</h3>
        <p class="prose-p">%s</p>
      </div>
    </div>
    %s
    <h3 class="minor">It keeps good company with</h3>
    <ul class="pairings">%s</ul>
    <p class="cuisines"><span>At home in these kitchens</span> %s</p>
    <p class="more"><a class="link" href="../flavor.html#spice=%s">Explore pairings in Flavor Discovery</a></p>
  </div>
</section>""" % (chapter_head(7, "flavor", "The Flavor"), flavor_chart(flav.get("profile") or {}, name),
                 paras(flav.get("paragraphs")), comps, t(flav.get("in_the_pan")), life_block(s, w), pairs, cuis, e(slug)))

    # 08 food
    dishes = []
    for i, d in enumerate(s.get("dishes") or []):
        kind = (d.get("kind") or "traditional").lower()
        im = d.get("image")
        dishes.append("""<article class="dish%s" id="dish-%d" data-reveal>
  %s
  <div class="dish-text">
    <p class="eyebrow">%s <span class="dot"></span> %s <span class="dot"></span> %s</p>
    <h3>%s</h3>
    <p>%s</p>
    <dl class="dish-facts">
      <div><dt>What %s does</dt><dd>%s</dd></div>
      <div><dt>With</dt><dd>%s</dd></div>
      <div><dt>Technique</dt><dd>%s</dd></div>
    </dl>
  </div>
</article>""" % ("" if im else " no-img", i + 1,
                 figure(im, "", "(min-width: 900px) 50vw, 100vw", caption=False, where=w) if im else "",
                 e(clean(d.get("region"))), e(clean(d.get("course"))),
                 "Traditional" if kind == "traditional" else "Contemporary",
                 e(clean(d.get("name"))), t(d.get("background")), e(name.lower()), t(d.get("role")),
                 e(clean(", ".join(d.get("ingredients") or []))), t(d.get("technique"))))
    b.append("""<section class="chapter ch-food" id="food" aria-labelledby="food-title">
  <div class="wrap">
    %s
    <div class="dishes">%s</div>
  </div>
</section>""" % (chapter_head(8, "food", "The Food", "What you can make with %s" % name.lower()), "".join(dishes)))

    # 09 kitchen
    tips = "".join("<li>%s</li>" % t(x) for x in kit.get("tips") or [])
    subs = "".join("<li>%s</li>" % t(x) for x in kit.get("substitutions") or [])
    rel = []
    for r in kit.get("related") or []:
        hit = all_names.get(str(r).strip().lower())
        rel.append('<a href="../%s">%s</a>' % (hit, e(r)) if hit else "<span>%s</span>" % e(r))
    b.append("""<section class="chapter ch-kitchen" id="kitchen" aria-labelledby="kitchen-title">
  <div class="wrap">
    %s
    <div class="recipes">%s%s</div>
    <div class="kitchen-notes">
      <div><h3 class="minor">Cooking notes</h3><ul class="notes">%s</ul></div>
      <div><h3 class="minor">If you have none</h3><ul class="notes">%s</ul>
           <h3 class="minor">Keeping it</h3><p class="prose-p">%s</p></div>
    </div>
    <p class="related"><span>Worth meeting next</span>%s</p>
  </div>
</section>""" % (chapter_head(9, "kitchen", "Bring It Into Your Kitchen"),
                 recipe_html(kit.get("simple"), "recipe-simple", "A place to begin",
                             stamp("Recipe", slug + "-simple", g(kit, "simple.title", ""), "spices/%s.html#recipe-simple" % slug)),
                 recipe_html(kit.get("adventurous"), "recipe-adventurous", "When you are ready for more",
                             stamp("Recipe", slug + "-adventurous", g(kit, "adventurous.title", ""), "spices/%s.html#recipe-adventurous" % slug)),
                 tips, subs, t(kit.get("storage")), " ".join(rel)))

    srcs = "".join('<li id="src-%s">%s%s</li>' % (
        e(x.get("id")), e(clean(x.get("cite"))),
        ' <a href="%s" rel="noopener" target="_blank">Link</a>' % e(x["url"]) if x.get("url") else "")
        for x in s.get("sources") or [])
    nh = g(nxt, "sensory.macro") or nxt.get("hero") or {}
    nth = theme_for(nxt["slug"]) or {}
    nimp = impression(nxt.get("sensory") or {}) or clean(nxt.get("regions_line") or "")
    b.append("""<section class="sources wrap" aria-labelledby="sources-title">
  <h2 id="sources-title">Sources</h2>
  <ol>%s</ol>
  <p class="src-note">Entries marked Documented rest on written or archaeological record. Interpretation marks a reading scholars still argue over. Legend marks a story told about the spice, kept here because it is part of its history, not because it happened.</p>
</section>
<a class="next-spice" href="%s.html" style="--next:%s">
  %s
  <span><small>Leave %s. Enter</small><b>%s</b><i>%s</i></span>
</a>""" % (srcs, e(nxt["slug"]), e(nth.get("espresso", "#2A1D15")), img_tag(nh, "100vw"), e(name.lower()), e(nxt["name"]), e(nimp)))

    desc = (s.get("intro") or [s.get("tagline") or name])[0]
    return shell(name, desc, "\n".join(b), root="../", page="spices/" + slug, accent=s.get("accent"), theme=theme_for(slug),
                 og=hero.get("url"), scripts=MAP_SCRIPTS)


# ---------------------------------------------------------------- data for the interactive pages

def build_data(spices, lib):
    out = []
    for s in spices:
        prof = g(s, "flavor.profile", {}) or {}
        out.append({
            "slug": s["slug"], "name": s["name"], "botanical": s.get("botanical"), "full": True,
            "url": "spices/%s.html" % s["slug"], "category": s.get("category"), "part": plain(s.get("part_used")),
            "accent": (theme_for(s["slug"]) or {}).get("accent") or s.get("accent") or "#A9502F",
            "origin": {"label": plain(g(s, "origin.label", "")), "certainty": g(s, "origin.certainty", "established")},
            "summary": plain((s.get("intro") or [""])[0]), "regions": clean(s.get("regions_line") or ""),
            "thumb": sized(g(s, "hero.url", ""), 960) or g(s, "hero.url"),
            "photo": {"src": sized(g(s, "land.images", [{}])[0].get("url", ""), 960) or g(s, "land.images", [{}])[0].get("url"),
                      "alt": clean(g(s, "land.images", [{}])[0].get("alt", "")),
                      "caption": plain(g(s, "land.images", [{}])[0].get("caption", "")),
                      "credit": "%s, %s" % (clean(g(s, "land.images", [{}])[0].get("credit", "")), g(s, "land.images", [{}])[0].get("license", "")),
                      "source": g(s, "land.images", [{}])[0].get("source", "")} if g(s, "land.images") and g(s, "land.images")[0] else None,
            "place": plain(g(s, "land.place", "")),
            "land": [{"label": clean(f.get("label")), "value": plain(f.get("value"))} for f in g(s, "land.facts", [])
                     if f.get("label") in ("Architecture", "At the market", "On the table")],
            "points": [{"name": clean(r.get("name")), "country": clean(r.get("country")), "lat": r.get("lat"),
                        "lon": r.get("lon"), "kind": r.get("kind", "modern"), "note": plain(r.get("note"))}
                       for r in g(s, "land.regions", []) if r.get("lat") is not None],
            "routes": [{"name": clean(r.get("name")), "era": clean(r.get("era")), "points": r.get("points")}
                       for r in g(s, "journey.routes", [])],
            "profile": {k: prof.get(k, 0) for k in FLAVORS},
            "pairings": [{"name": clean(p.get("name")), "why": plain(p.get("why"))} for p in g(s, "flavor.pairings", [])],
            "dishes": [{"name": clean(d.get("name")), "region": clean(d.get("region")), "course": clean(d.get("course")),
                        "kind": d.get("kind", "traditional"), "text": plain(d.get("role")),
                        "img": sized(g(d, "image.url", ""), 960) or g(d, "image.url"),
                        "alt": clean(g(d, "image.alt", "")),
                        "url": "spices/%s.html#dish-%d" % (s["slug"], i + 1)}
                       for i, d in enumerate(s.get("dishes") or [])],
            "recipes": [{"title": clean(g(s, "kitchen.%s.title" % k, "")), "origin": clean(g(s, "kitchen.%s.origin" % k, "")),
                         "time": clean(g(s, "kitchen.%s.time" % k, "")), "level": lvl,
                         "url": "spices/%s.html#recipe-%s" % (s["slug"], k)}
                        for k, lvl in (("simple", "A place to begin"), ("adventurous", "More adventurous"))
                        if g(s, "kitchen.%s.title" % k)],
        })
    for x in (lib or {}).get("entries", []):
        o = x.get("origin") or {}
        pts = []
        if o.get("lat") is not None:
            pts.append({"name": clean(o.get("label")), "country": "", "lat": o["lat"], "lon": o["lon"],
                        "kind": "origin", "note": plain(o.get("note"))})
        for p in x.get("producers") or []:
            if p.get("lat") is not None:
                pts.append({"name": clean(p.get("name")), "country": clean(p.get("country")), "lat": p["lat"],
                            "lon": p["lon"], "kind": "modern", "note": "Grown commercially today."})
        tags = [f for f in (x.get("flavors") or []) if f in FLAVORS]
        out.append({
            "slug": x["slug"], "name": x["name"], "botanical": x.get("botanical"), "full": False,
            "url": "notes/%s.html" % x["slug"], "category": x.get("category"), "part": plain(x.get("part_used")),
            "accent": "#7A5A3A", "origin": {"label": plain(o.get("label")), "certainty": o.get("certainty", "established")},
            "summary": plain(x.get("summary")), "regions": plain(o.get("label")),
            "thumb": sized(g(x, "image.url", ""), 500) or g(x, "image.url"),
            "photo": None, "place": "", "land": [],
            "points": pts, "routes": [], "profile": {k: (4 if k in tags else 0) for k in FLAVORS},
            "pairings": [{"name": clean(p), "why": ""} for p in x.get("pairings") or []],
            "dishes": [{"name": clean(d.get("name")), "region": clean(d.get("region")), "course": "", "kind": "traditional",
                        "text": "", "img": None, "alt": "", "url": "notes/%s.html" % x["slug"]} for d in x.get("dishes") or []],
            "recipes": [],
        })
    return out


# ---------------------------------------------------------------- other pages

def page_head(kicker, title, dek):
    return ('<header class="page-head wrap"><p class="eyebrow">%s</p><h1>%s</h1><p class="dek">%s</p></header>'
            % (e(kicker), e(title), e(clean(dek))))


# The six recipes written out in full that have an honest photograph of the dish beside them.
# (spice, recipe key, index of the matching dish in that spice's "dishes"). Ordered so that the
# weekend recipe never comes from the same spice as the spice of the week (both rotate by week).
WEEKEND = [("cardamom", "simple", 3), ("cinnamon", "adventurous", 0), ("turmeric", "adventurous", 3),
           ("saffron", "simple", 0), ("cardamom", "adventurous", 4), ("saffron", "adventurous", 1)]

# Spices named in recipe ingredients, matched to their pages. Optional ingredients are skipped.
SPICE_WORDS = [("saffron", r"saffron"), ("cardamom", r"cardamom"), ("cinnamon", r"cinnamon"),
               ("black-pepper", r"black pepper|peppercorn"), ("vanilla", r"vanilla"), ("turmeric", r"turmeric"),
               ("cloves", r"\bcloves?\b(?!\s+(of\s+)?garlic)"), ("cumin", r"\bcumin\b"), ("coriander", r"coriander seed"),
               ("fenugreek", r"fenugreek"), ("ginger", r"\bginger\b"), ("chili-peppers", r"\bchill?i"),
               ("star-anise", r"star anise"), ("nutmeg", r"nutmeg")]


def recipe_spices(recipe, first, by_slug):
    found = [first] if first in by_slug else []
    for line in recipe.get("ingredients") or []:
        if "optional" in line.lower():
            continue
        for slug, pat in SPICE_WORDS:
            if slug not in found and slug in by_slug and re.search(pat, line, re.I):
                found.append(slug)
    return found[:5]


def first_sentence(s):
    s = plain(s)
    m = re.match(r"(.+?[.!?])(\s|$)", s)
    return m.group(1) if m else s


def home(spices, lib, stories, data):
    lib = lib or {}
    sp = {s["slug"]: s for s in spices}
    by_slug = {d["slug"]: d for d in data}
    hero = lib.get("home_hero") or (spices[0].get("hero") if spices else {}) or {}

    # 1. Wonder: an extreme close-up and a vocabulary of aroma. Falls back to the photograph.
    lead = sp.get("saffron") or (spices[0] if spices else None)
    opening = sense_block(lead, "home", home=True) if lead else None
    if opening:
        b = [opening]
    else:
        CREDITS.append(("home", hero))
        b = ["""<section class="hero home-hero" aria-labelledby="home-title">
  <div class="hero-img">%s</div>
  <div class="hero-text">
    <p class="ch-num light"><span>The Spice</span></p>
    <h1 id="home-title">Every spice has a&nbsp;story.</h1>
    <p class="hero-actions"><a class="btn" href="map.html">Explore the map</a><a class="btn ghost" href="#collection">Meet the first six</a></p>
  </div>
  <p class="hero-credit"><span>%s</span> %s</p>
</section>""" % (img_tag(hero, "100vw", lazy=False), e(clean(hero.get("caption") or "")),
                 credit_line(hero) if hero.get("url") else "")]

    # 2. Curiosity: the premise, briefly
    b.append("""<section class="manifesto wrap" data-reveal>
  <h2 class="manifesto-h">Every spice has a&nbsp;story.</h2>
  <p>A spice is a plant before it is a powder. It belongs to a hillside, a season and the people who know when to pick it. These pages follow six of them, slowly and completely, from the ground to the plate.</p>
  <p class="triad"><span>See the flavor.</span><span>Imagine the aroma.</span><span>Discover the world.</span></p>
</section>""")

    b.append(aroma_landscape(spices, lib, data))

    # 3. Discovery: one spice followed through the six stages, all on one coast
    pep = sp.get("black-pepper")
    if pep:
        W = "spices/black-pepper"
        stages = [
            ("The land", g(pep, "land.images", [None])[0], "Wayanad, Western Ghats, Kerala",
             "Pepper is native to the rain forests of the Western Ghats. The monsoon breaks against these hills in June and leaves some 3,000 millimetres of rain a year.", "land"),
            ("The plant", pep.get("botanical_plate"), "Piper nigrum, from Köhler's Medizinal-Pflanzen",
             "A woody vine that grips a living tree with short roots at every node, and hangs its fruit on spikes about a finger long.", "cultivation"),
            ("The harvest", (g(pep, "craft.images", [None]) or [None])[0], "Beside Periyar National Park, Kerala",
             "When one or two berries on a spike turn red, pickers climb a single-pole bamboo ladder and snap the spikes off whole.", "craft"),
            ("The craft", (g(pep, "craft.images", [None, None]) + [None])[1], "A rooftop in the Munnar hills, Idukki",
             "Days in the sun turn the green skin black and wrinkled around the pale seed. That is all black pepper is.", "craft"),
            ("The trade", (g(pep, "land.images", [None, None, None]) + [None, None, None])[2], "Bazaar Street, Mattancherry, Kochi",
             "The harvest runs downhill to Kochi. Roman ships sailed on the monsoon for Muziris, just to the north; these warehouses still grade and bag pepper for export.", "journey"),
            ("The kitchen", g(pep, "dishes", [{}])[0].get("image"), "Erachi ularthiyathu, central Kerala",
             "Pepper was the heat of Malabar cooking long before chillies came from the Americas. Here it goes in twice: in the masala, and crushed at the end.", "food"),
        ]
        items = []
        for n, (stage, im, place, text, ch) in enumerate([x for x in stages if x[1] and x[1].get("url")]):
            CREDITS.append(("home", im))
            ratio = (float(im.get("w") or 4) / float(im.get("h") or 3)) if im.get("h") else 1.33
            items.append("""<li class="reel-item%s" style="--r:%.3f">
  <figure class="reel-fig">%s<figcaption class="credit-only">%s</figcaption></figure>
  <p class="reel-stage"><span>%s</span>%s</p>
  <p class="reel-place">%s</p>
  <p class="reel-text">%s</p>
  <a class="reel-link" href="%s.html#%s">In the chapter</a>
</li>""" % (" is-plate" if stage == "The plant" else "", ratio,
            img_tag(im, "(min-width: 900px) 40vw, 80vw"), credit_line(im),
            ["I", "II", "III", "IV", "V", "VI"][n], e(stage), e(place), e(text), W, ch))
        b.append("""<section class="journey" id="journey" aria-labelledby="jr-title">
  <div class="wrap jr-head" data-reveal>
    <header class="sec-head"><p class="eyebrow">From the ground to the plate</p><h2 id="jr-title">One berry, followed</h2>
    <p>Each of the six spices here is told in the same order: the land, the plant, the harvest, the craft, the trade and the kitchen. Here is that order in miniature, through black pepper on the Malabar Coast of India.</p></header>
    <p class="reel-nav" data-reel-nav hidden><button type="button" data-reel="-1" aria-label="Previous stage">&larr;</button><button type="button" data-reel="1" aria-label="Next stage">&rarr;</button></p>
  </div>
  <ol class="reel" data-reel-track tabindex="0" aria-label="Six stages of black pepper, from the land to the kitchen">%s</ol>
  <p class="wrap more"><a class="link" href="spices/black-pepper.html">Read black pepper in full</a></p>
</section>""" % "".join(items))

    # 4. Discovery: the spice of the week, rotating through the six in the browser
    weeks = []
    for i, s in enumerate(spices):
        im = g(s, "land.images", [None])[0] or s.get("hero")
        char = s.get("character") or {}
        weeks.append("""<article class="feature" data-week-item style="--accent:%s"%s>
  <div class="feature-img">%s</div>
  <div class="feature-text">
    <p class="eyebrow"><span data-week-label="Spice of the week">The featured spice</span> <span data-week-date></span></p>
    <h2>%s</h2>
    <p class="feature-bot"><i>%s</i> <span class="dot"></span> %s</p>
    <p>%s</p>
    <dl class="week-facts"><div><dt>Flavor</dt><dd>%s</dd></div><div><dt>In the kitchen</dt><dd>%s</dd></div></dl>
    <p class="week-links"><a class="link" href="spices/%s.html">Follow %s from field to table</a><a href="spices/%s.html#flavor">Its flavor</a><a href="spices/%s.html#kitchen">Two recipes</a></p>
  </div>
</article>""" % (e(s.get("accent") or "#A9502F"), "" if i == 0 else " hidden",
                 figure(im, "", "(min-width: 900px) 58vw, 100vw", where="home"),
                 e(s["name"]), e(s.get("botanical")), e(clean(s.get("regions_line") or "")),
                 e(plain((s.get("intro") or [""])[0])), e(plain(char.get("flavor"))), e(plain(char.get("culinary"))),
                 e(s["slug"]), e(s["name"].lower()), e(s["slug"]), e(s["slug"])))
    if weeks:
        b.append("""<section class="week" aria-label="Spice of the week" data-week-pick>
%s
<p class="week-note" data-week-note hidden>A different spice from the six leads here each Monday.</p>
</section>""" % "\n".join(weeks))

    # 5. The six
    cards = "".join("""<a class="plate-link" href="spices/%s.html" style="--accent:%s" data-reveal>
  <span class="plate-img">%s</span>%s
  <span class="plate-n">%02d</span>
  <b>%s</b><i>%s</i><em>%s</em>
</a>""" % (e(s["slug"]), e((theme_for(s["slug"]) or {}).get("accent") or "#A9502F"), img_tag(g(s, "sensory.macro") or s.get("hero"), "(min-width: 900px) 30vw, 90vw"),
           credit_text(g(s, "sensory.macro") or s.get("hero") or {}), i + 1, e(s["name"]), e(s.get("botanical")), e(impression(s.get("sensory") or {}) or clean(s.get("regions_line") or ""))) for i, s in enumerate(spices))
    b.append("""<section class="collection wrap" id="collection" aria-labelledby="coll-title">
  <header class="sec-head" data-reveal><p class="eyebrow">The first collection</p><h2 id="coll-title">Six spices, told in full</h2>
  <p>Each in nine chapters, with its sources: where it grows, how it is raised, picked and cured, how it travelled, how it tastes and what to cook with it.</p></header>
  <div class="plates">%s</div>
</section>""" % cards)

    # 6. Connection: geography
    ways = []
    for slug in ("black-pepper", "cinnamon", "vanilla"):
        d = by_slug.get(slug)
        if d and d["routes"]:
            r = d["routes"][0]
            ways.append('<a href="map.html#spice=%s"><b>%s</b><span>%s</span><small>%s</small></a>' % (
                e(slug), e(d["name"]), e(r["name"]), e(r["era"])))
    b.append("""<section class="home-map" aria-labelledby="hm-title">
  <div class="wrap">
    <div class="hm-head" data-reveal>
      <header class="sec-head"><p class="eyebrow">The World Spice Map</p><h2 id="hm-title">Where they began, and how they travelled</h2>
      <p>Twenty spices plotted where they began and where they grow now, with the routes that carried them wherever a written record survives.</p></header>
      <p class="map-legend"><span><i class="mk mk-origin"></i>Where a spice began</span><span><i class="mk-route"></i>A route on record</span></p>
    </div>
    <div class="map map-preview" data-map="preview" role="img" aria-label="World map showing where twenty spices originated and the documented routes that carried six of them."></div>
    <div class="hm-ways" data-reveal><p class="eyebrow">Three ways in</p>%s</div>
    <p class="more"><a class="btn dark" href="map.html">Open the World Spice Map</a></p>
  </div>
</section>""" % "".join(ways))

    # 7. Connection: people, then the long reads
    def img_of(slug, path, idx=None):
        s = sp.get(slug)
        if not s:
            return None
        v = g(s, path)
        if idx is not None:
            v = v[idx] if isinstance(v, list) and len(v) > idx else None
        return v if v and v.get("url") else None
    albius = None
    for x in (stories or {}).get("stories") or []:
        for bl in x.get("blocks") or []:
            if bl.get("type") == "image" and "Albius" in (bl.get("image") or {}).get("file", ""):
                albius = (x, bl["image"])
    sf, cf, vf = img_of("saffron", "craft.images", 0), img_of("cinnamon", "cultivation.image"), img_of("vanilla", "craft.images", 0)
    if sf and cf and vf:
        arch = ""
        if albius:
            x, im = albius
            arch = """<aside class="archive" data-reveal>
    %s
    <div>
      <p class="eyebrow">From the record</p>
      <h3>Edmond Albius, Sainte-Suzanne, 1841</h3>
      <p>Every vanilla flower on every plantation is still pollinated by hand, in a few seconds, with a splinter and a thumb. The method that made this possible at plantation scale was found by a twelve-year-old enslaved boy on the island of Bourbon, now Réunion. Freed in 1848, he was never paid for it.</p>
      <a class="link" href="read/%s.html">Read his story</a>
    </div>
  </aside>""" % (figure(im, "archive-fig", "(min-width: 900px) 22vw, 60vw", where="home"), e(x["slug"]))
        b.append("""<section class="people" aria-labelledby="pp-title">
  <div class="wrap">
    <div class="people-lead">
      <header class="sec-head" data-reveal><p class="eyebrow">The people behind the spice</p><h2 id="pp-title">Every jar has passed through someone's hands</h2>
      <p>Almost nothing in these pages is harvested by machine. These photographs were made where the work is done. Their captions on Wikimedia Commons do not name the people in them, so neither do we; the chapters linked below describe the work in full, with sources.</p></header>
      <div class="people-big">%s
        <p class="person-text">By afternoon the morning's saffron flowers are heaped on a table at home, and the household sits down together to draw three red threads from each one. A kilogram takes roughly 150,000 flowers.</p>
        <a class="link" href="spices/saffron.html#craft">How saffron is made</a>
      </div>
    </div>
    <div class="people-pair">
      <div class="person" data-reveal>%s
        <p class="person-text">Cinnamon is peeled the same day it is cut, with a curved scraper, a brass rod and a small knife called a kokaththa. The skill passes within families; under Portuguese and Dutch rule it was a duty laid on one community, the Salagama.</p>
        <a class="link" href="spices/cinnamon.html#craft">How cinnamon is made</a>
      </div>
      <div class="person" data-reveal>%s
        <p class="person-text">Curing vanilla takes months, and every bean is picked up, checked and sorted many times before it is sold, finally by length and quality into tied bundles.</p>
        <a class="link" href="spices/vanilla.html#craft">How vanilla is cured</a>
      </div>
    </div>
    %s
  </div>
</section>""" % (figure(sf, "", "(min-width: 900px) 60vw, 100vw", where="home"),
                 figure(cf, "", "(min-width: 900px) 40vw, 100vw", where="home"),
                 figure(vf, "", "(min-width: 900px) 46vw, 100vw", where="home"), arch))

    st = (stories or {}).get("stories") or []
    if st:
        items = "".join("""<li data-reveal><a href="read/%s.html"><small>%s <span class="dot"></span> %s</small><b>%s</b><i>%s</i></a></li>""" % (
            e(x["slug"]), e(x.get("kicker") or "Story"), e(x.get("reading_time") or ""), e(clean(x["title"])), e(clean(x.get("dek"))))
            for x in st[:4])
        b.append("""<section class="home-stories wrap" aria-labelledby="hs-title">
  <header class="sec-head" data-reveal><p class="eyebrow">Spice Stories</p><h2 id="hs-title">The long read</h2>
  <p>Researched essays on the trade, the harvests and the people behind them, with every source listed.</p></header>
  <ol class="reads">%s</ol>
  <p class="more"><a class="link" href="stories.html">All the stories</a></p>
</section>""" % items)

    # 8. Appetite: the weekend table, then more dishes
    wk = []
    used = set()
    for i, (slug, key, di) in enumerate(WEEKEND):
        s = sp.get(slug)
        r = g(s, "kitchen." + key) if s else None
        dishes = (s or {}).get("dishes") or []
        d = dishes[di] if len(dishes) > di else None
        if not r or not d or not g(d, "image.url"):
            continue
        used.add((slug, di))
        kind = (r.get("kind") or "traditional").lower()
        spl = ", ".join('<a href="%s">%s</a>' % (e(by_slug[x]["url"]), e(by_slug[x]["name"].lower()))
                        for x in recipe_spices(r, slug, by_slug))
        wk.append("""<article class="weekend" data-week-item%s>
  %s
  <div class="weekend-text">
    <p class="eyebrow"><span data-week-label="The weekend table">From the kitchen</span> <span data-week-date></span></p>
    <h3>%s</h3>
    <p class="weekend-meta"><span>%s</span><span>%s</span><span>%s</span><span>%s</span></p>
    <p class="weekend-intro">%s</p>
    <p class="weekend-spices"><span>The spices</span> %s</p>
    <p class="weekend-go"><a class="btn" href="spices/%s.html#recipe-%s">Cook it: the full recipe</a></p>
  </div>
</article>""" % ("" if not wk else " hidden", figure(d["image"], "weekend-fig", "(min-width: 900px) 58vw, 100vw", where="home"),
                 e(clean(r.get("title"))), e(clean(r.get("origin"))),
                 "Traditional" if kind == "traditional" else "An adaptation",
                 e(serves_label(r.get("serves"))), e(clean(r.get("time"))),
                 e(plain(d.get("background") or r.get("intro"))), spl, e(slug), e(key)))
    more = []
    want = ["Black pepper crab", "Nasi kuning", "Ada pradhaman", "Crème brûlée"]
    pool = [(s, i, d) for s in spices for i, d in enumerate(s.get("dishes") or []) if g(d, "image.url") and (s["slug"], i) not in used]
    pool.sort(key=lambda x: want.index(x[2]["name"]) if x[2]["name"] in want else 99)
    for s, i, d in pool[:4]:
        CREDITS.append(("home", d["image"]))
        more.append("""<a class="dish-card" href="spices/%s.html#dish-%d" data-reveal>
  <span class="dish-ph">%s</span>%s
  <small>%s</small><b>%s</b><i>%s</i>
</a>""" % (e(s["slug"]), i + 1, img_tag(d["image"], "(min-width: 900px) 24vw, 50vw"), credit_text(d["image"]), e(clean(d.get("region"))),
           e(clean(d["name"])), e(first_sentence(d.get("background") or d.get("role") or ""))))
    if wk:
        b.append("""<section class="home-table" id="table" aria-labelledby="ht-title">
  <div class="wrap">
    <header class="sec-head light" data-reveal><p class="eyebrow">What can I make?</p><h2 id="ht-title">And then, the table</h2>
    <p>Every spice here ends in something you can cook tonight.</p></header>
    <div class="weekends" data-week-pick data-week-shift="0">%s</div>
    <h3 class="table-sub">Also on the table</h3>
    <div class="dish-row">%s</div>
    <p class="more"><a class="btn" href="cook.html">Find something to cook</a></p>
  </div>
</section>""" % ("\n".join(wk), "".join(more)))

    # 9. Inspiration: lesser known
    by = {x["slug"]: x for x in lib.get("entries", [])}
    less = [by[k] for k in lib.get("lesser_known", []) if k in by]
    if less:
        rows = "".join("""<a class="lesser" href="notes/%s.html" data-reveal><span class="lesser-n">%s</span>
  <b>%s</b><i>%s</i><p>%s</p><small>%s</small></a>""" % (
            e(x["slug"]), ["i", "ii", "iii", "iv", "v"][i], e(x["name"]), e(x.get("botanical")), t(x.get("hook") or ""),
            e(plain(g(x, "origin.label", "")))) for i, x in enumerate(less[:4]))
        b.append("""<section class="home-lesser wrap" aria-labelledby="hl-title">
  <header class="sec-head" data-reveal><p class="eyebrow">From the library</p><h2 id="hl-title">Four you may not know</h2></header>
  <div class="lesser-grid">%s</div>
  <p class="more"><a class="link" href="library.html">Browse all twenty in the Spice Library</a></p>
</section>""" % rows)

    # 10. Action: an invitation, and the passport
    b.append("""<section class="closing" id="passport" aria-labelledby="cl-title">
  <p class="eyebrow">An invitation</p>
  <h2 id="cl-title">Open a jar. Smell it properly.<br>Then find out where it has been.</h2>
  <p class="hero-actions"><a class="btn dark" href="map.html">Explore</a><a class="btn dark ghost" href="stories.html">Discover</a><a class="btn dark ghost" href="cook.html">Cook</a></p>
  <div class="passport" data-passport hidden>
    <h3>Your spice passport</h3>
    <p class="passport-how" data-passport-empty>Wherever you see <b>Keep in my passport</b>, on a spice, a field note, a story or a recipe, press it and it will gather here.</p>
    <ul class="passport-list" data-passport-list></ul>
    <p class="passport-note">Kept in this browser, on this device only. Nothing is sent anywhere, and clearing your browser's site data clears it.</p>
  </div>
</section>""")
    return shell(SITE, "Follow the world's spices from the hillsides where they grow, through the hands and harbours that carried them, to the kitchens where they become food.",
                 "\n".join(b), page="index.html", og=hero.get("url"), scripts=MAP_SCRIPTS)


def world_map_page():
    body = page_head("The World Spice Map", "Where the world's spices come from",
                     "Choose a spice, or select a country, to see where it began, where it grows now and how it travelled.") + """
<section class="worldmap wrap" aria-label="Interactive world spice map">
  <div class="wm-bar">
    <div class="layers" role="group" aria-label="Map layers">
      <label><input type="checkbox" data-layer="origin" checked><i class="mk mk-origin"></i>Historical origins</label>
      <label><input type="checkbox" data-layer="modern" checked><i class="mk mk-modern"></i>Grown today</label>
      <label><input type="checkbox" data-layer="routes" checked><i class="mk-route"></i>Trade routes</label>
    </div>
    <button type="button" class="reset" data-wm-reset>Show whole world</button>
  </div>
  <div class="wm-layout">
    <div class="map map-world" data-map="world" role="application" aria-label="World map of spice origins and growing regions. Every spice is also listed in the panel beside the map."></div>
    <aside class="wm-panel" aria-live="polite">
      <div data-wm-detail></div>
      <h2 class="minor">The spices</h2>
      <ul class="wm-spices" data-wm-list></ul>
    </aside>
  </div>
  <p class="map-foot">Origins follow botanical and historical consensus where there is one, and are marked debated where there is not. Growing regions show major commercial producers, not every place a spice is planted. Routes are drawn only where a written record survives.</p>
</section>"""
    return shell("The World Spice Map", "An interactive map of where spices originated, where they grow today and the routes that carried them.",
                 body, page="map.html", scripts=MAP_SCRIPTS, hero=False)


def library_page(data):
    chips = "".join('<button type="button" data-cat="%s">%s</button>' % (e(c), e(c)) for c in CATEGORIES)
    body = page_head("The Spice Library", "Twenty spices, sorted by the part of the plant",
                     "A reference shelf. Six entries open into full journeys. The others are field notes, with their own journeys in preparation.") + """
<section class="library wrap">
  <div class="lib-tools">
    <label class="search"><span>Search the library</span><input type="search" data-lib-search placeholder="Name, plant, place or flavor" autocomplete="off"></label>
    <div class="chips" role="group" aria-label="Filter by part of the plant" data-lib-cats><button type="button" class="on" data-cat="">All</button>%s</div>
  </div>
  <p class="lib-count" data-lib-count aria-live="polite"></p>
  <div data-lib-results><noscript>%s</noscript></div>
  <p class="empty" data-lib-empty hidden>Nothing on the shelf matches that. Try a place, such as Kerala, or a flavor, such as floral.</p>
</section>""" % (chips, "".join('<p><a href="%s">%s</a>, <i>%s</i></p>' % (e(d["url"]), e(d["name"]), e(d["botanical"])) for d in data))
    return shell("The Spice Library", "A searchable reference of twenty spices, organised by seeds, bark, roots, fruits, flowers, pods and resins.",
                 body, page="library.html", scripts=("assets/data.js", "assets/explore.js"), hero=False)


def flavor_page():
    chips = "".join('<button type="button" data-flavor="%s">%s</button>' % (f, f.title()) for f in FLAVORS)
    body = page_head("Flavor Discovery", "Start with what you like",
                     "Pick a character you enjoy and see which spices carry it. Or pick a spice and see what it has always been cooked with.") + """
<section class="flavor-tool wrap">
  <h2 class="minor">By character</h2>
  <div class="chips big" role="group" aria-label="Choose a flavor" data-flavor-chips>%s</div>
  <div data-flavor-results class="flavor-results" aria-live="polite"></div>
</section>
<section class="pairing-tool" id="pairing">
  <div class="wrap">
    <header class="sec-head"><p class="eyebrow">The pairing explorer</p><h2>What goes with what</h2>
    <p>Pairings listed here come from established dishes and long kitchen practice in the regions that use each spice.</p></header>
    <div class="pair-layout">
      <div>
        <label class="select"><span>Choose a spice</span><select data-pair-spice></select></label>
        <label class="select"><span>Or an ingredient</span><select data-pair-ing><option value="">Any ingredient</option></select></label>
      </div>
      <div data-pair-results aria-live="polite"></div>
    </div>
  </div>
</section>""" % chips
    return shell("Flavor Discovery", "Discover spices by flavor: sweet, earthy, warm, floral, smoky, citrusy, peppery, pungent, bitter or hot, and explore traditional pairings.",
                 body, page="flavor.html", scripts=("assets/data.js", "assets/explore.js"), hero=False)


def cook_page():
    body = page_head("What can I make?", "Cook with what you have discovered",
                     "Every dish and recipe on the site, by spice and by course. Traditional preparations are marked apart from modern ones.") + """
<section class="cook wrap">
  <div class="cook-tools">
    <div><h2 class="minor">Cook with</h2><div class="chips" role="group" aria-label="Filter by spice" data-cook-spice></div></div>
    <div><h2 class="minor">I feel like</h2><div class="chips" role="group" aria-label="Filter by course" data-cook-course></div></div>
  </div>
  <h2 class="minor">Recipes written out in full</h2>
  <ul class="recipe-list" data-cook-recipes></ul>
  <h2 class="minor">Dishes to know</h2>
  <div class="cook-dishes" data-cook-dishes aria-live="polite"></div>
  <p class="empty" data-cook-empty hidden>No dishes match both choices yet. Clear one of them to see more.</p>
</section>"""
    return shell("What can I make?", "Traditional recipes, desserts, savory dishes, drinks and modern interpretations for every spice on the site.",
                 body, page="cook.html", scripts=("assets/data.js", "assets/explore.js"), hero=False)


def note_page(x, data_by):
    d = data_by[x["slug"]]
    o = x.get("origin") or {}
    cert = (o.get("certainty") or "established").lower()
    prods = "".join("<li><b>%s</b>%s</li>" % (e(clean(p.get("name"))), (", " + e(clean(p.get("country")))) if p.get("country") else "")
                    for p in x.get("producers") or [])
    body = """<article class="note wrap" style="--accent:#7A5A3A">
  <div class="note-plate">%s</div>
  <div class="note-text">
    <p class="eyebrow"><a href="../library.html">The Spice Library</a> <span class="dot"></span> %s</p>
    <h1>%s</h1>
    <p class="hero-bot"><i>%s</i></p>
    <p class="lede-p">%s</p>
    <dl class="facts">
      <div><dt>Family</dt><dd>%s</dd></div>
      <div><dt>Part used</dt><dd>%s</dd></div>
      <div><dt>Origin <span class="status status-%s">%s</span></dt><dd>%s<small>%s</small></dd></div>
      <div><dt>Character</dt><dd>%s</dd></div>
    </dl>
    <h2 class="minor">Grown today in</h2><ul class="plain">%s</ul>
    <h2 class="minor">Keeps company with</h2><p class="prose-p">%s</p>
    <h2 class="minor">Find it in</h2><ul class="plain">%s</ul>
    <p class="in-prep">This is a field note. The full nine chapter journey for %s is in preparation, and will be added only when it can be told as completely as the first six.</p>
    <p class="more"><a class="link" href="../map.html#spice=%s">See %s on the map</a> <a class="link" href="../flavor.html#spice=%s">Explore its pairings</a></p>
    %s
  </div>
</article>""" % (figure(x.get("image"), "plate", "(min-width: 900px) 36vw, 90vw", where="notes/" + x["slug"]),
                 e(x.get("category")), e(x["name"]), e(x.get("botanical")), t(x.get("summary")), e(x.get("family")),
                 t(x.get("part_used")), "documented" if cert == "established" else "interpretation",
                 "Historically established" if cert == "established" else "Debated", t(o.get("label")), t(o.get("note")),
                 e(", ".join(f.title() for f in x.get("flavors") or [])), prods,
                 e(clean(", ".join(x.get("pairings") or []))),
                 "".join("<li><b>%s</b>, %s</li>" % (e(clean(q.get("name"))), e(clean(q.get("region")))) for q in x.get("dishes") or []),
                 e(x["name"].lower()), e(x["slug"]), e(x["name"].lower()), e(x["slug"]),
                 stamp("Field note", x["slug"], x["name"], "notes/%s.html" % x["slug"]))
    return shell(x["name"], x.get("summary") or x["name"], body, root="../", page="notes/" + x["slug"], hero=False, theme=theme_for(x["slug"]))


def stories_index(stories):
    st = stories.get("stories") or []
    items = "".join("""<a class="story-link%s" href="read/%s.html" data-reveal>
  <span class="story-img">%s</span>
  <small>%s <span class="dot"></span> %s</small><b>%s</b><i>%s</i>
</a>""" % (" lead" if i == 0 else "", e(x["slug"]), img_tag(x.get("hero"), "(min-width: 900px) 50vw, 100vw"),
           e(x.get("kicker") or "Story"), e(x.get("reading_time") or ""), e(clean(x["title"])), e(clean(x.get("dek"))))
        for i, x in enumerate(st))
    body = page_head("The Spice Stories", "The long read",
                     "Researched essays on the trade, the harvests and the people behind the spices, with sources.") + \
        '<section class="wrap home-stories"><div class="story-grid">%s</div></section>' % items
    return shell("The Spice Stories", "Long-form stories about the spice trade, saffron harvests, the history of cinnamon and the journey of vanilla.",
                 body, page="stories.html", hero=False)


def story_page(x, names):
    w = "read/" + x["slug"]
    hero = x.get("hero") or {}
    CREDITS.append((w, hero))
    blocks = []
    first = True
    for bl in x.get("blocks") or []:
        ty = bl.get("type")
        if ty == "p":
            blocks.append('<p%s>%s</p>' % (' class="first"' if first else "", t(bl.get("text"))))
            first = False
        elif ty == "h":
            blocks.append("<h2>%s</h2>" % e(clean(bl.get("text"))))
        elif ty == "quote":
            blocks.append('<blockquote data-reveal><p>%s</p><footer>%s</footer></blockquote>' % (t(bl.get("text")), e(clean(bl.get("attribution")))))
        elif ty == "image":
            blocks.append(figure(bl.get("image"), "story-fig", "(min-width: 900px) 70vw, 100vw", where=w))
        elif ty == "timeline":
            blocks.append(timeline(bl.get("items")))
        elif ty == "note":
            blocks.append('<aside class="aside-note" data-reveal><b>On the evidence</b><p>%s</p></aside>' % t(bl.get("text")))
    rel = "".join('<a class="link" href="../spices/%s.html">The full journey of %s</a>' % (e(sl), e(names.get(sl, sl).lower()))
                  for sl in x.get("related_spices") or [] if sl in names)
    srcs = "".join('<li id="src-%s">%s%s</li>' % (e(q.get("id")), e(clean(q.get("cite"))),
                   ' <a href="%s" rel="noopener" target="_blank">Link</a>' % e(q["url"]) if q.get("url") else "")
                   for q in x.get("sources") or [])
    body = """<article class="story">
<section class="hero story-hero">
  <div class="hero-img">%s</div>
  <div class="hero-text">
    <p class="ch-num light"><span>%s</span> %s</p>
    <h1>%s</h1>
    <p class="hero-line">%s</p>
  </div>
  <p class="hero-credit">%s</p>
</section>
<div class="story-body">%s</div>
<p class="story-rel wrap">%s</p>
<p class="story-keep wrap">%s</p>
<section class="sources wrap"><h2>Sources</h2><ol>%s</ol></section>
</article>""" % (img_tag(hero, "100vw", lazy=False), e(x.get("kicker") or "Story"), e(x.get("reading_time") or ""),
                 e(clean(x["title"])), e(clean(x.get("dek"))), credit_line(hero) if hero.get("url") else "",
                 "\n".join(blocks), rel, stamp("Story", x["slug"], x["title"], "read/%s.html" % x["slug"]), srcs)
    return shell(clean(x["title"]), x.get("dek") or "", body, root="../", page="stories.html", og=hero.get("url"))


def credits_page():
    seen, rows = set(), []
    for where, im in CREDITS:
        if not im or not im.get("url") or im["url"] in seen:
            continue
        seen.add(im["url"])
        rows.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            e(clean(im.get("caption") or im.get("alt") or im.get("file") or "")), e(clean(im.get("credit") or "")),
            e(im.get("license") or ""),
            '<a href="%s" rel="noopener" target="_blank">Wikimedia Commons</a>' % e(im["source"]) if im.get("source") else ""))
    body = page_head("Sources and credits", "How The Spice is made",
                     "What we claim, how we mark what is uncertain, and who made every photograph.") + """
<section class="wrap credits">
  <div class="prose">
    <h2>Accuracy</h2>
    <p>Each spice page ends with its own numbered sources. Dates and events marked Documented rest on written or archaeological record. Interpretation marks a reading that scholars still debate. Legend marks stories told about a spice, which are part of its history even when they are not true.</p>
    <p>Origins are given where botanists and historians broadly agree, and described as debated where they do not. The Spice makes no claims about health. If you find an error, it should be corrected, not defended.</p>
    <h2>Photographs and plates</h2>
    <p>Every image is a real photograph or historical illustration from Wikimedia Commons, used under the licence shown and credited to its maker. None is generated. Botanical plates are from nineteenth century works now in the public domain.</p>
    <h2>Maps</h2>
    <p>Country outlines are from Natural Earth, a public domain map dataset. Boundaries are shown for orientation only.</p>
  </div>
  <div class="table-scroll"><table><thead><tr><th>Image</th><th>Author</th><th>Licence</th><th>Source</th></tr></thead><tbody>%s</tbody></table></div>
</section>""" % "".join(rows)
    return shell("Sources and credits", "How The Spice is researched, and credits for every photograph and illustration.",
                 body, page="credits.html", hero=False)


def notfound():
    body = """<section class="closing lost"><p class="eyebrow">Off the map</p><h2>This page is not part of The Spice.</h2>
<p class="hero-actions"><a class="btn dark" href="/">Return home</a><a class="btn dark ghost" href="/library.html">Open the library</a></p></section>"""
    return shell("Page not found", "This page is not part of The Spice.", body, root="/", hero=False)


# ---------------------------------------------------------------- main

def main():
    spices = [s for s in (load(k) for k in ORDER) if s]
    for s in spices:
        sn = load(s["slug"] + ".sensory")
        if sn:
            s["sensory"] = sn.get("sensory", sn)
    lib = load("library") or {"entries": []}
    stories = load("stories") or {"stories": []}
    if not spices:
        sys.exit("No spice content found in content/")
    print("Building", len(spices), "spices,", len(lib.get("entries", [])), "library notes,", len(stories["stories"]), "stories")

    data = build_data(spices, lib)
    by = {d["slug"]: d for d in data}
    names = {d["name"].lower(): d["url"] for d in data}
    names.update({"pepper": "spices/black-pepper.html", "green cardamom": "spices/cardamom.html", "chili": "notes/chili-peppers.html",
                  "chilli": "notes/chili-peppers.html", "chili pepper": "notes/chili-peppers.html", "clove": "notes/cloves.html",
                  "mustard": "notes/mustard-seed.html", "ceylon cinnamon": "spices/cinnamon.html"})
    names = {k: v for k, v in names.items() if v.split("/")[-1].replace(".html", "") in by}

    six = [("spices/%s.html" % s["slug"], s["name"], impression(s.get("sensory") or {}) or clean(s.get("regions_line") or "")) for s in spices]
    NAV_DROPS.update({
        "index.html#collection": six + [("library.html", "All twenty spices", "The library")],
        "map.html": [("map.html", "The whole world", "Origins, growing regions, routes")] +
                    [("map.html#spice=%s" % s["slug"], s["name"], plain(g(s, "land.place", ""))) for s in spices],
        "library.html": [("library.html", "The whole shelf", "Twenty spices, searchable")] +
                        [("notes/%s.html" % x["slug"], x["name"], "") for x in lib.get("entries", [])],
        "flavor.html": [("index.html#aroma", "The aroma landscape", "Five families of aroma"),
                        ("flavor.html", "By character", "Sweet, earthy, warm, floral and more"),
                        ("flavor.html#pairing", "The pairing explorer", "What goes with what")] +
                       [("spices/%s.html#portrait" % s["slug"], "%s, a sensory portrait" % s["name"], "") for s in spices if g(s, "sensory.portrait.aroma")],
        "cook.html": [("cook.html", "Everything to cook", "Dishes and recipes by spice and course"),
                      ("index.html#table", "The weekend table", "One recipe, changing each Monday")] +
                     [("cook.html#spice=%s" % s["slug"], "Cook with %s" % s["name"].lower(), "") for s in spices],
        "stories.html": [("read/%s.html" % x["slug"], clean(x["title"]), x.get("kicker") or "") for x in stories["stories"]] +
                        [("stories.html", "All the stories", "")],
    })
    for s in spices:
        write("spices/%s.html" % s["slug"], spice_page(s, spices, names))
    for x in lib.get("entries", []):
        write("notes/%s.html" % x["slug"], note_page(x, by))
    for x in stories["stories"]:
        write("read/%s.html" % x["slug"], story_page(x, {s["slug"]: s["name"] for s in spices}))
    write("index.html", home(spices, lib, stories, data))
    write("map.html", world_map_page())
    write("library.html", library_page(data))
    write("flavor.html", flavor_page())
    write("cook.html", cook_page())
    write("stories.html", stories_index(stories))
    write("credits.html", credits_page())
    write("404.html", notfound())
    write("assets/data.js", "window.SPICE=" + json.dumps({"spices": data, "flavors": FLAVORS, "categories": CATEGORIES},
                                                         ensure_ascii=False, separators=(",", ":")) + ";\n")
    pages = ["", "map.html", "library.html", "flavor.html", "cook.html", "stories.html", "credits.html"] + \
            ["spices/%s.html" % s["slug"] for s in spices] + ["notes/%s.html" % x["slug"] for x in lib.get("entries", [])] + \
            ["read/%s.html" % x["slug"] for x in stories["stories"]]
    write("sitemap.txt", "\n".join("/" + p for p in pages) + "\n")
    print("Done.", len(pages), "pages.")


if __name__ == "__main__":
    main()
