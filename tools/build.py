#!/usr/bin/env python3
"""Build the AI Frontier Briefing: briefing.json -> PDF + MP3 (Kokoro, local CPU).

Usage: python3 build.py briefing.json OUTDIR [--voice af_heart] [--speed 1.0]
Needs: pip install kokoro-onnx soundfile reportlab ; ffmpeg ; model files in ./models
"""
import argparse, json, os, re, subprocess, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = "/usr/share/fonts/truetype/google-fonts/ofl"


# ---------------------------------------------------------------- PDF
def build_pdf(b, path):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                    TableStyle, KeepTogether, HRFlowable)
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    serif, serif_b, sans, sans_i, sans_m = "Times-Roman", "Times-Bold", "Helvetica", "Helvetica-Oblique", "Helvetica-Bold"
    try:
        pdfmetrics.registerFont(TTFont("Crimson", f"{FONT_DIR}/crimsontext/CrimsonText-Regular.ttf"))
        pdfmetrics.registerFont(TTFont("CrimsonSB", f"{FONT_DIR}/crimsontext/CrimsonText-SemiBold.ttf"))
        pdfmetrics.registerFont(TTFont("Fira", f"{FONT_DIR}/firasans/FiraSans-Regular.ttf"))
        pdfmetrics.registerFont(TTFont("FiraI", f"{FONT_DIR}/firasans/FiraSans-Italic.ttf"))
        pdfmetrics.registerFont(TTFont("FiraM", f"{FONT_DIR}/firasans/FiraSans-Medium.ttf"))
        serif, serif_b, sans, sans_i, sans_m = "Crimson", "CrimsonSB", "Fira", "FiraI", "FiraM"
    except Exception as e:
        print("font fallback:", e, file=sys.stderr)

    ink, muted, accent = colors.HexColor("#1F1E1C"), colors.HexColor("#6B6962"), colors.HexColor("#B4532A")
    S = {
        "kicker": ParagraphStyle("k", fontName=sans_m, fontSize=8.5, leading=11, textColor=accent, spaceAfter=4),
        "title": ParagraphStyle("t", fontName=serif_b, fontSize=28, leading=32, textColor=ink, spaceAfter=4),
        "date": ParagraphStyle("d", fontName=sans, fontSize=10, leading=14, textColor=muted, spaceAfter=10),
        "intro": ParagraphStyle("i", fontName=serif, fontSize=14, leading=19, textColor=ink, spaceAfter=6),
        "h": ParagraphStyle("h", fontName=serif_b, fontSize=17, leading=21, textColor=ink, spaceBefore=4, spaceAfter=2),
        "src": ParagraphStyle("s", fontName=sans_m, fontSize=8.5, leading=11, textColor=muted, spaceAfter=6),
        "body": ParagraphStyle("b", fontName=sans, fontSize=10.5, leading=15.5, textColor=ink, spaceAfter=6),
        "you": ParagraphStyle("y", fontName=sans, fontSize=10, leading=14.5, textColor=ink),
        "link": ParagraphStyle("l", fontName=sans, fontSize=9, leading=13, textColor=muted),
    }
    esc = lambda t: (t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    story = [Paragraph("AI FRONTIER BRIEFING", S["kicker"]),
             Paragraph(esc(b.get("title", "What moved this week")), S["title"]),
             Paragraph(esc(b.get("edition", b.get("date", ""))), S["date"]),
             HRFlowable(width="100%", thickness=0.6, color=muted, spaceAfter=10)]
    if b.get("intro"):
        story += [Paragraph(esc(b["intro"]), S["intro"]), Spacer(1, 8)]

    for n, it in enumerate(b["items"], 1):
        block = [HRFlowable(width="100%", thickness=0.3, color=colors.HexColor("#D8D6CF"), spaceBefore=6, spaceAfter=8),
                 Paragraph(f"{n}. {esc(it['headline'])}", S["h"]),
                 Paragraph(esc(it.get("source", "")).upper(), S["src"])]
        paras = [p for p in it["body"].split("\n\n") if p.strip()]
        block += [Paragraph(esc(paras[0]), S["body"])]
        rest = [Paragraph(esc(p), S["body"]) for p in paras[1:]]
        story.append(KeepTogether(block))
        story += rest
        if it.get("for_you"):
            box = Table([[Paragraph(f"<font name='{sans_m}' color='#B4532A'>Why it matters for you</font><br/>{esc(it['for_you'])}", S["you"])]],
                        colWidths=[170 * mm])
            box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F6F3EC")),
                                     ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                                     ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
            story += [Spacer(1, 2), box, Spacer(1, 6)]
        for l in it.get("links", []):
            story.append(Paragraph(f"<link href='{esc(l['url'])}' color='#B4532A'>{esc(l['title'])}</link>", S["link"]))
        story.append(Spacer(1, 6))

    if b.get("outro"):
        story += [HRFlowable(width="100%", thickness=0.6, color=muted, spaceBefore=8, spaceAfter=8),
                  Paragraph(esc(b["outro"]), S["intro"])]

    def footer(c, d):
        c.saveState(); c.setFont(sans, 8); c.setFillColor(muted)
        c.drawString(20 * mm, 12 * mm, f"AI Frontier Briefing · {b.get('date', '')}")
        c.drawRightString(190 * mm, 12 * mm, str(d.page)); c.restoreState()

    SimpleDocTemplate(path, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm,
                      bottomMargin=20 * mm, title=b.get("title", "AI Frontier Briefing"),
                      author="AI Frontier Briefing").build(story, onFirstPage=footer, onLaterPages=footer)


# ---------------------------------------------------------------- AUDIO
def speakable(t):
    t = re.sub(r"https?://\S+", "", t or "")
    t = t.replace("&", " and ").replace("%", " percent").replace("~", "about ")
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def script_segments(b):
    """List of (text, pause_after_seconds)."""
    seg = [(f"AI Frontier Briefing. {b.get('edition', b.get('date', ''))}.", 0.6)]
    if b.get("intro"): seg.append((b["intro"], 1.0))
    n = len(b["items"])
    for i, it in enumerate(b["items"], 1):
        seg.append((f"Story {i} of {n}. {it['headline']}.", 0.5))
        for p in [p for p in it["body"].split("\n\n") if p.strip()]:
            seg.append((p, 0.35))
        if it.get("for_you"): seg.append((f"Why it matters for you. {it['for_you']}", 1.1))
    if b.get("outro"): seg.append((b["outro"], 0.5))
    return [(speakable(t), p) for t, p in seg if speakable(t)]


def build_mp3(b, path, voice, speed):
    from kokoro_onnx import Kokoro
    k = Kokoro(os.path.join(HERE, "models/kokoro-v1.0.onnx"), os.path.join(HERE, "models/voices-v1.0.bin"))
    out, sr, t0 = [], 24000, time.time()
    segs = script_segments(b)
    for i, (text, pause) in enumerate(segs, 1):
        a, sr = k.create(text, voice=voice, speed=speed, lang="en-us")
        out += [a.astype(np.float32), np.zeros(int(sr * pause), dtype=np.float32)]
        print(f"  audio {i}/{len(segs)}", file=sys.stderr, flush=True)
    audio = np.concatenate(out)
    wav = path[:-4] + ".wav"
    import soundfile as sf
    sf.write(wav, audio, sr)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-ac", "1", "-b:a", "80k",
                    "-metadata", f"title=AI Frontier Briefing {b.get('date', '')}",
                    "-metadata", "artist=AI Frontier Briefing", path], check=True)
    os.remove(wav)
    print(f"audio: {len(audio) / sr / 60:.1f} min, rendered in {(time.time() - t0) / 60:.1f} min", file=sys.stderr)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("json"); ap.add_argument("outdir")
    ap.add_argument("--voice", default="af_heart"); ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--skip-audio", action="store_true")
    a = ap.parse_args()
    b = json.load(open(a.json))
    os.makedirs(a.outdir, exist_ok=True)
    base = os.path.join(a.outdir, f"AI Frontier Briefing {b.get('date', '')}".strip())
    build_pdf(b, base + ".pdf"); print("pdf:", base + ".pdf")
    if not a.skip_audio:
        build_mp3(b, base + ".mp3", a.voice, a.speed); print("mp3:", base + ".mp3")
