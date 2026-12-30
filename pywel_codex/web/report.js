/* Pywel Codex: "Report a mistake". A step or an item says what is wrong; it opens a filled-in form on GitHub,
   where the player reads it and sends it with their own account. Nothing leaves the app before that.
   tools/reports.py reads what arrives. */
'use strict';

const RP_KINDS = ['place', 'none', 'text', 'other'];
const RP_EN = { place: 'Wrong place on the map', none: 'No place shown', text: 'Wrong text or item', other: 'Something else' };

function reportBtn(kind, key) {
  return `<button class="btn small rp-btn" data-report="${kind}:${key}" title="${t('rp_title')}">${IC.flag}<span>${t('rp_btn')}</span></button>`;
}
/* on every quest, before its steps */
function reportBar(q) { return `<div class="rp-bar">${IC.flag}<span class="grow">${t('rp_ask')}</span>${reportBtn('quest', q.key)}</div>`; }
function reportPlace(p) { return p ? nearestNode(p, 2500)?.title || regionAt(p[0], p[2])?.title || '' : ''; }
/* the button of the top bar: about what is on screen */
function reportHere() {
  const k = S.arg?.[0], num = k && /^\d+$/.test(k) ? +k : null;
  if (S.page === 'map' && S.mapSel && S.mapSel.cat !== 'pin') return ['map', 0];
  if (S.page === 'quests' && num && quest(num)) return ['quest', num];
  if (S.page === 'items' && num && itemBy(num)) return ['item', num];
  return ['page', 0];
}
/* what the report says by itself: internal names, which are the same in every language */
function reportAbout(kind, key) {
  const base = { v: 1, app: S.status?.version || (SITE_MODE ? 'web' : ''), lang: locale(), kind };
  const at = pos => ({ shown: pos ? pos.map(Math.round) : null, near: reportPlace(pos) });
  if (kind === 'item') {
    const it = itemBy(key), g = it && gearPoints().find(x => x.item === it.key), n = it && (it.at || []).map(nodeBy).find(n => n?.pos);
    return it && { ...base, name: it.name, title: it.title, ...at(g?.pos || n?.pos), ...(n ? { near: n.title } : {}) };
  }
  if (kind === 'quest') {
    const q = quest(key);
    return q && { ...base, name: q.name, title: '', quest: q.name, questTitle: q.title, ...at(questPos(q)) };
  }
  if (kind === 'map') {
    const it = S.mapSel; if (!it) return null;
    const m = it.mission && mission(it.mission), q = it.quest && quest(it.quest), gi = it.item && itemBy(it.item);
    const n = !m && !q && !gi && (S.cat.nodes || []).find(n => n.title === it.title && n.pos && Math.hypot(n.pos[0] - it.pos[0], n.pos[2] - it.pos[2]) < 5);
    const a = at(it.pos), cat = catLabel(CATBY[it.cat]) || it.cat;
    return { ...base, name: m?.name || gi?.name || q?.name || n?.name || `map_${it.cat}`, title: it.title && it.title !== q?.title ? it.title : cat, quest: q?.name || '', questTitle: q?.title || '', layer: it.cat, ...(it.idx != null ? { idx: it.idx } : {}), ...a };
  }
  if (kind === 'page') {
    const nk = 'nav_' + (S.page === 'quests' ? 'guide' : S.page), nm = t(nk);
    const v = S.view || {}, qs = Object.values(v.quests || {}), st = S.status || {};
    const read = { save: st.slot ? st.slot.store || 'pc' : null, quests: qs.length, done: qs.filter(x => x === 5).length, manual: !!v.manual, guide: Object.keys(S.cat.quests || {}).length,
      game: !!st.game?.found, unread: !!st.game?.unread, total: v.overview?.percent ?? null, ...(st.saveError ? { err: String(st.saveError).slice(0, 80) } : {}) };  // numbers only: no folder, no name
    return { ...base, read, name: 'page_' + S.page, title: nm === nk ? S.page : nm, hash: location.hash.slice(0, 120), shown: null, near: '' };
  }
  const m = mission(key), q = m && (quest(m.quest) || questOfMission(m.key));
  if (!m) return null;
  const pos = (wantedPoint(m.key) || stepPlace(m, q)).pos;
  return { ...base, name: m.name, title: missionTitle(m) || '', quest: q?.name || '', questTitle: q?.title || '', from: S.view?.missionPos?.[m.key] ? 'save' : m.posFrom || '', ...at(pos) };
}
/* the steps of a quest to choose from; parts with the same name are told apart by their place */
function reportSteps(q) {
  const ms = questMissions(q).filter(m => missionTitle(m)), seen = {};
  ms.forEach(m => { const n = missionTitle(m); seen[n] = (seen[n] || 0) + 1; });
  return ms.flatMap((m, i) => {
    const n = missionTitle(m), pl = seen[n] > 1 ? reportPlace(m.pos) : '';
    const subs = ms.length > 60 ? [] : (m.steps || []).map(mission).filter(x => x?.title && x.title !== n);
    return [[m.key, `${i + 1}. ${n}${pl ? ' · ' + pl : ''}`], ...subs.map(x => [x.key, '\u2003' + x.title])];
  });
}
/* laid out as GitHub lays out the form: tools/reports.py reads both */
function reportText(p) { return `### What is wrong\n\n${p.get('what')}\n\n### What is right\n\n${p.get('right') || '_No response_'}\n\n### Details from the app\n\n\`\`\`json\n${p.get('data')}\n\`\`\``; }
function reportURL(about, what, right, here) {
  const data = { ...about, what, ...(here ? { here } : {}) };
  const p = new URLSearchParams({
    template: 'wrong-place.yml',
    title: `[${what}] ${[about.questTitle, about.title].filter(Boolean).join(' › ')}`.slice(0, 200),
    what: RP_EN[what], right: right.slice(0, 1000), data: JSON.stringify(data),
  });
  // where GitHub shows a plain box instead of the form (its phone app, for one), the text is already in it
  const url = `${REPO_URL}/issues/new?${p}`; p.set('body', reportText(p));
  const full = `${REPO_URL}/issues/new?${p}`;
  return full.length < 7500 ? full : url;
}
function openReport(kind, key) {
  if (kind === 'here') [kind, key] = reportHere();
  key = Number(key);
  if (!S.cat) { openExternal(`${REPO_URL}/issues/new?template=wrong-place.yml`); return; }  // no guide yet: the empty form
  let a = reportAbout(kind, key); if (!a) return;
  const steps = kind === 'quest' ? reportSteps(quest(key)) : [];
  const pl = S.view?.player, here = kind !== 'page' && pl && Number.isFinite(pl.x) && Number.isFinite(pl.z) ? [pl.x, pl.y || 0, pl.z].map(Math.round) : null;
  const kinds = kind === 'page' ? ['text', 'other'] : RP_KINDS;
  const head = () => `${esc([a.questTitle, a.title].filter(Boolean).join(' › '))}`, spot = () => a.near ? `${IC.pin}<span>${esc(a.near)}</span>` : '';
  openModal(`<h2>${t('rp_title')}</h2>
    <p class="muted" id="rpHead">${head()}</p><div class="d where" id="rpSpot">${spot()}</div>
    ${steps.length > 1 ? `<label class="rp-right">${t('rp_which')}<select class="select" id="rpStep"><option value="">${t('rp_whole')}</option>${steps.map(([k, n]) => `<option value="${k}">${esc(n)}</option>`).join('')}</select></label>` : ''}
    <fieldset class="rp-kinds"><legend>${t('rp_what')}</legend>${kinds.map((k, i) => `<label><input type="radio" name="rpk" value="${k}" ${(kind === 'page' ? 1 : a.shown ? 0 : 1) === i ? 'checked' : ''}>${t('rp_' + k)}</label>`).join('')}</fieldset>
    <label class="rp-right">${t('rp_right')}<textarea id="rpText" rows="3" maxlength="1000"></textarea></label>
    ${here ? `<label class="toggle rp-here"><input type="checkbox" id="rpHere">${t('rp_here')}</label>` : ''}
    <p class="faint small">${t('rp_note')}</p>
    <div class="rp-acts"><button class="btn primary" id="rpSend">${t('rp_send')}</button><button class="btn" id="rpCopy">${t('rp_copy')}</button></div>`, 'small');
  const st = $('#rpStep'); if (st) st.onchange = () => { a = (st.value ? reportAbout('mission', Number(st.value)) : reportAbout(kind, key)) || a; $('#rpHead').innerHTML = head(); $('#rpSpot').innerHTML = spot(); };
  const url = () => reportURL(a, document.querySelector('[name=rpk]:checked').value, $('#rpText').value.trim(), $('#rpHere')?.checked ? here : null);
  $('#rpSend').onclick = async () => {
    const u = url();  // never written twice: a copy stays on the clipboard
    try { await navigator.clipboard.writeText(reportText(new URL(u).searchParams)); toast(t('rp_pasted'), { ms: 12000 }); } catch { /* no clipboard here */ }
    openExternal(u); closeModal();
  };
  $('#rpCopy').onclick = async () => {
    const p = new URL(url()).searchParams, text = p.get('title') + '\n\n' + reportText(p);
    try { await navigator.clipboard.writeText(text); toast(t('rp_copied')); }
    catch { $('#rpText').value = text; $('#rpText').select(); }  // no clipboard here: the text, ready to copy by hand
  };
}
document.addEventListener('click', e => {
  const b = e.target.closest?.('[data-report]'); if (!b) return;
  e.preventDefault(); e.stopPropagation();
  openReport(...b.dataset.report.split(':'));
});

