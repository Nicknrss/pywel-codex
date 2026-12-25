/* ================= items: database and set builder =================
   Everything comes from the game's item table (see data/items.py): stats at each enhancement
   level, grade, sockets, sets, the blueprint that crafts it and the quests that hand it out. */
const IT_TABS = ['weapon', 'armor', 'shield', 'accessory', 'abyss', 'backpack', 'steed', 'mount', 'home', 'tool', 'dye', 'build'];
const GRADE_C = ['#8b8b8b', '#cfcfcf', '#62c36f', '#4ea6e6', '#b47ff0', '#f2a33a', '#e5484d'];
let ITX = null;
function itIdx() {
  if (!ITX || ITX.cat !== S.cat) {
    const items = S.cat.items || [];
    const statKey = {}; for (const [k, v] of Object.entries(S.cat.stats || {})) statKey[v.name] = +k;
    ITX = { cat: S.cat, by: new Map(items.map(i => [i.key, i])), statKey };
  }
  return ITX;
}
const itemBy = k => itIdx().by.get(+k);
const statT = k => S.cat.stats?.[k]?.title || String(k);
const gradeT = g => t('grade_' + (g || 0));
function lvAt(it, lv) { const L = it.lv || []; return L.length ? L[Math.min(lv ?? 99, L.length - 1)] : []; }
function maxLv(it) { return Math.max(0, (it.lv || []).length - 1); }
function statOf(it, name, lv) { const k = itIdx().statKey[name]; const s = lvAt(it, lv).find(x => x[0] === k); return s ? s[1] : 0; }
/* The number that ranks an item in its slot: attack for weapons, defence for armour and shields. */
function primaryName(it) { return it.cat === 'weapon' || (it.cat === 'tool' && statOf(it, 'DDD', 0)) ? 'DDD' : (it.cat === 'armor' || it.cat === 'shield') ? 'DPV' : null; }
// a one-strike item (e.g. the Apocalypse Axe: 99999 attack, shatters on use) is not a real "best weapon"
const oneShot = it => it.cat === 'weapon' && statOf(it, 'DDD', 0) >= 9999;
function primary(it, lv) {
  if (oneShot(it)) return 0;
  const n = primaryName(it);
  if (n) return statOf(it, n, lv);
  return lvAt(it, lv).filter(s => s[1] > 0).reduce((a, s) => a + s[1], 0);
}
function fmtStat([k, v]) { return v < 0 ? `${esc(statT(k))} <b>${t('lvl_short')} ${-v}</b>` : `${esc(statT(k))} <b>${fmtNum(v)}</b>`; }
function fmtNum(v) { return Number.isInteger(v) ? String(v) : v.toFixed(1).replace(/\.0$/, ''); }
function typeT(it) { return it.type ? t('wt_' + it.type) : t('slot_' + it.slot); }
function itemIcon(it, cls = '') { const kn = !it?.icon && it?.cat === 'steed' && S.cat.knowledge[it.know]?.img; if (kn) return `<span class="it-ic pic ${cls}" style="--g:${GRADE_C[0]}"><img src="${imgUrl(kn)}" alt="" loading="lazy" decoding="async"></span>`; if (!it?.icon && it?.cat === 'steed') return `<span class="it-ic glyph ${cls}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true">${STEED_IC[it.slot] || ''}</svg></span>`; return it?.icon ? `<span class="it-ic ${cls}" style="--g:${GRADE_C[it.grade] || GRADE_C[0]}"><img src="itemicons/${it.icon}.webp" alt="" loading="lazy" decoding="async"></span>` : `<span class="it-ic none ${cls}" style="--g:${GRADE_C[it?.grade] || GRADE_C[0]}"></span>`; }
function gradeDot(g) { return `<span class="gdot" style="--g:${GRADE_C[g] || GRADE_C[0]}" title="${esc(gradeT(g))}"></span>`; }
/* ---------- "I own this" ----------
   With a save, what the player holds is ticked by itself; a tick by hand goes over it. Consoles and
   the website tick by hand. */
