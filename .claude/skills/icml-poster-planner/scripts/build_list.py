#!/usr/bin/env python3
"""Turn filtered posters into a time-ordered, booth-sorted poster-hunting plan.

Emits BOTH a Markdown file and a styled, print-ready HTML file (the HTML is what
gets rendered to PDF by the skill via headless Chrome).

Grouping: by poster session (session_time). Sessions are ordered chronologically;
within a session posters are sorted by booth number ascending, so you can walk
the hall in order.

Usage:
    python build_list.py --posters filtered.json \
        --out-md  plan.md \
        --out-html plan.html \
        [--title "..."]
"""
import argparse, html, json, re
from collections import defaultdict

MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
     "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}


def parse_session(st):
    """Return (sort_key_tuple, day_label, time_label) from a session_time string
    like 'Wed, Jul 8, 2026 • 5:00 PM – 6:45 PM KST'."""
    st = (st or "").strip()
    if not st:
        return ((9999, 99, 99, 9999), "未标注时间", "")
    parts = st.split("•")
    day = parts[0].strip()  # 'Wed, Jul 8, 2026'
    tail = parts[1].strip() if len(parts) > 1 else ""
    m = re.search(r"([A-Z][a-z]{2})\s+(\d+),\s+(\d{4})", day)
    if m:
        mon, d, yr = MONTHS.get(m.group(1), 99), int(m.group(2)), int(m.group(3))
    else:
        mon, d, yr = 99, 99, 9999
    tm = re.match(r"(\d+):(\d+)\s*(AM|PM)", tail)
    if tm:
        h = int(tm.group(1)) % 12 + (12 if tm.group(3) == "PM" else 0)
        minute = int(tm.group(2))
    else:
        h = minute = 99
    return ((yr, mon, d, h * 60 + minute), day, tail)


def booth_num(loc):
    m = re.search(r"#\s*(\d+)", loc or "")
    return int(m.group(1)) if m else 10 ** 9


def authors_label(authors):
    """First … last for a long list; join all if short."""
    if not authors:
        return ""
    if len(authors) <= 2:
        return " , ".join(authors)
    return f"{authors[0]} … {authors[-1]}（等 {len(authors)} 人）"


def is_spot(p):
    return str(p.get("type", "")).lower() in ("spotlight", "oral")


def type_badge(p):
    t = str(p.get("type", "")).lower()
    if t == "spotlight":
        return "⭐ Spotlight"
    if t == "oral":
        return "🎤 Oral"
    return ""


# ---------------------------------------------------------------- Markdown ----
def build_md(payload, title):
    posters = payload["posters"]
    groups = defaultdict(list)
    for p in posters:
        key, day, tm = parse_session(p.get("session_time"))
        groups[(key, day, tm)].append(p)
    ordered = sorted(groups.keys(), key=lambda k: k[0])

    kw = ", ".join(payload.get("keywords", []))
    out = [f"# {title}\n"]
    out.append(f"> 关键词：**{kw}**"
               + (f"；必含：{', '.join(payload['require'])}" if payload.get("require") else ""))
    out.append(f"> 共 **{len(posters)}** 篇匹配，分布在 **{len(ordered)}** 个 poster session。")
    out.append("> 时区：session 时间为韩国时间（KST），会议在首尔举办。⭐=Spotlight · 🎤=Oral。"
               "每个 session 内按展位号升序，现场顺号走位。\n")

    out.append("## 速览\n")
    for k in ordered:
        (_, day, tm), n = k, len(groups[k])
        sp = sum(1 for p in groups[k] if is_spot(p))
        out.append(f"- **{day} · {tm}** — **{n} 篇**" + (f"，{sp} ⭐/🎤" if sp else ""))

    for k in ordered:
        _, day, tm = k
        items = sorted(groups[k], key=lambda p: (booth_num(p.get("location")), p.get("title", "")))
        out.append(f"\n---\n\n## 📅 {day} · {tm} · {len(items)} 篇\n")
        for p in items:
            loc = p.get("location", "")
            badge = type_badge(p)
            badge_s = f" `{badge}`" if badge else ""
            kws = p.get("matched_keywords") or []
            kws_s = " ".join(f"`{k}`" for k in kws)
            out.append(f"### 📍 {loc} · [{p.get('title')}]({p.get('url')}){badge_s}")
            au = authors_label(p.get("authors") or [])
            if au:
                out.append(f"- 👤 {au}")
            if kws_s:
                out.append(f"- 🔑 {kws_s}")
            if p.get("summary_cn"):
                out.append(f"- 📝 {p['summary_cn']}")
            out.append("")
    return "\n".join(out)


