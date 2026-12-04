# Craft: the technical contract

Write the deck fresh for every talk, shaped by its creative concept. These are the behaviours
it must have, not a look. Anything visual is yours to invent.

## Must have

**Stage that scales.** Lay out every slide on a fixed design canvas (1920×1080 for 16:9; pick
another ratio only if the venue needs it) and scale the whole stage to fit the window with a
CSS transform, letterboxed. Then positions, font sizes and canvas coordinates are stable on
any screen, from a phone to a projector. Canvases render at `devicePixelRatio × scale` so they
stay crisp.

**Slides and steps.** Each slide is an element; each slide has 0..n steps. Pressing next
reveals the next step; after the last step it moves to the next slide. Step-driven content can
be declarative (e.g. an attribute "appears at step k", "disappears at step k") or driven by
the slide's own script.

**Controls.**
- Next step: → Space PageDown Enter, click / tap, swipe left.
- Previous step: ← PageUp Backspace, right-click, swipe right.
- Next / previous slide skipping steps: ↓ ↑. First / last: Home / End.
- F fullscreen, S speaker notes. Presenter clickers send PageDown/PageUp: they must work.
- The first click only focuses the page; it must not skip the title.
- Typing in an input on a slide must not change slides.

**Address in the URL.** Keep the current place in the hash (`#5.2` = slide 5, step 2), update
it on every move, and open there on load. Reviews depend on this ("this slide" = the hash).

**Speaker notes.** Per-slide notes (hidden in the slide), shown in a panel with S.

**Animation loop.** One `requestAnimationFrame` loop drives only the visible slide. Time
step-triggered animations with the wall clock (`performance.now()` when the step began), not
by adding up frame times, so they finish even when the browser throttles the tab. Build
expensive things once when a slide is first shown (and prebuild the next one shortly after).

**Isolation.** An error in one slide's script must not break the deck: catch it, log it once,
carry on.

**One source of numbers.** A data/model file computes every figure. The HTML shows them by
reference (e.g. `data-fill="key"`), never typed in by hand.

**Robust delivery.**
- Opens from disk with a double-click: classic `<script src>` files, no ES-module imports,
  no build step, no server needed.
- No inline `<script>` blocks or `on…=` attributes (hosted pages often enforce a
  Content-Security-Policy); scripts live in files.
- Libraries only if they earn their place (e.g. three.js for real 3D). Vendor them into the
  folder so the deck works offline; never depend on a CDN at presentation time.
- Fonts from a font service are fine with system fallbacks; or bundle font files.
- `?capture` in the URL: disable transitions for screenshots and PDF export.
- Respect `prefers-reduced-motion`.

## The automation contract (needed by `scripts/check.js`)

Expose a global `Deck` with:

```js
Deck.slides        // array, one per slide: { el, steps, scene }  (scene may be {} or null)
Deck.go(i, step)   // show slide i (0-based) at step; step 'end' allowed
Deck.scale         // current stage scale factor
Deck.index, Deck.step
```

If a slide has a script object, give it `frame(dt, t)` so the checker can run a frame. The
stage element must have class `stage`. With this in place, `scripts/check.js` can visit every
step and report errors, empty numbers, text off the stage and overlapping text.

## Suggested file layout

```
presentation/
  index.html          slides (markup, notes)
  css/deck.css        design tokens + styles
  js/data.js          numbers / model
  js/engine.js        stage, steps, keys, hash, notes, loop
  js/<helpers>.js     drawing helpers you write for this concept
  js/slides.js        per-slide scenes
  assets/             images, vendored libraries, fonts
  PLAN.md             plan and decisions (not published)
```

Keep `engine.js` small (≈200 lines). Spend the effort on the slides.
