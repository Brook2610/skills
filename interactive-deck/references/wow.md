# Wow: techniques for beautiful, interactive slides

A menu, not a checklist. Pick what serves the concept; one great moment per slide beats five
tricks. Everything here runs in a plain browser with canvas, SVG, CSS, or a vendored library.

## Motion that explains

- **Draw-on.** Lines, paths, outlines and charts that draw themselves as they're explained.
- **Build in steps.** Each press adds one element, label, comparison or highlight; earlier
  parts dim so the new one stands out.
- **Morph.** One representation turns into another: a 3D dome flattens into a chart, a map
  becomes a bar chart, a sentence rearranges into an equation. Interpolate positions with a
  0→1 value.
- **Live calculation.** A value on screen changes while a diagram changes, both from the same
  model; a dot lands where the calculated result says it should.
- **Scale shifts.** Zoom from the planet to a building; from a population to one person; a
  "powers of ten" camera move between slides.
- **Cause and effect.** Animate a parameter (time of day, price, temperature) and let the
  consequence redraw live, with a readout.
- **Count-up and grow.** Numbers count to their value; bars and areas grow; an icon array fills.

## Cinematic

- **One continuous world.** The deck is a single scene; slides are camera positions. Next =
  the camera flies to the next spot (canvas/3D transform interpolated over ~1 s).
- **Shared-element transitions.** An object on slide 4 travels to its place on slide 5 instead
  of fading out and in.
- **Depth.** Layers that move at different speeds (parallax), soft depth of field, light that
  falls on objects, shadows that follow a moving light.
- **Atmosphere.** Generative backgrounds tied to the concept: a starfield, drifting particles,
  flowing contour lines, a noise texture, a slowly changing sky colour that follows the story.
- **Kinetic type.** Headlines that assemble, words that swap in place, a key word that turns
  into the thing it names.
- **Real 3D** when the subject is spatial (globes, buildings, molecules, terrain): three.js,
  vendored locally; or hand-rolled projection for simple shapes (rotate, project, sort faces,
  shade by facing).
- **Shaders** for light, water, heat, fields and flows (WebGL fragment shaders on a full-screen
  quad) when canvas 2D can't make it beautiful enough.

## Interactive (presenter and audience)

- **Play it live.** Sliders, draggable handles and buttons on the slide itself, so the
  presenter can answer "what if…?" questions on the spot (inputs must not trigger slide
  changes).
- **Hover / click to reveal.** Hotspots that open a detail, a source or a zoomed view.
- **Ask the room.** A question with options, then a reveal; a guess on a scale ("how many?")
  with the true value animating in afterwards.
- **Follow along.** A QR code to the hosted deck or an explainer page so the audience can
  explore on their phones during or after the talk.
- **Live demo inside the deck.** Embed the real model or a slice of the app on a slide so the
  demo never leaves the presentation (no iframing sites that forbid it; reuse their code).
- **Explore mode.** After the talk, the same deck as a self-paced explainer (see explainers.md).
- **Sound** (sparingly, presenter-triggered): a single cue for a reveal; never autoplay.

## Recurring devices (structure that delights)

- A **journey gauge** or map that returns between sections and shows progress ("stop 2 of 3").
- A **running example** solved a bit more on each slide.
- A **callback**: the opening question answered visibly near the end.
- A **signature motif** (a shape, a colour, a character) that ties sections together.

## Polish that separates good from great

- Every label legible, never colliding with lines (background pills where they cross).
- Consistent colour meaning across the whole deck.
- Easing on everything; nothing linear, nothing jumps.
- Generous negative space; align to a grid; one focal point per step.
- Loading is invisible: build heavy things before they're needed.
- Test at the back of the room: big type, strong contrast, no thin lines on a projector.
