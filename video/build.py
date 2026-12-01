"""Build the QuantaMRP video: voice per scene (Piper), caption overlays and cards (Pillow),
one encoded file per scene (ffmpeg), then concat and mux.

    /home/claude/qff2026-quantamrp/.venv-pdf/bin/python /tmp/vid/build.py [scene_id ...]
"""
import json
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, "/tmp/vid")
from scenes import SCENES  # noqa: E402

V = Path("/tmp/vid")
SHOTS, AUD, CAP, OUT = V / "shots", V / "audio", V / "captions", V / "scenes"
for d in (AUD, CAP, OUT):
    d.mkdir(exist_ok=True)
W, H, FPS = 1920, 1080, 30
PAD_BEFORE, PAD_AFTER = 0.6, 0.9
FONT = "/tmp/vid/fonts/IBMPlexSans-Regular-Latin1.ttf"
BOLD = "/tmp/vid/fonts/IBMPlexSans-Bold-Latin1.ttf"
MONO = "/tmp/vid/fonts/IBMPlexMono-Regular-Latin1.ttf"
LOGO = "/home/claude/qff2026-quantamrp/site_src/brand/belvenar-logo-white.png"
ENC = ["-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", str(FPS)]


def run(cmd):
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode != 0:
        print(done.stderr[-3000:])
        raise SystemExit(f"failed: {' '.join(cmd[:6])}")


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          str(path)], capture_output=True, text=True).stdout
    return float(out)


def voice(scene):
    wav = AUD / f"{scene['id']}.wav"
    if not wav.exists():
        subprocess.run(["/tmp/tts/venv/bin/piper", "-m", "/tmp/tts/voice/en-us-lessac-medium.onnx",
                        "--length-scale", "1.05", "--sentence-silence", "0.35", "-f", str(wav)],
                       input=scene["say"], text=True, capture_output=True, check=True)
    return wav


