# Interactive explainers (optional add-on)

An explainer is a standalone page that lets one person explore a concept at their own pace:
the full step-by-step version of something the deck only shows in compressed form. Link it
from the deck's appendix. Offer it when the user says they or their audience struggle with a
concept; don't build it unasked.

## Layout

- Left panel (about 380–420 px): stage dots (1, 2, 3 …), a title, the explanation for the
  current stage, live numeric readouts, and controls (sliders, buttons) at the bottom.
- Right: one full-height canvas that redraws for the current stage.
- Back / Next buttons and ← → keys; stages may have numbered sub-steps (with → stepping
  through them before moving on). Put the stage and step in the URL hash (`#5.3`).
- Responsive: below ~820 px wide, stack canvas over panel. Check at phone width.

## Teaching structure (what worked)

1. **The question** in a concrete picture (3D if helpful, draggable to rotate).
2. **The model**: introduce the abstraction (e.g. a dome, a diagram, a coordinate system).
3. **Transform**: animate the concrete picture into the abstract one (morph slider).
4. **A "Given" step** before each calculation: what is given (with values), what we find,
   a notation table (symbol → meaning), and the numbered formulas used.
5. **Calculation steps**, one per step, each a card with the formula, the formula with the
   current numbers substituted, and the result highlighted. Past cards stay (faded); future
   ones are hidden. The canvas shows exactly that step's geometry: draw the right triangle
   being used, label sides opposite / adjacent / hypotenuse, mark the angle, show squares for
   Pythagoras, and so on. Dim the parts not in use.
6. **Plot / apply**: where the result lands in the bigger picture.
7. **Implications**: presets ("2× closer", "taller", another city) that change the inputs, with
   a summary readout of what changed.

## Engineering

- Same rules as the deck: numbers from the model, no inline scripts (put the code in a `.js`
  file next to the page), theme tokens shared with the deck.
- Keep controls and the drawing in sync from one state object; every change calls one
  `refresh()` that rebuilds the panel text and redraws.
- Test every stage and sub-step with a scripted sweep, as for the deck.
