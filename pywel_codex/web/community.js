/* Pywel Codex: what players send. Places, step-by-step guides and notices live on the website (community/content.json)
   and the app reads them from there, so something approved shows up everywhere without a new version.
   Sending opens a filled-in form on GitHub; tools/community.py is where each one is reviewed. */
'use strict';

const CM = { guides: [], places: [], notices: [] };
const cmText = x => typeof x === 'string' ? x : !x ? '' : x[locale()] || (locale().startsWith('pt') && x['pt-BR']) || (locale().startsWith('es') && (x.es || x['es-MX'])) || x.en || Object.values(x)[0] || '';
const cmImg = n => /^[\w-]+\.webp$/.test(n || '') ? `<a class="cm-img" href="community/img/${n}" data-cmimg="${n}"><img src="community/img/${n}" alt="" loading="lazy"></a>` : '';
const cmBy = x => x.by ? `<small class="faint">${t('cm_by', { n: esc(x.by) })}</small>` : '';

async function loadCommunity() {
  let d; try { const r = await fetch('community/content.json', { cache: 'no-cache' }); if (!r.ok) return; d = await r.json(); } catch { return; }
  if (d?.v !== 1 || d.updated === CM.updated) return;
  const list = k => Array.isArray(d[k]) ? d[k].filter(x => x && typeof x.id === 'string') : [];
  Object.assign(CM, { updated: d.updated, guides: list('guides'), places: list('places').filter(x => cmPos(x.pos)), notices: list('notices').filter(x => !x.until || Date.parse(x.until) > Date.now()), fixes: d.fixes || {} });
  cmFix();
  return true;
}
const cmPos = p => Array.isArray(p) && p.length === 3 && p.every(Number.isFinite);
/* places corrected on the website, over the ones read from the game */
function cmFix() {
  if (!S.cat || !CM.fixes) return;
  const by = new Map(); for (const x of [...Object.values(S.cat.quests), ...Object.values(S.cat.missions)]) by.set(x.name, x);
  for (const [name, pos] of Object.entries(CM.fixes)) {
    const x = by.get(name); if (!x || !cmPos(pos)) continue;
    x.pos = pos; x.posFrom = 'marker';
    if (x.quest) for (const l of Object.values(S.cat.points || {})) for (const p of l) if (p.mission === x.key) p.pos = pos;
  }
}

