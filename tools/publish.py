#!/usr/bin/env python3
"""Add one episode to the AI Frontier Briefing GitHub Pages repo and rebuild feed.xml + index.html.

Usage: python3 publish.py REPO_DIR EDITION_JSON MP3 [--pdf PDF] [--base-url URL]
"""
import argparse, datetime as dt, email.utils, html, json, os, shutil, subprocess

KEEP = 52  # newest episodes kept in the feed and the repo


def duration_secs(mp3):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp3],
                         capture_output=True, text=True, check=True).stdout.strip()
    return int(round(float(out)))


def hms(s):
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo"); ap.add_argument("edition"); ap.add_argument("mp3")
    ap.add_argument("--pdf"); ap.add_argument("--base-url", default="https://piyushgenwa.github.io/ai-briefing")
    a = ap.parse_args()
    b = json.load(open(a.edition))
    base = a.base_url.rstrip("/")
    date = b["date"]
    os.makedirs(os.path.join(a.repo, "episodes"), exist_ok=True)
    mp3_rel = f"episodes/{date}.mp3"
    shutil.copyfile(a.mp3, os.path.join(a.repo, mp3_rel))
    pdf_rel = None
    if a.pdf:
        pdf_rel = f"episodes/{date}.pdf"
        shutil.copyfile(a.pdf, os.path.join(a.repo, pdf_rel))

    idx_path = os.path.join(a.repo, "episodes.json")
    eps = json.load(open(idx_path)) if os.path.exists(idx_path) else []
    eps = [e for e in eps if e["date"] != date]
    headlines = [it["headline"] for it in b.get("items", [])]
    # Published Sunday 06:00 Prague time is fine as an approximation; use the run time.
    pub = email.utils.format_datetime(dt.datetime.now(dt.timezone.utc))
    eps.append({
        "date": date, "title": b.get("title", "AI Frontier Briefing"), "edition": b.get("edition", date),
        "intro": b.get("intro", ""), "headlines": headlines,
        "links": [l for it in b.get("items", []) for l in it.get("links", [])],
        "mp3": mp3_rel, "pdf": pdf_rel, "bytes": os.path.getsize(os.path.join(a.repo, mp3_rel)),
        "secs": duration_secs(os.path.join(a.repo, mp3_rel)), "pub": pub,
    })
    eps.sort(key=lambda e: e["date"], reverse=True)
    for old in eps[KEEP:]:
        for k in ("mp3", "pdf"):
            if old.get(k) and os.path.exists(os.path.join(a.repo, old[k])):
                os.remove(os.path.join(a.repo, old[k]))
    eps = eps[:KEEP]
    json.dump(eps, open(idx_path, "w"), indent=1)

    x = html.escape
    items = []
    for e in eps:
        desc = e["intro"] + "\n\nIn this episode:\n" + "\n".join(f"{i}. {h}" for i, h in enumerate(e["headlines"], 1))
        if e.get("pdf"):
            desc += f"\n\nPDF with all sources: {base}/{e['pdf']}"
        desc += "\n\nSources:\n" + "\n".join(f"- {l['title']}: {l['url']}" for l in e.get("links", []))
        items.append(f"""    <item>
      <title>{x(e['edition'])}: {x(e['title'])}</title>
      <description>{x(desc)}</description>
      <enclosure url="{base}/{e['mp3']}" length="{e['bytes']}" type="audio/mpeg"/>
      <guid isPermaLink="false">ai-frontier-briefing-{e['date']}</guid>
      <pubDate>{e['pub']}</pubDate>
      <itunes:duration>{hms(e['secs'])}</itunes:duration>
      <itunes:explicit>false</itunes:explicit>
      <link>{base}/</link>
    </item>""")
    feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>AI Frontier Briefing</title>
    <link>{base}/</link>
    <atom:link href="{base}/feed.xml" rel="self" type="application/rss+xml"/>
    <description>A weekly, personal briefing on what moved at the AI frontier, narrated in Piyush's own (cloned) voice. AI-generated from primary sources.</description>
    <language>en</language>
    <itunes:author>Piyush Genwa</itunes:author>
    <itunes:image href="{base}/cover.png"/>
    <itunes:category text="Technology"/>
    <itunes:explicit>false</itunes:explicit>
    <itunes:block>Yes</itunes:block>
{chr(10).join(items)}
  </channel>
</rss>
"""
    open(os.path.join(a.repo, "feed.xml"), "w").write(feed)

    rows = "\n".join(
        f"""<article><h2>{x(e['edition'])}</h2><p class="t">{x(e['title'])}</p>
<audio controls preload="none" src="{e['mp3']}"></audio>
<p class="m">{e['secs'] // 60} min{' · <a href="' + e['pdf'] + '">PDF with sources</a>' if e.get('pdf') else ''}</p></article>"""
        for e in eps)
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>AI Frontier Briefing</title>
<link rel="alternate" type="application/rss+xml" title="AI Frontier Briefing" href="feed.xml">
<style>
body{{margin:0 auto;max-width:640px;padding:32px 20px;font-family:-apple-system,"Segoe UI",Helvetica,Arial,sans-serif;color:#1F1E1C;background:#FBF9F5}}
h1,h2{{font-family:Georgia,"Times New Roman",serif;font-weight:600}} h1{{font-size:30px;margin:0 0 6px}} h2{{font-size:19px;margin:0 0 2px}}
.k{{color:#B4532A;font-size:12px;letter-spacing:.08em;text-transform:uppercase}} .sub{{color:#6B6962;font-size:14px}}
article{{border-top:1px solid #E2DFD8;padding:18px 0}} .t{{margin:0 0 10px}} .m{{color:#6B6962;font-size:13px}} audio{{width:100%}}
code{{background:#F0ECE4;padding:2px 6px;border-radius:4px;font-size:13px;word-break:break-all}} a{{color:#B4532A}}
</style></head><body>
<p class="k">Weekly · personal</p><h1>AI Frontier Briefing</h1>
<p class="sub">Add to any podcast app with this feed URL: <code>{base}/feed.xml</code></p>
{rows}
</body></html>
"""
    open(os.path.join(a.repo, "index.html"), "w").write(page)
    open(os.path.join(a.repo, ".nojekyll"), "w").close()
    print(f"published {date}: {len(eps)} episodes in feed")


if __name__ == "__main__":
    main()
