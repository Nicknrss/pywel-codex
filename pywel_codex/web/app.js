/* Pywel Codex front end. Plain JS, no build step. */
'use strict';

const S = { status: null, view: null, cat: null, guides: null, map: null, mapMeta: null, page: 'overview', follow: true, ui: {} };
const DONE = 5;
const $ = (sel, el = document) => el.querySelector(sel);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const nl = s => esc(s).replace(/\n/g, '<br>');

function locale() { return S.status?.settings?.locale || 'pt-BR'; }
function t(key, vars) {
  const d = I18N[locale()] || (locale().startsWith('pt') ? I18N['pt-BR'] : I18N.en);
  let s = d[key] ?? I18N.en[key] ?? key;
  if (vars) for (const k in vars) s = s.replaceAll('{' + k + '}', vars[k]);
  return s;
}
const fmtN = n => Number(n || 0).toLocaleString(locale());
const pct = (d, tot) => tot ? Math.round(d / tot * 1000) / 10 : 0;

async function api(path, body) {
  const r = await fetch(path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
  if (!r.ok) throw new Error(r.status + ' ' + path);
  return r.json();
}

/* ---------------- icons ---------------- */
const IC = {
  overview: '<svg viewBox="0 0 24 24"><rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/></svg>',
  map: '<svg viewBox="0 0 24 24"><path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2z"/><path d="M9 4v14M15 6v14"/></svg>',
  guide: '<svg viewBox="0 0 24 24"><path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2V5z"/><path d="M4 19a2 2 0 0 1 2-2h13v4H6a2 2 0 0 1-2-2zM9 8l2 2 4-4"/></svg>',
  quests: '<svg viewBox="0 0 24 24"><path d="M8 6h12M8 12h12M8 18h12"/><circle cx="4" cy="6" r="1"/><circle cx="4" cy="12" r="1"/><circle cx="4" cy="18" r="1"/></svg>',
  achievements: '<svg viewBox="0 0 24 24"><path d="M8 4h8v5a4 4 0 0 1-8 0V4z"/><path d="M8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13v4M8 21h8M9 17h6"/></svg>',
  collection: '<svg viewBox="0 0 24 24"><path d="M12 3 3 8l9 5 9-5-9-5z"/><path d="m3 13 9 5 9-5M3 17l9 5 9-5"/></svg>',
  settings: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg>',
  chev: '<svg class="chev" viewBox="0 0 24 24"><path d="m9 6 6 6-6 6"/></svg>',
  pin: '<svg viewBox="0 0 24 24"><path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/></svg>',
  refresh: '<svg viewBox="0 0 24 24"><path d="M21 12a9 9 0 1 1-2.6-6.4L21 8"/><path d="M21 3v5h-5"/></svg>',
};
const PAGES = ['overview', 'map', 'guide', 'quests', 'achievements', 'collection', 'settings'];

/* ---------------- model helpers ---------------- */
const qState = k => S.view?.quests?.[k];
const mState = k => S.view?.missions?.[k];
const qDone = k => qState(k) === DONE;
function qStatus(k) { const s = qState(k); return s === DONE ? 'done' : s != null ? 'active' : 'locked'; }
function quest(k) { return S.cat?.quests?.[k]; }
function mission(k) { return S.cat?.missions?.[k]; }
function chapterLabel(c) {
  if (!c) return '';
  if (c.title) return c.title;
  const m = /^Chapter_(\d+)$/.exec(c.name);
  if (m) return t('chapter') + ' ' + m[1];
  return { Prologue: t('prologue'), Epilogue: t('epilogue') }[c.name] || '';
}
function chapterName(g) { return chapterLabel(S.cat?.chapters?.find(c => c.key === g)); }
function questCategory(q) {
  if (q.name.startsWith('Challenge_')) return 'challenge';
  if (q.group >= 1000 && q.group <= 1013) return 'main';
  if (q.faction) return 'faction';
  return 'other';
}
function missionDone(mk, questDone) { return questDone || mState(mk) === DONE; }
function questMissions(q) { return (q.missions || []).map(mission).filter(m => m && (m.title || m.steps?.length)); }
function questProgress(q) {
  const ms = questMissions(q);
  if (!ms.length) return [qDone(q.key) ? 1 : 0, 1];
  if (qDone(q.key)) return [ms.length, ms.length];
  return [ms.filter(m => mState(m.key) === DONE).length, ms.length];
}
function statusBadge(k) {
  const s = qStatus(k);
  return s === 'done' ? `<span class="badge ok">${t('st_done')}</span>` : s === 'active' ? `<span class="badge warn">${t('st_active')}</span>` : `<span class="badge">${t('st_locked')}</span>`;
}
function checkFor(d, tot) { return `<span class="check ${d >= tot && tot ? 'on' : d > 0 ? 'half' : ''}"></span>`; }
function bar(d, tot, cls = '') { const p = pct(d, tot); return `<div class="progress ${p >= 100 ? 'done' : cls}"><i style="width:${p}%"></i></div>`; }
function distTo(pos) {
  const p = S.view?.player; if (!p || !pos) return null;
  return Math.round(Math.hypot(pos[0] - p.x, pos[2] - p.z));
}

/* ---------------- shell ---------------- */
function renderNav() {
  $('#nav').innerHTML = PAGES.map(p => `<a class="nav-item ${S.page === p ? 'active' : ''}" href="#/${p}">${IC[p]}<span class="nav-label">${t('nav_' + p)}</span></a>`).join('');
  document.documentElement.lang = locale();
  document.querySelectorAll('[data-i18n]').forEach(e => e.textContent = t(e.dataset.i18n));
  document.querySelectorAll('[data-i18n-title]').forEach(e => e.title = t(e.dataset.i18nTitle));
}
function renderLive() {
  const el = $('#live'), st = S.status;
  const sl = st?.slot;
  el.classList.toggle('on', !!(sl && S.view?.player));
  $('#liveText').textContent = sl ? t('live_on', { slot: sl.slot }) : t('live_off');
  el.title = sl ? `${sl.path}\n${t('updated')}: ${new Date(sl.mtime * 1000).toLocaleString(locale())}` : t('no_save');
}
function renderJob() {
  const j = S.status?.job;
  const on = j && j.running;
  $('#job').classList.toggle('hidden', !on && !j?.error);
  if (on) { $('#jobText').textContent = j.step || t('building'); $('#jobBar').style.width = Math.round((j.pct || 0) * 100) + '%'; }
  else if (j?.error) { $('#jobText').textContent = j.error === 'game-not-found' ? t('no_game') : j.error; $('#jobBar').style.width = '0'; }
}
function applyTheme() { document.body.dataset.theme = S.status?.settings?.theme || 'dark'; }

/* ---------------- routing ---------------- */
function route() {
  const h = location.hash.replace(/^#\/?/, '');
  const [page, ...rest] = h.split('/');
  if (page === 'overlay') { document.body.classList.add('overlay'); S.page = 'overlay'; S.arg = null; }
  else { S.page = PAGES.includes(page) ? page : 'overview'; S.arg = rest.join('/') || null; }
  render();
}
function render() {
  renderNav(); renderLive(); renderJob();
  const main = $('#main');
  if (S.page !== 'map' && S.page !== 'overlay') destroyMap();
  if (!S.cat) { main.innerHTML = firstRun(); return; }
  const fn = { overview: pageOverview, map: pageMap, guide: pageGuide, quests: pageQuests, achievements: pageAchievements, collection: pageCollection, settings: pageSettings, overlay: pageOverlay }[S.page];
  const keepScroll = main.scrollTop;
  fn(main);
  if (S.keepScroll) main.scrollTop = keepScroll;
  S.keepScroll = false;
}
function firstRun() {
  const st = S.status;
  if (S.page === 'settings') { setTimeout(() => pageSettings($('#main'))); return ''; }
  const err = st?.job?.error;
  return `<div class="page"><div class="empty"><div class="spinner" style="margin:0 auto 18px;width:28px;height:28px;${err ? 'display:none' : ''}"></div>
    <h2>${err ? '⚠' : t('first_title')}</h2><p>${err ? esc(err === 'game-not-found' ? t('no_game') : err) : t('first_text')}</p>
    <p class="faint">${esc(st?.job?.step || '')}</p>${err ? `<a class="btn" href="#/settings">${t('nav_settings')}</a>` : ''}</div></div>`;
}

/* ---------------- overview ---------------- */
function pageOverview(main) {
  const v = S.view, ov = v?.overview;
  if (!ov) { main.innerHTML = firstRun(); return; }
  const C = 2 * Math.PI * 80, off = C * (1 - ov.percent / 100);
  const ch = ov.currentChapter;
  const p = v.player, c = v.character || {};
  const nb = v.nearby || { nodes: [], missions: [] };
  const card = (label, d, tot, href) => `<a class="card click stat" href="${href}" style="text-decoration:none;color:inherit"><div class="eyebrow">${label}</div><div class="big pct">${fmtN(d)}<small> / ${fmtN(tot)}</small></div>${bar(d, tot)}<div class="sub" style="margin-top:6px">${pct(d, tot)}% ${t('complete')}</div></a>`;
  const nextQuests = pendingStory().slice(0, 5);
  main.innerHTML = `<div class="page">
    <div class="card hero">
      <div class="ring"><svg viewBox="0 0 180 180"><circle class="bg" cx="90" cy="90" r="80"/><circle class="fg" cx="90" cy="90" r="80" stroke-dasharray="${C}" stroke-dashoffset="${off}"/></svg>
        <div class="lbl"><div><b>${ov.percent}%</b><span class="muted">${t('complete')}</span></div></div></div>
      <div>
        <div class="eyebrow">${t('total_progress')}</div>
        <h1 style="margin:4px 0 6px;font:650 26px 'Segoe UI Variable Display','Segoe UI',sans-serif">${ch ? esc(chapterLabel(ch)) : ''}</h1>
        <div class="muted">${ch ? `${t('current_chapter')} · ${ch.done}/${ch.total}` : ''}</div>
        <dl class="kv" style="margin-top:14px">
          ${p ? `<dt>${t('where')}</dt><dd>${esc(whereText())}</dd>` : ''}
                    ${S.status?.slot ? `<dt>${t('slot')}</dt><dd>${esc(S.status.slot.slot)} · ${new Date(S.status.slot.mtime * 1000).toLocaleString(locale())}</dd>` : ''}
        </dl>
        ${S.status?.saveError ? `<div class="note" style="margin-top:10px">${esc(t('save_err', { e: S.status.saveError }))}</div>` : ''}
        ${!S.status?.slot ? `<div class="note" style="margin-top:10px">${t('no_save')}</div>` : ''}
        ${v.steam && !v.steam.available ? `<div class="note" style="margin-top:10px">${t('steam_off')}</div>` : ''}
      </div>
    </div>
    <div class="grid g4" style="margin-top:12px">
      ${card(t('achievements'), ov.achievements[0], ov.achievements[1], '#/achievements')}
      ${card(t('main_story'), ov.main[0], ov.main[1], '#/guide/story')}
      ${card(t('challenges'), ov.challenges[0], ov.challenges[1], '#/guide/challenges')}
      ${card(t('knowledge'), ov.knowledge[0], ov.knowledge[1], '#/collection')}
    </div>
    <div class="grid g2" style="margin-top:4px">
      <div><div class="section-title">${t('next_steps')}</div>
        <div class="list">${nextQuests.map(questRow).join('') || `<div class="row"><span class="muted">${t('all_done')}</span></div>`}</div></div>
      <div><div class="section-title">${t('nearby')} <a class="btn small" href="#/map" style="margin-left:auto">${IC.map}${t('nav_map')}</a></div>
        <div class="list">${nb.missions.slice(0, 4).map(m => nearMissionRow(m)).join('')}${nb.nodes.slice(0, 6).map(nearNodeRow).join('') || ''}${!nb.missions.length && !nb.nodes.length ? `<div class="row"><span class="muted">${t('none_near')}</span></div>` : ''}</div></div>
    </div>
    <div class="section-title">${t('main_story')}</div>
    <div class="grid g4">${ov.chapters.map(c => `<a class="card click" href="#/guide/story" style="text-decoration:none;color:inherit"><h3>${esc(chapterLabel(c))}</h3><div class="sub">${c.done}/${c.total}</div>${bar(c.done, c.total)}</a>`).join('')}</div>
  </div>`;
  bindRows(main);
}
function whereText() {
  const nb = S.view?.nearby; const p = S.view?.player;
  if (!p) return '';
  const n = nb?.nodes?.[0];
  return n ? `${n.title}${n.dist > 60 ? ` (${t('dist_far', { d: fmtN(n.dist) })})` : ''}` : `${Math.round(p.x)}, ${Math.round(p.z)}`;
}
function pendingStory() {
  const out = [];
  for (const c of S.view?.overview?.chapters || []) for (const k of c.quests) { const q = quest(k); if (q && !qDone(k)) out.push(q); }
  out.sort((a, b) => (qStatus(b.key) === 'active') - (qStatus(a.key) === 'active'));
  return out;
}
function questRow(q, opts = {}) {
  const [d, tot] = questProgress(q);
  const dist = distTo(q.pos);
  return `<div class="row click ${qDone(q.key) ? 'done' : ''}" data-quest="${q.key}">${checkFor(d, tot)}
    <div class="grow"><div class="t">${esc(q.title)}</div><div class="d">${esc(opts.sub ?? (q.subtitle || chapterName(q.group) || ''))}${tot > 1 ? ` · ${t('mission_count', { d, t: tot })}` : ''}</div></div>
    ${dist != null ? `<span class="dist">${t('dist_far', { d: fmtN(dist) })}</span>` : ''}${statusBadge(q.key)}</div>`;
}
function nearMissionRow(m) {
  return `<div class="row click" data-quest="${m.questKey}" data-pos="${m.pos.join(',')}"><span style="color:var(--accent)">${IC.pin}</span><div class="grow"><div class="t">${esc(m.title)}</div><div class="d">${esc(m.quest)}</div></div><span class="dist">${t('dist_far', { d: fmtN(m.dist) })}</span></div>`;
}
function nearNodeRow(n) {
  return `<div class="row click" data-pos="${n.pos.join(',')}"><span class="check ${n.known ? 'on' : ''}"></span><div class="grow"><div class="t">${esc(n.title)}</div><div class="d">${n.known ? t('known') : t('unknown')}</div></div><span class="dist">${t('dist_far', { d: fmtN(n.dist) })}</span></div>`;
}
function bindRows(root) {
  root.querySelectorAll('[data-quest]').forEach(el => el.addEventListener('click', e => { e.stopPropagation(); openQuest(+el.dataset.quest); }));
  root.querySelectorAll('[data-pos]:not([data-quest])').forEach(el => el.addEventListener('click', () => gotoMap(el.dataset.pos.split(',').map(Number))));
}

/* ---------------- quest modal ---------------- */
function openQuest(k) {
  const q = quest(k); if (!q) return;
  const done = qDone(k);
  const ms = questMissions(q);
  const fac = q.faction && S.cat.factions.find(f => f.key === q.faction);
  let firstOpen = true;
  const steps = ms.map(m => {
    const md = missionDone(m.key, done);
    const subs = (m.steps || []).map(mission).filter(s => s && s.title);
    let cls = md ? 'done' : '';
    if (!md && firstOpen && qState(k) != null) { cls = 'cur'; firstOpen = false; }
    return `<li class="${cls}"><span class="check ${md ? 'on' : ''}"></span><span><b>${esc(m.title || '—')}</b>${m.desc ? `<div class="quest-desc" style="margin:2px 0">${nl(m.desc)}</div>` : ''}
      ${subs.length ? `<ul class="steps">${subs.map(s => { const sd = missionDone(s.key, md); return `<li class="${sd ? 'done' : ''}"><span class="check ${sd ? 'on' : ''}"></span><span>${esc(s.title)}</span></li>`; }).join('')}</ul>` : ''}</span></li>`;
  }).join('');
  const pos = q.pos || ms.map(m => S.view?.missionPos?.[m.key]).find(Boolean);
  $('#modalBody').innerHTML = `<div class="eyebrow">${esc(t('cat_' + questCategory(q)))}${fac ? ' · ' + esc(fac.title) : ''}${chapterName(q.group) ? ' · ' + esc(chapterName(q.group)) : ''}</div>
    <h2>${esc(q.title)}</h2>${q.subtitle ? `<div class="muted">${esc(q.subtitle)}</div>` : ''}
    <div style="display:flex;gap:8px;align-items:center;margin:10px 0">${statusBadge(k)}${pos ? `<button class="btn small" id="qmap">${IC.map}${t('show_on_map')}</button>` : ''}</div>
    ${q.desc ? `<p class="quest-desc">${nl(q.desc)}</p>` : ''}
    ${steps ? `<div class="section-title" style="margin-top:14px">${t('objectives')}</div><ul class="steps">${steps}</ul>` : ''}`;
  $('#modal').classList.remove('hidden');
  const b = $('#qmap'); if (b) b.onclick = () => { closeModal(); gotoMap(pos, q.title); };
}
function closeModal() { $('#modal').classList.add('hidden'); }

/* ---------------- guide ---------------- */
function pageGuide(main) {
  const tab = S.arg || 'roadmap';
  const showDone = !!S.ui.showDone;
  const tabs = ['roadmap', 'story', 'factions', 'challenges', 'knowledge'];
  let body = '';
  if (tab === 'roadmap') body = guideRoadmap();
  if (tab === 'story') body = guideStory(showDone);
  if (tab === 'factions') body = guideFactions(showDone);
  if (tab === 'challenges') body = guideChallenges(showDone);
  if (tab === 'knowledge') body = guideKnowledge(showDone);
  main.innerHTML = `<div class="page"><div class="page-head"><div><div class="eyebrow">${t('nav_guide')}</div><h1>${t('tab_' + (tab === 'story' ? 'story' : tab))}</h1></div><div class="spacer"></div>
    <label class="toggle"><input type="checkbox" id="showDone" ${showDone ? 'checked' : ''}>${t('show_done')}</label></div>
    <div class="tabs">${tabs.map(x => `<a class="tab ${x === tab ? 'on' : ''}" href="#/guide/${x}" style="text-decoration:none">${t('tab_' + x)}</a>`).join('')}</div>${body}</div>`;
  $('#showDone').onchange = e => { S.ui.showDone = e.target.checked; S.keepScroll = true; render(); };
  bindRows(main);
  main.querySelectorAll('details.fold').forEach(d => {
    const id = d.dataset.id; if (S.ui.open?.[id]) d.open = true;
    d.addEventListener('toggle', () => { S.ui.open = S.ui.open || {}; S.ui.open[id] = d.open; });
  });
}
function guideRoadmap() {
  const g = S.guides?.roadmap || [];
  const ov = S.view?.overview;
  return `<div class="grid g2">${g.map(s => `<div class="card"><h3>${esc(s.title)}</h3><div class="quest-desc">${esc(s.text)}</div></div>`).join('')}</div>
    ${ov ? `<div class="section-title">${t('progress')}</div><div class="grid g4">
      <a class="card click" href="#/guide/story" style="text-decoration:none;color:inherit"><h3>${t('main_story')}</h3><div class="sub">${t('remaining', { n: ov.main[1] - ov.main[0] })}</div>${bar(...ov.main)}</a>
      <a class="card click" href="#/guide/factions" style="text-decoration:none;color:inherit"><h3>${t('factions')}</h3><div class="sub">${t('remaining', { n: (S.view.factions || []).reduce((a, f) => a + f.total - f.done, 0) })}</div>${bar((S.view.factions || []).reduce((a, f) => a + f.done, 0), (S.view.factions || []).reduce((a, f) => a + f.total, 0))}</a>
      <a class="card click" href="#/guide/challenges" style="text-decoration:none;color:inherit"><h3>${t('challenges')}</h3><div class="sub">${t('remaining', { n: ov.challenges[1] - ov.challenges[0] })}</div>${bar(...ov.challenges)}</a>
      <a class="card click" href="#/achievements" style="text-decoration:none;color:inherit"><h3>${t('achievements')}</h3><div class="sub">${t('remaining', { n: ov.achievements[1] - ov.achievements[0] })}</div>${bar(...ov.achievements)}</a></div>` : ''}
    <p class="faint" style="margin-top:18px">${t('readonly')}</p>`;
}
function fold(id, head, inner, d, tot) {
  return `<details class="fold" data-id="${esc(id)}"><summary>${IC.chev}${checkFor(d, tot)}<div class="grow" style="flex:1;min-width:0">${head}</div><span class="dist">${d}/${tot}</span></summary><div class="body">${inner}</div></details>`;
}
function guideStory(showDone) {
  return (S.view?.overview?.chapters || []).filter(c => showDone || c.done < c.total).map(c => {
    const qs = c.quests.map(quest).filter(q => q && (showDone || !qDone(q.key)));
    return fold('ch' + c.key, `<b>${esc(chapterLabel(c))}</b>`, `<div class="list">${qs.map(q => questRow(q, { sub: q.subtitle || '' })).join('')}</div>`, c.done, c.total);
  }).join('') || `<div class="empty">${t('all_done')}</div>`;
}
function guideFactions(showDone) {
  return (S.view?.factions || []).filter(f => showDone || f.done < f.total).map(f => {
    const g = S.guides?.factions?.[f.key];
    const qs = f.quests.map(quest).filter(q => q && (showDone || !qDone(q.key)));
    qs.sort((a, b) => (qStatus(b.key) === 'active') - (qStatus(a.key) === 'active'));
    const tip = g ? `<div class="note" style="margin:4px 0 10px">${esc(g.intro)}${g.order ? `<ol style="margin:8px 0 0;padding-left:18px">${g.order.map(o => `<li>${esc(o)}</li>`).join('')}</ol>` : ''}${g.tip ? `<div style="margin-top:6px"><b>${t('reward_hint')}:</b> ${esc(g.tip)}</div>` : ''}</div>` : '';
    return fold('f' + f.key, `<b>${esc(f.title)}</b><div class="sub faint" style="font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc((f.desc || '').split('\n')[0])}</div>`,
      tip + `<div class="list">${qs.map(q => questRow(q, { sub: q.subtitle || '' })).join('')}</div>`, f.done, f.total);
  }).join('') || `<div class="empty">${t('all_done')}</div>`;
}
function guideChallenges(showDone) {
  return (S.view?.challenges || []).filter(c => showDone || c.done < c.total).map(c => {
    const q = quest(c.key), qd = qDone(c.key);
    const ms = questMissions(q).filter(m => showDone || !missionDone(m.key, qd));
    const rows = ms.map(m => {
      const md = missionDone(m.key, qd);
      const pos = m.pos || S.view?.missionPos?.[m.key];
      const dist = distTo(pos);
      return `<div class="row ${md ? 'done' : ''} ${pos ? 'click' : ''}" ${pos ? `data-pos="${pos.join(',')}"` : ''}><span class="check ${md ? 'on' : ''}"></span><div class="grow"><div class="t">${esc(m.title || '—')}</div>${m.desc ? `<div class="d">${esc(m.desc)}</div>` : ''}</div>${dist != null ? `<span class="dist">${t('dist_far', { d: fmtN(dist) })}</span>` : ''}</div>`;
    }).join('');
    return fold('c' + c.key, `<b>${esc(c.title)}</b>${c.subtitle ? `<div class="sub faint" style="font-size:12px">${esc(c.subtitle)}</div>` : ''}`, `<div class="list">${rows}</div>`, c.done, c.total);
  }).join('') || `<div class="empty">${t('all_done')}</div>`;
}
function guideKnowledge(showDone) {
  return (S.view?.knowledge || []).filter(k => showDone || k.done < k.total).map(k =>
    `<a class="card click" href="#/collection/${k.key}" style="display:block;text-decoration:none;color:inherit;margin-bottom:8px"><div style="display:flex;gap:10px;align-items:center">${checkFor(k.done, k.total)}<h3 style="margin:0;flex:1">${esc(k.title)}</h3><span class="dist">${k.done}/${k.total} · ${t('remaining', { n: k.total - k.done })}</span></div>${bar(k.done, k.total)}</a>`).join('');
}

/* ---------------- quests ---------------- */
function pageQuests(main) {
  const f = S.ui.qf || (S.ui.qf = { q: '', st: 'pending', cat: 'all' });
  main.innerHTML = `<div class="page"><div class="page-head"><div><div class="eyebrow">${t('nav_quests')}</div><h1>${t('nav_quests')}</h1></div><div class="spacer"></div>
    <input class="search" id="qs" placeholder="${t('search')}" value="${esc(f.q)}"></div>
    <div style="display:flex;gap:16px;flex-wrap:wrap;margin-bottom:14px">
      <div class="chips" id="qst">${['all', 'pending', 'in_progress', 'completed'].map(x => `<button class="chip ${f.st === x ? 'on' : ''}" data-v="${x}">${t(x)}</button>`).join('')}</div>
      <div class="chips" id="qcat">${['all', 'main', 'faction', 'challenge', 'other'].map(x => `<button class="chip ${f.cat === x ? 'on' : ''}" data-v="${x}">${x === 'all' ? t('all') : t('cat_' + x)}</button>`).join('')}</div>
    </div><div class="list" id="qlist"></div><div class="faint" id="qcount" style="margin-top:8px"></div></div>`;
  const draw = () => {
    const needle = f.q.trim().toLowerCase();
    let qs = Object.values(S.cat.quests).filter(q => q.title && !q.meta);
    qs = qs.filter(q => {
      const s = qStatus(q.key);
      if (f.st === 'pending' && s === 'done') return false;
      if (f.st === 'in_progress' && s !== 'active') return false;
      if (f.st === 'completed' && s !== 'done') return false;
      if (f.cat !== 'all' && questCategory(q) !== f.cat) return false;
      if (needle && !(q.title + ' ' + (q.subtitle || '')).toLowerCase().includes(needle)) return false;
      return true;
    });
    const rank = { active: 0, locked: 1, done: 2 };
    qs.sort((a, b) => rank[qStatus(a.key)] - rank[qStatus(b.key)] || (distTo(a.pos) ?? 1e9) - (distTo(b.pos) ?? 1e9));
    $('#qlist').innerHTML = qs.slice(0, 400).map(q => questRow(q, { sub: [t('cat_' + questCategory(q)), q.subtitle].filter(Boolean).join(' · ') })).join('') || `<div class="row muted">—</div>`;
    $('#qcount').textContent = `${qs.length} ${t('nav_quests').toLowerCase()}`;
    bindRows($('#qlist'));
  };
  $('#qs').oninput = e => { f.q = e.target.value; draw(); };
  main.querySelectorAll('#qst .chip').forEach(b => b.onclick = () => { f.st = b.dataset.v; pageQuests(main); });
  main.querySelectorAll('#qcat .chip').forEach(b => b.onclick = () => { f.cat = b.dataset.v; pageQuests(main); });
  draw();
  if (S.arg && quest(+S.arg)) openQuest(+S.arg);
}

/* ---------------- achievements ---------------- */
function pageAchievements(main) {
  const list = S.view?.achievements || [];
  const f = S.ui.af || 'all';
  const shown = list.filter(a => f === 'all' || (f === 'pending' ? !a.unlocked : a.unlocked));
  const G = S.guides?.achievements || {};
  const un = list.filter(a => a.unlocked).length;
  main.innerHTML = `<div class="page"><div class="page-head"><div><div class="eyebrow">Steam</div><h1>${t('achievements')} <span class="muted" style="font-size:16px">${un}/${list.length}</span></h1></div><div class="spacer"></div>
    <div class="chips">${['all', 'pending', 'completed'].map(x => `<button class="chip ${f === x ? 'on' : ''}" data-v="${x}">${t(x)}</button>`).join('')}</div></div>
    ${S.view?.steam && !S.view.steam.available ? `<div class="note" style="margin-bottom:12px">${t('steam_off')}</div>` : ''}
    <div class="grid g2">${shown.map(a => {
      const g = G[a.id] || {};
      const [d, tot] = a.progress || [0, 0];
      const prog = a.unlocked ? `<span class="badge ok">${t('unlocked')}</span>` : tot ? `<span class="badge">${d}/${tot}</span>` : '';
      return `<div class="card ach ${a.unlocked ? '' : 'locked'}"><img src="${esc(a.unlocked ? a.icon : (a.icon_gray || a.icon))}" alt="" loading="lazy" onerror="this.style.visibility='hidden'">
        <div style="flex:1;min-width:0"><h3>${esc(a.name)} ${prog} ${g.missable && !a.unlocked ? `<span class="badge err">${t('missable')}</span>` : ''}${g.dlc ? `<span class="badge acc">${t('dlc')}</span>` : ''}</h3>
        <div class="sub">${esc(a.desc)}</div>${!a.unlocked && tot ? bar(d, tot, 'accent') : ''}
        ${g.how ? `<div class="how"><b>${t('how_to')}:</b> ${esc(g.how)}</div>` : ''}
        ${a.unlocked && a.time ? `<div class="faint" style="font-size:11.5px;margin-top:6px">${t('unlocked_on', { d: new Date(a.time * 1000).toLocaleDateString(locale()) })}</div>` : ''}
        ${!a.unlocked && a.quests?.length ? `<div class="chips" style="margin-top:8px">${a.quests.slice(0, 12).map(k => { const q = quest(k); if (!q) return ''; const [x, y] = questProgress(q); return `<button class="chip ${x >= y ? 'on' : ''}" data-quest="${k}">${esc(q.title)} · ${x}/${y}</button>`; }).join('')}</div>` : ''}
        </div></div>`;
    }).join('')}</div></div>`;
  main.querySelectorAll('.page-head .chip').forEach(b => b.onclick = () => { S.ui.af = b.dataset.v; render(); });
  bindRows(main);
}

/* ---------------- collection / journal ---------------- */
function pageCollection(main) {
  const learned = new Set(S.view?.learned || []);
  const K = S.cat.knowledgeGroups, KN = S.cat.knowledge;
  const gk = S.arg ? +S.arg : null;
  if (!gk || !K[gk]) {
    main.innerHTML = `<div class="page"><div class="page-head"><div><div class="eyebrow">${t('nav_collection')}</div><h1>${t('knowledge')}</h1></div></div>
      <div class="grid g3">${(S.view?.knowledge || []).map(k => `<a class="card click" href="#/collection/${k.key}" style="text-decoration:none;color:inherit"><h3>${esc(k.title)}</h3><div class="sub">${k.done}/${k.total} ${t('learned')}</div>${bar(k.done, k.total)}</a>`).join('')}</div></div>`;
    return;
  }
  const g = K[gk];
  const showDone = S.ui.showDone !== false;
  const allItems = gg => { const s = [...gg.items]; for (const c of gg.children) if (K[c]) s.push(...allItems(K[c])); return s; };
  const cnt = gg => { const it = allItems(gg).filter(k => KN[k]?.title); return [it.filter(k => learned.has(+k)).length, it.length]; };
  const crumbs = []; let p = g; while (p) { crumbs.unshift(p); p = K[p.parent]; }
  const items = g.items.map(k => KN[k]).filter(x => x && x.title).filter(x => showDone || !learned.has(x.key));
  main.innerHTML = `<div class="page"><div class="page-head"><div><div class="eyebrow"><a href="#/collection" style="color:inherit">${t('nav_collection')}</a>${crumbs.slice(0, -1).map(c => ` / <a href="#/collection/${c.key}" style="color:inherit">${esc(c.title)}</a>`).join('')}</div><h1>${esc(g.title)}</h1>${g.desc ? `<div class="muted">${esc(g.desc)}</div>` : ''}</div><div class="spacer"></div>
    <label class="toggle"><input type="checkbox" id="kd" ${showDone ? 'checked' : ''}>${t('show_done')}</label></div>
    ${g.children.length ? `<div class="grid g3" style="margin-bottom:16px">${g.children.map(c => K[c]).filter(c => c && c.title).map(c => { const [d, tt] = cnt(c); return tt ? `<a class="card click" href="#/collection/${c.key}" style="text-decoration:none;color:inherit"><h3>${esc(c.title)}</h3><div class="sub">${d}/${tt}</div>${bar(d, tt)}</a>` : ''; }).join('')}</div>` : ''}
    ${items.length ? `<div class="list">${items.map(x => { const on = learned.has(x.key); return `<div class="row ${on ? 'done' : ''}"><span class="check ${on ? 'on' : ''}"></span><div class="grow"><div class="t">${esc(x.title)}</div>${x.desc ? `<div class="d">${esc(x.desc.split('\n')[0]).slice(0, 220)}</div>` : ''}</div></div>`; }).join('')}</div>` : ''}</div>`;
  $('#kd').onchange = e => { S.ui.showDone = e.target.checked; render(); };
}

/* ---------------- map ---------------- */
const LAYER_COLORS = { places: '#e6e6e6', placesUnknown: '#7d7d7d', quests: '#d8b878', active: '#d9534a', found: '#8fbd91', foundOpen: '#8fb3d9', gates: '#b48ee0' };
function destroyMap() { if (S.map) { S.map.remove(); S.map = null; S.mapLayers = null; S.playerMarker = null; } }
function makeMap(el, opts = {}) {
  const P = S.mapMeta;
  const CRS = L.extend({}, L.CRS.Simple, { transformation: new L.Transformation(P.a, P.b, P.c, P.d) });
  const map = L.map(el, { crs: CRS, minZoom: 0, maxZoom: P.maxZoom + 2, zoomSnap: 0.5, preferCanvas: true, attributionControl: false, zoomControl: false, maxBounds: L.latLngBounds(P.bounds).pad(0.1) });
  L.tileLayer('/map/{z}/{x}_{y}.jpg?v=' + P.version, { tileSize: P.tile, maxNativeZoom: P.maxZoom, maxZoom: P.maxZoom + 2, bounds: P.bounds, noWrap: true, keepBuffer: 4 }).addTo(map);
  if (!opts.mini) L.control.zoom({ position: 'bottomright' }).addTo(map);
  const p = S.view?.player;
  map.setView(p ? [p.z, p.x] : [-2000, -6000], opts.zoom ?? (p ? 4 : 2));
  return map;
}
function playerIcon(yaw) {
  return L.divIcon({ className: 'player-marker', iconSize: [34, 34], iconAnchor: [17, 17],
    html: `<div class="halo"></div><div class="arrow" style="transform:rotate(${-yaw}deg)"><svg viewBox="0 0 34 34"><path d="M17 3 27 29 17 23 7 29z"/></svg></div>` });
}
function updatePlayer(map, follow) {
  const p = S.view?.player; if (!p || !map) return;
  const ll = [p.z, p.x];
  if (!S.playerMarker || S.playerMarker._map !== map) { S.playerMarker = L.marker(ll, { icon: playerIcon(p.yaw), zIndexOffset: 1000, interactive: false }).addTo(map); }
  else { S.playerMarker.setLatLng(ll); const a = S.playerMarker.getElement()?.querySelector('.arrow'); if (a) a.style.transform = `rotate(${-p.yaw}deg)`; }
  if (follow) map.panTo(ll, { animate: true });
}
function buildLayers(map) {
  const learned = new Set(S.view?.learned || []);
  const L_ = {};
  const dot = (pos, color, r, html, extra = {}) => L.circleMarker([pos[2], pos[0]], { radius: r, color: '#111', weight: 1, fillColor: color, fillOpacity: 0.95, ...extra }).bindPopup(html);
  L_.places = L.layerGroup(S.cat.nodes.filter(n => n.title).map(n => {
    const known = n.knowledge ? learned.has(n.knowledge) : null;
    return dot(n.pos, known === false ? LAYER_COLORS.placesUnknown : LAYER_COLORS.places, 3.5, `<b>${esc(n.title)}</b><br><span class="muted">${known === false ? t('unknown') : t('known')}</span>`);
  }));
  const qs = Object.values(S.cat.quests).filter(q => q.title && !q.meta && q.pos && !qDone(q.key));
  L_.quests = L.layerGroup(qs.map(q => dot(q.pos, LAYER_COLORS.quests, 5, `<b>${esc(q.title)}</b><br><span class="muted">${esc(t('cat_' + questCategory(q)))} · ${statusLabel(q.key)}</span><br><a href="#" data-openq="${q.key}">${t('open')}</a>`, { weight: 1.5 })));
  const mp = S.view?.missionPos || {};
  L_.active = L.layerGroup(Object.entries(mp).map(([mk, pos]) => {
    const m = mission(mk); if (!m) return null;
    let top = m; while (top.parent && mission(top.parent)) top = mission(top.parent);
    const q = quest(top.quest);
    return L.circleMarker([pos[2], pos[0]], { radius: 5, color: '#fff', weight: 1.5, fillColor: LAYER_COLORS.active, fillOpacity: 1 }).bindPopup(`<b>${esc(m.title || top.title)}</b><br><span class="muted">${esc(q?.title || '')}</span>${q ? `<br><a href="#" data-openq="${q.key}">${t('open')}</a>` : ''}`);
  }).filter(Boolean));
  L_.found = L.layerGroup((S.view?.discovered || []).filter(d => d.pos).map(d => dot(d.pos, d.done ? LAYER_COLORS.found : LAYER_COLORS.foundOpen, 3, d.done ? t('disc_done') : t('disc_open'))));
  L_.gates = L.layerGroup(S.cat.gates.map(g => dot(g.pos, LAYER_COLORS.gates, 3.5, `<b>${t('l_gates')}</b>`)));
  const on = S.status?.settings?.mapLayers || {};
  const def = { places: true, quests: true, active: true, found: false, gates: false };
  for (const k in L_) if (on[k] ?? def[k]) L_[k].addTo(map);
  map.on('popupopen', e => e.popup.getElement().querySelectorAll('[data-openq]').forEach(a => a.onclick = ev => { ev.preventDefault(); openQuest(+a.dataset.openq); }));
  return L_;
}
function statusLabel(k) { return t({ done: 'st_done', active: 'st_active', locked: 'st_locked' }[qStatus(k)]); }
function pageMap(main) {
  if (!S.mapMeta) { main.innerHTML = firstRun(); return; }
  if (S.map && $('#map')) { refreshMap(); return; }
  destroyMap();
  const lay = S.status?.settings?.mapLayers || {};
  const def = { places: true, quests: true, active: true, found: false, gates: false };
  main.style.overflow = 'hidden';
  main.innerHTML = `<div class="map-wrap"><div style="position:relative;min-height:0"><div id="map"></div>
    <div class="map-tools"><div class="panel chips" id="layers">${Object.keys(def).map(k => `<button class="chip ${(lay[k] ?? def[k]) ? 'on' : ''}" data-l="${k}"><span class="sw" style="background:${LAYER_COLORS[k]}"></span>${t('l_' + k)}</button>`).join('')}
      <button class="chip ${S.follow ? 'on' : ''}" id="follow">${IC.pin}${t('follow')}</button></div></div>
    <div class="map-coords" id="coords"></div></div><aside class="map-side" id="side"></aside></div>`;
  S.map = makeMap($('#map'));
  S.mapLayers = buildLayers(S.map);
  updatePlayer(S.map, false);
  S.map.on('mousemove', e => $('#coords').textContent = `X ${Math.round(e.latlng.lng)} · Z ${Math.round(e.latlng.lat)}`);
  S.map.on('dragstart', () => { if (S.follow) { S.follow = false; $('#follow').classList.remove('on'); } });
  main.querySelectorAll('#layers [data-l]').forEach(b => b.onclick = () => {
    const k = b.dataset.l, L_ = S.mapLayers[k], on = !S.map.hasLayer(L_);
    on ? L_.addTo(S.map) : S.map.removeLayer(L_); b.classList.toggle('on', on);
    const ml = { ...(S.status.settings.mapLayers || {}), [k]: on }; S.status.settings.mapLayers = ml; api('/api/settings', { mapLayers: ml });
  });
  $('#follow').onclick = () => { S.follow = !S.follow; $('#follow').classList.toggle('on', S.follow); if (S.follow) updatePlayer(S.map, true); };
  if (S.pendingGoto) { const g = S.pendingGoto; S.pendingGoto = null; S.follow = false; $('#follow').classList.remove('on'); S.map.setView([g.pos[2], g.pos[0]], 5); if (g.label) L.popup().setLatLng([g.pos[2], g.pos[0]]).setContent(`<b>${esc(g.label)}</b>`).openOn(S.map); }
  renderSide();
  setTimeout(() => S.map && S.map.invalidateSize(), 50);
}
function refreshMap() {
  if (!S.map) return;
  for (const k in S.mapLayers) { const was = S.map.hasLayer(S.mapLayers[k]); S.map.removeLayer(S.mapLayers[k]); S.mapLayers[k]._was = was; }
  const old = S.mapLayers; S.mapLayers = buildLayers(S.map);
  for (const k in S.mapLayers) { if (old[k]._was && !S.map.hasLayer(S.mapLayers[k])) S.mapLayers[k].addTo(S.map); if (!old[k]._was && S.map.hasLayer(S.mapLayers[k])) S.map.removeLayer(S.mapLayers[k]); }
  updatePlayer(S.map, S.follow);
  renderSide();
}
function renderSide() {
  const el = $('#side'); if (!el) return;
  const nb = S.view?.nearby || { nodes: [], missions: [] };
  el.innerHTML = `<div class="eyebrow">${t('where')}</div><h3 style="margin:4px 0 12px">${esc(whereText() || '—')}</h3>
    <div class="section-title" style="margin-top:6px">${t('nearby_missions')} <span class="count">${nb.missions.length}</span></div>
    <div class="list">${nb.missions.slice(0, 15).map(nearMissionRow).join('') || `<div class="row muted">${t('none_near')}</div>`}</div>
    <div class="section-title">${t('nearby_places')} <span class="count">${nb.nodes.length}</span></div>
    <div class="list">${nb.nodes.slice(0, 25).map(nearNodeRow).join('') || `<div class="row muted">—</div>`}</div>`;
  el.querySelectorAll('[data-pos]').forEach(r => r.addEventListener('click', ev => {
    const pos = r.dataset.pos.split(',').map(Number);
    if (S.map) { S.follow = false; $('#follow')?.classList.remove('on'); S.map.setView([pos[2], pos[0]], Math.max(S.map.getZoom(), 5)); }
    if (r.dataset.quest) { ev.stopPropagation(); openQuest(+r.dataset.quest); }
  }));
}
function gotoMap(pos, label) { S.pendingGoto = { pos, label }; destroyMap(); location.hash = '#/map'; }

/* ---------------- overlay ---------------- */
function pageOverlay(main) {
  if (!S.mapMeta) { main.innerHTML = firstRun(); return; }
  if (!S.map) {
    main.innerHTML = `<div class="ov"><div id="map"></div><div class="ov-head"><b id="ovWhere"></b><span class="faint" id="ovPct" style="margin-left:auto"></span></div><div class="ov-list" id="ovList"></div></div>`;
    S.map = makeMap($('#map'), { mini: true, zoom: 5 });
    S.mapLayers = buildLayers(S.map);
  } else refreshMap();
  updatePlayer(S.map, true);
  $('#ovWhere').textContent = whereText();
  $('#ovPct').textContent = (S.view?.overview?.percent ?? 0) + '%';
  const nb = S.view?.nearby || { nodes: [], missions: [] };
  $('#ovList').innerHTML = `<div class="list">${nb.missions.slice(0, 6).map(nearMissionRow).join('')}${nb.nodes.slice(0, 8).map(nearNodeRow).join('')}</div>`;
}

/* ---------------- settings ---------------- */
function pageSettings(main) {
  const st = S.status, s = st?.settings || {};
  const slots = st?.slots || [];
  main.innerHTML = `<div class="page" style="max-width:860px"><div class="page-head"><div><div class="eyebrow">Pywel Codex ${esc(st?.version || '')}</div><h1>${t('settings')}</h1></div></div>
    <div class="card">
      <div class="form-row"><div class="lbl"><b>${t('language')}</b><small>${t('language_d')}</small></div><select class="search" id="sLoc">${LOCALES.map(([k, n]) => `<option value="${k}" ${k === s.locale ? 'selected' : ''}>${n}</option>`).join('')}</select></div>
      <div class="form-row"><div class="lbl"><b>${t('save_slot')}</b><small>${t('save_slot_d')}</small></div><select class="search" id="sSlot"><option value="auto">${t('auto')}</option>${slots.map(x => `<option value="${esc(x.id)}" ${x.id === s.slot ? 'selected' : ''}>${esc(x.slot)} · ${new Date(x.mtime * 1000).toLocaleString(locale())}</option>`).join('')}</select></div>
      <div class="form-row"><div class="lbl"><b>${t('theme')}</b><small>${t('theme_d')}</small></div><select class="search" id="sTheme"><option value="dark">${t('dark')}</option><option value="light" ${s.theme === 'light' ? 'selected' : ''}>${t('light')}</option></select></div>
      <div class="form-row"><div class="lbl"><b>${t('radius')}</b><small>${t('radius_d')}</small></div><input class="search" id="sRad" type="number" min="200" max="10000" step="100" value="${s.nearbyRadius}" style="min-width:0;width:120px"></div>
      <div class="form-row"><div class="lbl"><b>${t('lan')}</b><small>${t('lan_d')}</small>${(st?.lan || []).map(u => `<div><code>${esc(u)}</code></div>`).join('')}</div><input type="checkbox" id="sLan" ${s.lan ? 'checked' : ''} style="accent-color:var(--accent);width:18px;height:18px"></div>
      <div class="form-row"><div class="lbl"><b>${t('game_dir')}</b><small>${esc(st?.game?.dir || t('no_game'))}</small></div><input class="search" id="sGame" placeholder="N:\\SteamLibrary\\steamapps\\common\\Crimson Desert" value="${esc(s.gameDir || '')}"></div>
      <div class="form-row"><div class="lbl"><b>${t('rebuild')}</b><small>${t('rebuild_d')}</small></div><button class="btn" id="sRebuild">${IC.refresh}${t('rebuild')}</button></div>
    </div>
    <div class="section-title">${t('about')}</div>
    <div class="card quest-desc">Pywel Codex — companion 100% para Crimson Desert. ${t('readonly')}<br>
      Crimson Desert © Pearl Abyss. Projeto de fãs, sem afiliação. Mapa e textos são lidos da sua própria instalação do jogo.<br>
      Créditos de engenharia reversa: comunidade de modding de Crimson Desert (crimson-rs, CrimsonAtomtic e outros). Mapa: Leaflet (BSD-2).</div></div>`;
  const set = (k, v) => api('/api/settings', { [k]: v }).then(x => { S.status = x; applyTheme(); render(); });
  $('#sLoc').onchange = e => { set('locale', e.target.value); S.cat = null; };
  $('#sSlot').onchange = e => set('slot', e.target.value);
  $('#sTheme').onchange = e => set('theme', e.target.value);
  $('#sRad').onchange = e => set('nearbyRadius', +e.target.value);
  $('#sLan').onchange = e => set('lan', e.target.checked);
  $('#sGame').onchange = e => api('/api/settings', { gameDir: e.target.value.trim() || null }).then(() => api('/api/rebuild', {})).then(x => { S.status = x; render(); });
  $('#sRebuild').onclick = () => api('/api/rebuild', {}).then(x => { S.status = x; render(); });
}

/* ---------------- data loading & live updates ---------------- */
async function loadStatus() { S.status = await api('/api/status'); applyTheme(); }
async function loadCatalog() {
  if (!S.status?.catalog) { S.cat = null; return; }
  const cat = await api('/api/catalog');
  // integer-keyed lookups
  for (const k of ['quests', 'missions', 'knowledge', 'knowledgeGroups']) cat[k] = Object.fromEntries(Object.entries(cat[k]).map(([a, b]) => [a, b]));
  S.cat = cat;
  try { S.guides = await api('/api/guides?locale=' + encodeURIComponent(locale())); } catch { S.guides = null; }
}
async function loadMapMeta() { if (!S.status?.map) { S.mapMeta = null; return; } try { S.mapMeta = await (await fetch('/map/map.json?t=' + Date.now())).json(); } catch { S.mapMeta = null; } }
async function loadView() { S.view = await api('/api/view'); }

let viewTimer = null;
function scheduleView() {
  clearTimeout(viewTimer);
  viewTimer = setTimeout(async () => {
    await loadView(); await loadStatus();
    if (S.page === 'map' && S.map) { refreshMap(); renderLive(); }
    else if (S.page === 'overlay') pageOverlay($('#main'));
    else if (!$('#modal').classList.contains('hidden')) renderLive();
    else { S.keepScroll = true; render(); }
  }, 250);
}
function connect() {
  const es = new EventSource('/api/events');
  es.addEventListener('progress', scheduleView);
  es.addEventListener('status', e => { try { S.status = { ...S.status, ...{ job: JSON.parse(e.data).job } }; } catch {} renderJob(); });
  es.addEventListener('catalog', async () => { await loadStatus(); await loadCatalog(); await loadView(); render(); });
  es.addEventListener('map', async () => { await loadStatus(); await loadMapMeta(); destroyMap(); render(); });
  es.onerror = () => { es.close(); setTimeout(connect, 3000); };
}

async function boot() {
  $('#modalClose').onclick = closeModal;
  $('#modal').addEventListener('click', e => { if (e.target.id === 'modal') closeModal(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });
  $('#themeBtn').onclick = () => { const th = (S.status.settings.theme === 'light') ? 'dark' : 'light'; S.status.settings.theme = th; applyTheme(); api('/api/settings', { theme: th }); };
  $('#overlayBtn').onclick = () => { if (window.pywebview?.api?.toggle_overlay) window.pywebview.api.toggle_overlay(); else window.open('#/overlay', 'pywel-overlay', 'width=380,height=560'); };
  window.addEventListener('hashchange', () => { if (S.page === 'map') $('#main').style.overflow = ''; route(); });
  await loadStatus();
  route();
  await Promise.all([loadCatalog(), loadMapMeta()]);
  if (S.cat) await loadView();
  route();
  if (new URLSearchParams(location.search).has('static')) return;  // screenshots / printing
  connect();
  // poll job state while building (SSE also pushes it)
  setInterval(async () => { if (S.status?.job?.running || !S.cat) { await loadStatus(); renderJob(); if (S.status.catalog && !S.cat) { await loadCatalog(); await loadView(); await loadMapMeta(); render(); } else if (S.status.map && !S.mapMeta) { await loadMapMeta(); render(); } } }, 2000);
}
boot();
