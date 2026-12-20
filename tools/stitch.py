#!/usr/bin/env python3
"""ElevenLabs narration helpers for the AI Frontier Briefing.

  python3 stitch.py segments EDITION_JSON         -> prints a JSON list of narration chunks (one per TTS call)
  python3 stitch.py stitch OUT.mp3 COVER.png SEG1.mp3 SEG2.mp3 ...
      -> joins the chunks with short pauses, normalises loudness to -16 LUFS (podcast standard),
         embeds the cover art and writes a 128 kbps MP3.
"""
import json, os, re, subprocess, sys, tempfile


def clean(t):
    t = re.sub(r"https?://\S+", "", t or "")
    t = t.replace("&", " and ").replace("%", " percent")
    return re.sub(r"\s+", " ", t).strip()


def segments(b):
    """One chunk per TTS call: intro, each story (headline + body + 'what it means for me'), outro.
    ElevenLabs v4 audio tags such as [pause] are allowed inside the text."""
    n = len(b["items"])
    out = []
    first = f"This is the AI Frontier Briefing, {b.get('edition', b.get('date', ''))}. [pause] {b.get('intro', '')}"
    out.append(clean(first))
    for i, it in enumerate(b["items"], 1):
        body = " ".join(p.strip() for p in it["body"].split("\n\n") if p.strip())
        t = f"Story {i} of {n}. {it['headline']}. [pause] {body}"
        if it.get("for_you"):
            t += f" [pause] What this means for me. {it['for_you']}"
        out.append(clean(t))
    if b.get("outro"):
        out.append(clean(b["outro"]))
    return out


def stitch(out_mp3, cover, segs, gap=0.9):
    with tempfile.TemporaryDirectory() as d:
        sil = os.path.join(d, "sil.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                        "-t", str(gap), sil], check=True)
        lst = os.path.join(d, "list.txt")
        with open(lst, "w") as f:
            for i, s in enumerate(segs):
                w = os.path.join(d, f"s{i:02d}.wav")
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", s, "-ac", "1", "-ar", "44100", w], check=True)
                f.write(f"file '{w}'\n")
                if i < len(segs) - 1:
                    f.write(f"file '{sil}'\n")
        joined = os.path.join(d, "joined.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", joined], check=True)
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", joined]
        if cover and os.path.exists(cover):
            cmd += ["-i", cover, "-map", "0:a", "-map", "1:v", "-c:v", "mjpeg", "-disposition:v", "attached_pic",
                    "-metadata:s:v", "title=Cover"]
        cmd += ["-c:a", "libmp3lame", "-b:a", "128k", "-id3v2_version", "3",
                "-metadata", "artist=AI Frontier Briefing", "-metadata", "album=AI Frontier Briefing", out_mp3]
        subprocess.run(cmd, check=True)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out_mp3],
                               capture_output=True, text=True).stdout)
    print(f"{out_mp3}: {dur / 60:.1f} min from {len(segs)} segments")


if __name__ == "__main__":
    if sys.argv[1] == "segments":
        segs = segments(json.load(open(sys.argv[2])))
        print(json.dumps(segs, indent=1))
        print(f"# {len(segs)} segments, {sum(len(s) for s in segs)} characters total", file=sys.stderr)
    elif sys.argv[1] == "stitch":
        stitch(sys.argv[2], sys.argv[3], sys.argv[4:])
