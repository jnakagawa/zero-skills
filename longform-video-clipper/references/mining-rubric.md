# Mining rubric — finding viral clip moments

Paste this into each mining sub-agent so scores are comparable across segments.

## What makes a moment viral (score 1–5 each, sum = /25)

| Axis | 5 looks like |
|---|---|
| **contrarian** | Directly attacks a consensus the audience holds ("fine-tuning is dead", "your evals are theater", "RAG is dead") |
| **insider** | Numbers nobody publishes: real costs, failure rates, scale, "we tried X at [lab] and it broke" — specifics, not vague "best results" |
| **prediction** | Dated, falsifiable, stakes-y — quote-tweet bait for agreers AND dunkers |
| **gravity** | Big name / big-lab affiliation (adds first-1000-impressions lift) |
| **punch** | Laugh line, gasp line, "screenshot this"; identity-threatening or myth-busting |

## Calibration anchors (score against these)

- **~22/25** — a marquee speaker: *"The hottest new programming language is English. We're all
  writing code for a compiler nobody understands, and the people best at it never learned to
  code."* → contrarian 5, insider 3, prediction 3, gravity 5, punch 5.
- **~9/25 (reject)** — *"We found combining retrieval with fine-tuning gave the best results on
  our internal benchmarks, so evaluate both."* → 1/2/1/2/1. Sounds informative; does 40 likes.

A candidate under ~14 usually isn't worth submitting unless unusually punchy in one dimension.
Return the top 1–4 moments per talk — fewer if weak. Don't pad.

## Hard filters (a moment MUST pass ALL)

- **Self-contained** — hook in the first ~5 seconds; no setup required.
- **~30–60s** between clean sentence boundaries (natural in/out points).
- **Audio-first** — comprehensible WITHOUT seeing a slide. Reject "as you can see here…".
- **Accurately quotable** — the hook is something the speaker actually says or directly implies.
  Never invent a claim.

## Method per transcript

1. **Read the whole thing.** Timestamps are inline `[m:ss]` (or word-level). Use them to locate.
2. **Pass 1 — mark peaks** (over-mark, ~8–12/talk). Salience markers (most viral moments hit 2+):
   contrast frames ("everyone thinks… but", "the dirty secret", "stop doing X"); absolutes
   ("dead", "over", "never works"); numbers with stakes; confessions/against-interest; meta-flags
   ("hot take", "I'll get in trouble for saying this"); dated predictions; one-sentence
   debate-enders.
3. **Pass 2 — deep read** each with ±90s context. Fairness check: if the next sentence walks the
   claim back, kill it or include the reversal. Then set boundaries.
4. **Boundaries:** IN cold-opens on the punch (not "so/um/you know"). OUT ends on the COMPLETE
   THOUGHT / payoff — bias longer; verify the last word's end-time.

## Reject even if it scores well on one axis

Generic best-practice ("evals matter", "start simple"); hype with no specific claim ("agents will
change everything"); product/company pitches; inside-the-room jokes; Q&A/audience-mic crosstalk;
anything whose heat depends on a slide.

## Output schema (one object per candidate)

```json
{ "video_id":"…","speaker":"…","company":"…","t_start":"M:SS","t_end":"M:SS","duration_s":45,
  "money_quote":"verbatim (proper-noun-corrected) hottest 1–2 sentences",
  "context_summary":"1–2 sentences: what's argued and why it lands",
  "scores":{"contrarian":0,"insider":0,"prediction":0,"gravity":0,"punch":0},"virality_score":0,
  "x_hook_draft":"spicy opener (<=200 chars, no hashtags)",
  "linkedin_hook_draft":"'what this means for builders' framing",
  "audio_first_ok":true,"notes":"risk flags: slide-dependence, needs-prior-sentence, ASR uncertainty, delivery-may-be-flat" }
```
Fan out one agent per talk/segment; the orchestrator re-scores the top ~20 itself for consistency.