const NO_STATS = new Set(['home', 'steed']);
// most mounts have no picture in the game's files: a drawn sign of their kind stands in
const STEED_IC = {
  horse: '<path d="M7 20H4v-3l1-1V9a7 7 0 0 1 14 0v7l1 1v3h-3l-1-4V9a4 4 0 0 0-8 0v7z"/>',
  beast: '<path d="M12 12c-3 0-5 2.5-5 5 0 1.8 1.2 3 2.8 3 .9 0 1.4-.4 2.2-.4s1.3.4 2.2.4c1.6 0 2.8-1.2 2.8-3 0-2.5-2-5-5-5z"/><ellipse cx="5" cy="11" rx="1.6" ry="2.2"/><ellipse cx="9" cy="6.5" rx="1.6" ry="2.4"/><ellipse cx="15" cy="6.5" rx="1.6" ry="2.4"/><ellipse cx="19" cy="11" rx="1.6" ry="2.2"/>',
  wagon: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="2"/><path d="M12 3.500V10M12 14v6.500M3.5 12H10M14 12h6.500M6 6l4.6 4.600M13.4 13.4 18 18M18 6l-4.6 4.600M10.6 13.4 6 18"/>',
  ship: '<path d="M3 16h18l-3 5H6zM12 3v13M12 4c4 2 6 5 6 9h-6M12 6c-3 2-5 4-5 7h5"/>',
  machine: '<circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="6.5"/><path d="M12 2.500v3M12 18.500v3M2.5 12h3M18.5 12h3M5.3 5.300l2.1 2.100M16.6 16.600l2.1 2.100M18.7 5.300l-2.1 2.100M7.4 16.600l-2.1 2.1"/>',
};
const STEED_ORDER = Object.keys(STEED_IC);
let OWNX = null;
function owns(k) {
  const m = manualData().own?.[k];
  if (m != null) return !!m;
  if (OWNX?.view !== S.view) OWNX = { view: S.view, set: new Set(S.view?.owned || []) };
  return OWNX.set.has(+k);
}
function ownBtn(it, label = false) {
  const on = owns(it.key), tx = t(on ? 'own_on' : 'own_off');
  return label ? `<button class="btn small own-btn ${on ? 'on' : ''}" data-own="${it.key}" aria-pressed="${on}"><span class="check ${on ? 'on' : ''}"></span><span class="own-l">${tx}</span></button>`
    : `<button class="check btnlike own ${on ? 'on' : ''}" data-own="${it.key}" aria-pressed="${on}" title="${tx}" aria-label="${esc(it.title)}: ${t('own_off')}"></button>`;
}
function ownTotal(list) { return totalBar(t('own_total'), list.filter(i => owns(i.key)).length, list.length); }
document.addEventListener('click', async e => {
  const b = e.target.closest('[data-own]'); if (!b) return;
  e.preventDefault(); e.stopPropagation();
  const k = b.dataset.own, on = !owns(k), saved = new Set(S.view?.owned || []).has(+k);
  // back to what the save says: drop the hand mark instead of storing the same answer
  const val = saved === on ? null : on;
  const own = { ...(manualData().own || {}) }; if (val == null) delete own[k]; else own[k] = val ? 1 : 0;
  S.status = { ...S.status, manual: { ...manualData(), own } };
  $$(`[data-own="${k}"]`).forEach(x => {
    x.setAttribute('aria-pressed', on); x.classList.toggle('on', on); x.querySelector('.check')?.classList.toggle('on', on);
    const l = x.querySelector('.own-l'); if (l) l.textContent = t(on ? 'own_on' : 'own_off'); else x.title = t(on ? 'own_on' : 'own_off');
  });
  const tot = $('#ownTotal'), it = itemBy(k); if (tot && it) tot.innerHTML = ownTotal((S.cat.items || []).filter(i => i.cat === S.ui.itf?.tab));
  try { const st = await api('/api/manual', { own: { [k]: val } }); S.status = { ...S.status, ...st }; } catch { toast(t('own_err')); }
  if (S.page === 'guide' && S.arg?.[0] === 'honorary') { S.keepScroll = true; render(); }
}, true);
const HEROES = ['kliff', 'damian', 'oongka'];
function whoOf(it) { return it?.who?.length ? it.who : it?.char ? [it.char] : null; }  // null: anyone
function charOk(it, ch) { const w = whoOf(it); return !ch || ch === 'all' || !w || w.includes(ch); }
function heroChips(it) { const w = whoOf(it); return w ? `<span class="hero-chips" title="${esc(t('it_only', { c: w.map(c => t('char_' + c)).join(', ') }))}">${w.map(c => `<span class="hero-chip h-${c}">${esc(t('char_' + c))}</span>`).join('')}</span>` : `<span class="hero-chips"><span class="hero-chip any">${esc(t('it_any_hero'))}</span></span>`; }

/* the shops that sell it, by kind of shop, each town a link to the map */
function itemShops(it) {
  const by = new Map();
  for (const [type, at] of it.shop || []) {
    const name = dict()['shop_' + type] || t('shop_other'), n = at && !isNaN(at) ? nodeBy(at) : null;
    const place = n?.pos ? `<a href="#" data-goto="${n.pos.join(',')}" data-label="${esc(name + ' · ' + n.title)}">${esc(n.title)}</a>` : at === 'camp' ? esc(t('at_camp')) : at === 'home' ? esc(t('at_home')) : '';
    const s = by.get(name) || by.set(name, new Set()).get(name); if (place) s.add(place);
  }
  return [...by].map(([name, s]) => `<div>${esc(name)}${s.size ? `: ${[...s].join(', ')}` : ` <span class="faint">(${esc(t('shop_nowhere'))})</span>`}</div>`).join('');
}
function chapterOfQuest(q) {
  const c = (S.view?.overview?.chapters || []).find(c => c.quests.some(k => +k === +q.key));
  return c ? `${t('chapter_main')}, ${chapterLabel(c)}` : '';
}
/* a quest reward that was left behind: is it too late, and where to look */
const RESOLD = new Set(['weapon', 'shield', 'armor', 'accessory']);
function itemMissed(it, qs) {
  const li = [], left = qs.find(o => !qDone(o.q.key)), alt = [it.shop?.length && t('miss_buy'), it.recipe && t('miss_craft')].filter(Boolean);
  if (owns(it.key)) li.push(t('miss_have'));
  else if (left) li.push(t('miss_yet', { q: left.q.title }));
  if (alt.length) li.push(t('miss_alt', { w: alt.join(t('miss_or')) }));
  li.push(t(qs.some(o => questCategory(o.q) === 'main') ? 'miss_once' : 'miss_once_side'));
  if (!owns(it.key)) li.push(t('miss_chest'));
  if (RESOLD.has(it.cat)) li.push(t('miss_lost'));
  if (!owns(it.key) && !left && !alt.length) li.push(t('miss_save'));
  return `<div class="iw miss"><b>${IC.info || IC.spark}${t('miss_t')}</b><ul>${li.map(x => `<li>${esc(x)}</li>`).join('')}</ul></div>`;
}

