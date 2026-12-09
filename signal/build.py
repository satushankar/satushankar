#!/usr/bin/env python3
"""
Playable Signal: a self-hosted GitHub profile skin.

Pulls live data for one GitHub user and writes five animated SVG cards
next to this file:

    header.svg    avatar, handle, name, tagline, top languages
    projects.svg  pinned repos as terminal cards with language rings
    signal.svg    contribution grid that a little rocket shoots at
    stats.svg     stars / contributions / repos / followers
    footer.svg    GitHub handle pill

Runs on the standard library only. In GitHub Actions it uses GITHUB_TOKEN
(or GH_PAT if you add that secret, which also counts private contributions).

    python signal/build.py                  # live data
    python signal/build.py --sample s.json  # offline render from a JSON dump
    python signal/build.py --dump s.json    # save the fetched data for later
"""

import base64
import datetime as dt
import html
import json
import math
import os
import sys
import urllib.request

USER = os.environ.get("PROFILE_USER", "satushankar")
TOKEN = os.environ.get("GH_PAT") or os.environ.get("GITHUB_TOKEN")
OUT = os.path.dirname(os.path.abspath(__file__))

# Edit these to override what GitHub returns. Leave as None / [] for live data.
CONFIG = {
    "name": "Krish Singh",
    "tagline": "Product Engineer, IIT Patna. I ship products, not prototypes.",
    "projects": ["expensio-app", "linknest", "tripsplit", "academic-research-platform"],
    "max_projects": 4,
    "languages": ["TypeScript", "React Native", "Next.js", "Python"],
    # Replaces the star count + language ring on a project card. Showcase repos have
    # no code languages, so without this they render "0 stars" and an "n/a" ring.
    "badges": {
        "expensio-app": "Google Play",
        "linknest": "Live",
        "tripsplit": "Live",
        "academic-research-platform": "Paid client",
    },
    # Proof tiles, in place of stars/followers counts (which read as zeros early on).
    # (value, label, sub-label, colour). Every claim must be clickable from the README.
    "proof": [
        ("1", "App on Google Play", "com.krish.expensio", "#3fb950"),
        ("3", "Live web apps", "in production", "#58a6ff"),
        ("20", "ADRs written", "LinkNest decisions", "#a371f7"),
        ("1st", "NJACK OSS Sprint", "open source", "#22d3ee"),
    ],
    "grid_weeks": 34,      # how many recent weeks the playable grid shows
}

W = 840
SANS = "'Segoe UI',-apple-system,BlinkMacSystemFont,'Helvetica Neue',Ubuntu,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Consolas,'Liberation Mono',Menlo,monospace"
BORDER = "#3a6db0"

# --------------------------------------------------------------------------- data

QUERY = """
query($login: String!) {
  user(login: $login) {
    login name bio avatarUrl(size: 200)
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes { ...R }
    }
    pinnedItems(first: 6, types: REPOSITORY) { nodes { ...R } }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount date weekday } }
      }
    }
  }
}
fragment R on Repository {
  name nameWithOwner description stargazerCount pushedAt url
  languages(first: 6, orderBy: {field: SIZE, direction: DESC}) {
    totalSize edges { size node { name color } }
  }
}
"""


