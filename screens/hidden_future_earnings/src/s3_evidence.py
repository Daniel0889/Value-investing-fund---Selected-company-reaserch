"""Stage 3 helper - collect primary-source evidence for the selected companies.

For each ticker (no search engine involved, only direct page fetches):
  * the ticker page on finviz.com  -> fundamentals snapshot and the list of company
    press releases carried by the news wires (Business Wire, GlobeNewswire, PR Newswire...)
  * the full text of the latest results releases and of project-related releases
  * analyst estimates and historical ratios tables from stockanalysis.com
The text is reduced to the passages that matter (headline section plus keyword
windows) and written as one evidence pack per company.
Usage: python3 s3_evidence.py <work_dir> TICKER [TICKER ...]
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
from pathlib import Path

import requests

UA = {"User-Agent": "equity-research-screener/1.0"}
work = Path(sys.argv[1])
tickers = [t.upper() for t in sys.argv[2:]]
(work / "raw").mkdir(parents=True, exist_ok=True)
(work / "packs").mkdir(parents=True, exist_ok=True)

WIRES = ("business wire", "globenewswire", "globe newswire", "pr newswire", "prnewswire", "newsfile",
         "access newswire", "accesswire", "cnw", "acn newswire")
RESULTS = re.compile(r"\bresults\b|reports? (first|second|third|fourth|fiscal|q[1-4]|record)|quarter(ly)? (and|financial)|"
                     r"announces? .*(quarter|fiscal|year)|earnings", re.I)
PROJECT = re.compile(r"expan|facilit|plant|mill|mine|commission|ramp|complet|construction|capacity|contract|award|"
                     r"agreement|acqui|investor day|outlook|guidance|production|delivery|newbuild|vessel|charter|"
                     r"backlog|first (gold|oil|steel|production|cathode)|start-?up|update|strategic|long-term", re.I)
NOISE = re.compile(r"class action|shareholder alert|investors? (alert|reminder|notice)|law (firm|offices)|deadline|"
                   r"to (present|participate)|conference call|webcast|dividend declar|declares (quarterly|regular)|"
                   r"schedules|sets date|date for|to (announce|report|host|release)", re.I)
KEYS = re.compile(r"capital expenditure|capex|guidance|outlook|expect|project|expansion|facilit|commission|ramp|"
                  r"complet|on schedule|on budget|ahead of schedule|backlog|contract|synerg|free cash flow|net debt|"
                  r"leverage|liquidity|repurchase|dividend|capacity|utili[sz]ation|start-?up|invest|adjusted ebitda|"
                  r"run-rate|target|take-or-pay|offtake|charter|deliver", re.I)


def get(url: str, dest: Path) -> str | None:
    if dest.exists() and dest.stat().st_size > 500:
        return dest.read_text(errors="ignore")
    for attempt in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=40)
        except requests.RequestException:
            time.sleep(3)
            continue
        if r.status_code == 200:
            dest.write_text(r.text)
            time.sleep(1.0)
            return r.text
        if r.status_code in (403, 404):
            return None
        time.sleep(4 + 4 * attempt)
    return None


def text_of(page: str) -> str:
    page = re.sub(r"<script.*?</script>|<style.*?</style>|<svg.*?</svg>", " ", page, flags=re.S)
    page = re.sub(r"</(p|div|tr|li|h[1-6]|table)>|<br\s*/?>", "\n", page)
    page = re.sub(r"</t[dh]>", " | ", page)
    t = html.unescape(re.sub(r"<[^>]+>", " ", page))
    t = re.sub(r"[ \t\xa0]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t).strip()


def tables(page: str, limit: int = 6) -> str:
    out = []
    for tb in re.findall(r"<table.*?</table>", page, flags=re.S)[:limit]:
        rows = []
        for tr in re.findall(r"<tr.*?</tr>", tb, flags=re.S):
            cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S)]
            if cells:
                rows.append(" | ".join(cells))
        if rows:
            out.append("\n".join(rows))
    return "\n\n".join(out)


def release_body(page: str) -> str:
    t = text_of(page)
    # the article body follows the headline; cut site chrome before and after when markers exist
    for marker in ("Disclaimer", "Related Quotes", "Latest News"):
        i = t.rfind(marker)
        if i > len(t) * 0.6:
            t = t[:i]
    # drop the site navigation: the article starts at the wire dateline
    m = re.search(r"/PRNewswire/|\(BUSINESS WIRE\)|\(GLOBE NEWSWIRE\)|\(Newsfile Corp|/CNW/|\(ACCESS Newswire\)|\(ACCESSWIRE\)", t)
    if m:
        t = t[max(m.start() - 160, 0):]
    return t


def condense(body: str, head: int = 5500, window: int = 350, cap: int = 15000) -> str:
    """Opening section in full, then non-overlapping keyword windows from the rest."""
    out = [body[:head]]
    rest, pos, used = body[head:], 0, head
    for m in KEYS.finditer(rest):
        if m.start() < pos:
            continue
        a, b = max(m.start() - window, pos), min(m.end() + window, len(rest))
        chunk = rest[a:b].strip()
        if sum(ch.isdigit() for ch in chunk) > 0.35 * len(chunk):      # skip pure number tables
            pos = b
            continue
        out.append("[...] " + chunk)
        used += len(chunk)
        pos = b
        if used > cap:
            break
    return "\n".join(out)


for tk in tickers:
    page = get(f"https://finviz.com/quote.ashx?t={tk}&p=d", work / "raw" / f"{tk}_quote.html")
    pack = [f"# Evidence pack: {tk}", "Fetched 2026-12-07. Sources: company press releases as carried on finviz.com "
            "(wire copies), finviz fundamentals snapshot, stockanalysis.com estimates.\n"]
    meta: dict = {"ticker": tk, "releases": []}
    if page:
        snap = re.findall(r"snapshot-td-label[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>", page, flags=re.S)
        clean = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
        snap = {clean(a): clean(b) for a, b in snap}
        meta["snapshot"] = snap
        keep = ["Market Cap", "Enterprise Value", "Income", "Sales", "P/E", "Forward P/E", "EV/EBITDA", "P/FCF",
                "EPS (ttm)", "EPS next Y", "EPS next 5Y", "Dividend TTM", "Insider Own", "Inst Own", "Short Float",
                "Shs Outstand", "Target Price", "Recom", "Price", "Earnings", "Perf Year", "52W High", "Debt/Eq"]
        pack.append("## Fundamentals snapshot (finviz, third-party)\n" + "; ".join(f"{k}: {snap.get(k)}" for k in keep if k in snap))
        title = re.search(r"<title>(.*?)</title>", page, flags=re.S)
        pack.append("Page title: " + (clean(title.group(1)) if title else ""))
        news = []
        for row in re.findall(r"<tr[^>]*data-news-row.*?</tr>", page, flags=re.S):
            a = re.search(r'<a class="tab-link-news" href="([^"]+)"[^>]*>(.*?)</a>', row, flags=re.S)
            src = re.search(r'news-link-right">\s*<span>\((.*?)\)</span>', row, flags=re.S)
            dt = re.search(r'<td width="130"[^>]*>\s*(.*?)\s*</td>', row, flags=re.S)
            if a:
                news.append({"url": a.group(1), "title": clean(a.group(2)), "source": clean(src.group(1)) if src else "",
                             "date": clean(dt.group(1)) if dt else ""})
        title = re.search(r"<title>(.*?)</title>", page, flags=re.S)
        co = clean(title.group(1)).split(" - ", 1)[-1] if title else ""
        first = re.sub(r"[^A-Za-z0-9&']", " ", co).split()[0].lower() if co else ""
        # only the company's own releases: its name must be in the headline
        wire = [n for n in news if n["source"].lower() in WIRES and not NOISE.search(n["title"])
                and (not first or first in n["title"].lower())]
        results = [n for n in wire if RESULTS.search(n["title"])][:2]
        proj = [n for n in wire if n not in results and PROJECT.search(n["title"])][:3]
        if not wire:      # headline uses a short name or the ticker (e.g. "CMC Reports ...")
            wire = [n for n in news if n["source"].lower() in WIRES and not NOISE.search(n["title"])
                    and (tk.lower() in n["title"].lower().split() or RESULTS.search(n["title"]))]
        meta["news_total"], meta["wire_releases"] = len(news), len(wire)
        meta["wire_list"] = [{"date": n["date"], "title": n["title"],
                              "url": n["url"] if n["url"].startswith("http") else "https://finviz.com" + n["url"]}
                             for n in wire[:30]]
        pack.append("## Recent company press releases (titles)\n" + "\n".join(
            f"- {n['date']} | {n['title']} ({n['source']})" for n in wire[:25]))
        for i, n in enumerate(results + proj):
            url = n["url"] if n["url"].startswith("http") else "https://finviz.com" + n["url"]
            if "finviz.com/news/" not in url:
                continue
            p2 = get(url, work / "raw" / f"{tk}_rel{i}.html")
            if not p2:
                continue
            body = release_body(p2)
            kind = "RESULTS RELEASE" if n in results else "PROJECT / CORPORATE RELEASE"
            pack.append(f"\n## {kind}: {n['title']}\nDate: {n['date']} | Wire: {n['source']} | URL: {url}\n"
                        + condense(body, head=5500 if n in results else 3500, cap=15000 if n in results else 6000))
            meta["releases"].append({"title": n["title"], "date": n["date"], "url": url, "chars": len(body)})
    else:
        pack.append("(ticker page not available)")
    for name, path in [("Analyst estimates (stockanalysis.com forecast page)", "forecast/"),
                       ("Historical ratios by fiscal year (stockanalysis.com)", "financials/ratios/")]:
        p3 = get(f"https://stockanalysis.com/stocks/{tk.lower()}/{path}", work / "raw" / f"{tk}_{path.strip('/').replace('/', '_')}.html")
        if p3:
            tb = tables(p3, 4)
            pack.append(f"\n## {name}\n" + tb[:5000])
            m = re.search(r"(\d+)\s+analysts?", text_of(p3))
            if m and "forecast" in path:
                meta["analysts"] = int(m.group(1))
                pack.append(f"Analyst count mentioned on page: {m.group(1)}")
    (work / "packs" / f"{tk}.md").write_text("\n".join(pack))
    (work / "packs" / f"{tk}.meta.json").write_text(json.dumps(meta, indent=1))
    print(tk, "releases", len(meta["releases"]), "wire", meta.get("wire_releases"), "pack chars",
          len("\n".join(pack)), flush=True)