/* Where an item comes from: its blueprint (and who gives it), its journal entry's places, quest rewards. */
function itemWhere(it) {
  const out = [];
  const rk = it.recipe && S.cat.knowledge[it.recipe];
  if (rk) {
    const w = knowWhere(rk);
    out.push(`<div class="iw"><b>${IC.collection}${t('it_craft')}</b><div><div>${esc(rk.title)}${(S.view?.learned || []).includes(rk.key) ? ` <span class="badge ok sm">${t('known')}</span>` : ''}</div>
      ${rk.desc ? `<div class="d full">${nl(rk.desc)}</div>` : ''}
      ${w.qs.length ? `<div class="d where">${IC.quests}<span>${t('it_bp_from')}: ${w.qs.slice(0, 3).map(o => `<a href="#/quests/${o.q.key}">${esc(o.q.title)}</a> <span class="badge sm">${t('st_' + qStatus(o.q.key))}</span>`).join(' · ')}</span></div>` : ''}
      ${w.nodes.length ? `<div class="d where">${IC.pin}<span>${w.nodes.slice(0, 4).map(n => `<a href="#" data-goto="${n.pos.join(',')}" data-label="${esc(rk.title)}">${esc(n.title)}</a>`).join(' · ')}</span></div>` : ''}</div></div>`);
  }
  const qs = [];
  for (const mk of it.src || []) { const q = questOfMission(mk); if (q?.title && !qs.some(o => o.q.key === q.key)) qs.push({ q, m: mission(mk) }); }
  if (qs.length) out.push(`<div class="iw"><b>${IC.quests}${t('reward_of')}</b><div>${qs.slice(0, 4).map(o => `<a href="#/quests/${o.q.key}">${esc(o.q.title)}</a>${o.m && missionTitle(o.m) && missionTitle(o.m) !== o.q.title ? ` <span class="faint">(${esc(missionTitle(o.m))})</span>` : ''}${chapterOfQuest(o.q) ? `<span class="faint">, ${esc(chapterOfQuest(o.q))}</span>` : ''} <span class="badge sm">${t('st_' + qStatus(o.q.key))}</span>`).join('<br>')}</div></div>`);
  const buy = itemShops(it);
  if (buy) out.unshift(`<div class="iw"><b>${IC.pin}${t('it_buy')}</b><div>${buy}</div></div>`);
  if (it.via?.length) out.push(`<div class="iw"><b>${IC.spark}${t('it_ways')}</b><div>${it.via.map(v => `<div>${esc(t('via_' + v))}</div>`).join('')}</div></div>`);
  const at = (it.at || []).map(nodeBy).filter(n => n?.pos);
  if (at.length) out.unshift(`<div class="iw"><b>${IC.pin}${t('found_at')}</b><div>${at.map(n => `<a href="#" data-goto="${n.pos.join(',')}" data-label="${esc(it.title)}">${esc(n.title)}</a> <span class="faint">${distLabel(distTo(n.pos))}</span>`).join(' · ')}</div></div>`);
  const kn = it.know && S.cat.knowledge[it.know];
  if (kn) {
    const w = knowWhere(kn);
    if (w.nodes.length) out.push(`<div class="iw"><b>${IC.pin}${t('found_at')}</b><div>${w.nodes.slice(0, 5).map(n => `<a href="#" data-goto="${n.pos.join(',')}" data-label="${esc(it.title)}">${esc(n.title)}</a> <span class="faint">${distLabel(distTo(n.pos))}</span>`).join(' · ')}</div></div>`);
  }
  if (qs.length) out.push(itemMissed(it, qs));
  return out.join('') || `<p class="faint">${t(it.cat === 'steed' ? 'it_where_steed' : 'it_where_none')}</p>`;
}
function itemDetail(it) {
  const L = it.lv || [];
  const keys = []; for (const lv of L) for (const [k] of lv) if (!keys.includes(k)) keys.push(k);
  const table = L.length ? `<div class="it-table-wrap"><table class="it-table"><thead><tr><th>${t('it_level')}</th>${keys.map(k => `<th>${esc(statT(k))}</th>`).join('')}</tr></thead>
    <tbody>${L.map((lv, i) => `<tr><td>+${i}</td>${keys.map(k => { const s = lv.find(x => x[0] === k); return `<td>${s ? (s[1] < 0 ? `${t('lvl_short')} ${-s[1]}` : fmtNum(s[1])) : '—'}</td>`; }).join('')}</tr>`).join('')}</tbody></table></div>` : '';
  const set = it.set && S.cat.itemSets?.[it.set];
  return `${it.icon ? `<div class="it-hero">${itemIcon(it, 'big')}</div>` : ''}${it.desc ? `<p class="it-desc">${nl(it.desc)}</p>` : ''}
    <div class="it-own">${ownBtn(it, true)}</div>
    <div class="it-meta">${NO_STATS.has(it.cat) && !it.grade ? '' : `${gradeDot(it.grade)}<span>${esc(gradeT(it.grade))}</span><span>· </span>`}<span>${esc(typeT(it))}</span>${it.sockets ? `<span>· ${t('it_sockets', { n: it.sockets })}</span>` : ''}${whoOf(it) ? `<span>· ${t('it_only', { c: whoOf(it).map(c => t('char_' + c)).join(', ') })}</span>` : NO_STATS.has(it.cat) ? '' : `<span>· ${t('it_any_hero')}</span>`}</div>
    ${set ? `<div class="it-set">${IC.layers}<span>${t('it_set')}: <b>${esc(set.title)}</b> — ${set.items.map(itemBy).filter(Boolean).map(p => `<a href="#/items/${p.key}">${esc(t('slot_' + p.slot))}</a>`).join(' · ')}</span></div>` : ''}
    ${table}
    <div class="qg-sec">${t('it_how')}</div>${itemWhere(it)}
    ${reportBtn('item', it.key)}
    ${!['abyss', 'tool', 'home', 'steed', 'mount'].includes(it.cat) ? `<button class="btn small" data-build-add="${it.key}">${IC.plus || '+'}${t('it_add_build')}</button>` : ''}`;
}
function itemRow(it, lv) {
  const pn = primaryName(it), pv = primary(it, lv);
  const head = `${ownBtn(it)}${itemIcon(it)}<div class="grow it-lines"><b class="it-name" title="${esc(it.title)}">${esc(it.title)}</b><div class="fsub it-sub"><span>${esc(typeT(it))}</span>${NO_STATS.has(it.cat) && !it.grade ? '' : `<span>${esc(gradeT(it.grade))}</span>`}${it.sockets ? `<span>${t('it_sockets', { n: it.sockets })}</span>` : ''}${it.recipe ? `<span>${t('it_craftable')}</span>` : ''}${oneShot(it) ? `<span class="it-once">${t('it_one_shot')}</span>` : ''}</div>${NO_STATS.has(it.cat) ? '' : heroChips(it)}</div>
    ${it.lv?.length ? `<span class="it-main">${pn ? esc(statT(itIdx().statKey[pn])) + ' ' : ''}<b>${fmtNum(oneShot(it) ? statOf(it, 'DDD', 0) : pv)}</b><small>+${Math.min(lv, maxLv(it))}</small></span>` : ''}`;
  return `<details class="fold it" data-id="it${it.key}" ${S.ui.itOpen === it.key ? 'open' : ''}><summary>${IC.chev}${head}</summary><div class="body">${itemDetail(it)}</div></details>`;
}