def http(url, data=None, raw=False):
    req = urllib.request.Request(url, data=data)
    req.add_header("User-Agent", "playable-signal")
    if TOKEN and "api.github.com" in url:
        req.add_header("Authorization", f"bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read()
    return body if raw else json.loads(body)


def fetch():
    if not TOKEN:
        sys.exit("Set GITHUB_TOKEN or GH_PAT (the workflow does this for you).")
    payload = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    res = http("https://api.github.com/graphql", payload)
    if res.get("errors"):
        sys.exit(f"GraphQL error: {res['errors']}")
    u = res["data"]["user"]
    try:
        png = http(u["avatarUrl"], raw=True)
        u["avatar_b64"] = base64.b64encode(png).decode()
    except Exception as e:  # avatar is cosmetic, never fail the build for it
        print(f"avatar fetch failed: {e}")
        u["avatar_b64"] = None
    return u


# --------------------------------------------------------------------------- helpers

def esc(s):
    return html.escape(str(s or ""), quote=True)


def ago(iso):
    if not iso:
        return ""
    then = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    days = (dt.datetime.now(dt.timezone.utc) - then).days
    if days < 1:
        return "updated today"
    if days < 30:
        return f"updated {days}d ago"
    if days < 365:
        return f"updated {days // 30}mo ago"
    return f"updated {days // 365}y ago"


def wrap(text, width, lines=2):
    words, out, cur = (text or "").split(), [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) <= width:
            cur = f"{cur} {w}" if cur else w
        else:
            out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    if len(out) > lines:
        out = out[:lines]
        out[-1] = out[-1][: width - 1].rstrip(" ,.;:") + "…"
    return [o if len(o) <= width else o[: width - 1] + "…" for o in out]


def fmt(n):
    return f"{n / 1000:.1f}k".replace(".0k", "k") if n >= 10000 else f"{n:,}"


def svg(h, body, css="", label=""):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" aria-label="{esc(label)}">
<style>
text{{font-family:{SANS}}}
.mono{{font-family:{MONO}}}
@keyframes blink{{0%,49%{{opacity:1}}50%,100%{{opacity:0}}}}
@keyframes pulse{{0%,100%{{opacity:.35}}50%{{opacity:1}}}}
@keyframes twinkle{{0%,100%{{opacity:.15}}50%{{opacity:.7}}}}
@keyframes drift{{0%,100%{{transform:translate(0,0)}}50%{{transform:translate(18px,8px)}}}}
.cursor{{animation:blink 1.1s step-end infinite}}
.pulse{{animation:pulse 2.4s ease-in-out infinite}}
.neb{{animation:drift 16s ease-in-out infinite}}
{css}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
{body}
</svg>
"""


def frame(h, uid, inner=None):
    """Dark glass panel with a soft nebula glow. inner=(x,y,w,h) adds the inset card."""
    g = f"""<defs>
  <radialGradient id="{uid}b" cx="18%" cy="0%" r="45%"><stop offset="0" stop-color="#3b82f6" stop-opacity=".42"/><stop offset="1" stop-color="#3b82f6" stop-opacity="0"/></radialGradient>
  <radialGradient id="{uid}g" cx="72%" cy="8%" r="40%"><stop offset="0" stop-color="#22c55e" stop-opacity=".16"/><stop offset="1" stop-color="#22c55e" stop-opacity="0"/></radialGradient>
  <radialGradient id="{uid}p" cx="58%" cy="100%" r="38%"><stop offset="0" stop-color="#a855f7" stop-opacity=".30"/><stop offset="1" stop-color="#a855f7" stop-opacity="0"/></radialGradient>
  <radialGradient id="{uid}t" cx="100%" cy="72%" r="30%"><stop offset="0" stop-color="#14b8a6" stop-opacity=".22"/><stop offset="1" stop-color="#14b8a6" stop-opacity="0"/></radialGradient>
  <clipPath id="{uid}c"><rect x="1" y="1" width="{W - 2}" height="{h - 2}" rx="18"/></clipPath>
</defs>
<rect x="1" y="1" width="{W - 2}" height="{h - 2}" rx="18" fill="#0b0f15"/>
<g clip-path="url(#{uid}c)">
  <g class="neb"><rect x="-40" y="-40" width="{W + 80}" height="{h + 80}" fill="url(#{uid}b)"/></g>
  <rect width="{W}" height="{h}" fill="url(#{uid}g)"/>
  <rect width="{W}" height="{h}" fill="url(#{uid}p)"/>
  <rect width="{W}" height="{h}" fill="url(#{uid}t)"/>
</g>
<rect x="1" y="1" width="{W - 2}" height="{h - 2}" rx="18" fill="none" stroke="{BORDER}" stroke-opacity=".55"/>
"""
    if inner:
        x, y, w, hh = inner
        g += f'<rect x="{x}" y="{y}" width="{w}" height="{hh}" rx="14" fill="#0a0d12" fill-opacity=".55" stroke="{BORDER}" stroke-opacity=".7"/>\n'
    return g


def identicon(cx, cy, r):
    """Vector fallback for the default GitHub identicon if the avatar can't be fetched."""
    rows = ["PPWPP", "PPWPP", "WPPPW", "WPWPW", "PWPWP"]
    s = r * 2 * 0.8 / 5
    x0, y0 = cx - 2.5 * s, cy - 2.5 * s
    cells = "".join(
        f'<rect x="{x0 + c * s:.1f}" y="{y0 + rr * s:.1f}" width="{s + .5:.1f}" height="{s + .5:.1f}" fill="#dd7c9b"/>'
        for rr, row in enumerate(rows) for c, ch in enumerate(row) if ch == "P"
    )
    return f'<rect x="{cx - r}" y="{cy - r}" width="{2 * r}" height="{2 * r}" fill="#f0f0f0"/>{cells}'


def languages(u):
    if CONFIG["languages"]:
        return CONFIG["languages"]
    totals = {}
    for r in u["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            totals[e["node"]["name"]] = totals.get(e["node"]["name"], 0) + e["size"]
    return [k for k, _ in sorted(totals.items(), key=lambda kv: -kv[1])][:4]


# --------------------------------------------------------------------------- cards

def header(u):
    h = 196
    name = CONFIG["name"] or u.get("name") or u["login"]
    langs = languages(u)
    tagline = CONFIG["tagline"] or u.get("bio") or (
        f"Building with {langs[0]} on GitHub." if langs else "Building on GitHub.")
    tagline = wrap(tagline, 80, 1)[0] if tagline else ""
    cx, cy, r = 92, 82, 42
    if u.get("avatar_b64"):
        avatar = f'<image href="data:image/png;base64,{u["avatar_b64"]}" x="{cx - r}" y="{cy - r}" width="{2 * r}" height="{2 * r}" preserveAspectRatio="xMidYMid slice"/>'
    else:
        avatar = identicon(cx, cy, r)
    pills, px = [], 48
    for lang in langs:
        w = max(84, int(len(lang) * 7.6 + 34))
        pills.append(
            f'<rect x="{px}" y="146" width="{w}" height="26" rx="13" fill="#11151c" stroke="{BORDER}" stroke-opacity=".8"/>'
            f'<text x="{px + 18}" y="163.5" font-size="12.5" font-weight="700" fill="#f0f3f8">{esc(lang)}</text>')
        px += w + 14
    body = frame(h, "h", (26, 22, W - 52, h - 44)) + f"""
<defs><clipPath id="av"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>
<linearGradient id="arc" x1="0" x2="1"><stop offset="0" stop-color="#5b8fd6" stop-opacity="0"/><stop offset=".5" stop-color="#5b8fd6" stop-opacity=".7"/><stop offset="1" stop-color="#5b8fd6" stop-opacity="0"/></linearGradient></defs>
<g clip-path="url(#av)">{avatar}</g>
<circle cx="{cx}" cy="{cy}" r="{r + 1.5}" fill="none" stroke="#4f8fe0" stroke-width="3"/>
<path d="M150 50 Q 250 30 370 58" fill="none" stroke="url(#arc)" stroke-width="2"/>
<text x="156" y="62" font-size="13" font-weight="700" letter-spacing="2.6" fill="#8b93a1">@{esc(u["login"])}</text>
<text x="154" y="104" font-size="40" font-weight="800" fill="#e8edf5" letter-spacing="-.5">{esc(name)}</text>
<text x="156" y="130" font-size="14.5" fill="#8b949e">{esc(tagline)}</text>
<circle class="pulse" cx="{W - 58}" cy="58" r="4.5" fill="#3b82f6"/>
<circle cx="{W - 140}" cy="112" r="28" fill="none" stroke="#5b8fd6" stroke-opacity=".12"/>
{''.join(pills)}
"""
    return svg(h, body, label=f"{name} (@{u['login']})")


def donut(cx, cy, langs, total):
    r, sw = 30, 8
    c = 2 * math.pi * r
    if not total or not langs:
        return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#30363d" stroke-width="{sw}"/>'
                f'<text x="{cx}" y="{cy + 4}" text-anchor="middle" font-size="11" font-weight="700" fill="#8b949e">n/a</text>')
    segs, off = [], 0.0
    for e in langs:
        share = e["size"] / total
        color = e["node"]["color"] or "#8b949e"
        segs.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="{sw}" '
            f'stroke-dasharray="{share * c:.2f} {c:.2f}" stroke-dashoffset="{-off * c:.2f}" '
            f'transform="rotate(-90 {cx} {cy})"/>')
        off += share
    top = round(langs[0]["size"] / total * 100)
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#1c2129" stroke-width="{sw}"/>' + "".join(segs) +
            f'<text x="{cx}" y="{cy + 4.5}" text-anchor="middle" font-size="12.5" font-weight="800" fill="#f0f3f8">{top}%</text>')


