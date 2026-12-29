#!/usr/bin/env python3
"""Check what search engines and AI readers see on the built site.

    python3 tools/check-seo.py [--dir DIR]

Needs protego (pip install protego; Google's robots.txt rules: the longest match wins, * and $ are patterns; Python's
urllib.robotparser reads them differently). Checks, on the built files in DIR (default: this checkout):
- robots.txt: every URL in the sitemap, the llms files, the sitemap itself and every file a page loads are allowed
  for search engines, AI readers and link previews; the build's own files (tools/, data/, *.src.html) are not; one
  Sitemap line, pointing at https://omarkable.org/sitemap.xml.
- sitemap.xml: well-formed XML in the sitemap protocol (namespace, absolute https://omarkable.org/ URLs, each once,
  lastmod YYYY-MM-DD, a known changefreq, a priority from 0.0 to 1.0, at most 50,000 URLs), each URL a file in DIR,
  every page in DIR listed (404.html apart).
- each listed page: one canonical equal to its sitemap URL, og:url the same, robots "index, follow" and no noindex
  anywhere, a title and description no other page has, og/twitter tags with an absolute 1200x630 og:image that
  exists, and the llms.txt link in its head; the front page's JSON-LD (WebSite and SoftwareApplication).
- 404.html: noindex, no canonical, every file it names root-absolute and present.
- llms.txt: llmstxt.org's shape (an H1, a blockquote summary, link sections), every link https.
Exit 0 when all pass, 1 with the list of failures.
"""
import json
import os
import re
import struct
import sys
import xml.etree.ElementTree as ET

try:
    from protego import Protego
except ImportError:
    sys.exit("check-seo: needs protego (python3 -m venv VENV && VENV/bin/pip install protego, then VENV/bin/python3 tools/check-seo.py)")

SITE = "https://omarkable.org/"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
AGENTS = ["*", "Googlebot", "Googlebot-Image", "Bingbot", "Applebot", "DuckDuckBot", "YandexBot", "OAI-SearchBot",
          "ChatGPT-User", "GPTBot", "Claude-SearchBot", "Claude-User", "ClaudeBot", "PerplexityBot", "Perplexity-User",
          "Google-Extended", "CCBot", "facebookexternalhit", "Twitterbot", "LinkedInBot", "Slackbot", "Discordbot"]
KEPT_OUT = ["/tools/og.html", "/tools/build.py", "/data/commands.json", "/index.src.html", "/install.src.html"]
FAILS = []


def fail(msg):
    FAILS.append(msg)


def refs(text):
    """Every local file a page names (href, src, srcset), as a path from the site root."""
    out = set()
    vals = re.findall(r'\b(?:href|src)="([^"]+)"', text)
    for s in re.findall(r'\bsrcset="([^"]+)"', text):
        vals += [part.split()[0] for part in s.split(",") if part.strip()]
    for v in vals:
        if v.startswith(SITE):
            v = "/" + v[len(SITE):]
        if v.startswith(("#", "http:", "https:", "mailto:", "data:", "//")):
            continue
        v = v.split("#")[0].split("?")[0]
        if v:
            out.add(v if v.startswith("/") else "/" + v)
    return out


def file_of(d, path):
    path = path.lstrip("/")
    return os.path.join(d, path or "index.html")


def meta(text, attr, name):
    return re.findall(rf'<meta {attr}="{re.escape(name)}" content="([^"]*)">', text)