function pageItems(main) {
  const items = S.cat.items || [];
  if (!items.length) { main.innerHTML = `<div class="page"><div class="empty">${t('it_none')}</div></div>`; return; }
  const f = S.ui.itf || (S.ui.itf = { tab: 'weapon', q: '', type: 'all', grade: 0, char: 'all', sort: 'best', lv: 10, bySet: false, view: 'grid', own: 'all' });
  const sel = S.arg?.[0] && /^\d+$/.test(S.arg[0]) ? itemBy(S.arg[0]) : null;
  if (S.arg?.[0] && IT_TABS.includes(S.arg[0])) { f.tab = S.arg[0]; if (S.arg[1] && S.ui.itArg !== S.arg.join('/')) { S.ui.itArg = S.arg.join('/'); f.q = decodeURIComponent(S.arg[1]); } }
  if (sel && S.ui.itSel !== sel.key) { S.ui.itSel = sel.key; f.tab = sel.cat; f.q = ''; f.type = 'all'; f.grade = 0; f.own = 'all'; S.ui.itOpen = sel.key; }
  const counts = {}; items.forEach(i => counts[i.cat] = (counts[i.cat] || 0) + 1);
  counts.dye = dyeGroups('92').reduce((a, g) => a + g.items.length, 0);
  let body;
  if (f.tab === 'build') body = buildView();
  else if (f.tab === 'abyss') body = abyssView(f);
  else if (f.tab === 'dye') body = dyeView(f);
  else body = listView(f, items.filter(i => i.cat === f.tab));
  main.innerHTML = `<div class="page"><div class="page-head it-head"><div><h1>${t('items_title')}</h1><p class="muted">${t('items_text')}</p></div>${['build', 'dye'].includes(f.tab) ? '' : `<div id="ownTotal">${ownTotal(items.filter(i => i.cat === f.tab))}</div>`}</div>
    <div class="chips scroll it-tabs">${IT_TABS.map(x => `<a class="chip ${f.tab === x ? 'on' : ''}" href="#/items/${x}">${t('itc_' + x)}${counts[x] ? `<span class="n">${counts[x]}</span>` : ''}</a>`).join('')}</div>
    ${body}</div>`;
  bindRows(main);
  $$('details.fold.it', main).forEach(d => d.addEventListener('toggle', () => { if (d.open) S.ui.itOpen = +d.dataset.id.slice(2); }));
  const on = (id, ev, fn) => { const el = $('#' + id); if (el) el[ev] = fn; };
  const re = () => { S.keepScroll = true; render(); };
  on('itq', 'oninput', e => { f.q = e.target.value; const p = e.target.selectionStart; clearTimeout(S.itT); S.itT = setTimeout(() => { render(); const n = $('#itq'); n.focus(); n.setSelectionRange(p, p); }, 160); });
  on('ittype', 'onchange', e => { f.type = e.target.value; re(); });
  on('itgrade', 'onchange', e => { f.grade = +e.target.value; re(); });
  on('itchar', 'onchange', e => { f.char = e.target.value; re(); });
  on('itsort', 'onchange', e => { f.sort = e.target.value; re(); });
  on('itlv', 'onchange', e => { f.lv = +e.target.value; re(); });
  { const box = $('.it-tabs', main), cur = $('.it-tabs .on', main); if (box && cur && box.scrollWidth > box.clientWidth) box.scrollLeft = cur.offsetLeft - box.offsetLeft - (box.clientWidth - cur.offsetWidth) / 2; }
  on('itown', 'onchange', e => { f.own = e.target.value; re(); });
  on('itmore', 'onclick', () => { S.ui.itN = (S.ui.itN || 300) + 300; re(); });
  on('itset', 'onchange', e => { f.bySet = e.target.checked; re(); });
  $$('#itview button', main).forEach(b => b.onclick = () => { f.view = b.dataset.v; re(); });
  if (f.tab === 'build') bindBuild(main);
  if (sel) { const d = $(`details[data-id="it${sel.key}"]`, main); if (d) setTimeout(() => d.scrollIntoView({ block: 'center' }), 30); }
}
function filters(f, list, opts = {}) {
  const types = [...new Set(list.map(i => i.type ? 't:' + i.type : 's:' + i.slot))];
  const tl = v => v.startsWith('t:') ? t('wt_' + v.slice(2)) : t('slot_' + v.slice(2));
  return `<div class="it-filters">
    <div class="searchbox">${IC.search}<input id="itq" placeholder="${t('it_search')}" value="${esc(f.q)}"></div>
    ${types.length > 1 ? `<select id="ittype" class="select" aria-label="${t('it_type_l')}"><option value="all">${t('it_all_types')}</option>${types.sort((a, b) => tl(a).localeCompare(tl(b))).map(v => `<option value="${v}" ${f.type === v ? 'selected' : ''}>${esc(tl(v))}</option>`).join('')}</select>` : ''}
    <select id="itown" class="select" aria-label="${t('own_filter')}">${['all', 'yes', 'no'].map(v => `<option value="${v}" ${(f.own || 'all') === v ? 'selected' : ''}>${t('own_f_' + v)}</option>`).join('')}</select>
    ${f.tab === 'steed' ? '' : `<select id="itgrade" class="select" aria-label="${t('it_grade_l')}"><option value="0">${t('it_all_grades')}</option>${[5, 4, 3, 2, 1].map(g => `<option value="${g}" ${f.grade === g ? 'selected' : ''}>${esc(gradeT(g))}</option>`).join('')}</select>`}
    ${NO_STATS.has(f.tab) ? '' : `<select id="itchar" class="select" aria-label="${t('it_char_l')}">${['all', 'kliff', 'damian', 'oongka'].map(c => `<option value="${c}" ${f.char === c ? 'selected' : ''}>${c === 'all' ? t('it_all_chars') : t('char_' + c)}</option>`).join('')}</select>`}
    ${opts.noSort || NO_STATS.has(f.tab) ? '' : `<select id="itsort" class="select" aria-label="${t('it_sort_l')}">${['best', 'grade', 'name'].map(s => `<option value="${s}" ${f.sort === s ? 'selected' : ''}>${t('it_sort_' + s)}</option>`).join('')}</select>
    <select id="itlv" class="select" title="${t('it_level')}" aria-label="${t('it_level')}">${Array.from({ length: 11 }, (_, i) => `<option value="${i}" ${f.lv === i ? 'selected' : ''}>+${i}</option>`).join('')}</select>`}
    ${opts.sets ? `<label class="toggle"><input type="checkbox" id="itset" ${f.bySet ? 'checked' : ''}>${t('it_by_set')}</label>` : ''}
    ${opts.views ? `<div class="seg" id="itview" role="group" aria-label="${t('it_view_l')}">${['grid', 'heroes'].map(v => `<button data-v="${v}" class="${(f.view || 'grid') === v ? 'on' : ''}" aria-pressed="${(f.view || 'grid') === v}">${t('it_view_' + v)}</button>`).join('')}</div>` : ''}</div>`;
}
function applyFilters(f, list) {
  const qw = normW(f.q), qu = normU(f.q);
  if (qu) loadNames();
  return list.filter(i => (f.type === 'all' || (i.type ? 't:' + i.type : 's:' + i.slot) === f.type) && (!f.grade || i.grade === f.grade || i.cat === 'steed') && (NO_STATS.has(i.cat) || charOk(i, f.char)) && (!f.own || f.own === 'all' || owns(i.key) === (f.own === 'yes'))
    && (!qu || nameHit('i', i.key, i.title, qu) || (qw.trim() && normW(i.desc).includes(qw)) || normU(i.desc).includes(qu)));
}
function levelSum(it, lv) { return lvAt(it, lv).filter(s => s[1] < 0).reduce((a, s) => a - s[1], 0); }
function sortItems(f, list) {
  if (NO_STATS.has(f.tab)) return list.slice().sort((a, b) => STEED_ORDER.indexOf(a.slot) - STEED_ORDER.indexOf(b.slot) || a.slot.localeCompare(b.slot) || b.grade - a.grade || a.title.localeCompare(b.title));
  const by = { best: (a, b) => primary(b, f.lv) - primary(a, f.lv) || levelSum(b, f.lv) - levelSum(a, f.lv) || b.grade - a.grade, grade: (a, b) => b.grade - a.grade || primary(b, f.lv) - primary(a, f.lv), name: (a, b) => a.title.localeCompare(b.title) }[f.sort] || (() => 0);
  return list.slice().sort(by);
}
function listView(f, all) {
  const list = sortItems(f, applyFilters(f, all));
  let out;
  if (f.tab === 'armor' && f.bySet) {
    const sets = Object.values(S.cat.itemSets || {}).map(s => ({ ...s, its: s.items.map(itemBy).filter(i => i && list.includes(i)) })).filter(s => s.its.length);
    sets.sort((a, b) => b.its.reduce((x, i) => x + primary(i, f.lv), 0) - a.its.reduce((x, i) => x + primary(i, f.lv), 0));
    out = sets.map(s => {
      const def = s.its.reduce((x, i) => x + primary(i, f.lv), 0), g = Math.max(...s.its.map(i => i.grade));
      return `<details class="fold" data-id="set${s.key}"><summary>${IC.chev}${s.its.find(i => i.icon) ? itemIcon(s.its.find(i => i.slot === 'armor' && i.icon) || s.its.find(i => i.icon)) : gradeDot(g)}<div class="grow"><b>${esc(s.title)}</b><div class="fsub"><span>${t('it_pieces', { n: s.its.length })}</span><span>${s.its.map(i => esc(t('slot_' + i.slot))).join(', ')}</span></div></div>
        <span class="it-main">${esc(statT(itIdx().statKey.DPV))} <b>${fmtNum(def)}</b><small>+${f.lv}</small></span><button class="btn small ghost" data-build-set="${s.key}">${t('it_use_set')}</button></summary>
        <div class="body">${s.its.map(i => itemRow(i, f.lv)).join('')}</div></details>`;
    }).join('');
    out = `<div class="it-grid sets">${out}</div>`;
  } else if (f.view === 'heroes' && !NO_STATS.has(f.tab)) {
    // one column per hero, side by side: what each of them can hold, best first
    out = `<div class="hero-cols">${HEROES.filter(h => f.char === 'all' || f.char === h).map(h => {
      const xs = list.filter(i => charOk(i, h)), own = xs.filter(i => whoOf(i)?.length === 1).length;
      return `<section class="hero-col h-${h}" aria-label="${esc(t('char_' + h))}"><header><b>${esc(t('char_' + h))}</b><small>${t('it_hero_count', { n: xs.length, o: own })}</small></header>
        ${xs.slice(0, 120).map(i => itemRow(i, f.lv)).join('') || `<div class="empty small">${t('no_results')}</div>`}${xs.length > 120 ? `<p class="faint small">${t('it_rest', { n: xs.length - 120 })}</p>` : ''}</section>`;
    }).join('')}</div>`;
  } else {
    const at = list.findIndex(i => i.key === S.ui.itSel);  // a linked item is always on the page
    if (at >= (S.ui.itN || 300)) S.ui.itN = Math.ceil((at + 1) / 300) * 300;
    out = `<div class="it-grid">${list.slice(0, S.ui.itN || 300).map(i => itemRow(i, f.lv)).join('')}</div>` + (list.length > (S.ui.itN || 300) ? `<p><button class="btn" id="itmore">${t('it_more', { n: list.length - (S.ui.itN || 300) })}</button></p>` : '');
  }
  return filters(f, all, { sets: f.tab === 'armor', views: !(f.tab === 'armor' && f.bySet) && !NO_STATS.has(f.tab) }) + `<p class="faint small">${t('it_count', { n: list.length })}${f.sort === 'best' && !NO_STATS.has(f.tab) ? ' · ' + t('it_best_note', { lv: f.lv }) : ''}</p>` + (list.length ? out : `<div class="empty">${t('no_results')}</div>`);
}
/* Abyss gear (runes): the same effect comes in tiers I, II, III…; the highest tier is the best of its kind. */
/* A rune's effect, as its blueprint explains it: the last paragraph of the blueprint text. */
function runeEffect(it) {
  const st = (it.lv?.[0] || []).map(s => s[1] < 0 ? `${statT(s[0])} ${t('lvl_short')} ${-s[1]}` : `${statT(s[0])} +${fmtNum(s[1])}`).join(', ');
  const rk = it.recipe && S.cat.knowledge[it.recipe];
  const paras = (rk?.desc || '').split(/\n\s*\n/).map(x => x.trim()).filter(Boolean);
  const use = (rk?.desc || '').match(/(?:Equipável em|Equipamentos Utilizados|Equippable on|Equipment Used)[^:\n]*:\s*([^\n]+)/i);
  return { stats: st, text: paras.length ? paras[paras.length - 1] : '', use: use ? use[1].trim() : '' };
}
function abyssFamily(it) { return it.title.replace(/\s+(I|II|III|IV|V|VI)$/, ''); }
function abyssView(f) {
  const all = applyFilters({ ...f, type: 'all', grade: f.grade, char: 'all' }, (S.cat.items || []).filter(i => i.cat === 'abyss'));
  const fam = {};
  for (const it of all) (fam[abyssFamily(it)] = fam[abyssFamily(it)] || []).push(it);
  const roman = s => ({ I: 1, II: 2, III: 3, IV: 4, V: 5, VI: 6 })[(s.match(/\s(I|II|III|IV|V|VI)$/) || [])[1]] || 0;
  const rows = Object.entries(fam).sort((a, b) => a[0].localeCompare(b[0])).map(([name, its]) => {
    its.sort((a, b) => roman(b.title) - roman(a.title) || b.grade - a.grade);
    const best = its[0], ef = its.map(runeEffect).find(e => e.text || e.stats) || {};
    return `<details class="fold" data-id="ab${best.key}"><summary>${IC.chev}${itemIcon(its.find(i => i.icon) || best)}<div class="grow"><b>${esc(name)}</b><div class="fsub"><span>${t('it_tiers', { n: its.length })}</span>${ef.use ? `<span>${t('it_fits')}: ${esc(ef.use)}</span>` : ''}</div><div class="d">${esc(short((ef.text || '').replace(/\n+/g, ' '), 220))}</div></div>${runeEffect(best).stats ? `<span class="it-main"><b>${esc(runeEffect(best).stats)}</b></span>` : ''}</summary>
      <div class="body">${its.map((it, i) => { const e = runeEffect(it); return `<div class="ab-tier"><div class="ab-h">${ownBtn(it)}${itemIcon(it)}<b>${esc(it.title)}</b>${e.stats ? `<span class="badge sm">${esc(e.stats)}</span>` : ''}${i === 0 && its.length > 1 ? ` <span class="badge acc sm">${t('it_best_tier')}</span>` : ''}</div>${itemWhere(it)}</div>`; }).join('')}</div></details>`;
  }).join('');
  return filters(f, [], { noSort: true }) + `<div class="tipbox">${IC.book}<div><p>${t('abyss_tip')}</p></div></div>` + (rows || `<div class="empty">${t('no_results')}</div>`);
}