def pick_projects(u):
    pool = {r["name"]: r for r in u["repositories"]["nodes"]}
    pool.update({r["nameWithOwner"]: r for r in u["repositories"]["nodes"]})
    for r in u["pinnedItems"]["nodes"]:
        pool.setdefault(r["name"], r)
        pool.setdefault(r["nameWithOwner"], r)
    if CONFIG["projects"]:
        picked = [pool[n] for n in CONFIG["projects"] if n in pool]
    else:
        picked = list(u["pinnedItems"]["nodes"]) or sorted(
            u["repositories"]["nodes"], key=lambda r: -r["stargazerCount"])
    return picked[: CONFIG["max_projects"]]


def status(x, y, cw, r, langs, accent):
    badge = CONFIG["badges"].get(r["name"])
    if not badge:
        return (f'<text class="mono" x="{x + 22}" y="{y + 168}" font-size="12" fill="{accent}">★</text>'
                f'<text class="mono" x="{x + 40}" y="{y + 168}" font-size="12" fill="#9aa4b2">{r["stargazerCount"]}   {esc(ago(r.get("pushedAt")))}</text>'
                + donut(x + cw - 62, y + 112, langs, r["languages"]["totalSize"]))
    cx, cy = x + cw - 62, y + 112
    return (f'<circle class="pulse" cx="{x + 26}" cy="{y + 164}" r="4" fill="#3fb950"/>'
            f'<text class="mono" x="{x + 38}" y="{y + 168}" font-size="12" font-weight="700" fill="#3fb950">{esc(badge.upper())}</text>'
            f'<text class="mono" x="{x + cw - 22}" y="{y + 168}" text-anchor="end" font-size="11" fill="#6e7681">{esc(ago(r.get("pushedAt")))}</text>'
            f'<circle cx="{cx}" cy="{cy}" r="30" fill="none" stroke="#1c2129" stroke-width="8"/>'
            f'<circle cx="{cx}" cy="{cy}" r="30" fill="none" stroke="#3fb950" stroke-width="8" stroke-opacity=".85"/>'
            f'<circle class="pulse" cx="{cx}" cy="{cy}" r="36" fill="none" stroke="#3fb950" stroke-opacity=".35"/>'
            f'<text x="{cx}" y="{cy + 4.5}" text-anchor="middle" font-size="11.5" font-weight="800" fill="#f0f3f8">LIVE</text>')


