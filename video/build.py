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
PAD_BEFORE, PAD_AFTER = 0.7, 1.2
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
    font = ImageFont.truetype(FONT, 36)
    lines = textwrap.wrap(text, width=82)
    line_h = 48
    band_h = line_h * len(lines) + 40
    top = H - band_h - 16
    draw.rectangle([120, top, W - 120, top + band_h], fill=(22, 22, 22, 218))
    for i, line in enumerate(lines):
        w = draw.textlength(line, font=font)
        draw.text(((W - w) / 2, top + 18 + i * line_h), line, font=font, fill=(244, 244, 244, 255))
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


MOVE_START, MOVE_TIME = 0.4, 2.6   # camera moves only at the start of a scene, then holds


def ease(t_expr, dur):
    """Smoothstep from 0 to 1 between MOVE_START and MOVE_START + MOVE_TIME, as an ffmpeg expression."""
    u = f"clip(({t_expr}-{MOVE_START})/{MOVE_TIME},0,1)"
    return f"({u})*({u})*(3-2*({u}))"


def smooth(t):
    u = min(1.0, max(0.0, (t - MOVE_START) / MOVE_TIME))
    return u * u * (3 - 2 * u)


def fades(total):
    """Fade in from and out to Gray 100 at every scene edge, so sections read as separate beats."""
    return f"fade=t=in:st=0:d=0.35:color=0x161616,fade=t=out:st={total - 0.35:.3f}:d=0.35:color=0x161616"


def zoom_frames(path, total):
    """Raw RGB frames of a smooth zoom into the "How it works" column.

    Drawn with Pillow at sub-pixel precision (ffmpeg's zoompan rounds to whole pixels,
    which makes a slow zoom shake). The visible rectangle moves in a straight line from
    the whole page to the target, so the zoom heads for the column, not the centre.
    """
    src = Image.open(SHOTS / "landing2x.jpg").convert("RGB")
    full = (0.0, 0.0, 3840.0, 2160.0)
    target = (2020.0, 274.5, 3580.0, 1152.0)   # 16:9 window around the right column, ending at the hero's lower edge
    frames = int(round(total * FPS))
    # Frames go straight into ffmpeg through a pipe (raw frames would need several GB on disk).
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-framerate", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-crf", "12", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                            str(path)], stdin=subprocess.PIPE)
    held = None
    for f in range(frames):
        e = smooth(f / FPS)
        if e >= 1.0 and held is not None:
            enc.stdin.write(held)   # the zoom has ended: repeat the last frame
            continue
        box = tuple(a + (b - a) * e for a, b in zip(full, target))
        frame = src.transform((W, H), Image.Transform.EXTENT, box, Image.Resampling.BICUBIC).tobytes()
        if e >= 1.0:
            held = frame
        enc.stdin.write(frame)
    enc.stdin.close()
    if enc.wait() != 0:
        raise SystemExit("zoom encode failed")
    return frames


def divider_card(scene, path):
    img = Image.new("RGB", (W, H), (22, 22, 22))
    d = ImageDraw.Draw(img)
    for i, colour in enumerate([(15, 98, 254), (120, 169, 255), (71, 219, 217)]):
        d.rectangle([160 + i * 34, 430, 160 + i * 34 + 24, 454], fill=colour)
    d.text((160, 480), scene["num"], font=ImageFont.truetype(MONO, 40), fill=(120, 169, 255))
    d.text((160, 530), scene["label"], font=ImageFont.truetype(BOLD, 96), fill=(244, 244, 244))
    d.text((160, 660), scene["sub"], font=ImageFont.truetype(FONT, 40), fill=(198, 198, 198))
    img.save(path, quality=95)


def chime(path, total):
    """A soft two-note chime under each section card, then silence."""
    run(["ffmpeg", "-y", "-v", "error",
         "-f", "lavfi", "-i", "sine=frequency=659.25:sample_rate=22050:duration=1.6",
         "-f", "lavfi", "-i", "sine=frequency=987.77:sample_rate=22050:duration=1.6",
         "-filter_complex",
         "[0:a]volume=0.10,afade=t=out:st=0.05:d=1.5:curve=exp[a];"
         "[1:a]adelay=180,volume=0.07,afade=t=out:st=0.25:d=1.3:curve=exp[b];"
         f"[a][b]amix=inputs=2:normalize=0,apad,atrim=duration={total}[o]",
         "-map", "[o]", str(path)])


def overlay_chain(caps, first_label):
    """ffmpeg filter text that overlays each caption PNG during its time window."""
    chain, label = [], first_label
    for i, (_, start, end) in enumerate(caps):
        nxt = f"v{i}"
        chain.append(f"[{label}][{i + 1}:v]overlay=0:0:enable='between(t,{start:.3f},{end:.3f})'[{nxt}]")
        label = nxt
    return chain, label


DIVIDER_TIME = 2.6


def encode(scene):
    if scene["kind"] == "divider":
        total = DIVIDER_TIME
        wav = AUD / f"{scene['id']}.wav"
        chime(wav, total)
        src = V / f"card_{scene['id']}.jpg"
        divider_card(scene, src)
        tmp, final = OUT / f"{scene['id']}.tmp.mp4", OUT / f"{scene['id']}.mp4"
        run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", str(src), "-vf",
             f"format=yuv420p,loop=-1:1,trim=duration={total},setpts=PTS-STARTPTS,{fades(total)}",
             "-t", str(total), *ENC, str(tmp)])
        tmp.rename(final)
        return final, wav, total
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
        base = f"[0:v]format=yuv420p,loop=-1:1,trim=duration={total},setpts=PTS-STARTPTS[b]"
        inputs = ["-framerate", str(FPS), "-i", str(src)]
        # The cards carry their own text; only the opening card gets captions too.
        if scene["card"] == "end":
            caps, cap_inputs = [], []
    elif kind == "pan" and scene.get("zoom_right"):
        zoom_base = V / "zoom_base.mp4"
        zoom_frames(zoom_base, total)
        base = f"[0:v]format=yuv420p,trim=duration={total},setpts=PTS-STARTPTS[b]"
        inputs = ["-i", str(zoom_base)]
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
        chain.append(f"[{label}]{fades(total)}[f]")
        run(["ffmpeg", "-y", "-v", "error", *inputs, *cap_inputs, "-filter_complex",
             ";".join(filt + chain), "-map", "[f]", "-t", str(total), *ENC, str(tmp)])
        tmp.rename(final)
        return final, wav, total
    chain, label = overlay_chain(caps, "b")
    chain.append(f"[{label}]{fades(total)}[f]")
    run(["ffmpeg", "-y", "-v", "error", *inputs, *cap_inputs, "-filter_complex",
         ";".join([base] + chain), "-map", "[f]", "-t", str(total), *ENC, str(tmp)])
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
         "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-19:TP=-2:LRA=11",
         "-ar", "48000", "-c:a", "aac", "-b:a", "160k", "-shortest",
         str(V / "QuantaMRP_video.mp4")])
    print("total", f"{sum(t for _, _, t in timeline):.1f} s")
    json.dump([[str(f), t] for f, _, t in timeline], open(V / "timeline.json", "w"), indent=1)


if __name__ == "__main__":
    main(set(sys.argv[1:]))