/* ---------- dyes ----------
   Colours (the dye journal) are applied by the experienced dyer of a region or by Oliver; the dye
   recipes (the inks) are brewed in a cauldron from the herbs their entry names. */
function dyeGroups(parent) { const g = S.cat.knowledgeGroups?.[parent]; return (g?.children || []).map(k => S.cat.knowledgeGroups[k]).filter(Boolean); }
function dyerShops(desc) {
  const m = (desc || '').match(/Regi[ãa]o (?:de )?([A-ZÀ-Ý][\wÀ-ÿ]+)/), region = m && m[1];
  const nodes = (S.cat.shops || []).filter(s => s.type === 'Dye').map(s => nodeBy(s.node)).filter(n => n?.pos);
  return { region, nodes: region ? nodes.filter(n => normQ(n.title).includes(normQ(region))) : [] };
}
function oliver() { const k = Object.values(S.cat.knowledge).find(x => /^Oliver$/.test(x.title)); return k ? knowWhere(k).nodes : []; }
/* a dye's swatch: the game's own shades (dark, middle, light) */
function dyeSwatch(x, big) {
  const sw = x?.sw || (x?.color ? [x.color] : null) || inkColor(x?.title);
  if (!sw) return '';
  return `<span class="dye-sw ${big ? 'big' : ''}" role="img" aria-label="${esc(t('dye_color_of', { c: x.title }))}" style="--c:${sw[Math.floor(sw.length / 2)]};background:linear-gradient(135deg,${sw.join(',')})"></span>`;
}
const INK_C = [[/vermelh|red/i, '#c0392b'], [/violet/i, '#8e44ad'], [/roxa|púrpura|purple/i, '#6c3483'], [/petróleo|teal/i, '#117a65'], [/azul-c|azul-clara|sky|light blue/i, '#5dade2'],
  [/azul|blue/i, '#2e5fa8'], [/limão|lime/i, '#9acd32'], [/verde|green/i, '#2e8b57'], [/amarel|yellow/i, '#e2b82f'], [/laranja|orange/i, '#e67e22'], [/pret|black/i, '#111'], [/branc|white/i, '#eee']];