def caption_png(text, path):
    """Bottom caption band: Gray 100 at 85 % opacity, white Plex Sans, at most 3 lines."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, 38)
    lines = textwrap.wrap(text, width=78)
    line_h = 52
    band_h = line_h * len(lines) + 44
    top = H - band_h - 40
    draw.rectangle([120, top, W - 120, top + band_h], fill=(22, 22, 22, 218))
    for i, line in enumerate(lines):
        w = draw.textlength(line, font=font)
        draw.text(((W - w) / 2, top + 22 + i * line_h), line, font=font, fill=(244, 244, 244, 255))
    img.save(path)


def captions(scene, total):
    """Split the caption text at '|' and time each part by its share of characters."""
    parts = [p.strip() for p in scene["show"].split("|")]
    speech = total - PAD_BEFORE - PAD_AFTER
    chars = sum(len(p) for p in parts)
    t = PAD_BEFORE
    out = []
    for i, part in enumerate(parts):
        length = speech * len(part) / chars
        png = CAP / f"{scene['id']}_{i}.png"
        caption_png(part, png)
        end = total if i == len(parts) - 1 else t + length
        out.append((png, 0 if i == 0 else t, end))
        t += length
    return out


def card(kind, path):
    img = Image.new("RGB", (W, H), (22, 22, 22))
    d = ImageDraw.Draw(img)
    # Three-square motif: Blue 60, Sky, Turquoise
    for i, colour in enumerate([(15, 98, 254), (120, 169, 255), (71, 219, 217)]):
        d.rectangle([160 + i * 34, 200, 160 + i * 34 + 24, 224], fill=colour)
    logo = Image.open(LOGO).convert("RGBA")
    logo = logo.resize((int(logo.width * 330 / logo.height), 330), Image.LANCZOS)
    img.paste(logo, (W - 160 - logo.width, 200), logo)
    mono = ImageFont.truetype(MONO, 30)
    if kind == "title":
        d.text((160, 270), "QISKIT FALL FEST 2026  ·  CHALLENGE 1: ROVER ENERGY", font=mono, fill=(198, 198, 198))
        d.text((160, 330), "QuantaMRP", font=ImageFont.truetype(BOLD, 120), fill=(244, 244, 244))
        body = ImageFont.truetype(FONT, 44)
        d.text((160, 500), "Learned terrain costs and a quantum route planner,", font=body, fill=(198, 198, 198))
        d.text((160, 560), "tested honestly. A negative result.", font=body, fill=(198, 198, 198))
        d.text((160, 700), "Carlos Erick Velazquez Villaseñor  ·  Belvenar Analytics", font=mono, fill=(244, 244, 244))
        d.text((160, 750), "Narrated screen recording made with AI assistance. Carlos does not appear on camera.",
               font=ImageFont.truetype(FONT, 30), fill=(198, 198, 198))
    else:
        d.text((160, 270), "THANKS FOR WATCHING", font=mono, fill=(198, 198, 198))
        d.text((160, 330), "QuantaMRP", font=ImageFont.truetype(BOLD, 120), fill=(244, 244, 244))
        link = ImageFont.truetype(MONO, 44)
        d.text((160, 510), "quantamrp.pages.dev", font=link, fill=(120, 169, 255))
        d.text((160, 580), "github.com/Raven-V1/qff2026-quantamrp", font=link, fill=(120, 169, 255))
        small = ImageFont.truetype(FONT, 30)
        lines = ["Narrated screen recording made with AI assistance (Claude, Anthropic).",
                 "Carlos does not appear on camera. Synthetic voice: Piper text to speech, Lessac voice.",
                 "Data: BorealTC (LaRocque et al., IROS 2024). Route maps are constructed scenarios, not real places.",
                 "Costs are a charge proxy in A·s, not energy. No quantum advantage is claimed."]
        for i, line in enumerate(lines):
            d.text((160, 720 + i * 46), line, font=small, fill=(198, 198, 198))
    img.save(path, quality=95)


def ease(t_expr, dur):
    """Smoothstep from 0 to 1 over the scene (after the pad), as an ffmpeg expression."""
    u = f"clip(({t_expr}-{PAD_BEFORE})/({dur}-{PAD_BEFORE}-{PAD_AFTER}),0,1)"
    return f"({u})*({u})*(3-2*({u}))"


def overlay_chain(caps, first_label):
    """ffmpeg filter text that overlays each caption PNG during its time window."""
    chain, label = [], first_label
    for i, (_, start, end) in enumerate(caps):
        nxt = f"v{i}"
        chain.append(f"[{label}][{i + 1}:v]overlay=0:0:enable='between(t,{start:.3f},{end:.3f})'[{nxt}]")
        label = nxt
    return chain, label


def encode(scene):
    wav = voice(scene)
    total = round(duration(wav) + PAD_BEFORE + PAD_AFTER, 2)
    caps = captions(scene, total)
    tmp, final = OUT / f"{scene['id']}.tmp.mp4", OUT / f"{scene['id']}.mp4"
    cap_inputs = []
    for png, _, _ in caps:
        cap_inputs += ["-i", str(png)]
    kind = scene["kind"]
    if kind == "card":
        src = V / f"card_{scene['card']}.jpg"
        card(scene["card"], src)
        base = f"[0:v]format=yuv420p,loop=-1:1,trim=duration={total},fade=t=in:st=0:d=0.5,setpts=PTS-STARTPTS[b]"
        if scene["card"] == "end":
            base = base.replace("[b]", f",fade=t=out:st={total - 0.8}:d=0.8[b]")
        inputs = ["-framerate", str(FPS), "-i", str(src)]
        # The cards carry their own text; only the opening card gets captions too.
        if scene["card"] == "end":
            caps, cap_inputs = [], []
    elif kind == "pan" and scene.get("zoom_right"):
        src = SHOTS / "landing2x.jpg"
        frames = int(total * FPS)
        e = ease("on/30", total)
        zoom = f"1+(2.526-1)*{e}"
        base = (f"[0:v]zoompan=z='{zoom}':x='2060*{e}':y='260*{e}':d={frames}:s={W}x{H}:fps={FPS},"
                f"format=yuv420p,trim=duration={total}[b]")
        inputs = ["-i", str(src)]
    elif kind == "pan":
        src = SHOTS / f"{scene['img']}.jpg"
        y0, y1 = scene["pan"]
        y = f"{y0}+({y1}-{y0})*{ease('t', total)}"
        base = (f"[0:v]loop=-1:1,trim=duration={total},setpts=PTS-STARTPTS,"
                f"crop={W}:{H}:0:'{y}',format=yuv420p[b]")
        inputs = ["-framerate", str(FPS), "-i", str(src)]
    elif kind == "seeds":
        # Three stills of the same window (seed 11, 23, 37 selected), cross-faded in one file.
        y = scene["y"]
        seg = total / 3
        inputs, parts = [], []
        for i, name in enumerate(scene["imgs"]):
            inputs += ["-framerate", str(FPS), "-i", str(SHOTS / f"{name}.jpg")]
        cap_offset = len(scene["imgs"])
        filt = []
        for i in range(3):
            filt.append(f"[{i}:v]loop=-1:1,trim=duration={seg + 0.6:.3f},setpts=PTS-STARTPTS,"
                        f"crop={W}:{H}:0:{y},format=yuv420p[p{i}]")
        filt.append(f"[p0][p1]xfade=transition=fade:duration=0.6:offset={seg - 0.3:.3f}[x1]")
        filt.append(f"[x1][p2]xfade=transition=fade:duration=0.6:offset={2 * seg - 0.6:.3f},"
                    f"trim=duration={total}[b]")
        chain, label = [], "b"
        for i, (_, start, end) in enumerate(caps):
            chain.append(f"[{label}][{i + cap_offset}:v]overlay=0:0:enable='between(t,{start:.3f},{end:.3f})'[v{i}]")
            label = f"v{i}"
        run(["ffmpeg", "-y", "-v", "error", *inputs, *cap_inputs, "-filter_complex",
             ";".join(filt + chain), "-map", f"[{label}]", "-t", str(total), *ENC, str(tmp)])
        tmp.rename(final)
        return final, wav, total
    chain, label = overlay_chain(caps, "b")
    run(["ffmpeg", "-y", "-v", "error", *inputs, *cap_inputs, "-filter_complex",
         ";".join([base] + chain), "-map", f"[{label}]", "-t", str(total), *ENC, str(tmp)])
    tmp.rename(final)
    return final, wav, total


def main(only):
    timeline = []
    for scene in SCENES:
        if only and scene["id"] not in only:
            final = OUT / f"{scene['id']}.mp4"
            timeline.append((final, AUD / f"{scene['id']}.wav", duration(final)))
            continue
        timeline.append(encode(scene))
        print("scene", scene["id"], f"{timeline[-1][2]:.1f} s")
    # Video: concat the scene files without re-encoding.
    (V / "list.txt").write_text("".join(f"file '{f}'\n" for f, _, _ in timeline))
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(V / "list.txt"),
         "-c", "copy", str(V / "video_only.mp4")])
    # Audio: each voice track delayed by the pad and padded to its scene's length.
    inputs, parts = [], []
    for i, (_, wav, total) in enumerate(timeline):
        inputs += ["-i", str(wav)]
        parts.append(f"[{i}:a]aresample=48000,adelay={int(PAD_BEFORE * 1000)}:all=1,apad,"
                     f"atrim=duration={total:.3f}[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(timeline))) + f"concat=n={len(timeline)}:v=0:a=1[a]"
    run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(parts + [mix]),
         "-map", "[a]", "-c:a", "aac", "-b:a", "160k", str(V / "audio.m4a")])
    run(["ffmpeg", "-y", "-v", "error", "-i", str(V / "video_only.mp4"), "-i", str(V / "audio.m4a"),
         "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "copy", "-shortest",
         str(V / "QuantaMRP_video.mp4")])
    print("total", f"{sum(t for _, _, t in timeline):.1f} s")
    json.dump([[str(f), t] for f, _, t in timeline], open(V / "timeline.json", "w"), indent=1)


if __name__ == "__main__":
    main(set(sys.argv[1:]))