/* What is new, once: after an update, or on the next visit of the website. Kept in the settings, because the
   app's window forgets its localStorage when it closes. Another window open (first steps): next time. */
const NEWS = 'star';
let newsLater = false;
function news() {
  if (!S.cat || !S.view || S.page === 'overlay' || !$('#modal').classList.contains('hidden') || new URLSearchParams(location.search).has('static')) return;
  if (S.status?.settings?.news === NEWS) return;
  try { if (REMOTE && !SITE_MODE && localStorage.getItem('pywel.news') === JSON.stringify(NEWS)) return; } catch { /* no storage: shown */ }
  // someone new has not used it yet: asked the next time it opens
  if (newsLater) return;
  if (!S.status?.settings?.news) { newsLater = true; setSetting('news', 'new').catch(() => {}); return; }
  openModal(`<div class="confirm"><h3>${t('nw_title')}</h3><p>${t('nw_text')}</p><p>${t('nw_note')}</p>
    <div class="wz-foot"><span class="spacer"></span><button class="btn" id="nwOk">${t('nw_ok')}</button><button class="btn primary" id="nwGo">${IC.star}${t('nw_star')}</button></div></div>`, 'small');
  $('#nwOk').onclick = closeModal; $('#nwGo').onclick = () => { openExternal(REPO_URL); closeModal(); }; $('#nwGo').focus();
  setSetting('news', NEWS).catch(() => {});
}
