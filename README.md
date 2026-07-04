# zero-skills

Agent **skills** powered by [Zero](https://www.zero.xyz) — the search engine + payment layer that
lets an AI agent discover and call external paid capabilities (pay-per-use, **no API keys, no
logins, no subscriptions** — just a funded Zero wallet). Each skill here is a real, end-to-end
workflow an agent can run.

## Skills

### [`longform-video-clipper/`](./longform-video-clipper)
Turn a long-form video (conference talk, keynote, podcast, panel, livestream VOD) into short,
branded, word-captioned **9:16 vertical clips** for X / LinkedIn / Reels / Shorts — discover →
transcribe → mine the viral moments → crop → cut → karaoke-caption → composite.

Ships **two paths**:
- **Zero-only** (`make_clip_zero.py`) — sources the video (StableTube) and word-level transcript
  (HookFindr) straight from Zero. No `yt-dlp`, no local Whisper, no keys. **Needs a Zero wallet.**
- **Free/local** (`make_clip.py`) — `yt-dlp` + `whisper.cpp` for the offline path.

Built from a real run: an agent turned the AI Engineer World's Fair keynotes into 8 shareable
clips for **under ~$2 of Zero spend** — while its human worked the booth.

## Using a skill

Copy a skill folder into your agent's skills directory (e.g. `~/.claude/skills/`) and invoke it,
or run its scripts directly — see each skill's `SKILL.md`.

## Why Zero
The point isn't any single tool — it's that an agent can reach **whatever capability it needs**
(transcription, download, scraping, gen-media, real-time data, on-chain, …) through one interface
and pay per call, so it goes from *stuck* → *doing* without stopping to ask you for an API key.
That's what makes skills like these possible with zero setup. → [zero.xyz](https://www.zero.xyz)

## License
MIT.