function inkColor(title) { const m = INK_C.find(([re]) => re.test(title || '')); return m ? [m[1]] : null; }
function dyeView(f) {
  const learned = new Set(S.view?.learned || []), qw = normW(f.q);
  const qu = normU(f.q), hit = x => !qu || normU(x.title).includes(qu) || normU(x.desc).includes(qu) || (qw.trim() && (normW(x.title).includes(qw) || normW(x.desc).includes(qw)));
  const ol = oliver();
  const olLinks = ol.map(n => `<a href="#" data-goto="${n.pos.join(',')}" data-label="Oliver">${esc(n.title || '—')}</a>`).join(' · ');
  const colorRow = x => {
    const on = learned.has(x.key), w = dyerShops(x.desc), n0 = w.nodes[0];
    return `<div class="row ${on ? 'done' : ''}" id="dye-${x.key}"><span class="check ${on ? 'on' : ''}"></span>${dyeSwatch(x, true)}<div class="grow"><div class="t">${esc(x.title)}${x.color ? ` <code class="hex">${x.color}</code>` : ''}</div><div class="d">${esc((x.desc || '').split('\n')[0])}</div>
      <div class="d where">${IC.pin}<span>${t('dye_where')}: ${w.nodes.length ? w.nodes.map(n => `<a href="#" data-goto="${n.pos.join(',')}" data-label="${esc(t('shop_Dye') + ' · ' + n.title)}">${esc(t('shop_Dye'))} · ${esc(n.title)}</a>`).join(' · ') : esc(w.region ? t('dye_region', { r: w.region }) : '—')}${olLinks ? ` · Oliver (${olLinks})` : ''}</span></div></div>
      ${n0 ? `<span class="dist">${distLabel(distTo(n0.pos))}</span>${mapBtn(n0.pos, x.title)}${pinBtn(n0.pos, x.title)}` : ''}</div>`;
  };
  const sec = (g, rowFn) => {
    const xs = g.items.map(k => S.cat.knowledge[k]).filter(x => x && hit(x));
    if (!xs.length) return '';
    const got = xs.filter(x => learned.has(x.key)).length;
    return `<details class="fold" data-id="dye${g.key}" ${f.q.trim() ? 'open' : ''}><summary>${IC.chev}<span class="dye-strip">${xs.map(x => dyeSwatch(x)).join('')}</span><div class="grow"><b>${esc(g.title)}</b>${g.desc && g.desc !== g.title ? `<div class="fsub"><span>${esc(short(g.desc, 120))}</span></div>` : ''}</div><span class="cnt">${got}/${xs.length}</span></summary>
      <div class="body"><div class="list">${xs.map(rowFn).join('')}</div></div></details>`;
  };
  const colors = dyeGroups('92').map(g => sec(g, colorRow)).join('');
  const inks = dyeGroups('147').map(g => sec(g, x => knowRow(x, learned.has(x.key), true).replace('<div class="grow">', dyeSwatch(x, true) + '<div class="grow">'))).join('');
  // the whole palette at a glance; a click jumps to the colour
  const all = dyeGroups('92').flatMap(g => g.items.map(k => S.cat.knowledge[k]).filter(x => x?.sw));
  const black = all.find(x => /^Knowledge_Grey_DyeColor_10$/.test(x.name));
  const palette = all.length ? `<div class="dye-palette" role="list">${all.map(x => `<a href="#" role="listitem" class="${learned.has(x.key) ? 'on' : ''}" title="${esc(x.title)}" data-dyejump="${x.key}">${dyeSwatch(x)}</a>`).join('')}</div>` : '';
  const bw = black ? dyerShops(black.desc) : null;
  const blackBox = black ? `<div class="tipbox dye-black">${dyeSwatch(black, true)}<div><b>${t('dye_black_t', { c: black.title })}</b><p>${esc((black.desc || '').split('\n').slice(-1)[0])}${bw?.nodes?.length ? ' ' + bw.nodes.map(n => `<a href="#" data-goto="${n.pos.join(',')}" data-label="${esc(t('shop_Dye') + ' · ' + n.title)}">${esc(t('shop_Dye'))} · ${esc(n.title)}</a>`).join(' · ') : ''}</p></div></div>` : '';
  const by = shopsByType();
  return `<div class="it-filters"><div class="searchbox">${IC.search}<input id="itq" placeholder="${t('dye_search')}" value="${esc(f.q)}"></div></div>
    <div class="tipbox">${IC.book}<div><p>${t('dye_tip')}</p></div></div>${blackBox}${palette}
    <div class="section-title"><div><h3>${t('dye_colors')}</h3><p>${t('dye_colors_text')}</p></div></div>${colors || `<div class="empty">${t('no_results')}</div>`}
    <div class="section-title"><div><h3>${t('dye_inks')}</h3><p>${t('dye_inks_text')}</p></div></div>${inks || `<div class="empty">${t('no_results')}</div>`}
    ${by.Dye?.length ? `<div class="section-title"><div><h3>${t('dye_shops')}</h3></div></div><div class="ex-grid">${shopBlock('Dye', by.Dye)}</div>` : ''}`;
}

