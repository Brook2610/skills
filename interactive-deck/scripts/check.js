/* Deck sweep: paste into the browser console (or run with a browser tool's JavaScript
   runner) on the open deck. It visits every slide and step, runs each scene's frame,
   and reports:
     - scene errors
     - [data-fill] elements left empty
     - text boxes that overflow the 1920×1080 stage
     - visible HTML text boxes that overlap each other on the same step
   Returns a summary object; an empty report means clean. It waits ~0.25 s per step, so a big
   deck takes a minute: if your tool times out, read the result from window.__deckCheck
   once window.__deckCheck.done is true. */
(async () => {
  const report = { errors: [], empty: [], offStage: [], overlaps: [], done: false };
  window.__deckCheck = report;
  // Freeze CSS transitions while checking: a hidden or throttled tab may never finish them.
  const freeze = document.createElement('style');
  freeze.textContent = '*, *::before, *::after { transition: none !important; animation: none !important; }';
  document.head.appendChild(freeze);
  const errs = [];
  const onErr = e => errs.push(e.message || String(e));
  addEventListener('error', onErr);
  const origError = console.error; console.error = (...a) => { errs.push(a.map(String).join(' ')); origError(...a); };
  const stage = document.querySelector('.stage').getBoundingClientRect(), s = Deck.scale;
  const toStage = r => ({ x: (r.left - stage.left) / s, y: (r.top - stage.top) / s, w: r.width / s, h: r.height / s });
  // Effective opacity: a child of a hidden step is hidden even if its own opacity is 1.
  const shown = (n, root) => { let o = 1; for (let e = n; e && e !== root.parentElement; e = e.parentElement) { const cs = getComputedStyle(e); if (cs.visibility === 'hidden' || cs.display === 'none') return false; o *= Number(cs.opacity); } return o > 0.05; };
  const textBoxes = el => [...el.querySelectorAll('h1,h2,h3,p,.card,.eyebrow,.lede,.chip,.big-number,li')]
    .filter(n => n.offsetParent && !n.closest('aside') && shown(n, el));
  for (let i = 0; i < Deck.slides.length; i++) {
    const sl = Deck.slides[i];
    for (let st = 0; st <= (sl.steps || 0); st++) {
      errs.length = 0;
      Deck.go(i, st);
      await new Promise(r => setTimeout(r, 250));      // let scripts react to the step
      try { if (sl.scene && sl.scene.frame) { sl.scene.frame(0.5, 3); sl.scene.frame(3, 9); } } catch (e) { errs.push(e.message); }
      const where = `${i + 1}${st ? '.' + st : ''}`;
      errs.forEach(m => report.errors.push(`${where}: ${m}`));
      const boxes = textBoxes(sl.el).map(n => ({ n, r: toStage(n.getBoundingClientRect()) }));
      for (const { n, r } of boxes) if (r.x < -2 || r.y < -2 || r.x + r.w > 1922 || r.y + r.h > 1082) report.offStage.push(`${where}: ${n.tagName.toLowerCase()} "${n.textContent.trim().slice(0, 40)}"`);
      // Overlaps between leaf-level boxes (ignore a box and its own ancestors).
      const leaves = boxes.filter(b => !boxes.some(o => o !== b && b.n.contains(o.n)));
      for (let a = 0; a < leaves.length; a++) for (let b = a + 1; b < leaves.length; b++) {
        const A = leaves[a].r, B = leaves[b].r;
        const ox = Math.min(A.x + A.w, B.x + B.w) - Math.max(A.x, B.x), oy = Math.min(A.y + A.h, B.y + B.h) - Math.max(A.y, B.y);
        if (ox > 8 && oy > 8 && !leaves[a].n.contains(leaves[b].n) && !leaves[b].n.contains(leaves[a].n)) report.overlaps.push(`${where}: "${leaves[a].n.textContent.trim().slice(0, 30)}" × "${leaves[b].n.textContent.trim().slice(0, 30)}"`);
      }
    }
  }
  report.empty = [...document.querySelectorAll('[data-fill]')].filter(e => !e.textContent.trim()).map(e => e.dataset.fill);
  removeEventListener('error', onErr); console.error = origError; freeze.remove();
  Deck.go(0, 0);
  report.slides = Deck.slides.length;
  report.done = true;
  report.clean = !report.errors.length && !report.empty.length && !report.offStage.length && !report.overlaps.length;
  return report;
})();
