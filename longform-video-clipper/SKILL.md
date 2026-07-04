---
name: longform-video-clipper
description: Use when turning a long-form video (conference talk, keynote, podcast, panel, livestream VOD) into short vertical social clips for X / LinkedIn / Reels / Shorts — finding the viral moments, cutting them, and rendering branded 9:16 clips with word-synced karaoke captions. Works from a YouTube URL or any video file.
---

# Long-form video → viral vertical clips

Turn hours of talk/podcast footage into a set of punchy, captioned 9:16 clips. The hard parts
are **finding the moments** (semantic, not keyword) and **producing clean clips at scale**
(consistent crop, accurate captions, no black frames, complete thoughts). This skill encodes a
pipeline that does both, with deterministic scripts so every clip renders identically.

## The shape of the work

```
DISCOVER → TRANSCRIBE → MINE (find viral moments) → [human picks] → CROP (once per source)
        → CUT → CAPTION (word-synced) → COMPOSITE (9:16 + bumpers) → HOST/REVIEW
```

Two ways to source the raw material (video + transcript); rendering is always local ffmpeg+PIL:
- **Zero-only (`make_clip_zero.py`) — no yt-dlp, no local whisper.** The video and word-level
  transcript both come from **Zero** capabilities (pay-per-use, no API keys/logins/installs — just
  an authenticated Zero wallet). Use this when you want zero local setup, a locked-down/ephemeral
  box where yt-dlp isn't available, or a fully-attributable "made with Zero" pipeline. See
  **"Zero-only mode"** below. **This path requires Zero** (`zero auth whoami` must succeed).
- **Free & local (`make_clip.py`):** `yt-dlp` (segment download + auto-subs) + `whisper.cpp`
  (word-level timing). Cheaper/offline, but yt-dlp is an unofficial scraper (breaks on YouTube
  changes, needs a JS runtime, blocked in some envs) — that fragility is exactly why the Zero
  path is the robust default. Always `zero search` before assuming something needs a paid API.

## 0. Preflight (once)

- `ffmpeg`/`ffprobe` with **libx264 + libvpx-vp9** (`ffmpeg -encoders | grep -E 'libx264|libvpx-vp9'`).
  Reinstall ffmpeg if `drawtext`/`subtitles` are missing — but this pipeline renders all text as
  PIL PNG overlays, so it does **not** need libfreetype/libass in ffmpeg.
- `whisper.cpp`: `whisper-cli` on PATH + a model (`ggml-small.en.bin` is enough; set
  `WHISPER_MODEL=/path/to/model.bin`). small.en makes proper-noun errors — you WILL hand-correct.
