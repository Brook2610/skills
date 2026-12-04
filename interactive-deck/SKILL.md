---
name: interactive-deck
description: "Guide for making beautiful, interactive, animated HTML presentations (lectures, pitches, research talks, reports, product demos, workshops) that run in any browser, step by step from the keyboard, with live animation and numbers computed from real data. Use when the user wants a presentation, slide deck, talk, lecture, pitch or keynote and has not asked for PowerPoint, Google Slides or Keynote files. Draws the talk out of the user (a quick voice ramble is ideal), proposes bold creative concepts, agrees an outline before building, then builds a one-of-a-kind deck and reviews it slide by slide."
---

# Interactive deck

This is a guide, not a template. Every deck is designed fresh around its own concept. The
result is a small web page: a fixed stage that scales to any screen, slides with steps,
animation that explains, live interaction, speaker notes, and every number from one data
source. It opens offline with a double-click and can be shared as a link.

Aim higher than the user can ask for. Most people don't know what's possible; your job is to
propose it, then build it well.

## The workflow

Work through these phases in order. Don't jump to building.

### 1. Listen, with minimal effort from the user — `references/discovery.md`

- Invite a **voice ramble** first (most chat apps have a microphone button): two minutes of
  talking about who it's for, what they want people to leave with, how long, what they have.
  Typed bullet points are fine too.
- **Read everything they point to** (notes, papers, slides, data, an app) before asking.
- Ask **one short round** of only what's missing (≤ 5 questions, each with a default).
- With almost no input, proceed on defaults and say what you assumed.

### 2. Shape the story — `references/story.md`

Pick the archetype (teach, persuade, report, research, demo, workshop), find the hook, the
arc, the recurring device and the takeaways. Draft the slide outline.

### 3. Propose the concept — `references/concept.md`

Pitch 2–3 genuinely different creative directions, each with a look, a **signature wow
moment** and what's interactive. Recommend one. Show this with the outline in one message and
ask the user to pick and correct. **Build nothing until they agree** (unless they asked you to
just go, in which case pick the strongest and say so).

Write `PLAN.md` from `references/plan-template.md` and keep it current for the whole project:
brief, concept, design tokens, slide table, verified numbers, open questions, decisions log.

### 4. Build — `references/craft.md`, `references/design.md`, `references/wow.md`

- Write the deck from scratch to the technical contract in `craft.md` (scaling stage, steps,
  keys, URL hash, notes, animation loop, offline, no inline scripts, the `Deck` automation
  API). Keep the engine small; spend the effort on the slides.
- Design it from the chosen concept with `design.md` (legibility, colour meaning, type,
  layout) and `wow.md` (motion, cinematic, interactive techniques).
- Build the title, the signature moment and one data slide first; check them in a browser;
  show the user; then build the rest.
- **One idea per step.** Motion must explain (change, cause, comparison, scale); ambient
  motion only where it sets the mood.
- **Every number from one source** (a data file or the real model), shown by reference.
- Detail goes to an **Appendix · Reference** after the recap. Speaker notes on every slide.

### 5. Review slide by slide — `references/review.md`

The user steps through in a browser; "this slide" = the exact step open (URL hash). After
every change, run `scripts/check.js` in the deck (errors, empty numbers, off-stage text,
overlaps), look at a screenshot of what changed, and only then report back.

### 6. Deliver — `references/publishing.md`

Always hand over the folder (opens offline). If they want a link, recommend the simplest free
route for who will view it, ask before publishing, and give them the link.

## Optional: an interactive explainer — `references/explainers.md`

For a concept the audience should explore at their own pace, offer a standalone explainer
page linked from the deck. Don't build it unasked.

## Hard rules

- Agree the outline and concept before building, unless told to go straight ahead.
- Every deck gets its own look; never fall back on a generic template style.
- One source for every number; recheck after data changes. Never invent facts, quotes, data or
  citations; mark placeholders clearly and replace them before the talk.
- Readable at the back of the room: body ≥ 28 px and labels ≥ 20 px on a 1920-wide stage;
  strong contrast.
- No inline scripts; works offline; no CDN dependency at presentation time.
- Never report "done" with errors, empty numbers or overlaps from the sweep.