/* ---------- reading ---------- */
const cmGuides = names => CM.guides.filter(g => (g.for || []).some(n => names.includes(n)));
/* what gives nothing away is on the page; the solution stays folded until the player opens it, one guide at a time */
function cmGuide(g) {
  const step = s => `<li>${nl(cmText(s.t))}${(s.img ? [].concat(s.img) : []).map(cmImg).join('')}</li>`, steps = (g.steps || []).map(step).join('');
  return `<div class="cm-guide"><div class="cm-h">${IC.book}<b class="grow">${esc(cmText(g.title))}</b>${cmBy(g)}</div>
    ${g.intro ? `<p>${nl(cmText(g.intro))}</p>` : ''}${(g.imgs || []).map(cmImg).join('')}
    ${cmPos(g.pos) ? mapBtn(g.pos, cmText(g.title)) : ''}
    ${!steps ? '' : g.spoiler ? `<details data-id="cm-${esc(g.id)}"><summary>${IC.chev}${t('cm_show')}</summary><ol>${steps}</ol></details>` : `<ol>${steps}</ol>`}
    <button class="link-btn" data-cm="change:${esc(g.id)}">${t('cm_change')}</button></div>`;
}
/* the help of a quest page: its own and its parts' guides, or the invitation to write the first one */
function cmQuestBox(q) {
  const names = [q.name, ...(q.missions || []).map(m => mission(m)?.name)], gs = cmGuides(names), ns = CM.notices.filter(n => (n.for || []).some(x => names.includes(x)));
  return `${ns.map(cmNotice).join('')}<section class="cm-box"><h3>${t('cm_help')}</h3>${gs.map(cmGuide).join('') || `<p class="muted">${t('cm_none')}</p>`}
    <button class="btn small" data-cm="guide:${esc(q.name)}">${IC.flag}${t('cm_new')}</button></section>`;
}
function cmNotice(n) { return `<div class="note cm-notice">${IC.flag}<div class="grow"><b>${esc(cmText(n.title))}</b><p>${nl(cmText(n.text))}</p>${cmBy(n)}</div></div>`; }
function cmPlace(p) {
  const body = `${p.text ? `<p>${nl(cmText(p.text))}</p>` : ''}${(p.imgs || []).map(cmImg).join('')}`;
  return `<div class="cm-place">${p.spoiler ? `<details><summary>${IC.chev}${t('cm_show')}</summary>${body}</details>` : body}${cmBy(p)} <button class="link-btn" data-cm="change:${esc(p.id)}">${t('cm_change')}</button></div>`;
}
/* the card of a point on the map */
function cmCard(it) {
  if (it.temp && it.cat === 'pin') return `<button class="btn small" data-cm="${CMD ? 'use' : 'here'}">${IC.pin}${t(CMD ? 'cm_use' : 'cm_place')}</button>`;
  if (it.cm) { const p = CM.places.find(x => x.id === it.cm); return p ? cmPlace(p) : ''; }
  const m = it.mission && mission(it.mission), q = !m && it.quest && quest(it.quest), gs = cmGuides([m?.name, q?.name].filter(Boolean));
  if (gs.length) return `<div class="cm-card">${gs.map(cmGuide).join('')}</div>`;
  return m && CATBY[it.cat]?.group === 'explore' ? `<p class="cm-ask"><span>${t('cm_none')}</span><button class="link-btn" data-cm="guide:${esc(m.name)}">${t('cm_new')}</button></p>` : '';
}
const cmTarget = n => Object.values(S.cat.missions).find(x => x.name === n) || Object.values(S.cat.quests).find(x => x.name === n);
const cmTitle = x => x ? x.quest ? missionTitle(x) : x.title : '';
function cmHome() {
  return `<div class="section-title"><div><h3>${t('cm_title')}</h3></div></div>${CM.notices.filter(n => !n.for?.length).slice(0, 2).map(cmNotice).join('')}
    <div class="cm-home"><p class="grow muted">${t('cm_d')}</p><a class="btn" href="#/community">${IC.book}${t('cm_title')}</a><button class="btn primary" data-cm="place">${IC.flag}${t('cm_new')}</button></div>`;
}
function pageCommunity(main) {
  const sec = (h, l) => l.length ? `<h2>${t(h)} <small class="faint">${l.length}</small></h2>${l.join('')}` : '';
  const about = g => (g.for || []).map(cmTarget).filter(Boolean).map(x => `<a href="#/quests/${x.quest || x.key}">${esc(cmTitle(x))}</a>`).join(' · ');
  main.innerHTML = `<div class="page narrowish cm-page"><div class="page-head"><div><h1>${t('cm_title')}</h1><p class="muted">${t('cm_d')}</p></div></div>
    <div class="row-btns">${['place', 'guide', 'notice'].map(k => `<button class="btn ${k === 'place' ? 'primary' : ''}" data-cm="${k}">${t('cm_' + k)}</button>`).join('')}</div>
    ${sec('cm_notice', CM.notices.map(cmNotice))}
    ${sec('cm_guide', CM.guides.map(g => `<section class="cm-box">${cmGuide(g)}${about(g)}</section>`))}
    ${sec('cm_place', CM.places.map(p => `<section class="cm-box"><h3>${esc(cmText(p.title))}</h3>${cmPlace(p)}${mapBtn(p.pos, cmText(p.title))}</section>`))}
    ${CM.notices.length + CM.guides.length + CM.places.length ? '' : `<div class="empty">${t('cm_empty')}</div>`}</div>`;
}