def main():
    d = sys.argv[sys.argv.index("--dir") + 1] if "--dir" in sys.argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    read = lambda n: open(os.path.join(d, n), encoding="utf-8").read()

    # sitemap.xml
    try:
        root = ET.parse(os.path.join(d, "sitemap.xml")).getroot()
    except (ET.ParseError, OSError) as e:
        sys.exit(f"check-seo: sitemap.xml is not well-formed XML: {e}")
    if root.tag != NS + "urlset":
        fail(f"sitemap.xml: root is {root.tag}, not the sitemap protocol's urlset")
    urls = {}
    for u in root:
        loc, lastmod, freq, prio = (u.findtext(NS + k) for k in ("loc", "lastmod", "changefreq", "priority"))
        if u.tag != NS + "url" or not loc:
            fail(f"sitemap.xml: an entry without <loc>: {ET.tostring(u)[:80]}")
            continue
        if not loc.startswith(SITE) or loc in urls:
            fail(f"sitemap.xml: {loc} is not ours or listed twice")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", lastmod or ""):
            fail(f"sitemap.xml: {loc} lastmod {lastmod!r} is not YYYY-MM-DD")
        if freq not in ("always", "hourly", "daily", "weekly", "monthly", "yearly", "never"):
            fail(f"sitemap.xml: {loc} changefreq {freq!r}")
        try:
            if not 0.0 <= float(prio) <= 1.0:
                raise ValueError
        except (TypeError, ValueError):
            fail(f"sitemap.xml: {loc} priority {prio!r}")
        urls[loc] = "/" + loc[len(SITE):]
        if not os.path.isfile(file_of(d, urls[loc])):
            fail(f"sitemap.xml: {loc} is no file in the site")
    if not urls or len(urls) > 50000:
        fail(f"sitemap.xml: {len(urls)} URLs")
    pages = {loc: p for loc, p in urls.items() if file_of(d, p).endswith(".html")}
    listed = {os.path.basename(file_of(d, p)) for p in pages.values()}
    for f in sorted(os.listdir(d)):
        if f.endswith(".html") and not f.endswith(".src.html") and f != "404.html" and f not in listed:
            fail(f"sitemap.xml: the page {f} is not listed")

    # robots.txt
    robots = read("robots.txt")
    rp = Protego.parse(robots)
    if re.findall(r"(?im)^sitemap:\s*(\S+)", robots) != [SITE + "sitemap.xml"]:
        fail("robots.txt: needs exactly one line Sitemap: " + SITE + "sitemap.xml")
    allowed = set(urls.values()) | {"/robots.txt", "/sitemap.xml", "/llms.txt", "/llms-full.txt"}
    texts = {loc: read(os.path.basename(file_of(d, p))) for loc, p in pages.items()}
    for t in texts.values():
        allowed |= refs(t)
    for path in sorted(allowed):
        for ua in AGENTS:
            if not rp.can_fetch(SITE.rstrip("/") + path, ua):
                fail(f"robots.txt: {path} is refused to {ua}")
    for path in KEPT_OUT:
        if rp.can_fetch(SITE.rstrip("/") + path, "Googlebot"):
            fail(f"robots.txt: {path} (not a page of the site) is allowed")

    # each page
    seen_t, seen_d = {}, {}
    for loc, t in texts.items():
        name = os.path.basename(file_of(d, pages[loc]))
        canon = re.findall(r'<link rel="canonical" href="([^"]*)">', t)
        if canon != [loc]:
            fail(f"{name}: canonical {canon} is not its sitemap URL {loc}")
        if meta(t, "property", "og:url") != [loc]:
            fail(f"{name}: og:url is not {loc}")
        if meta(t, "name", "robots") != ["index, follow"] or re.search(r"noindex", t, re.I):
            fail(f"{name}: robots must be exactly 'index, follow' with no noindex")
        title = re.findall(r"<title>([^<]+)</title>", t)
        desc = meta(t, "name", "description")
        if len(title) != 1 or len(desc) != 1 or len(desc[0]) < 50:
            fail(f"{name}: needs one title and one description of 50+ characters")
        else:
            if title[0] in seen_t or desc[0] in seen_d:
                fail(f"{name}: title or description repeats {seen_t.get(title[0]) or seen_d.get(desc[0])}")
            seen_t[title[0]], seen_d[desc[0]] = name, name
        for attr, key in (("property", "og:title"), ("property", "og:description"), ("property", "og:type"),
                          ("property", "og:site_name"), ("name", "twitter:card"), ("name", "twitter:title"),
                          ("name", "twitter:description"), ("name", "twitter:image")):
            if len(meta(t, attr, key)) != 1:
                fail(f"{name}: needs one {key}")
        for img in meta(t, "property", "og:image") + meta(t, "name", "twitter:image"):
            path = file_of(d, "/" + img[len(SITE):]) if img.startswith(SITE) else None
            if not path or not os.path.isfile(path):
                fail(f"{name}: og/twitter image {img} is not an absolute URL of a file in the site")
            else:
                head = open(path, "rb").read(24)
                if head[:8] != b"\x89PNG\r\n\x1a\n" or struct.unpack(">II", head[16:24]) != (1200, 630):
                    fail(f"{name}: {img} is not a 1200x630 PNG")
        if '<link rel="alternate" type="text/markdown" href="/llms.txt"' not in t:
            fail(f"{name}: no llms.txt link in its head")
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S)
        if loc == SITE:
            try:
                graph = json.loads(blocks[0])["@graph"]
                app = next(x for x in graph if "SoftwareApplication" in x["@type"])
                need = ("name", "operatingSystem", "applicationCategory", "offers", "license", "softwareVersion",
                        "downloadUrl", "codeRepository", "author")
                missing = [k for k in need if not app.get(k)]
                if missing or app["offers"].get("price") != "0" or app["author"].get("@type") != "Person":
                    fail(f"index.html: JSON-LD SoftwareApplication lacks {missing or 'a free offer or a Person author'}")
                pill = re.search(r'data-release="([^"]*)"', t)
                if pill and pill.group(1).lstrip("v") != app["softwareVersion"]:
                    fail(f"index.html: JSON-LD softwareVersion {app['softwareVersion']} is not the pill's {pill.group(1)}")
                if not any(x.get("@type") == "WebSite" for x in graph):
                    fail("index.html: JSON-LD has no WebSite")
            except (IndexError, KeyError, StopIteration, ValueError) as e:
                fail(f"index.html: JSON-LD missing or invalid: {e!r}")
        elif blocks:
            fail(f"{name}: carries JSON-LD (only the front page does)")

    # 404.html
    t = read("404.html")
    if meta(t, "name", "robots") != ["noindex, follow"] or 'rel="canonical"' in t:
        fail("404.html: needs noindex and no canonical")
    for r in refs(t):
        if not os.path.isfile(file_of(d, r)):
            fail(f"404.html: {r} is no file in the site")
    if re.search(r'\b(?:href|src)="(?!/|#|https?:|mailto:|data:)', t):
        fail("404.html: a relative link (it is served at any depth)")

    # llms.txt
    llms = read("llms.txt")
    lines = llms.splitlines()
    if lines[:1] != ["# omarkable"] or not any(l.startswith("> ") for l in lines[1:4]) or "\n## " not in llms:
        fail("llms.txt: needs '# omarkable', a '> ' summary, then ## sections")
    for u in re.findall(r"\]\(([^)]+)\)", llms):
        if not u.startswith("https://"):
            fail(f"llms.txt: link {u} is not https")
        elif u.startswith(SITE) and not os.path.isfile(file_of(d, "/" + u[len(SITE):])):
            fail(f"llms.txt: {u} is no file in the site")

    if FAILS:
        print("\n".join("check-seo: " + f for f in FAILS))
        sys.exit(1)
    print(f"check-seo: {len(urls)} sitemap URLs and {len(allowed)} paths open to {len(AGENTS)} crawlers, "
          f"{len(KEPT_OUT)} build files kept out, {len(pages)} pages canonical and index, follow; 404 and llms.txt ok")


if __name__ == "__main__":
    main()