def projects(u):
    repos = pick_projects(u)
    cols, gap, top = 2, 20, 92
    cw = (W - 60 - gap) // 2
    ch = 182
    rows = max(1, math.ceil(len(repos) / cols))
    h = top + rows * ch + (rows - 1) * gap + 30
    cards = []
    for i, r in enumerate(repos):
        x = 30 + (i % cols) * (cw + gap)
        y = top + (i // cols) * (ch + gap)
        langs = r["languages"]["edges"]
        lang = langs[0]["node"] if langs else {"name": "", "color": "#8b949e"}
        accent = lang["color"] or "#58a6ff"
        name = r["name"] if len(r["name"]) <= 22 else r["name"][:21] + "…"
        desc = wrap(r.get("description") or "No description provided.", 35, 2)
        desc_svg = "".join(
            f'<text class="mono" x="{x + 22}" y="{y + 96 + j * 18}" font-size="12" fill="#9aa4b2">{esc(line)}</text>'
            for j, line in enumerate(desc))
        pill = ""
        if lang["name"]:
            pw = int(len(lang["name"]) * 6.6 + 26)
            pill = (f'<rect x="{x + 22}" y="{y + 128}" width="{pw}" height="20" rx="10" fill="#0f1a2b" stroke="#3a6db0"/>'
                    f'<text class="mono" x="{x + 22 + pw / 2}" y="{y + 141.5}" text-anchor="middle" font-size="10" font-weight="700" fill="#79b8ff">{esc(lang["name"])}</text>')
        tw = len(name) * 10.3
        cards.append(f"""
<g>
<rect x="{x}" y="{y}" width="{cw}" height="{ch}" rx="12" fill="#0a0d12" fill-opacity=".78" stroke="{BORDER}" stroke-opacity=".85"/>
<line x1="{x}" y1="{y + 32}" x2="{x + cw}" y2="{y + 32}" stroke="{BORDER}" stroke-opacity=".6"/>
<circle cx="{x + 20}" cy="{y + 16.5}" r="2" fill="#58a6ff"/>
<text class="mono" x="{x + 30}" y="{y + 20.5}" font-size="11.5" fill="#9aa4b2">{esc(r["name"])}</text>
<circle cx="{x + cw - 20}" cy="{y + 16}" r="4.5" fill="#6e7681"/>
<text class="mono" x="{x + 22}" y="{y + 68}" font-size="17" font-weight="800" fill="#f0f3f8">{esc(name)}</text>
<rect class="cursor" x="{x + 30 + tw:.0f}" y="{y + 66}" width="11" height="2.5" fill="#58a6ff"/>
{desc_svg}
{pill}
{status(x, y, cw, r, langs, accent)}
</g>""")
    body = frame(h, "p") + f"""
<text class="mono" x="44" y="50" font-size="12.5" font-weight="700" letter-spacing="2.4" fill="#58a6ff">PROJECTS.LIST</text>
<text class="mono" x="222" y="50" font-size="12" fill="#8b949e">./projects.sh --all</text>
<text class="mono" x="{W - 44}" y="50" text-anchor="end" font-size="12" fill="#8b949e">{len(repos)} project{'s' if len(repos) != 1 else ''}</text>
<line x1="40" y1="64" x2="{W - 40}" y2="64" stroke="#2f6fb5" stroke-width="1.5"/>
{''.join(cards)}
"""
    return svg(h, body, label="Projects")


def signal(u):
    """Contribution grid; a rocket sweeps the bottom and shoots the busiest days."""
    weeks = u["contributionsCollection"]["contributionCalendar"]["weeks"][-CONFIG["grid_weeks"]:]
    nweeks = len(weeks)
    cell, pitch = 17, 22
    gx = (W - (nweeks * pitch - (pitch - cell))) / 2
    gy = 30
    h = 268
    counts = [d["contributionCount"] for wk in weeks for d in wk["contributionDays"]]
    peak = max(counts) if counts else 0
    levels = ["#1a1f27", "#0e4429", "#006d32", "#26a641", "#39d353"]

    def level(n):
        if n <= 0 or not peak:
            return 0
        return min(4, 1 + int(3 * n / peak))

    cells, active = [], []
    for wi, wk in enumerate(weeks):
        for d in wk["contributionDays"]:
            x = gx + wi * pitch
            y = gy + d["weekday"] * pitch
            lv = level(d["contributionCount"])
            cells.append((x, y, lv, d["contributionCount"]))
            if lv:
                active.append((x, y, lv, d["contributionCount"]))

    # pick the busiest days as targets, at most one per column so shots don't overlap
    by_col = {}
    for c in sorted(active, key=lambda c: -c[3]):
        by_col.setdefault(c[0], c)
    targets = sorted(sorted(by_col.values(), key=lambda c: -c[3])[:14], key=lambda c: c[0])
    tset = {(t[0], t[1]) for t in targets}

    T = 14.0                       # loop length, seconds
    rx0, rx1 = gx - 10, gx + nweeks * pitch - pitch + cell / 2 + 10
    sweep = 0.82                   # share of the loop the rocket spends moving
    nose_y = 214
    css = [f"""
@keyframes fly{{0%{{transform:translateX(0);opacity:0}}3%{{opacity:1}}{sweep * 100:.1f}%{{transform:translateX({rx1 - rx0:.1f}px);opacity:1}}{sweep * 100 + 5:.1f}%,100%{{transform:translateX({rx1 - rx0:.1f}px);opacity:0}}}}
@keyframes flame{{0%,100%{{transform:scaleY(1)}}50%{{transform:scaleY(.55)}}}}
.ship{{animation:fly {T}s linear infinite}}
.flame{{transform-box:fill-box;transform-origin:top;animation:flame .18s ease-in-out infinite}}
"""]
    grid = []
    for (x, y, lv, n) in cells:
        cls = ""
        if (x, y) in tset:
            cls = f' class="t{len(css)}"'
            i = len(css)
            cxm = x + cell / 2
            f = ((cxm - rx0) / (rx1 - rx0)) * sweep * 100
            hit = f + 2.2
            css.append(f"""
@keyframes c{i}{{0%,{hit:.2f}%{{fill:{levels[lv]}}}{hit + .6:.2f}%{{fill:#b6ffcc}}{hit + 6:.2f}%,95%{{fill:#39d353}}100%{{fill:{levels[lv]}}}}}
@keyframes b{i}{{0%,{f:.2f}%{{opacity:0;transform:translateY(0)}}{f + .1:.2f}%{{opacity:1;transform:translateY(0)}}{hit:.2f}%{{opacity:1;transform:translateY({y + cell / 2 - nose_y:.1f}px)}}{hit + .05:.2f}%,100%{{opacity:0;transform:translateY({y + cell / 2 - nose_y:.1f}px)}}}}
@keyframes r{i}{{0%,{hit:.2f}%{{opacity:0;transform:scale(.5)}}{hit + 3:.2f}%{{opacity:.95;transform:scale(1.15)}}{hit + 6:.2f}%,94%{{opacity:.75;transform:scale(1)}}100%{{opacity:0;transform:scale(1)}}}}
@keyframes d{i}{{0%,{f:.2f}%{{opacity:.25}}{f + .2:.2f}%,95%{{opacity:1}}100%{{opacity:.25}}}}
.t{i}{{animation:c{i} {T}s linear infinite}}
.b{i}{{animation:b{i} {T}s linear infinite}}
.r{i}{{transform-box:fill-box;transform-origin:center;animation:r{i} {T}s ease-out infinite}}
.d{i}{{animation:d{i} {T}s linear infinite}}""")
            grid.append(f'<rect{cls} x="{x:.1f}" y="{y}" width="{cell}" height="{cell}" rx="3.5" fill="{levels[lv]}"><title>{n} contributions</title></rect>')
            grid.append(f'<circle class="r{i}" cx="{cxm:.1f}" cy="{y + cell / 2}" r="15" fill="none" stroke="#3fb950" stroke-width="2.2" opacity="0"/>')
            grid.append(f'<circle class="b{i}" cx="{cxm:.1f}" cy="{nose_y}" r="2.6" fill="#7ee787" opacity="0"/>')
            grid.append(f'<circle class="d{i}" cx="{cxm:.1f}" cy="{gy + 7 * pitch + 16}" r="3.4" fill="#56d364" opacity=".25"/>')
        else:
            grid.append(f'<rect x="{x:.1f}" y="{y}" width="{cell}" height="{cell}" rx="3.5" fill="{levels[lv]}"/>')

    stars = "".join(
        f'<circle cx="{sx}" cy="{sy}" r="1.6" fill="#c9d1d9" style="animation:twinkle {2.5 + k * .7:.1f}s ease-in-out infinite"/>'
        for k, (sx, sy) in enumerate([(18, 40), (16, 110), (20, 180), (W - 18, 52), (W - 16, 124), (W - 20, 196), (60, 250), (W - 70, 250)]))
    ship = f"""
<g class="ship"><g transform="translate({rx0:.1f},0)">
  <path class="flame" d="M-5 246 L0 262 L5 246 Z" fill="#f97316"/>
  <path d="M0 {nose_y} C 9 226, 10 238, 8 246 L-8 246 C -10 238, -9 226, 0 {nose_y} Z" fill="#3b82f6"/>
  <path d="M-8 236 L-19 252 L-8 247 Z M8 236 L19 252 L8 247 Z" fill="#2563eb"/>
  <circle cx="0" cy="231" r="3.6" fill="#dbeafe"/>
</g></g>"""
    body = f"""<rect x="1" y="1" width="{W - 2}" height="{h - 2}" rx="18" fill="#0d1117"/>
<rect x="1" y="1" width="{W - 2}" height="{h - 2}" rx="18" fill="none" stroke="#30363d" stroke-opacity=".6"/>
{stars}
{''.join(grid)}
{ship}"""
    total = u["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    return svg(h, body, css="".join(css), label=f"Contribution activity: {total} contributions in the last year")


def stats(u):
    h = 238
    vals = CONFIG["proof"]
    n = len(vals)
    gap = 16
    tw = (W - 72 - 2 * 20 - (n - 1) * gap) / n
    x0 = (W - (n * tw + (n - 1) * gap)) / 2
    y0 = 92
    tiles = []
    for i, (v, label, sub, color) in enumerate(vals):
        x = x0 + i * (tw + gap)
        bw = tw - 48
        tiles.append(f"""
<rect x="{x:.1f}" y="{y0}" width="{tw:.1f}" height="104" rx="14" fill="#090c11" fill-opacity=".8" stroke="{BORDER}" stroke-opacity=".85"/>
<text x="{x + 22:.1f}" y="{y0 + 50}" font-size="34" font-weight="800" fill="{color}">{esc(v)}</text>
<text x="{x + 24:.1f}" y="{y0 + 72}" font-size="12.5" font-weight="700" fill="#e6edf3">{esc(label)}</text>
<text class="mono" x="{x + 24:.1f}" y="{y0 + 88}" font-size="10" fill="#8b949e">{esc(sub)}</text>
<rect x="{x + 24:.1f}" y="{y0 + 94}" width="{bw:.1f}" height="3" rx="1.5" fill="{color}" fill-opacity=".8"><animate attributeName="width" values="0;0;{bw:.1f}" keyTimes="0;{0.08 * i:.2f};1" dur="{1.4 + 0.15 * i:.2f}s" calcMode="spline" keySplines="0 0 1 1;.2 .8 .2 1" fill="freeze"/></rect>""")
    body = frame(h, "s", (36, 24, W - 72, h - 48)) + f"""
<text x="62" y="58" font-size="26" font-weight="800" fill="#f0f3f8">Proof of Work</text>
<text x="63" y="78" font-size="13" font-weight="700" letter-spacing=".8" fill="#8b949e">Shipped, live, and clickable</text>
<circle class="pulse" cx="{W - 140}" cy="56" r="4" fill="#3fb950"/>
<circle cx="{W - 140}" cy="56" r="22" fill="none" stroke="#3fb950" stroke-opacity=".15"/>
{''.join(tiles)}
"""
    return svg(h, body, label="Proof of work: " + ", ".join(f"{v} {l}" for v, l, _, _ in vals))


def footer(u):
    h = 122
    handle = f"@{u['login']}"
    pw = max(190, int(len(handle) * 9 + 92))
    px = (W - pw) / 2
    body = frame(h, "f", (36, 20, W - 72, h - 40)) + f"""
<defs><linearGradient id="pill" x1="0" x2="1"><stop offset="0" stop-color="#6b7280"/><stop offset=".5" stop-color="#e5e7eb"/><stop offset="1" stop-color="#6b7280"/></linearGradient></defs>
<rect x="{px}" y="37" width="{pw}" height="48" rx="24" fill="#101318" stroke="url(#pill)" stroke-width="1.5"/>
<circle cx="{px + 30}" cy="61" r="13" fill="#2a2f37"/>
<text x="{px + 30}" y="66" text-anchor="middle" font-size="13" font-weight="800" fill="#f0f3f8">G</text>
<text x="{px + 54}" y="56" font-size="11" font-weight="700" letter-spacing=".6" fill="#9aa4b2">GitHub</text>
<text x="{px + 54}" y="74" font-size="14" font-weight="800" fill="#f0f3f8">{esc(handle)}</text>
"""
    return svg(h, body, label=f"GitHub {handle}")


# --------------------------------------------------------------------------- main

def main():
    args = sys.argv[1:]
    if "--sample" in args:
        with open(args[args.index("--sample") + 1]) as f:
            u = json.load(f)
    else:
        u = fetch()
    if "--dump" in args:
        with open(args[args.index("--dump") + 1], "w") as f:
            json.dump(u, f)
    for name, fn in [("header", header), ("projects", projects), ("signal", signal),
                     ("stats", stats), ("footer", footer)]:
        with open(os.path.join(OUT, f"{name}.svg"), "w", encoding="utf-8") as f:
            f.write(fn(u))
        print(f"wrote signal/{name}.svg")


if __name__ == "__main__":
    main()
