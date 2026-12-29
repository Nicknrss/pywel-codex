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
  const list = k => Array.isArray(d[k]) ? d[k].filter(x => x && typeof x.id === 'string').map(x => x.spoiler === 'no' ? { ...x, spoiler: '' } : x) : [];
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
/* a guide's name: in the player's language, or as the game itself names the place */
const cmName = g => g.title?.[locale()] || (typeof g.title !== 'string' && cmTitle(cmTarget(g.for?.[0]))) || cmText(g.title);
/* finished: every part it is about is done, or what it gives is already in the Journal */
const cmDone = x => x.know ? (S.view?.learned || []).includes(x.know) : !!x.for?.length && x.for.every(n => { const o = cmTarget(n); return o && (o.quest ? missionDone(o.key, qDone(o.quest)) : qDone(o.key)); });
const cmTick = x => cmDone(x) ? `<span class="badge ok">${IC.check}</span>` : '';
const cmGuides = names => CM.guides.filter(g => (g.for || []).some(n => names.includes(n)));
/* what gives nothing away is on the page; the solution stays folded until the player opens it, one guide at a time */
const cmSrc = g => { const l = (Array.isArray(g.src) ? g.src : []).filter(u => /^https:\/\/[\w.-]+\//.test(u)); return l.length ? `<small class="cm-src faint">${l.map(u => `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(new URL(u).hostname.replace(/^www\./, ''))}</a>`).join(' · ')}</small>` : ''; };
const cmShow = x => t({ story: 'cm_show_story', loot: 'cm_show_loot' }[x.spoiler] || 'cm_show');
/* where it is: the nearest place the game names, and the button that opens the map there */
const cmAt = (pos, title) => cmPos(pos) ? `<div class="cm-at">${IC.pin}<span class="grow">${esc([...new Set([nearestNode(pos, 2500)?.title, regionAt(pos[0], pos[2])?.title])].filter(x => x && x !== catLabel('ocean_ruins')).join(' · ') || t('grp_dlc'))}</span>${mapBtn(pos, title)}</div>` : '';
function cmGuide(g, folded = false) {
  const step = s => `<li>${nl(cmText(s.t))}${(s.img ? [].concat(s.img) : []).map(cmImg).join('')}</li>`, steps = (g.steps || []).map(step).join('');
  const fact = (k, label) => g[k] ? `<p class="cm-fact"><b>${t(label)}:</b> ${esc(cmText(g[k]))}</p>` : '', loot = fact('reward', 'cf_reward') + fact('items', 'cf_items');
  return `<div class="cm-guide"><div class="cm-h">${IC.book}<b class="grow">${folded ? '' : esc(cmName(g))}</b>${cmBy(g)}</div>
    ${g.intro ? `<p>${nl(cmText(g.intro))}</p>` : ''}${(g.imgs || []).map(cmImg).join('')}
    ${fact('needs', 'cf_needs')}${g.spoiler === 'loot' ? '' : loot}
    ${folded ? cmAt(g.pos || cmTarget(g.for?.[0])?.pos, cmName(g)) : cmPos(g.pos) ? mapBtn(g.pos, cmName(g)) : ''}
    ${!steps ? '' : g.spoiler ? `<details data-id="cm-${esc(g.id)}"><summary>${IC.chev}${cmShow(g)}</summary>${g.spoiler === 'loot' ? loot : ''}<ol>${steps}</ol></details>` : `<ol>${steps}</ol>`}
    <button class="link-btn" data-cm="change:${esc(g.id)}">${t('cm_change')}</button>${cmSrc(g)}</div>`;
}
const cmFold = (g, more = '') => `<details class="cm-fold" data-id="cf-${esc(g.id)}"><summary>${IC.chev}<b class="grow">${esc(cmName(g))}</b>${cmTick(g)}</summary>${cmGuide(g, true)}${more}</details>`;
/* the help of a quest page: its own and its parts' guides, or the invitation to write the first one */
function cmQuestBox(q) {
  const names = [q.name, ...(q.missions || []).map(m => mission(m)?.name)], gs = cmGuides(names), ns = CM.notices.filter(n => (n.for || []).some(x => names.includes(x)));
  return `${ns.map(cmNotice).join('')}<section class="cm-box"><h3>${t('cm_help')}</h3>${gs.length > 2 ? `<details class="cm-all" data-id="cm-all"><summary>${IC.chev}<b>${t('cm_guide')}</b> <small class="faint">${gs.length}</small></summary>${gs.map(g => cmFold(g)).join('')}</details>` : gs.map(g => cmGuide(g)).join('') || `<p class="muted">${t('cm_none')}</p>`}
    <button class="btn small" data-cm="guide:${esc(q.name)}">${IC.flag}${t('cm_new')}</button></section>`;
}
function cmNotice(n) { return `<div class="note cm-notice">${IC.flag}<div class="grow"><b>${esc(cmText(n.title))}</b><p>${nl(cmText(n.text))}</p>${cmBy(n)}</div></div>`; }
function cmPlace(p) {
  const text = p.text ? `<p>${nl(cmText(p.text))}</p>` : '';
  return `<div class="cm-place">${p.how ? `<p>${nl(cmText(p.how))}</p>` : ''}${p.needs ? `<p class="cm-fact"><b>${t('cf_needs')}:</b> ${esc(cmText(p.needs))}</p>` : ''}${(p.imgs || []).map(cmImg).join('')}
    ${text && p.spoiler ? `<details data-id="cp-${esc(p.id)}"><summary>${IC.chev}${cmShow(p)}</summary>${text}</details>` : text}${cmBy(p)} <button class="link-btn" data-cm="change:${esc(p.id)}">${t('cm_change')}</button>${cmSrc(p)}</div>`;
}
/* the card of a point on the map */
function cmCard(it) {
  if (it.temp && it.cat === 'pin') return it.ask ? cmAsk() : '';
  if (it.cg) { const g = CM.guides.find(x => x.id === it.cg); return g ? `<div class="cm-card">${cmGuide(g)}</div>` : ''; }
  if (it.cm) { const p = CM.places.find(x => x.id === it.cm); return p ? cmPlace(p) : ''; }
  const m = it.mission && mission(it.mission), q = !m && it.quest && quest(it.quest), gs = cmGuides([m?.name, q?.name].filter(Boolean));
  if (gs.length) return `<div class="cm-card">${gs.map(g => cmGuide(g)).join('')}</div>`;
  return m && CATBY[it.cat]?.group === 'explore' ? `<p class="cm-ask"><span>${t('cm_none')}</span><button class="link-btn" data-cm="guide:${esc(m.name)}">${t('cm_new')}</button></p>` : '';
}
/* on the map: a mark on what has a guide, and a point of its own for the guides that are somewhere else (another entrance, a place with no marker) */
function cmMapItems(out) {
  const has = new Set(CM.guides.flatMap(g => g.for || []));
  for (const it of out) if (it.mission && has.has(mission(it.mission)?.name)) it.help = true;
  for (const g of CM.guides) if (cmPos(g.pos)) out.push({ cat: 'community', pos: g.pos, title: cmName(g), sub: cmCatName(cmCat(g)), cg: g.id, done: !!g.know && (S.view?.learned || []).includes(g.know), trackable: false });
}
/* what the map asks when a point is marked */
function cmAsk() {
  const row = (act, ic, k, d, hi) => `<button class="cm-opt ${hi ? 'hi' : ''}" data-cm="${act}">${ic}<span><b>${t(k)}</b><small>${t(d)}</small></span>${IC.chev}</button>`;
  return `<div class="cm-choose"><b>${t('mk_title')}</b>${row('at:guide', IC.book, 'cm_guide', 'mk_guide_d', 1)}${row('at:place', IC.pin, 'cm_place', 'mk_place_d')}${row('at:notice', IC.flag, 'cm_notice', 'mk_notice_d')}${row('mine', IC.target, 'mk_me', 'mk_me_d')}</div>`;
}
/* what is around a point: a guide says which of these it is about */
function cmNear(pos) {
  const l = [], seen = new Set();
  for (const x of [...Object.values(S.cat.quests).filter(q => q.name.startsWith('Challenge_')).flatMap(q => q.missions.map(mission)).filter(Boolean), ...Object.values(S.cat.quests).filter(q => followable(q) && !q.name.startsWith('Challenge_'))]) {
    const title = x.pos && cmTitle(x), d = title ? Math.hypot(x.pos[0] - pos[0], x.pos[2] - pos[2]) : 1e9;
    if (d < 400) l.push([d, x.name, title]);
  }
  return l.sort((a, b) => a[0] - b[0]).filter(x => !seen.has(x[2]) && seen.add(x[2])).slice(0, 8);
}
const cmTarget = n => Object.values(S.cat.missions).find(x => x.name === n) || Object.values(S.cat.quests).find(x => x.name === n);
const cmTitle = x => x ? x.quest ? missionTitle(x) : x.title : '';
function cmHome() {
  return `<div class="section-title"><div><h3>${t('cm_title')}</h3></div></div>${CM.notices.filter(n => !n.for?.length).slice(0, 2).map(cmNotice).join('')}
    <div class="cm-home"><p class="grow muted">${t('cm_d')}</p><a class="btn" href="#/community">${IC.book}${t('cm_title')}</a><button class="btn primary" data-cm="mark">${IC.pin}${t('mk_btn')}</button></div>`;
}
/* what each thing is about: one tab each. tools/community.py accepts only these */
const CM_CATS = ['memory', 'ruins', 'ocean', 'maze', 'sanctum', 'strongbox', 'secret', 'abyss', 'other'];
const cmCat = x => CM_CATS.includes(x.cat) ? x.cat : 'other';
const cmMemRoot = () => Object.values(S.cat.knowledgeGroups || {}).find(g => g.name === 'KnowledgeGroup_VisioneReadMemory');
const cmCatName = c => ({ memory: () => t('cm_mem'), ruins: () => catLabel('ancient_ruins'), ocean: () => catLabel('ocean_ruins'), maze: () => catLabel('maze'), sanctum: () => catLabel('sanctum'), strongbox: () => t('cm_box'), secret: () => catLabel('hidden_place'), abyss: () => t('layer_abyss') }[c]?.() || t('mk_other'));
/* every memory fragment of the game's journal, by region: the ones players found, the ones named after a place, and the ones still to be found */
function cmMemories() {
  const K = S.cat.knowledgeGroups, KN = S.cat.knowledge, learned = new Set(S.view?.learned || []), by = new Map(CM.places.filter(p => p.know).map(p => [p.know, p]));
  const all = (g, n = 0) => !g || n > 5 ? [] : [...(g.items || []), ...(g.children || []).flatMap(c => all(K[c], n + 1))];
  const row = (x, ask) => {
    const p = by.get(x.key), on = learned.has(x.key);
    if (p) return `<details class="cm-fold" data-id="cf-${esc(p.id)}"><summary>${IC.chev}<b class="grow">${esc(x.title)}</b>${on ? `<span class="badge ok">${IC.check}</span>` : IC.pin}</summary>${cmPlace(p)}${cmAt(p.pos, x.title)}</details>`;
    return knowRow({ ...x, hush: !on }, on) + (on || !ask || knowWhere(x).nodes.length ? '' : `<p class="cm-ask"><button class="link-btn" data-cm="mem:${x.key}">${t('cm_mem_send')}</button></p>`);
  };
  return (cmMemRoot()?.children || []).map(c => K[c]).filter(Boolean).map(g => {
    const l = [...new Set(all(g))].map(k => KN[k]).filter(x => x?.title).sort((a, b) => by.has(b.key) - by.has(a.key) || learned.has(a.key) - learned.has(b.key) || a.title.localeCompare(b.title, locale()));
    return l.length ? `<details class="cm-all cm-mem" data-id="cm-mem-${g.key}"><summary>${IC.chev}<b class="grow">${esc(g.title)}</b> <small class="faint">${l.filter(x => learned.has(x.key)).length}/${l.length} ${t('learned')}</small></summary>${l.map(x => cmIt(row(x, !/BossRematch|Journal/.test(g.name)), x.title, learned.has(x.key))).join('')}</details>` : '';  // a boss leaves its own where it falls; the archive's are read there
  }).join('');
}
/* an entry the search box and "show completed" can hide */
const cmIt = (html, q, done) => `<div class="cm-it" data-q="${esc(normU(q))}" ${done ? 'data-done' : ''}>${html}</div>`;
function cmFilter(main) {
  const q = normU(S.ui.cmQ || ''), all = S.ui.cmDone !== false; let n = 0;
  main.querySelectorAll('.cm-it').forEach(e => { const ok = (all || !('done' in e.dataset)) && q.split(' ').every(w => e.dataset.q.includes(w)); e.hidden = !ok; n += ok; });
  main.querySelectorAll('.cm-sec, .cm-mem').forEach(e => {
    const has = !!e.querySelector('.cm-it:not([hidden])'); e.hidden = !has;
    if (e.tagName === 'DETAILS') { if (q && has && !e.open) { e.open = true; e.dataset.auto = 1; } else if (!q && e.dataset.auto) { e.open = false; delete e.dataset.auto; } }
  });
  const no = main.querySelector('#cmNone'); if (no) no.hidden = !!n;
}
function pageCommunity(main) {
  const about = g => (g.for || []).map(cmTarget).filter(Boolean).map(x => `<a href="#/quests/${x.quest || x.key}">${esc(cmTitle(x))}</a>`).join(' · ');
  const ttl = x => x.steps ? cmName(x) : cmText(x.title), name = (a, b) => ttl(a).localeCompare(ttl(b), locale()), of = (l, c) => l.filter(x => cmCat(x) === c).sort(name);
  const count = c => of(CM.guides, c).length + of(CM.places, c).length + of(CM.notices, c).length;
  const cats = CM_CATS.filter(c => count(c) || (c === 'memory' && cmMemRoot())), cur = cats.includes(S.arg?.[0]) ? S.arg[0] : '';
  const place = p => `<section class="cm-box"><h3>${esc(cmText(p.title))}</h3>${cmPlace(p)}${cmAt(p.pos, cmText(p.title))}</section>`;
  const body = c => of(CM.notices, c).map(x => cmIt(cmNotice(x), cmText(x.title))).join('') + of(CM.guides, c).map(g => cmIt(cmFold(g, about(g)), `${cmName(g)} ${g.title?.en || ''}`, cmDone(g))).join('') + (c === 'memory' ? '' : of(CM.places, c).map(p => cmIt(place(p), cmText(p.title), cmDone(p))).join(''));
  const tab = (c, label, n) => `<a href="#/community${c ? '/' + c : ''}" ${c === cur ? 'class="on" aria-current="page"' : ''}>${esc(label)}${n ? ` <small>${n}</small>` : ''}</a>`;
  const card = c => c === 'memory' ? `<h2><a href="#/community/memory">${esc(cmCatName(c))}</a> <small class="faint">${count(c)}</small></h2>${of(CM.places, c).map(p => cmIt(`<details class="cm-fold" data-id="cf-${esc(p.id)}"><summary>${IC.chev}<b class="grow">${esc(cmText(p.title))}</b>${cmTick(p)}</summary>${cmPlace(p)}${cmAt(p.pos, cmText(p.title))}</details>`, cmText(p.title), cmDone(p))).join('')}` : `<h2>${esc(cmCatName(c))} <small class="faint">${count(c)}</small></h2>${body(c)}`;
  main.innerHTML = `<div class="page narrowish cm-page"><div class="page-head"><div><h1>${t('cm_title')}</h1><p class="muted">${t('cm_d')}</p></div></div>
    <nav class="cm-tabs" aria-label="${t('cm_title')}">${tab('', t('cm_all'), 0)}${cats.map(c => tab(c, cmCatName(c), count(c))).join('')}</nav>
    ${cats.length ? `<div class="hon-tools"><div class="searchbox">${IC.search}<input id="cmQ" placeholder="${t('search')}" value="${esc(S.ui.cmQ || '')}" aria-label="${t('search')}"></div><label class="toggle"><input type="checkbox" id="cmD" ${S.ui.cmDone !== false ? 'checked' : ''}>${t('show_done')}</label></div>` : ''}
    ${cur ? '' : `<div class="note cm-invite">${IC.pin}<div class="grow"><b>${t('nw_title')}</b><p>${t('nw_text')}</p><div class="row-btns"><button class="btn primary" data-cm="mark">${IC.pin}${t('mk_btn')}</button>${['guide', 'place', 'notice'].map(k => `<button class="btn" data-cm="${k}">${t('cm_' + k)}</button>`).join('')}</div></div></div>`}
    ${cur === 'memory' ? `<h2>${esc(cmCatName(cur))}</h2><p class="muted">${t('cm_mem_d')}</p>${cmMemories()}` : cur ? `<h2>${esc(cmCatName(cur))} <small class="faint">${count(cur)}</small></h2>${body(cur)}` : cats.map(c => `<section class="cm-sec">${card(c)}</section>`).join('')}
    ${cats.length ? `<div class="empty" id="cmNone" hidden>${t('no_results')}</div>` : `<div class="empty">${t('cm_empty')}</div>`}</div>`;
  bindRows(main);
  const q = $('#cmQ'), d = $('#cmD'); if (!q) return;
  q.oninput = () => { S.ui.cmQ = q.value; cmFilter(main); };
  d.onchange = () => { S.ui.cmDone = d.checked; cmFilter(main); };
  cmFilter(main);
}

/* ---------- sending ---------- */
let CMPICK = false;  // the next tap on the map answers the form
let CMD = null;  // what is being written; kept while a place is chosen on the map
const CM_SP = ['no', 'puzzle', 'story', 'loot'], CM_EN = { no: 'No spoilers', puzzle: 'Spoiler: puzzle solution', story: 'Spoiler: story', loot: 'Spoiler: reward' };
/* to the map, ready for the tap */
function cmMark(pick) { CMPICK = pick; S.placing = true; if (S.page !== 'map') location.hash = '#/map'; else { S.mapSel = null; renderCard(); startMark(true); } }
/* a guide has a sheet of its own on GitHub (guide.yml); the last three may stay empty */
const CF_TEXT = ['adds', 'spWhat', 'items', 'needs'], CF_REWARD = { artifact: 'Abyss Artifact', gear: 'Weapon or armor', item: 'Item or material', skill: 'Skill', money: 'Money', other: 'Other' };
function openContribute(kind, about, pos = null) {
  if (!S.cat) return;
  CMD = { kind, title: '', text: '', spoiler: null, pos, imgs: [], for: '', change: '', adds: '', spWhat: '', items: '', needs: '', reward: [], know: null };
  if (kind === 'change') { const x = [...CM.guides, ...CM.places].find(g => g.id === about); CMD.change = about; CMD.title = x ? cmText(x.title) : ''; }
  else if (about) { CMD.for = about; CMD.title = cmTitle(cmTarget(about)); }
  drawContribute();
}
function drawContribute() {
  const guide = CMD.kind === 'guide', line = (k, label, opt) => `<label>${t(label)}${opt ? ` <small class="faint">${t('cf_opt')}</small>` : ''}<input class="select" id="cf_${k}" maxlength="160" value="${esc(CMD[k])}"></label>`;
  const d = CMD, p = S.view?.player, needPos = d.kind === 'place' || (d.kind === 'guide' && !d.for), near = d.kind === 'guide' && d.pos ? cmNear(d.pos) : [];
  openModal(`<div class="cm-form"><h2>${t('cm_' + d.kind)}</h2><p class="muted">${t('cm_s3')}</p>
    <label>${t(guide ? 'cf_name' : 'cm_name')}<input class="select" id="cmName" maxlength="120" value="${esc(d.title)}"></label>
    ${guide ? line('adds', 'cf_adds') : ''}
    ${d.kind === 'notice' ? '' : `<div class="cm-where"><b>${t('cm_where')}</b> <span id="cmAt">${d.pos ? esc(reportPlace(d.pos) || d.pos.map(Math.round).join(', ')) : '—'}</span>
      <div class="row-btns"><button class="btn small" id="cmPick">${IC.map}${t('cm_pick')}</button>${p ? `<button class="btn small" id="cmMe">${IC.target}${t('cm_me')}</button>` : ''}</div></div>`}
    ${near.length ? `<label>${t('mk_about')}<select class="select" id="cmFor">${near.map(([, n, x]) => `<option value="${esc(n)}" ${n === d.for ? 'selected' : ''}>${esc(x)}</option>`).join('')}<option value="" ${d.for ? '' : 'selected'}>${t('mk_other')}</option></select></label>` : ''}
    <label>${t(guide ? 'cf_steps' : 'cm_text')}<textarea id="cmText" rows="6" maxlength="4000">${esc(d.text)}</textarea></label>
    <fieldset class="rp-kinds"><legend>${t('cm_sp')}</legend>${CM_SP.map(k => `<label><input type="radio" name="cmsp" value="${k}" ${d.spoiler === k ? 'checked' : ''}>${t('cm_sp_' + k)}</label>`).join('')}</fieldset>
    ${guide ? `<div id="cfSp" class="${d.spoiler && d.spoiler !== 'no' ? '' : 'hidden'}">${line('spWhat', 'cf_spwhat')}</div>` : ''}
    ${d.kind === 'notice' ? '' : `<div class="cm-pics"><b>${t('cm_imgs')}</b><p class="faint small">${t('cm_imgs_d')}</p><div class="cm-thumbs">${d.imgs.map((f, i) => `<button data-i="${i}" title="×"><img src="${f.url}" alt=""></button>`).join('')}</div><button class="btn small" id="cmAdd">${t('cm_add')}</button></div>`}
    ${guide ? `<fieldset class="rp-kinds cf-reward"><legend>${t('cf_reward')} <small class="faint">${t('cf_opt')}</small></legend>${Object.keys(CF_REWARD).map(k => `<label><input type="checkbox" name="cfrw" value="${k}" ${d.reward.includes(k) ? 'checked' : ''}>${t('cf_r_' + k)}</label>`).join('')}</fieldset>${line('items', 'cf_items', 1)}${line('needs', 'cf_needs', 1)}` : ''}
    <div id="cmMsg" role="alert"></div><div class="rp-acts"><button class="btn primary" id="cmNext">${t('cm_next')}</button></div></div>`, 'small');
  const keep = () => { d.title = $('#cmName').value.trim(); d.text = $('#cmText').value.trim(); d.spoiler = $('[name=cmsp]:checked')?.value || null; if (guide) { for (const k of CF_TEXT) d[k] = $('#cf_' + k).value.trim(); d.reward = $$('[name=cfrw]:checked').map(x => x.value); if (d.spoiler === 'no') d.spWhat = ''; } }, again = () => { keep(); drawContribute(); };
  const fo = $('#cmFor'); if (fo) fo.onchange = () => { const old = cmTitle(cmTarget(d.for)), n = $('#cmName'); d.for = fo.value; if (!n.value.trim() || n.value.trim() === old) n.value = cmTitle(cmTarget(d.for)) || ''; };
  if (guide) $$('[name=cmsp]').forEach(r => r.onchange = () => $('#cfSp').classList.toggle('hidden', r.value === 'no'));
  const on = (id, f) => { const b = $(id); if (b) b.onclick = f; };
  on('#cmMe', () => { d.pos = [p.x, p.y || 0, p.z]; again(); });
  on('#cmPick', () => { keep(); closeModal(); CMD = d; cmMark(true); });
  on('#cmAdd', () => { const i = document.createElement('input'); i.type = 'file'; i.accept = 'image/*'; i.multiple = true; i.onchange = async () => { keep(); for (const f of [...i.files].slice(0, 6 - d.imgs.length)) { const x = await cmShrink(f); if (x) d.imgs.push(x); } drawContribute(); }; i.click(); });
  $$('.cm-thumbs button').forEach(b => b.onclick = () => { d.imgs.splice(+b.dataset.i, 1); again(); });
  on('#cmNext', () => {
    keep();
    const miss = [!d.title && (guide ? 'cf_name' : 'cm_name'), guide && !d.adds && 'cf_adds', needPos && !d.pos && 'cm_where', d.text.length < 10 && (guide ? 'cf_steps' : 'cm_text'), !d.spoiler && 'cm_sp', guide && d.spoiler && d.spoiler !== 'no' && !d.spWhat && 'cf_spwhat', d.kind !== 'notice' && d.kind !== 'change' && !d.imgs.length && 'cm_imgs'].filter(Boolean);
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
/* everything travels in the address, except the yes or no of the spoiler: GitHub does not let a choice be filled in from outside */
function cmGuideURL(d, data) {
  const where = [d.pos && reportPlace(d.pos), d.for && cmTitle(cmTarget(d.for)), d.pos && d.pos.map(Math.round).join(', ')].filter(Boolean).join(' · ');
  const f = { name: d.title, adds: d.adds, where, steps: d.text, spoiler_what: d.spoiler === 'no' ? '' : `${CM_EN[d.spoiler].replace('Spoiler: ', '')}: ${d.spWhat}`, reward: d.reward.map(k => CF_REWARD[k]).join(', '), items: d.items, needs: d.needs };
  const make = o => `${REPO_URL}/issues/new?${new URLSearchParams({ template: 'guide.yml', title: `[guide] ${d.title}`, ...Object.fromEntries(Object.entries(o).filter(x => x[1])), data })}`;
  let u = make(f); if (u.length < 7500) return [u, ''];
  u = make({ ...f, steps: '' }); if (u.length < 7500) return [u, d.text];
  return [make({ name: d.title }), Object.entries(f).filter(x => x[1]).map(([k, v]) => `${k}: ${v}`).join('\n\n')];
}
function cmURL(d) {
  const data = JSON.stringify({ v: 1, app: S.status?.version || 'web', lang: locale(), kind: d.kind, pos: d.pos && d.pos.map(Math.round), for: d.for || null, change: d.change || null, know: d.know || undefined, spoiler: d.spoiler, images: d.imgs.length });
  if (d.kind === 'guide') return cmGuideURL(d, data);
  const make = text => `${REPO_URL}/issues/new?${new URLSearchParams({ template: 'community.yml', title: `[${d.kind}] ${d.title}`, name: d.title, text, spoiler: CM_EN[d.spoiler], data })}`;
  const u = make(d.text); return u.length < 7500 ? [u, ''] : [make(''), d.text];  // too long for an address: pasted by hand
}
function sendContribute() {
  const d = CMD, [url, long] = cmURL(d), clip = !!(navigator.clipboard?.write && window.ClipboardItem);
  openModal(`<div class="cm-form"><h2>${esc(d.title)}</h2><ol class="cm-steps"><li><p>${t('cm_s1')}${d.kind === 'guide' ? ` <b>${t('cf_spgh', { a: `“${t(d.spoiler === 'no' ? 'cf_no' : 'cf_yes')}”` })}</b>` : ''}</p><button class="btn primary" id="cmOpen">${IC.linkOut}${t('cm_open')}</button></li>
    ${d.imgs.length ? `<li><p>${t('cm_s2')}</p><div class="cm-thumbs">${d.imgs.map((f, i) => `<div><img src="${f.url}" alt="">${clip ? `<button class="btn small" data-copy="${i}">${t('cm_copy')}</button>` : `<a class="btn small" download="pywel-${i + 1}.png" href="${f.url}">${IC.download}</a>`}</div>`).join('')}</div></li>` : ''}
    <li><p>${t('cm_s3')}</p></li></ol></div>`, 'small');
  $('#cmOpen').onclick = async () => { if (long) try { await navigator.clipboard.writeText(long); toast(t('rp_pasted'), { ms: 12000 }); } catch { /* no clipboard */ } openExternal(url); };
  $$('[data-copy]').forEach(b => b.onclick = async () => { try { await navigator.clipboard.write([new ClipboardItem({ 'image/png': d.imgs[+b.dataset.copy].blob })]); b.innerHTML = IC.check; } catch { const a = document.createElement('a'); a.href = d.imgs[+b.dataset.copy].url; a.download = 'pywel.png'; a.click(); } });
}
document.addEventListener('click', e => {
  const im = e.target.closest?.('[data-cmimg]'); if (im) { e.preventDefault(); openModal(`<img class="cm-full" src="community/img/${im.dataset.cmimg}" alt="">`); return; }
  const b = e.target.closest?.('[data-cm]'); if (!b) return;
  e.preventDefault(); e.stopPropagation();
  const [act, ...rest] = b.dataset.cm.split(':');
  if (act === 'mark') { closeModal(); cmMark(false); }
  else if (act === 'mine') { S.mapSel.ask = false; S.mapSel.sub = t('pin_new_d'); renderCard(); }
  else if (act === 'at') {
    const pos = S.mapSel?.pos, near = rest[0] === 'guide' && pos ? cmNear(pos)[0] : null;
    openContribute(rest[0], near && near[0] < 80 ? near[1] : '', pos);
  }
  else if (act === 'mem') { const x = S.cat.knowledge[rest[0]]; openContribute('place', ''); CMD.know = x.key; CMD.title = x.title; drawContribute(); }  // which fragment it is goes along
  else openContribute(act, rest.join(':'));
});