- `pip install yt-dlp Pillow`. yt-dlp needs a JS runtime for some formats (`deno` optional).
- Fonts: put `Inter-Bold.ttf`, `Inter-SemiBold.ttf`, `Inter-Regular.ttf` in a dir and set
  `BRAND_FONT_DIR`. Download real TTFs from the jsDelivr fontsource CDN (GitHub "raw" links often
  return HTML error pages that PIL can't load — verify with `file *.ttf`).
- Brand (all optional env vars, read by `render_karaoke.py`): `BRAND_ACCENT="R,G,B"` (caption
  highlight), `BRAND_WORDMARK=/path/white-logo.png` (transparent bg), `BRAND_HANDLE="@you"`.

## 1. Discover the source(s)

- One known talk → just grab its YouTube URL / file. Skip to step 2.
- A channel / event with many talks → enumerate and shortlist. Use **Zero: "YouTube Channel
  Videos"** (AnyAPI ~\$0.002, `sort=latest|popular`, cursor pagination) to list videos with
  titles/dates, or `yt-dlp --flat-playlist -J <channel/playlist URL>`.
- **Watch the layout trap:** the freshest uploads of a conference are often the *online track*
  (screen-share + tiny webcam PiP — crops to a slide, not a face). The punchy stage footage is
  usually in the **keynote livestream VODs** or main-stage/company playlists. Check a thumbnail
  (`https://i.ytimg.com/vi/<id>/maxresdefault.jpg`) before committing — a stage shot has the
  speaker on camera; an online-track thumbnail is a title card.

## 2. Transcribe (for mining)

- Cheapest & best: `yt-dlp --skip-download --write-auto-subs --sub-langs en --sub-format vtt`
  → a word-timestamped VTT, **free**. Clean it with `scripts/parse_vtt.py <file.vtt> <out.txt>`
  (dedupes rolling captions → `[H:MM:SS] text` blocks).
- Or **Zero transcript APIs** (glim.sh / AnyAPI / Influship, ~\$0.002–0.01/video) if yt-dlp subs
  aren't available. `zero search "youtube transcript timestamps vtt"`.
- Transcripts have **no punctuation intent and mangled proper nouns**. That's fine for *mining*
  (you read for claims); you re-transcribe + hand-correct at render time.

## 3. Mine for viral moments

This is the value step. Read transcripts **semantically** (not grep). For a long VOD, first build
a **speaker map** so you only mine the segments worth mining:

- `scripts/speaker_map.py <transcript.txt> "<label>"` scans for MC/intro cues ("please welcome",
  "give it up for", self-intros) → a rough schedule of who speaks when. Slice each marquee
  speaker's segment and mine only those (turns 9 hours into a handful of 20–40 min windows).

Score each candidate moment on 5 axes (1–5): **contrarian** (attacks a consensus), **insider**
(numbers nobody publishes / against-interest confession), **prediction** (dated, falsifiable),
**gravity** (name/lab recognition), **punch** (laugh/gasp/"screenshot this"). Hard filters: must
be **self-contained** (hook in first ~5s), **30–60s** between clean sentence boundaries,
**audio-first** (lands without seeing a slide), **accurately quotable**.

See `references/mining-rubric.md` for the full rubric + calibration anchors to paste into
sub-agents. Fan out one agent per speaker/segment for parallel mining; the orchestrator
re-scores the top candidates itself for consistency.

**Boundary rules (learned the hard way):**
- **IN = cold-open on the punch**, not the setup ("so", "um", "you know"). The setup is the
  caption hook's job, not the clip's.
- **OUT = end on the COMPLETE THOUGHT / payoff sentence, not the punchy line before it.** Bias
  *longer*. A clip that lands the takeaway ("…so the real skill is deciding where to spend it")
  beats a tighter one that trails off. Always **pin the last word's end-time with word-level
  whisper and pad the cut ~0.4s past it** — tail-clipping is the #1 recurring bug.

Present a **candidate board** (quote, timestamp link, scores, draft hooks) and let the human pick.

## 4. Set the crop — ONCE per source

The speaker sits in a **fixed** region of the broadcast frame for a whole talk. Don't re-detect
per clip (auto-detectors drift, and they break on jump-cut concats because every frame looks
"in motion"). Instead:

- Open `assets/crop_tool.html` in a browser (serve it next to a reference frame, or `file://`),
  load a representative frame of the talk, drag a **square** box onto the speaker (avoid animated
  backdrop graphics / lower-third tickers at the edges), copy the `crop=W:H:X:Y` string.
- Reuse that **one crop string** for every clip from that source.
- `scripts/detect_crop.py <clip.mp4>` is an optional auto-first-guess (motion + tint detection:
  the speaker moves, the graphic border is static). Treat it as a starting point, confirm by eye.
- Different layout (fireside two-shot, screen-share) → different crop or a different composite;
  the single-speaker square assumes a speaker-dominant shot.

## 5. Cut + caption + composite (one command per clip)

`scripts/make_clip.py` does everything deterministically. The **caller supplies the judgment**
(in/out, corrected text, hook); the script does the mechanics:

```
python3 scripts/make_clip.py \
  --raw source.mp4 --id c1 --slug jane_hook \
  --in 393.1 --out 431.6 \
  --crop 388:388:36:654 \
  --speaker "Jane Doe" --company "ACME" \
  --head1 "The hook line" --head2 "second line (non-spoiler)" \
  --clean "Verbatim-ish, PROPER-NOUN-CORRECTED transcript of exactly what is said in [in,out]."
```

For a YouTube source, get `source.mp4` (or just the segment) first with:
```
yt-dlp -f "bv*[height<=1080]+ba/b[height<=1080]" --merge-output-format mp4 \
  --download-sections "*HH:MM:SS-HH:MM:SS" -o "source.%(ext)s" "<url>"
```
(Use `--merge-output-format mp4` — the default webm merge can fail. Delete a stale file before
re-downloading with a longer range; `--download-sections` is cached by output name.)

What make_clip does: cut → word-level whisper → **align your clean text to whisper onsets**
(clean display text + real timing; `align_words.py`) → per-word karaoke overlays
(`render_karaoke.py`) → one transparent caption track → composite: 1080×1920, square speaker crop
centered, dark top/bottom **bumpers** (speaker chyron + hook up top, karaoke captions + wordmark
below). Writes `out/<slug>.mp4`.

**The `--clean` text must match ALL spoken audio in the window.** If you omit something the
speaker actually says (a tangent, an aside), the aligner has nothing to place there and captions
**vanish for that stretch**. Either caption everything, or jump-cut the tangent out of the audio
first (see references/gotchas.md).

## Zero-only mode (`make_clip_zero.py`) — the "needs Zero" path

Same judgment inputs as `make_clip.py`, but you pass a **`--url`** instead of a local `--raw`
file, and the script sources everything from Zero — **no yt-dlp, no local whisper**:

```bash
export BRAND_FONT_DIR=~/fonts BRAND_ACCENT="60,200,75" BRAND_WORDMARK=~/logo.png BRAND_HANDLE="@you"
python3 scripts/make_clip_zero.py \
  --url "https://www.youtube.com/watch?v=ID" \
  --id c1 --slug my_clip --in 389 --out 404 --crop 388:388:36:654 \
  --speaker "Jane Doe" --company "ACME" --head1 "Hook" --head2 "line" \
  --clean "corrected transcript of what's said in [in,out]"
```

It calls two Zero capabilities (both **cached per video URL** — N clips from one talk pay ONCE):

| Step | Zero capability | slug | ~price |
|---|---|---|---|
| word-level transcript | **HookFindr Video Transcription** | `hookfindr-video-transcription-7eabe575` | \$0.05 |
| mp4 download | **StableTube YouTube Video Downloader** | `stabletube-youtube-video-downloader-edae78f6` | \$0.20 |

Then locally: filter the transcript words to `[in,out]`, align your corrected `--clean` text to
their onsets (`align_words.py`), cut, render karaoke, composite. Requires `zero auth whoami` to
succeed + a funded wallet — **so the skill genuinely needs Zero to run this path.**

Caveats (documented in the script): (1) HookFindr may return YouTube's *native* auto-captions,
which are slightly **word-scrambled** — `align_words.py` tolerates it (aligns your clean text to
onsets + enforces monotonic timing), but expect minor caption bunching vs whisper; its Whisper
fallback (caption-less sources) is cleaner. (2) **Hardcoded slugs churn** — if a call 404s,
`zero search "video transcription word-level timestamps"` / `"youtube video download mp4"` and
update the constants (or set `ZERO_TRANSCRIBE_CAP` / `ZERO_DOWNLOAD_CAP`). (3) StableTube can't
practically pull multi-hour VODs — for those, clip an individual talk upload, or use the local
`yt-dlp --download-sections` path.

## 6. Host / review

Serve `out/` however you like. We used `tailscale serve` for a tailnet-only review gallery
(posters + `preload="none"` so the page doesn't try to download every video at once). A simple
`python3 -m http.server` + an index page with `<video poster=... preload="none">` works too.

## Zero capabilities (what we actually paid for)

All optional — the whole pipeline can run free on yt-dlp + whisper. We used Zero for
discovery/transcripts before switching downloads to yt-dlp:

| Need | Zero capability (family) | ~price | Notes |
|---|---|---|---|
| List a channel's videos | AnyAPI **YouTube Channel Videos** | \$0.002 | `sort=latest/popular`, cursor pagination |
| List playlists / playlist videos | AnyAPI **YouTube Channel Playlists / Playlist** | \$0.002 | map an event's tracks |
| Video transcript | **glim.sh / AnyAPI / Influship YouTube Transcript** | \$0.002–0.01 | timestamped; yt-dlp subs are the free alt |
| Segment / full download | **StableTube YouTube Downloader** | \$0.05–0.20 | async (poll job); **yt-dlp replaced this for free** |
| Discourse temperature check | AnyAPI **Twitter/X Search** | \$0.01 | see what's currently getting engagement |

Total Zero spend for an 8-clip run: **well under \$2** (metadata + ~20 transcripts + a few
discourse checks + a couple downloads before switching to yt-dlp). Always `zero search` for the
current capability + price; tokens/prices churn. Review every paid call (`zero review …`).

## Gotchas (all learned on a real run — see references/gotchas.md)

- **Black frame-0:** the video's first frame PTS can be >0, so the dark background shows through
  the square for one frame. Fixed in the composite with `setpts=PTS-STARTPTS` + `fps=30`.
- **Tail-clipping:** pin the last word's end-time and pad ~0.4s; don't trust the mined `t_end`.
- **Caption gaps:** `--clean` must cover ALL spoken audio in the window.
- **Fixed crop per source:** define once (crop tool), reuse; never re-detect per clip.
- **ASR proper nouns:** small.en mangles names ("Claude Code"→"cloud code", "DeepMind"→"deep
  mind", "AlphaZero"→"alpha zero"). Correct them in `--clean`; captions are burned in.
- **Fonts:** verify downloaded TTFs are real fonts (`file *.ttf`), not HTML error pages.
- **Complete thoughts:** bias longer; land the payoff sentence.

## Files

- `scripts/make_clip_zero.py` — **Zero-only** one-clip pipeline (video + transcript from Zero; needs a Zero wallet)
- `scripts/make_clip.py` — free/local one-clip pipeline (yt-dlp + whisper.cpp)
- `scripts/align_words.py` — align human-corrected text to whisper word onsets
- `scripts/render_karaoke.py` — PIL overlays: bumpers + per-word karaoke caption states (brandable)
- `scripts/detect_crop.py` — optional motion+tint auto-crop first guess
- `scripts/speaker_map.py` — MC-intro scanner → speaker schedule for long VODs
- `scripts/parse_vtt.py` — clean yt-dlp auto-sub VTT → timestamped text
- `assets/crop_tool.html` — interactive square-crop picker (drag on a frame → crop string)
- `references/mining-rubric.md` — full viral-moment rubric + calibration anchors for sub-agents
- `references/gotchas.md` — detailed failure modes + fixes