/* ---------- sending ---------- */
let CMD = null;  // what is being written; kept while a place is chosen on the map
const CM_SP = ['no', 'puzzle', 'story', 'loot'], CM_EN = { no: 'No spoilers', puzzle: 'Spoiler: puzzle solution', story: 'Spoiler: story', loot: 'Spoiler: reward' };
function openContribute(kind, about) {
  if (!S.cat) return;
  CMD = { kind, title: '', text: '', spoiler: null, pos: null, imgs: [], for: '', change: '' };
  if (kind === 'change') { const x = [...CM.guides, ...CM.places].find(g => g.id === about); CMD.change = about; CMD.title = x ? cmText(x.title) : ''; }
  else if (about) { CMD.for = about; CMD.title = cmTitle(cmTarget(about)); }
  drawContribute();
}
function drawContribute() {
  const d = CMD, p = S.view?.player, needPos = d.kind === 'place';
  openModal(`<div class="cm-form"><h2>${t('cm_' + d.kind)}</h2><p class="muted">${t('cm_s3')}</p>
    <label>${t('cm_name')}<input class="select" id="cmName" maxlength="120" value="${esc(d.title)}"></label>
    ${d.kind === 'notice' ? '' : `<div class="cm-where"><b>${t('cm_where')}</b> <span id="cmAt">${d.pos ? esc(reportPlace(d.pos) || d.pos.map(Math.round).join(', ')) : '—'}</span>
      <div class="row-btns"><button class="btn small" id="cmPick">${IC.map}${t('cm_pick')}</button>${p ? `<button class="btn small" id="cmMe">${IC.target}${t('cm_me')}</button>` : ''}</div></div>`}
    <label>${t('cm_text')}<textarea id="cmText" rows="6" maxlength="4000">${esc(d.text)}</textarea></label>
    <fieldset class="rp-kinds"><legend>${t('cm_sp')}</legend>${CM_SP.map(k => `<label><input type="radio" name="cmsp" value="${k}" ${d.spoiler === k ? 'checked' : ''}>${t('cm_sp_' + k)}</label>`).join('')}</fieldset>
    ${d.kind === 'notice' ? '' : `<div class="cm-pics"><b>${t('cm_imgs')}</b><p class="faint small">${t('cm_imgs_d')}</p><div class="cm-thumbs">${d.imgs.map((f, i) => `<button data-i="${i}" title="×"><img src="${f.url}" alt=""></button>`).join('')}</div><button class="btn small" id="cmAdd">${t('cm_add')}</button></div>`}
    <div id="cmMsg" role="alert"></div><div class="rp-acts"><button class="btn primary" id="cmNext">${t('cm_next')}</button></div></div>`, 'small');
  const keep = () => { d.title = $('#cmName').value.trim(); d.text = $('#cmText').value.trim(); d.spoiler = $('[name=cmsp]:checked')?.value || null; }, again = () => { keep(); drawContribute(); };
  const on = (id, f) => { const b = $(id); if (b) b.onclick = f; };
  on('#cmMe', () => { d.pos = [p.x, p.y || 0, p.z]; again(); });
  on('#cmPick', () => { keep(); closeModal(); CMD = d; if (S.page !== 'map') location.hash = '#/map'; toast(t('cm_pick_tip'), { ms: 9000 }); });
  on('#cmAdd', () => { const i = document.createElement('input'); i.type = 'file'; i.accept = 'image/*'; i.multiple = true; i.onchange = async () => { keep(); for (const f of [...i.files].slice(0, 6 - d.imgs.length)) { const x = await cmShrink(f); if (x) d.imgs.push(x); } drawContribute(); }; i.click(); });
  $$('.cm-thumbs button').forEach(b => b.onclick = () => { d.imgs.splice(+b.dataset.i, 1); again(); });
  on('#cmNext', () => {
    keep();
    const miss = [!d.title && 'cm_name', needPos && !d.pos && 'cm_where', d.text.length < 10 && 'cm_text', !d.spoiler && 'cm_sp', d.kind !== 'notice' && d.kind !== 'change' && !d.imgs.length && 'cm_imgs'].filter(Boolean);
    if (miss.length) { $('#cmMsg').innerHTML = `<div class="note warn">${t('cm_miss', { f: miss.map(k => t(k)).join(', ') })}</div>`; return; }
    sendContribute();
  });
}
/* redrawn smaller; what the camera wrote inside the file (the place it was taken…) does not go along */
async function cmShrink(file) {
  try {
    const im = await createImageBitmap(file), k = Math.min(1, 1600 / Math.max(im.width, im.height));
    const c = Object.assign(document.createElement('canvas'), { width: Math.round(im.width * k), height: Math.round(im.height * k) });
    c.getContext('2d').drawImage(im, 0, 0, c.width, c.height);
    const blob = await new Promise(r => c.toBlob(r, 'image/png')); return { blob, url: URL.createObjectURL(blob) };
  } catch { return null; }
}
function cmURL(d) {
  const data = JSON.stringify({ v: 1, app: S.status?.version || 'web', lang: locale(), kind: d.kind, pos: d.pos && d.pos.map(Math.round), for: d.for || null, change: d.change || null, spoiler: d.spoiler, images: d.imgs.length });
  const make = text => `${REPO_URL}/issues/new?${new URLSearchParams({ template: 'community.yml', title: `[${d.kind}] ${d.title}`, name: d.title, text, spoiler: CM_EN[d.spoiler], data })}`;
  const u = make(d.text); return u.length < 7500 ? [u, false] : [make(''), true];  // too long for an address: pasted by hand
}
function sendContribute() {
  const d = CMD, [url, long] = cmURL(d), clip = !!(navigator.clipboard?.write && window.ClipboardItem);
  openModal(`<div class="cm-form"><h2>${esc(d.title)}</h2><ol class="cm-steps"><li><p>${t('cm_s1')}</p><button class="btn primary" id="cmOpen">${IC.linkOut}${t('cm_open')}</button></li>
    ${d.imgs.length ? `<li><p>${t('cm_s2')}</p><div class="cm-thumbs">${d.imgs.map((f, i) => `<div><img src="${f.url}" alt="">${clip ? `<button class="btn small" data-copy="${i}">${t('cm_copy')}</button>` : `<a class="btn small" download="pywel-${i + 1}.png" href="${f.url}">${IC.download}</a>`}</div>`).join('')}</div></li>` : ''}
    <li><p>${t('cm_s3')}</p></li></ol></div>`, 'small');
  $('#cmOpen').onclick = async () => { if (long) try { await navigator.clipboard.writeText(d.text); toast(t('rp_pasted'), { ms: 12000 }); } catch { /* no clipboard */ } openExternal(url); };
  $$('[data-copy]').forEach(b => b.onclick = async () => { try { await navigator.clipboard.write([new ClipboardItem({ 'image/png': d.imgs[+b.dataset.copy].blob })]); b.innerHTML = IC.check; } catch { const a = document.createElement('a'); a.href = d.imgs[+b.dataset.copy].url; a.download = 'pywel.png'; a.click(); } });
}
document.addEventListener('click', e => {
  const im = e.target.closest?.('[data-cmimg]'); if (im) { e.preventDefault(); openModal(`<img class="cm-full" src="community/img/${im.dataset.cmimg}" alt="">`); return; }
  const b = e.target.closest?.('[data-cm]'); if (!b) return;
  e.preventDefault(); e.stopPropagation();
  const [act, ...rest] = b.dataset.cm.split(':');
  if (act === 'use' && CMD) { CMD.pos = S.mapSel?.pos; S.mapSel = null; renderCard(); drawContribute(); }
  else if (act === 'here') { const pos = S.mapSel?.pos; openContribute('place'); CMD.pos = pos; drawContribute(); }
  else openContribute(act, rest.join(':'));
});