/* ---------- set builder ---------- */
const BUILD_SLOTS = [
  ['main', i => i.cat === 'weapon' && i.slot !== 'range'], ['sub', i => i.cat === 'shield'], ['range', i => i.cat === 'weapon' && i.slot === 'range'],
  ['helm', i => i.slot === 'helm'], ['body', i => i.slot === 'body'], ['cloak', i => i.slot === 'cloak'], ['gloves', i => i.slot === 'gloves'], ['boots', i => i.slot === 'boots'],
  ['necklace', i => i.slot === 'necklace'], ['earring', i => i.slot === 'earring'], ['ring', i => i.slot === 'ring'],
];
function buildData() { const b = S.status?.settings?.build; return { char: 'kliff', lv: 10, slots: {}, ...(b || {}) }; }
function saveBuild(b) { setSetting('build', b); S.keepScroll = true; render(); }
function slotFor(it) { const s = BUILD_SLOTS.find(([, f]) => f(it)); return s && s[0]; }
function buildTotals(b) {
  const sum = {}, lvl = {};
  for (const [slot] of BUILD_SLOTS) {
    const e = b.slots[slot], it = e && itemBy(e.k); if (!it) continue;
    const add = ([k, v]) => { if (v < 0) lvl[k] = Math.max(lvl[k] || 0, -v); else sum[k] = (sum[k] || 0) + v; };
    lvAt(it, e.lv ?? b.lv).forEach(add);
    for (const rk of e.runes || []) { const r = rk && itemBy(rk); if (r) lvAt(r, 0).forEach(add); }
  }
  return { sum, lvl };
}
function buildView() {
  const b = buildData(), abyss = (S.cat.items || []).filter(i => i.cat === 'abyss').sort((a, b2) => a.title.localeCompare(b2.title));
  const tot = buildTotals(b);
  const slotHTML = ([slot, fit]) => {
    const e = b.slots[slot] || {}, it = e.k && itemBy(e.k);
    const opts = (S.cat.items || []).filter(i => fit(i) && charOk(i, b.char) && i.lv?.length).sort((x, y) => primary(y, b.lv) - primary(x, b.lv));
    const runes = it?.sockets ? Array.from({ length: it.sockets }, (_, i) => `<select class="select sm" data-rune="${slot}:${i}"><option value="">${t('it_rune_empty', { n: i + 1 })}</option>${abyss.map(a => `<option value="${a.key}" ${e.runes?.[i] === a.key ? 'selected' : ''}>${esc(a.title)}</option>`).join('')}</select>`).join('') : '';
    return `<div class="bd-slot ${it ? 'set' : ''}"><div class="bd-h">${it ? itemIcon(it) : ''}<b>${t('bslot_' + slot)}</b>${it ? `<span class="spacer"></span><a class="link" href="#/items/${it.key}">${t('it_details')}</a>` : ''}</div>
      <select class="select" data-bslot="${slot}"><option value="">${t('it_none_sel')}</option>${opts.map(i => `<option value="${i.key}" ${it?.key === i.key ? 'selected' : ''}>${esc(i.title)} — ${fmtNum(primary(i, b.lv))} (${esc(gradeT(i.grade))})</option>`).join('')}</select>
      ${it ? `<div class="bd-stats">${lvAt(it, b.lv).map(s => `<span>${fmtStat(s)}</span>`).join('')}${it.sockets ? `<span class="faint">${t('it_sockets', { n: it.sockets })}</span>` : ''}</div>${runes ? `<div class="bd-runes">${runes}</div>` : ''}` : ''}</div>`;
  };
  const runeList = BUILD_SLOTS.flatMap(([slot]) => (b.slots[slot]?.runes || []).filter(Boolean).map(itemBy)).filter(Boolean);
  return `<div class="tipbox">${IC.spark}<div><p>${t('build_tip')}</p></div></div>
    <div class="it-filters"><select id="bdchar" class="select">${['kliff', 'damian', 'oongka'].map(c => `<option value="${c}" ${b.char === c ? 'selected' : ''}>${t('char_' + c)}</option>`).join('')}</select>
      <select id="bdlv" class="select">${Array.from({ length: 11 }, (_, i) => `<option value="${i}" ${b.lv === i ? 'selected' : ''}>${t('it_enh')} +${i}</option>`).join('')}</select>
      <button class="btn primary small" id="bdauto">${IC.spark}${t('build_auto')}</button><button class="btn small ghost" id="bdclear">${t('build_clear')}</button></div>
    <div class="bd-wrap"><div class="bd-grid">${BUILD_SLOTS.map(slotHTML).join('')}</div>
      <aside class="bd-sum"><h3>${t('build_total')}</h3>
        ${Object.keys(tot.sum).length + Object.keys(tot.lvl).length ? `<ul>${Object.entries(tot.sum).map(([k, v]) => `<li><span>${esc(statT(k))}</span><b>${fmtNum(Math.round(v * 10) / 10)}</b></li>`).join('')}${Object.entries(tot.lvl).map(([k, v]) => `<li><span>${esc(statT(k))}</span><b>${t('lvl_short')} ${v}</b></li>`).join('')}</ul>` : `<p class="faint">${t('build_empty')}</p>`}
        ${runeList.length ? `<h4>${t('build_runes')}</h4><ul class="bd-rl">${runeList.map(r => { const e = runeEffect(r); return `<li><b>${esc(r.title)}</b><small>${esc(e.stats || short(e.text, 120))}</small></li>`; }).join('')}</ul>` : ''}
      </aside></div>`;
}
function bindBuild(root) {
  const b = buildData();
  $$('[data-bslot]', root).forEach(s => s.onchange = () => { const v = +s.value; const slots = { ...b.slots }; if (v) slots[s.dataset.bslot] = { k: v, runes: [] }; else delete slots[s.dataset.bslot]; saveBuild({ ...b, slots }); });
  $$('[data-rune]', root).forEach(s => s.onchange = () => { const [slot, i] = s.dataset.rune.split(':'); const e = { ...(b.slots[slot] || {}) }; e.runes = [...(e.runes || [])]; e.runes[+i] = +s.value || null; saveBuild({ ...b, slots: { ...b.slots, [slot]: e } }); });
  const ch = $('#bdchar'); if (ch) ch.onchange = e => saveBuild({ ...b, char: e.target.value });
  const lv = $('#bdlv'); if (lv) lv.onchange = e => saveBuild({ ...b, lv: +e.target.value });
  const au = $('#bdauto'); if (au) au.onclick = () => {
    const slots = {};
    for (const [slot, fit] of BUILD_SLOTS) {
      const best = (S.cat.items || []).filter(i => fit(i) && charOk(i, b.char) && i.lv?.length).sort((x, y) => primary(y, b.lv) - primary(x, b.lv) || levelSum(y, b.lv) - levelSum(x, b.lv) || y.grade - x.grade)[0];
      if (best) slots[slot] = { k: best.key, runes: b.slots[slot]?.k === best.key ? b.slots[slot].runes : [] };
    }
    saveBuild({ ...b, slots });
  };
  const cl = $('#bdclear'); if (cl) cl.onclick = () => saveBuild({ ...b, slots: {} });
}
document.addEventListener('click', e => {
  const a = e.target.closest('[data-build-add]'), st = e.target.closest('[data-build-set]');
  if (!a && !st) return;
  e.preventDefault(); e.stopPropagation();
  const b = buildData(), slots = { ...b.slots };
  const add = it => { const s = it && slotFor(it); if (s) slots[s] = { k: it.key, runes: [] }; };
  if (a) add(itemBy(a.dataset.buildAdd));
  else (S.cat.itemSets?.[st.dataset.buildSet]?.items || []).map(itemBy).forEach(add);
  setSetting('build', { ...b, slots });
  S.ui.itf = { ...(S.ui.itf || {}), tab: 'build' };
  location.hash = '#/items/build';
}, true);

document.addEventListener('click', e => {  // palette: open the colour's family and scroll to it
  const a = e.target.closest('[data-dyejump]'); if (!a) return;
  e.preventDefault();
  const row = document.getElementById('dye-' + a.dataset.dyejump); if (!row) return;
  const d = row.closest('details'); if (d) d.open = true;
  row.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'center' });
  row.classList.add('flash'); setTimeout(() => row.classList.remove('flash'), 1600);
});
