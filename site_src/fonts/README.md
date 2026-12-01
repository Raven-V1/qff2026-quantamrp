# Fonts for the results viewer

IBM Plex, copyright IBM Corp., licensed under the SIL Open Font License 1.1 (`OFL.txt`, copied
from the package's `LICENSE.txt`). The files are self-hosted so that the site makes no request to
another website (constitution V; research.md R5).

| File | Package (npm) | Path in the package |
|---|---|---|
| `IBMPlexSans-Light-Latin1.woff2` | `@ibm/plex-sans` 2.0.0 | `fonts/split/woff2/` |
| `IBMPlexSans-Regular-Latin1.woff2` | `@ibm/plex-sans` 2.0.0 | `fonts/split/woff2/` |
| `IBMPlexSans-SemiBold-Latin1.woff2` | `@ibm/plex-sans` 2.0.0 | `fonts/split/woff2/` |
| `IBMPlexSans-Regular-Pi.woff2` | `@ibm/plex-sans` 2.0.0 | `fonts/split/woff2/` (arrows, used with a `unicode-range`) |
| `IBMPlexSansCondensed-Light-Latin1.woff2` | `@ibm/plex-sans-condensed` 3.0.0 | `fonts/split/woff2/` |
| `IBMPlexMono-Regular-Latin1.woff2` | `@ibm/plex-mono` 2.5.0 | `fonts/split/woff2/` |

Fetched with `npm pack @ibm/plex-sans@2.0.0 @ibm/plex-sans-condensed@3.0.0 @ibm/plex-mono@2.5.0`
on 2026-12-01 and copied unchanged. The build copies this folder to `site/fonts/` (this README
is not copied).