# -------------------------------------------------------------------- HTML ----
HTML_HEAD = """<meta charset="utf-8">
<style>
  @page { size: A4; margin: 14mm 12mm; }
  * { box-sizing: border-box; }
  body { font-family: -apple-system, "PingFang SC", "Helvetica Neue", Arial, sans-serif;
         color: #1a1a1a; line-height: 1.5; font-size: 12px; margin: 0; }
  h1 { font-size: 22px; margin: 0 0 4px; color: #b3261e; }
  .meta { color: #555; font-size: 11px; margin-bottom: 14px; }
  .meta b { color: #1a1a1a; }
  h2.session { font-size: 15px; background: #f3f0ff; color: #4b2ea6;
               border-left: 4px solid #6c4cd6; padding: 6px 10px; margin: 18px 0 8px;
               border-radius: 3px; }
  .overview { background: #fafafa; border: 1px solid #eee; border-radius: 6px;
              padding: 10px 14px; margin-bottom: 6px; }
  .overview ul { margin: 6px 0 0; padding-left: 18px; }
  .overview li { margin: 2px 0; }
  .card { border: 1px solid #ececec; border-radius: 6px; padding: 8px 12px;
          margin: 6px 0; page-break-inside: avoid; }
  .card .row1 { display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; }
  .booth { font-weight: 700; color: #0a7d3c; background: #eafaf0;
           padding: 1px 7px; border-radius: 4px; white-space: nowrap; font-size: 11px; }
  .title { font-weight: 600; font-size: 12.5px; flex: 1 1 60%; }
  .title a { color: #123; text-decoration: none; }
  .badge { font-size: 10px; font-weight: 700; padding: 1px 6px; border-radius: 4px;
           background: #fff3d6; color: #a6690a; white-space: nowrap; }
  .badge.oral { background: #ffe3e0; color: #b3261e; }
  .authors { color: #666; font-size: 10.5px; margin-top: 2px; }
  .kws { margin-top: 3px; }
  .kw { display: inline-block; font-size: 10px; color: #4b2ea6; background: #f0ecfb;
        padding: 0 6px; border-radius: 3px; margin-right: 4px; }
  .summary { margin-top: 4px; color: #333; font-size: 11px; }
</style>
"""


def esc(s):
    return html.escape(s or "")


def build_html(payload, title):
    posters = payload["posters"]
    groups = defaultdict(list)
    for p in posters:
        key, day, tm = parse_session(p.get("session_time"))
        groups[(key, day, tm)].append(p)
    ordered = sorted(groups.keys(), key=lambda k: k[0])

    kw = ", ".join(payload.get("keywords", []))
    h = [HTML_HEAD, f"<h1>{esc(title)}</h1>"]
    meta = (f"关键词：<b>{esc(kw)}</b>"
            + (f"；必含：{esc(', '.join(payload['require']))}" if payload.get("require") else "")
            + f" &nbsp;|&nbsp; 共 <b>{len(posters)}</b> 篇匹配，分布在 <b>{len(ordered)}</b> 个 session"
            + " &nbsp;|&nbsp; 每个 session 内按展位号升序 · ⭐Spotlight 🎤Oral")
    h.append(f'<div class="meta">{meta}</div>')

    # overview
    h.append('<div class="overview"><b>速览</b><ul>')
    for k in ordered:
        (_, day, tm), n = k, len(groups[k])
        sp = sum(1 for p in groups[k] if is_spot(p))
        h.append(f"<li><b>{esc(day)} · {esc(tm)}</b> — {n} 篇"
                 + (f"，{sp} ⭐/🎤" if sp else "") + "</li>")
    h.append("</ul></div>")

    for k in ordered:
        _, day, tm = k
        items = sorted(groups[k], key=lambda p: (booth_num(p.get("location")), p.get("title", "")))
        h.append(f'<h2 class="session">📅 {esc(day)} · {esc(tm)} · {len(items)} 篇</h2>')
        for p in items:
            badge = type_badge(p)
            badge_cls = "badge oral" if "Oral" in badge else "badge"
            badge_html = f'<span class="{badge_cls}">{esc(badge)}</span>' if badge else ""
            au = esc(authors_label(p.get("authors") or []))
            kws = p.get("matched_keywords") or []
            kws_html = "".join(f'<span class="kw">{esc(k)}</span>' for k in kws)
            summary = esc(p.get("summary_cn", ""))
            h.append('<div class="card">')
            h.append('<div class="row1">'
                     f'<span class="booth">📍 {esc(p.get("location",""))}</span>'
                     f'<span class="title"><a href="{esc(p.get("url"))}">{esc(p.get("title"))}</a></span>'
                     f'{badge_html}</div>')
            if au:
                h.append(f'<div class="authors">👤 {au}</div>')
            if kws_html:
                h.append(f'<div class="kws">🔑 {kws_html}</div>')
            if summary:
                h.append(f'<div class="summary">📝 {summary}</div>')
            h.append("</div>")
    return "\n".join(h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--posters", required=True, help="filter_posters.py output JSON")
    ap.add_argument("--out-md", required=True)
    ap.add_argument("--out-html", required=True)
    ap.add_argument("--title", default="ICML 2026 · Poster 逛会规划 · 按 session 时间排序")
    args = ap.parse_args()

    payload = json.load(open(args.posters, encoding="utf-8"))
    open(args.out_md, "w", encoding="utf-8").write(build_md(payload, args.title))
    open(args.out_html, "w", encoding="utf-8").write(build_html(payload, args.title))
    print(f"WROTE {args.out_md} and {args.out_html}: {len(payload['posters'])} posters.")


if __name__ == "__main__":
    main()
