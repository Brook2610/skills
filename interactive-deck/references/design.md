# Design: turn the concept into a legible, beautiful system

The concept (see concept.md) decides the look. These rules keep any look readable in a room
and consistent across the deck.

## Stage and layout

- Design on a 1920×1080 stage (stage pixels). Safe margins ≈ 128 px left/right, ≈ 96 px top;
  keep the bottom ≈ 60 px clear for progress/page chrome.
- Decide a grid per concept (e.g. 12 columns, or a fixed left text column + right visual
  zone) and stick to it. Asymmetry, overlap and full-bleed visuals are welcome; alignment is
  not optional.
- One focal point per step. Generous negative space.

## Type

| Use | Minimum on the 1920 stage |
|---|---|
| Title | 140 px+ |
| Slide headline | 64–84 px, at most two lines |
| Body, captions | 28–36 px, at most two lines per caption |
| Labels in diagrams | 20 px (ticks), 24–30 px for anything that matters |
| Small caps / tags | 18 px, letter-spaced |

Three roles: display (headlines, big numbers), text, mono or tabular (numbers, labels,
code). Choose faces with character that fit the concept (a serif with optical sizes for
wonder and science; a grotesk for product and tech; a slab or rounded face for playful
talks). Avoid defaulting to Inter/Roboto/Arial. Always give system fallbacks; bundle the font
files if the deck must look identical offline.

## Colour

Define tokens once and use them in both CSS and canvas/WebGL code: background, surface,
text, dim text, faint lines, one accent, one contrast colour, and a few semantic colours
(good, warning). Rules:

- **Colour carries meaning**, consistently: e.g. the accent is the main quantity everywhere;
  the contrast colour is the comparison. Write the mapping in PLAN.md.
- One accent + one contrast + at most one semantic colour per slide.
- Text contrast ≥ 4.5:1 against its background; thin lines get extra weight on projectors.
- Dark themes suit dark rooms and luminous subjects; light themes suit bright rooms and weak
  projectors. Ask about the venue; if unknown, design for both by keeping tokens swappable.
- From a brand: brand colour → accent (adjust lightness for the background), pick a
  complementary contrast colour, keep their logo small and in the chrome.

## Motion language

Decide it once: how elements enter (rise and fade, draw-on, scale from a point), how slides
change (fade, camera move, shared element), the easing (always eased, 0.4–1.5 s), and what
never moves (body text after it lands). Consistency is what makes motion feel designed.

## Before calling a slide done

- Nothing overlaps at any step; nothing runs off the stage (run `scripts/check.js`; check canvas
  labels by eye, with a background pill where a label crosses a line).
- The headline says the point, not the topic ("Tilt makes the seasons", not "Seasons").
- At least one strong visual that isn't text.
- It reads in two seconds from the back of the room.
