#!/usr/bin/env python3
"""Filter ICML 2026 posters by keywords, scoring on title / abstract.

Works directly on the self-contained ICML2026_posters.json (each poster already
carries location / session_time / authors / abstract), so no schedule join or
booth fetching is needed.

Usage:
    python filter_posters.py --keywords "sparse attention,KV cache,长上下文" \
        [--require "inference"] [--min-score 2] [--data PATH] [--out PATH]

Keyword matching is case-insensitive substring over title + abstract. A title
hit weighs more than an abstract hit; matching multiple distinct keywords adds a
small bonus. Prints a JSON payload of matched posters (with every field needed
to build the list) to --out.
"""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
DEFAULT_DATA = os.path.join(PROJECT, "src", "ICML2026_posters.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keywords", required=True,
                    help="Comma-separated keywords/phrases (any-match).")
    ap.add_argument("--require", default="",
                    help="Comma-separated terms that must ALL appear (AND filter). Optional.")
    ap.add_argument("--min-score", type=float, default=2.0,
                    help="Minimum score to keep a poster (default 2).")
    ap.add_argument("--data", default=DEFAULT_DATA)
    ap.add_argument("--out", default="-", help="Output JSON path, or - for stdout.")
    args = ap.parse_args()

    kws = [k.strip().lower() for k in args.keywords.split(",") if k.strip()]
    reqs = [r.strip().lower() for r in args.require.split(",") if r.strip()]
    if not kws:
        sys.exit("No keywords provided.")

    data = json.load(open(args.data, encoding="utf-8"))
    posters = data["posters"] if isinstance(data, dict) else data

    results = []
    for p in posters:
        title = (p.get("title") or "").lower()
        abstract = (p.get("abstract") or "").lower()
        alltext = title + " " + abstract

        if reqs and not all(r in alltext for r in reqs):
            continue

        matched, score = [], 0.0
        for kw in kws:
            if kw in title:
                score += 3.0; matched.append(kw)
            elif kw in abstract:
                score += 1.0; matched.append(kw)
        if len(matched) > 1:
            score += 0.5 * (len(matched) - 1)

        if score >= args.min_score:
            authors = p.get("authors") or []
            results.append({
                "id": p.get("id"),
                "url": p.get("url"),
                "title": p.get("title"),
                "authors": authors,
                "type": p.get("type", "Poster"),
                "session_time": p.get("session_time", ""),
                "location": p.get("location", ""),
                "abstract": p.get("abstract", ""),
                "score": round(score, 2),
                "matched_keywords": matched,
                # 中文导读留空：由 Claude 在 build 前根据 abstract 逐条补写（数据无中文字段）。
                "summary_cn": p.get("summary_cn", ""),
            })

    results.sort(key=lambda r: (-r["score"], r["title"]))
    payload = {"n": len(results), "keywords": kws, "require": reqs, "posters": results}
    txt = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out == "-":
        print(txt)
    else:
        open(args.out, "w", encoding="utf-8").write(txt)
        print(f"Matched {len(results)} posters -> {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
