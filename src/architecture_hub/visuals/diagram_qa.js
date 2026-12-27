/* AHQA: in-browser visual QA for figures (figure.ah-fig > svg).
   Checks, per figure, after layout with real fonts:
   - text-overlap   two labels overlap each other
   - line-over-text a line, edge, lifeline or border visibly crosses a label
   - covered        a box painted later sits on top of a label
   - clipped        a label runs outside the figure
   - contrast       label colour vs what is behind it is under WCAG AA (4.5, or 3 for large text)
   - tiny           rendered label smaller than 9px
   - static-arrow   an arrow (marker-end) does not move while the figure is in motion
   - no-key         the figure has no reading key (type, how to read, what it represents)
   - small          rendered label under 12 px (our rule; tiny, under 9 px, stays an error)
   - many-kinds     more than six kinds of box in one figure
   - many-boxes     more than nine boxes with no grouping (frames, lanes, rows)
   - no-number      neither the title nor the takeaway carries a number
   - no-entrance    nothing in the figure animates in
   - low-variety    (page) fewer than five kinds of visual on a page of eight figures or more, or one kind on more than half
   Usage: await AHQA({sel:'figure.ah-fig', onProgress:(i,n)=>{}}) -> [{fig, type, title, issues:[{kind,text,detail}]}] */
