# Project video: how it was made

`QuantaMRP_Challenge01_video.mp4` (about 3 min 30 s, 1920 x 1080, 30 fps) is a narrated screen recording
of the results viewer, made with AI assistance (Claude, Anthropic). Carlos does not appear on camera. The
video file itself is not stored in this repository; it is published on YouTube (link in the README once
uploaded).

- `scenes.py`: what each scene shows, the narration text (`say`, spelled for the voice) and the captions
  (`show`). Every number said or shown is taken from the results viewer, which reads the committed results.
- `build.py`: the build record. It screenshots the local site (Playwright, Chrome), speaks each scene with
  Piper text to speech (voice `en-us-lessac-medium`, release v0.0.2 of rhasspy/piper on GitHub), draws the
  captions and the title and end cards with Pillow and IBM Plex, and encodes one file per scene with ffmpeg
  before joining them. Paths point to the temporary build folder used on 2026-12-01.

Voice: synthetic (Piper, Lessac voice, trained on the Lessac Blizzard 2013 data; non-commercial use).
