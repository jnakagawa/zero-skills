# Gotchas & fixes (from a real 8-clip run)

Every one of these cost a review cycle. They're baked into `make_clip.py` where possible; the
rest are process rules.

## 1. Black frame-0 (video square black, bumpers show)
**Symptom:** at timestamp 00:00 the speaker square is black while the top/bottom bumpers render.
**Cause:** the cut video's first frame PTS is slightly > 0, so at the background's t=0 tick the
dark bg shows *through* the square before the video's first frame arrives. Intermittent
(depends on where the cut lands).
**Fix (in composite):** `[0:v]crop=…,scale=…,fps=30,setpts=PTS-STARTPTS` — resets the video to
start at exactly t=0 so a real frame exists at frame 0. Verify:
`ffmpeg -i clip.mp4 -vf "select=eq(n\,0)" -frames:v 1 f0.png` then check the square region isn't
~10 (pure bg). Note: genuinely dark footage (dark clothes/dim light) reads ~11 too but shows the
speaker — look at the frame, don't just threshold.

## 2. Tail-clipping (last words cut off)
**Symptom:** clip ends mid-word / misses the payoff ("…just by playing against—").
**Cause:** the mined `t_end` (or a tight `--out`) lands before the last word finishes; whisper
alignment can also push the final word slightly past a too-short clip.
**Fix (process):** before finalizing, word-level whisper the end region, find the last word's
END time, set `--out` ~0.4s past it. Bias the OUT toward the complete thought, not the punchy
line just before it.

## 3. Caption gaps mid-clip
**Symptom:** captions freeze/disappear for a stretch (e.g. ~10s), then resume.
**Cause:** `--clean` omitted something the speaker actually says (a tangent), so the aligner has
no words to place there → a gap. (Aligner interpolates across the missing span.)
**Fix:** caption **all** spoken audio in [in,out]. If a tangent is filler you want gone, jump-cut
it out of the *audio* first (cut two sub-segments, concat), then `--clean` matches the shorter
audio. Verify: no gap > ~2s between consecutive aligned word onsets.

## 4. Crop drift / wrong crop on jump-cut clips
**Symptom:** auto-crop grabs a too-wide box or the wrong region on a concatenated (jump-cut) clip.
**Cause:** motion-based auto-crop assumes one continuous shot; across concatenated segments every
region looks "in motion" (and the slide changes too), so it can't isolate the speaker window.
**Fix:** define the crop **once** on a single continuous frame (crop tool), lock it, reuse for
every clip from that source — including concats. The speaker inset is fixed for a whole talk.

## 5. Layout traps
- **Online-track vs stage:** the freshest conference uploads are often screen-share + tiny webcam
  PiP (crops to a slide). Stage footage lives in keynote VODs / main-stage playlists. Check
  thumbnails before committing a whole batch.
- **Fireside two-shots / screen-shares:** the single-speaker square crop doesn't fit. Use a
  different crop (or a different composite: full-frame letterbox, or dual-crop).
- **Animated backdrop graphics:** decorative triangles/tickers drift across the stage backdrop
  and can enter the crop at some moments. A slightly tighter crop helps but can't always remove
  one that sits inside the speaker's region — pick the crop on a frame where it's visible.

## 6. ASR proper nouns (burned-in, so they must be right)
small.en mangles names: "Claude Code"→"cloud code", "DeepMind"→"deep mind", "AlphaZero"→"alpha
zero", "Codex"→"code X", "Sonnet"→"SANA". Always hand-correct in `--clean`; the karaoke keeps
whisper's *timing* but your *text* (via `align_words.py`), so clean text + real onsets.

## 7. Fonts that aren't fonts
GitHub "raw" font URLs often return an HTML error page; PIL then throws "unknown file format".
Download static TTFs from the jsDelivr fontsource CDN and verify with `file *.ttf` (should say
"TrueType Font data", not "HTML document").

## 8. yt-dlp download quirks
- Use `--merge-output-format mp4`; the default webm merge can fail (`ffmpeg exited with code`).
- `--download-sections "*HH:MM:SS-HH:MM:SS"` is cached by output filename — delete a stale file
  before re-downloading a longer range, or it silently reuses the short one.
- Some formats need a JS runtime (install `deno`), else you get a deprecation warning + missing
  formats.

## 9. Review-gallery page won't load
`preload="auto"` on many `<video>` tags makes the browser download every clip at once → the page
stalls, especially on mobile. Use `preload="none"` + a real `poster` image per clip.

## 10. Render performance
Don't stack one `overlay` filter per caption word (200+ overlays = slow, huge filtergraph).
Render the captions as a **single transparent vp9 track** (concat the per-word PNGs with
`duration` entries + a blank filler for gaps) and overlay it once. `make_clip.py` does this.
