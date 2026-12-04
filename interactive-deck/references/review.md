# Review: check your own work, then review with the user

## Run the deck

Serve the folder over HTTP for testing (scripts and fonts behave as when hosted):

```bash
python -m http.server 8790 --bind 127.0.0.1 --directory presentation
```

Open `http://localhost:8790/`. In a desktop app with a browser pane, configure it as a
preview server instead of running it in a shell. `#5.2` in the URL opens slide 5, step 2.

## Self-check after every change

1. **Reload without cache.** Browsers cache scripts aggressively. In the page:
   `for (const u of ['/', ...[...document.scripts].map(s => s.src).filter(Boolean), ...[...document.styleSheets].map(s => s.href).filter(Boolean)]) await fetch(u, {cache: 'reload'}); location.reload();`
2. **Sweep.** Run the contents of this skill's `scripts/check.js` in the page (it needs the `Deck` automation API from craft.md) (console or a browser tool's
   JavaScript runner). It visits every slide and step and returns
   `{errors, empty, offStage, overlaps, clean}`. It takes ~0.25 s per step; if your tool
   times out, poll `window.__deckCheck` until `done` is true. Fix everything it reports.
3. **Look.** Screenshot the slides you touched, at each step you changed. Check that labels
   don't collide with lines, nothing is clipped, and the motion reads at a glance.
4. **Numbers.** If data changed, confirm every `data-fill` and every scene label shows the
   new value (they all read the one data source).

Gotchas:
- A background browser tab throttles animation frames; time animations by wall clock.
- Canvas text does not take part in the overlap sweep: check canvases by eye.
- Shell one-liners mangle JavaScript template literals (`${…}`); write scripts to files or
  use quoted heredocs.

## Reviewing with the user

- The user steps through in their browser and comments. **"This slide" means the exact step
  they have open**: read the URL hash / the visible slide first, never guess from the number.
- Users rarely care about slide numbers; refer to slides by their title.
- "Consolidate into N slides" usually means one slide with N steps.
- When they ask a concept question about a slide, answer it directly (they may be relearning
  the material), and offer an edit only if the slide itself is unclear.
- Small edit → do it, sweep, screenshot. Structural change (reorder, new section, cut) →
  confirm in a sentence first, then update PLAN.md's table and decisions log.
- When something is too detailed for the talk, move it to the appendix instead of deleting it.