window.AHQA = async function AHQA(opts) {
  opts = opts || {};
  const BG = [15, 20, 25];
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const html = document.documentElement, wasStill = html.classList.contains('ah-still');
  const figs = [...document.querySelectorAll(opts.sel || 'figure.ah-fig')].filter(f => f.offsetParent !== null);
  const rgb = c => { const m = c && c.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[\s,\/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1] };
  const lum = c => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4) }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]) };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05) };
  const over = (t, b) => [0, 1, 2].map(i => t[i] * t[3] + b[i] * (1 - t[3]));
  const SHAPE = /^(rect|circle|ellipse|polygon|path|polyline)$/;
  const before = (a, b) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
  const short = s => (s || '').replace(/\s+/g, ' ').trim().slice(0, 48);
  // every arrow must carry a pulse (the moving cue) so no arrow sits still while others move
  const moving = new Map();
  for (const f of figs) {
    const svg = f.querySelector('svg'); if (!svg) continue;
    const arrows = [...svg.querySelectorAll('[marker-end]')].filter(e => !e.closest('defs') && !e.classList.contains('pulse') && !e.closest('[data-legend]') && !e.closest('.e-was'));   // a replaced (was) edge stays still by design
    const still = arrows.filter(a => { const nx = a.nextElementSibling; return !(nx && nx.classList.contains('pulse')) });
    moving.set(f, [arrows.length, still.length]);
  }
  // still pass: measure the settled picture
  html.classList.add('ah-still');
  figs.forEach(f => { const s = f.querySelector('svg'); if (s) { s.classList.add('ah-play'); s.classList.remove('focus') } });
  await sleep(80);
  const out = [];
  let k = 0;
  for (const f of figs) {
    if (opts.onProgress) opts.onProgress(++k, figs.length);
    const svg = f.querySelector('svg'); if (!svg) continue;
    const R0 = svg.getBoundingClientRect();
    const issues = [];
    const add = (kind, text, detail) => { if (issues.length < 40) issues.push({ kind, text: short(text), detail }) };
    let small = 0;
    const [na, ns] = moving.get(f) || [0, 0];
    if (ns) add('static-arrow', `${ns} de ${na} setas`, 'sem pulso: ficam paradas com a animação ligada');
    if (!svg.querySelector('.key')) add('no-key', 'sem legenda de leitura', 'todo visual precisa da chave: tipo, como ler, o que representa');
    const alphaOf = el => { let a = 1; for (let e = el; e && e !== svg; e = e.parentElement) a *= parseFloat(getComputedStyle(e).opacity || 1); return a };
    const fillOf = el => {
      const cs = getComputedStyle(el); const f0 = cs.fill; if (!f0 || f0 === 'none') return null;
      let c;
      if (f0.startsWith('url(')) {
        const id = f0.match(/#([^"')]+)/), g = id && svg.querySelector('#' + CSS.escape(id[1]));
        const st = g ? [...g.querySelectorAll('stop')] : []; if (!st.length) return null;
        const cs2 = st.map(s => { const sc = getComputedStyle(s), q = rgb(sc.stopColor) || [0, 0, 0, 0]; return [q[0], q[1], q[2], q[3] * parseFloat(sc.stopOpacity || 1)] });
        c = cs2.reduce((a, q) => a.map((v, i) => v + q[i] / cs2.length), [0, 0, 0, 0]);
      } else c = rgb(f0);
      if (!c) return null;
      return [c[0], c[1], c[2], c[3] * parseFloat(cs.fillOpacity || 1) * alphaOf(el)];
    };
    const inSvg = e => e !== svg && svg.contains(e);
    const behind = (x, y, T) => {
      const st = document.elementsFromPoint(x, y).filter(e => inSvg(e) && e !== T && !T.contains(e) && SHAPE.test(e.nodeName) && before(e, T));
      let c = BG.slice();
      for (const e of st.reverse()) { const q = fillOf(e); if (q && q[3] > .02) c = over(q, c) }
      return c;
    };
    const texts = [...svg.querySelectorAll('text')].filter(t => t.textContent.trim() && !t.closest('defs') && !t.classList.contains('hl') && getComputedStyle(t).display !== 'none' && alphaOf(t) > .2);
    const lines = [...svg.querySelectorAll('line,polyline,path,rect,circle,ellipse,polygon')].filter(e => {
      if (e.closest('defs,marker') || e.classList.contains('pulse') || e.classList.contains('hl')) return false;
      const cs = getComputedStyle(e);
      return cs.stroke !== 'none' && parseFloat(cs.strokeWidth) > .3 && parseFloat(cs.strokeOpacity || 1) * alphaOf(e) > .2 && cs.visibility !== 'hidden';
    });
    const done = new Set(), boxes = new Map();
    const vh = innerHeight;
    // walk the figure in viewport-sized slices so hit-testing sees every label
    for (let off = 0; off < Math.max(1, R0.height); off += Math.max(200, vh - 80)) {
      const top0 = R0.top + scrollY + off - 40;
      scrollTo(0, top0); await sleep(30);
      const R = svg.getBoundingClientRect();
      for (const T of texts) {
        if (done.has(T)) continue;
        const b = T.getBoundingClientRect();
        if (b.width < 1 || b.top < 0 || b.bottom > vh - 2) continue;
        done.add(T);
        const label = T.textContent;
        const cs = getComputedStyle(T), m = T.getScreenCTM(), px = parseFloat(cs.fontSize) * (m ? Math.hypot(m.a, m.b) : 1);
        boxes.set(T, { l: b.left, r: b.right, t: b.top + scrollY, b: b.bottom + scrollY, txt: label });
        if (b.left < R.left - 1 || b.right > R.right + 1 || b.top < R.top - 1 || b.bottom > R.bottom + 1) add('clipped', label, 'sai da área da figura');
        if (px < 9) add('tiny', label, px.toFixed(1) + 'px');
        else if (px < 11.95) { small++; if (small <= 3) add('small', label, px.toFixed(1) + 'px: our rule is nothing under 12 px') }
        // contrast at the label centre
        const tc = fillOf(T);
        if (tc && tc[3] > .05) {
          const bg = behind((b.left + b.right) / 2, (b.top + b.bottom) / 2, T), fg = over(tc, bg);
          const bold = parseInt(cs.fontWeight) >= 600, need = (px >= 24 || (bold && px >= 18.66)) ? 3 : 4.5, r = ratio(fg, bg);
          if (r < need) add('contrast', label, r.toFixed(2) + ':1 (mín ' + need + ')');
        }
        // something painted later on top of the label
        let cov = 0;
        const ix = 1.5, iy = Math.min(3, b.height / 4);
        for (let gx = 0; gx < 6; gx++) for (let gy = 0; gy < 2; gy++) {
          const x = b.left + ix + (b.width - 2 * ix) * (gx + .5) / 6, y = b.top + iy + (b.height - 2 * iy) * (gy + .5) / 2;
          const top = document.elementsFromPoint(x, y).find(inSvg);
          if (top && top !== T && !T.contains(top) && SHAPE.test(top.nodeName) && before(T, top)) { const q = fillOf(top); if (q && q[3] > .5) cov++ }
        }
        if (cov >= 2) add('covered', label, cov + '/12 pontos cobertos');
        // lines crossing the label
        const sb = { l: b.left + 1, r: b.right - 1, t: b.top + Math.min(2, b.height * .15), b: b.bottom - Math.min(2, b.height * .15) };
        for (const L of lines) {
          const lb = L.getBoundingClientRect();
          if (lb.right < sb.l || lb.left > sb.r || lb.bottom < sb.t || lb.top > sb.b) continue;
          let len = 0; try { len = L.getTotalLength() } catch (e) { continue }
          const M = L.getScreenCTM(); if (!M || !len) continue;
          const sc = Math.hypot(M.a, M.b) || 1, n = Math.min(1400, Math.ceil(len * sc / 1.25));
          let hits = 0;
          for (let i = 0; i <= n && hits < 3; i++) {
            const p = L.getPointAtLength(len * i / n), q = new DOMPoint(p.x, p.y).matrixTransform(M);
            if (q.x < sb.l || q.x > sb.r || q.y < sb.t || q.y > sb.b) continue;
            const st = document.elementsFromPoint(q.x, q.y), at = st.indexOf(L);
            if (at < 0) continue;
            const hid = st.slice(0, at).some(e => inSvg(e) && e !== T && !T.contains(e) && SHAPE.test(e.nodeName) && (() => { const z = fillOf(e); return z && z[3] > .85 })());
            if (!hid) hits++;
          }
          if (hits >= 2) { add('line-over-text', label, (L.getAttribute('class') || L.nodeName) + ' cruza o texto'); break }
        }
      }
      if (off + vh - 80 >= R0.height) break;
    }
    // label on label
    const arr = [...boxes.values()];
    for (let i = 0; i < arr.length; i++) for (let j = i + 1; j < arr.length; j++) {
      const A = arr[i], B = arr[j];
      const w = Math.min(A.r, B.r) - Math.max(A.l, B.l), h = Math.min(A.b, B.b) - Math.max(A.t, B.t);
      if (w <= 0 || h <= 0) continue;
      const a = Math.min((A.r - A.l) * (A.b - A.t), (B.r - B.l) * (B.b - B.t));
      if (A.txt === B.txt && Math.abs(A.l - B.l) < 1 && Math.abs(A.t - B.t) < 1) continue;
      if (w * h > .12 * a) add('text-overlap', A.txt + ' × ' + B.txt, Math.round(100 * w * h / a) + '% sobrepostos');
    }
    const title = (f.querySelector('svg text') || {}).textContent || '';
    // reading rules for complex figures: few kinds, few boxes unless chunked, a title that states the finding, an entrance
    if (small > 3) add('small', (small - 3) + ' more labels', 'under 12 px');
    const nodes = [...svg.querySelectorAll('g.n')];
    // kinds are counted as the eye sees them: distinct box outline colours (two kinds drawn in one colour read as one)
    const kinds = new Set(nodes.map(n => { const r = n.querySelector('rect'); return r && (r.getAttribute('stroke') || '').toLowerCase() }).filter(Boolean));
    // an overview map (class overview: zoned by frames, followed by focused views) may carry more colours
    if (kinds.size > 6 && !f.classList.contains('overview')) add('many-kinds', kinds.size + ' box colours', 'more than about six kinds is hard to tell apart: merge kinds or split the figure');
    const chunked = svg.querySelector('g.gf, .lane, .col, [data-group]') || /^(kanban|matrix|gantt|roadmap|timeline|sequence|heatmap|er|tiles|bands)$/.test(f.dataset.type || '');
    const nb = nodes.length - (/^(tree|radial)$/.test(f.dataset.type || '') ? 1 : 0);   // a tree or a radial: the root or hub is not one of the parts
    if (nb > 9 && !chunked) add('many-boxes', nb + ' boxes, no grouping', 'more than about nine: group them (frames, lanes, rows) or split the figure');
    const cap = (f.querySelector('figcaption') || {}).textContent || '';
    if (!/\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|um|uma|dois|duas|tr\u00eas|quatro|cinco|seis|sete|oito|nove|dez|once|twice|both|half|zero|single|uma vez|ambos|metade)\b/i.test(title + ' ' + ((svg.querySelector('text.st') || svg.querySelectorAll('text')[1] || {}).textContent || '') + ' ' + cap))
      add('no-number', title, 'title and takeaway carry no number: fine only when the figure has no quantity to state');
    if (!svg.querySelector('.n, .e, .grow, .grow-y, .draw, .sweep, .fade, .pop')) add('no-entrance', 'nothing enters', 'no element animates in: tag nodes (.n), arrows (.e) or marks (.grow, .draw, .sweep, .fade, .pop)');
    out.push({ fig: f.id.replace(/^fig-/, ''), type: f.dataset.type || '', title: short(title), issues });
  }
  // page-level variety: a page with many figures should use the catalogue, not one kind of visual
  if (out.length >= 8) {
    const kinds = figs.map(f => f.classList.contains('c4fig') ? 'hand-laid' : (f.dataset.type || 'flow'));
    const count = {}; kinds.forEach(k => count[k] = (count[k] || 0) + 1);
    const auto = Object.entries(count).filter(([k]) => k !== 'hand-laid').sort((a, b) => b[1] - a[1]);
    const issues = [];
    if (Object.keys(count).length < 5) issues.push({ kind: 'low-variety', text: Object.keys(count).length + ' kinds of visual on ' + out.length + ' figures', detail: 'use at least five kinds' });
    if (auto.length && auto[0][1] > out.length / 2) issues.push({ kind: 'low-variety', text: auto[0][1] + ' of ' + out.length + ' figures are ' + auto[0][0], detail: 'one kind of visual carries more than half the page' });
    if (issues.length) out.push({ fig: '(page)', type: 'page', title: 'variety', issues });
  }
  html.classList.toggle('ah-still', wasStill);
  return out;
};
