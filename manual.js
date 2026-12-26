/* Pywel Codex: manual progress for PlayStation / Xbox players (or a PC without its save).
   A short questionnaire fills in the big picture; quick marks (quest dots, the map card,
   achievement cards) fix the details. Everything is stored on the PC, so a phone on the
   local network marks the same progress. */
'use strict';

const isManual = () => !!S.view?.manual;
const noSteam = () => !!S.view?.steam && !S.view.steam.available && !isManual();  // a PC without Steam: Epic, Xbox app
const manualData = () => S.status?.manual || {};
const MAIN_CH = ['Prologue', ...Array.from({ length: 12 }, (_, i) => `Chapter_${i + 1}`), 'Epilogue'];

async function manualSave(patch) {
  const st = await api('/api/manual', patch);
  S.status = { ...S.status, ...st };
  await loadView();
  S.keepScroll = true;
  if (S.page === 'map' && S.map) refreshMap(); else if (S.page !== 'overlay') render();
}

/* ---------- the questionnaire ---------- */
function maybeAskManual() {
  const m = manualData(), qp = new URLSearchParams(location.search);
  if (S.cat && S.view && qp.has('wizard')) { openWizard(); S.wiz.step = +qp.get('wizard') || 0; renderWizard(); return; }  // screenshots
  if (!S.cat || !S.view || m.asked || (m.enabled && !SITE_MODE) || S.status?.slot) return;
  if (new URLSearchParams(location.search).has('static')) return;
  if (S.page === 'overlay' || !$('#modal').classList.contains('hidden')) return;
  openWizard();
}
function openWizard() {
  const m = manualData();
  S.wiz = {
    step: 0,
    platform: m.platform || null,
    chapter: m.chapter || null,
    finished: m.chapter === 'done',
    factions: new Set(m.factions || []),
    challenges: new Set(m.challenges || []),
    achievements: new Set(m.achievements || []),
    quests: Object.fromEntries(Object.entries(m.quests || {}).map(([k, v]) => [k, !!v])),
    missions: Object.fromEntries(Object.entries(m.missions || {}).filter(([, v]) => v != null).map(([k, v]) => [k, !!v])),
    openFac: null, openCh: null,
  };
  renderWizard();
}
const WIZ_STEPS = ['platform', 'story', 'factions', 'challenges', 'achievements'];
function renderWizard() {
  const w = S.wiz, step = WIZ_STEPS[w.step];
  const dots = WIZ_STEPS.map((s, i) => `<i class="${i < w.step ? 'done' : i === w.step ? 'on' : ''}"></i>`).join('');
  let body = '';
  if (step === 'platform') {
    const opt = (id, ic, sub) => `<button class="wz-opt ${w.platform === id ? 'on' : ''}" data-plat="${id}">${ic}<span><b>${t('plat_' + id)}</b><small>${sub}</small></span></button>`;
    body = `<h2>${t('wz_title')}</h2><p class="muted">${S.status?.slot ? t('wz_intro_save') : t(SITE_MODE ? 'wz_intro_site' : 'wz_intro')}</p>
      <div class="wz-opts">${opt('ps5', IC.play, t('plat_console_d'))}${opt('xbox', IC.play, t('plat_console_d'))}${opt('pc', IC.save, t('plat_pc_d'))}</div>
      ${w.platform === 'pc' ? `<div class="note">${t('wz_pc_note')}</div><div class="note xb-offer"><span>${t('sv_d')}</span><button class="btn small" data-cs="save">${IC.save}${t('sv_title')}</button></div>` : ''}
      ${w.platform === 'xbox' && !SITE_MODE && !REMOTE ? `<div class="note xb-offer"><span>${t('xb_d')}</span><button class="btn small" id="wzXbox">${IC.download}${t('xb_title')}</button></div>` : ''}
      ${w.platform === 'ps5' && !SITE_MODE && !REMOTE && S.status?.platform === 'windows' ? `<div class="note xb-offer"><span>${t('ps_d')}</span><button class="btn small" id="wzPs5">${IC.download}${t('ps_title')}</button></div>` : ''}
      ${w.platform && SITE_MODE ? `<div class="note xb-offer"><span>${t('cs_d')}</span><button class="btn small" data-cs="how">${IC.download}${t('cs_how')}</button></div>` : ''}`;
  } else if (step === 'story') {
    body = `<h2>${t('wz_story')}</h2><p class="muted">${t('wz_story_d')}</p>
      <div class="wz-opts two"><button class="wz-opt ${w.finished ? 'on' : ''}" data-fin="1">${IC.crown}<span><b>${t('wz_story_yes')}</b><small>${t('wz_story_yes_d')}</small></span></button>
        <button class="wz-opt ${!w.finished && w.chapter ? 'on' : ''}" data-fin="0">${IC.book}<span><b>${t('wz_story_no')}</b><small>${t('wz_story_no_d')}</small></span></button></div>
      ${!w.finished ? `<div class="eyebrow" style="margin-top:14px">${t('wz_which_ch')}</div><div class="wz-chs">${MAIN_CH.map(n => { const c = S.cat.chapters.find(x => x.name === n); return c ? `<button class="chip ${w.chapter === n ? 'on' : ''}" data-ch="${n}">${esc(chapterLabel(c))}</button>` : ''; }).join('')}</div>` : ''}`;
  } else if (step === 'factions') {
    const fs = (S.view?.factions || []).filter(f => f.total);
    const qs = f => (faction(f.key)?.quests || []).map(quest).filter(q => q && q.title && !q.meta && stepList(q).length > 0);
    const isOn = (f, q) => w.quests[q.key] ?? w.factions.has(f.key);
    body = `<h2>${t('wz_factions')}</h2><p class="muted">${t('wz_factions_d2')}</p>
      <div class="wz-tools"><button class="link" data-all="factions">${t('wz_all')}</button><button class="link" data-none="factions">${t('wz_none')}</button></div>
      <div class="wz-list">${fs.map(f => { const list = qs(f), n = list.filter(q => isOn(f, q)).length; const open = w.openFac === f.key;
        return `<div class="wz-fac ${open ? 'open' : ''}"><div class="wz-row"><input type="checkbox" data-fac="${f.key}" ${n === list.length && n ? 'checked' : ''} aria-label="${esc(f.title)}: ${t('wz_all')}" ${n && n < list.length ? 'data-mixed="1"' : ''}>
          <button class="grow wz-facbtn" data-facopen="${f.key}" aria-expanded="${open}"><b>${esc(f.title)}</b><small>${t('wz_fac_count', { d: n, t: list.length })}</small></button><span class="wz-chev" aria-hidden="true">${IC.chev}</span></div>
          ${open ? `<div class="wz-qs">${list.map(q => `<label class="wz-q"><input type="checkbox" data-wq="${q.key}" data-wf="${f.key}" ${isOn(f, q) ? 'checked' : ''}><span>${esc(q.title)}</span></label>`).join('')}</div>` : ''}</div>`; }).join('')}</div>`;
  } else if (step === 'challenges') {
    // each challenge opens on its parts (every maze, every constellation…): done ones are ticked one by one
    const cs = (S.view?.challenges || []).filter(c => c.total);
    const parts = c => { const q = quest(c.key); return q ? questMissions(q).filter(m => !m.endless) : []; };
    const isOn = (c, m) => w.missions[m.key] ?? w.challenges.has(c.key);
    const label = (c, m) => { const p = m.pos; return missionTitle(m) === c.title && p ? (placeName(p) || missionTitle(m)) : missionTitle(m) || '—'; };
    body = `<h2>${t('wz_challenges')}</h2><p class="muted">${t('wz_challenges_d')}</p>
      <div class="note">${t('wz_ch_recommend')}</div>
      <div class="wz-tools"><button class="link" data-all="challenges">${t('wz_all')}</button><button class="link" data-none="challenges">${t('wz_none')}</button></div>
      <div class="wz-list">${cs.map(c => { const list = parts(c), n = list.filter(m => isOn(c, m)).length, open = w.openCh === c.key;
        return `<div class="wz-fac ${open ? 'open' : ''}"><div class="wz-row"><input type="checkbox" data-chal="${c.key}" ${list.length && n === list.length ? 'checked' : ''} ${n && n < list.length ? 'data-mixed="1"' : ''} aria-label="${esc(c.title)}: ${t('wz_all')}">
          <button class="grow wz-facbtn" data-chopen="${c.key}" aria-expanded="${open}"><b>${esc(c.title)}</b><small>${t('wz_fac_count', { d: n, t: list.length })}</small></button><span class="wz-chev" aria-hidden="true">${IC.chev}</span></div>
          ${open ? `<div class="wz-qs">${list.map(m => `<label class="wz-q"><input type="checkbox" data-wm="${m.key}" data-wc="${c.key}" ${isOn(c, m) ? 'checked' : ''}><span>${esc(label(c, m))}</span></label>`).join('')}</div>` : ''}</div>`; }).join('')}</div>`;
  } else {
    const as = S.view?.achievements || [];
    body = `<h2>${t('wz_ach')}</h2><p class="muted">${t('wz_ach_d')}</p>
      <div class="wz-ach">${as.map(a => { const on = w.achievements.has(a.id); return `<button class="wz-a ${on ? 'on' : ''}" data-ach="${esc(a.id)}" title="${esc(a.desc || '')}"><img src="${esc(on ? a.icon : (a.icon_gray || a.icon))}" alt="" onerror="achImgErr(this)"><span>${esc(a.name)}</span>${on ? `<i>${IC.check}</i>` : ''}</button>`; }).join('')}</div>`;
  }
  const last = w.step === WIZ_STEPS.length - 1;
  const canNext = step !== 'platform' || w.platform;
  openModal(`<div class="wizard"><div class="wz-dots">${dots}</div>${body}
    <div class="wz-foot">${w.step ? `<button class="btn ghost" id="wzBack">${IC.back}${t('back')}</button>` : `<button class="btn ghost" id="wzSkip">${t('wz_skip')}</button>`}
      <span class="spacer"></span>${step === 'platform' && w.platform === 'pc' ? `<button class="btn" id="wzPc">${IC.settings}${t('wz_pc_settings')}</button>` : ''}
      <button class="btn primary" id="wzNext" ${canNext ? '' : 'disabled'}>${last ? IC.check + t('wz_finish') : t('wz_next')}</button></div></div>`, 'wide wz-modal');
  const box = $('#modalBody');
  const xb = $('#wzXbox', box); if (xb) xb.onclick = openXbox;
  const ps = $('#wzPs5', box); if (ps) ps.onclick = openPs5;
  $$('[data-plat]', box).forEach(b => b.onclick = () => { w.platform = b.dataset.plat; renderWizard(); });
  $$('[data-fin]', box).forEach(b => b.onclick = () => { w.finished = b.dataset.fin === '1'; if (w.finished) w.chapter = 'done'; else if (w.chapter === 'done') w.chapter = null; renderWizard(); });
  $$('[data-ch]', box).forEach(b => b.onclick = () => { w.chapter = b.dataset.ch; renderWizard(); });
  $$('[data-fac]', box).forEach(c => { if (c.dataset.mixed) c.indeterminate = true; c.onchange = () => { const fk = +c.dataset.fac; c.checked ? w.factions.add(fk) : w.factions.delete(fk); (faction(fk)?.quests || []).forEach(q => delete w.quests[q]); renderWizard(); }; });
  $$('[data-facopen]', box).forEach(b => b.onclick = () => { w.openFac = w.openFac === +b.dataset.facopen ? null : +b.dataset.facopen; renderWizard(); });
  $$('[data-wq]', box).forEach(c => c.onchange = () => { w.quests[+c.dataset.wq] = c.checked; renderWizard(); });
  $$('[data-chal]', box).forEach(c => { if (c.dataset.mixed) c.indeterminate = true; c.onchange = () => { const ck = +c.dataset.chal; c.checked ? w.challenges.add(ck) : w.challenges.delete(ck); const q = quest(ck); (q?.missions || []).forEach(m => delete w.missions[m]); renderWizard(); }; });
  $$('[data-chopen]', box).forEach(b => b.onclick = () => { w.openCh = w.openCh === +b.dataset.chopen ? null : +b.dataset.chopen; renderWizard(); });
  $$('[data-wm]', box).forEach(c => c.onchange = () => { w.missions[+c.dataset.wm] = c.checked; renderWizard(); });
  $$('[data-ach]', box).forEach(b => b.onclick = () => { const id = b.dataset.ach; w.achievements.has(id) ? w.achievements.delete(id) : w.achievements.add(id); renderWizard(); });
  $$('[data-all]', box).forEach(b => b.onclick = () => { const k = b.dataset.all; (k === 'factions' ? (S.view.factions || []) : (S.view.challenges || [])).forEach(x => w[k].add(x.key)); renderWizard(); });
  $$('[data-none]', box).forEach(b => b.onclick = () => { const k = b.dataset.none; w[k].clear(); if (k === 'challenges') w.missions = {}; else w.quests = {}; renderWizard(); });
  const sk = $('#wzSkip'); if (sk) sk.onclick = () => { manualSave({ asked: true }); closeModal(); };
  const bk = $('#wzBack'); if (bk) bk.onclick = () => { w.step--; renderWizard(); };
  const pc = $('#wzPc'); if (pc) pc.onclick = () => { manualSave({ asked: true }); closeModal(); location.hash = '#/settings'; };
  $('#wzNext').onclick = async () => {
    if (!last) { w.step++; renderWizard(); $('#modalBody')?.scrollTo?.(0, 0); return; }
    await manualSave({ enabled: true, asked: true, platform: w.platform, chapter: w.finished ? 'done' : w.chapter,
      factions: [...w.factions], challenges: [...w.challenges], achievements: [...w.achievements],
      quests: marksPatch(manualData().quests, w.quests), missions: marksPatch(manualData().missions, w.missions) });
    closeModal();
    toast(`${IC.check}<div><b>${t('wz_saved')}</b><span>${t('wz_saved_d')}</span></div>`, { ms: 6000 });
    location.hash = '#/overview';
  };
}

/* the questionnaire's per-quest / per-part ticks; a tick taken back (the whole faction or challenge
   re-ticked) is cleared on the PC too */
function marksPatch(before, now) {
  const out = {};
  for (const k of Object.keys(before || {})) if (!(k in now)) out[k] = null;
  for (const [k, v] of Object.entries(now)) out[k] = v ? 1 : 0;
  return out;
}

/* ---------- taking the progress to the web version ----------
   What the app shows as done (from the save, Steam and the hand marks) in the shape of the manual
   progress. It travels in the part of the address after "#", which browsers never send to a server. */
function progressOut() {
  const v = S.view || {}, m = manualData(), num = o => Object.keys(o || {}).map(Number);
  const quests = num(v.quests).filter(k => v.quests[k] === DONE && quest(k) && !closedBy(k)), all = new Set([...quests, ...num(v.closed)]);
  const missions = num(v.missions).filter(k => { const x = v.missions[k] === DONE && mission(k); return x && !all.has(x.quest ?? mission(x.parent)?.quest) && !(x.parent && v.missions[x.parent] === DONE); });
  const own = new Set(v.owned || []);
  for (const [k, on] of Object.entries(m.own || {})) on ? own.add(+k) : own.delete(+k);
  const [d, tt] = v.overview?.main || [0, 0], ones = a => Object.fromEntries(a.map(k => [k, 1]));
  return { chapter: tt && d >= tt ? 'done' : null, quests: ones(quests), missions: ones(missions), points: v.pointsDone || {},
    know: (v.learned || []).map(Number).filter(k => S.cat.knowledge[k]?.title), own: ones([...own]),
    achievements: (v.achievements || []).filter(a => a.unlocked || (a.progress && a.progress[1] && a.progress[0] >= a.progress[1])).map(a => a.id) };
}
const deltas = a => { let p = 0; return [...a].sort((x, y) => x - y).map(k => { const d = k - p; p = k; return d; }); };
const undeltas = a => { let p = 0; return (Array.isArray(a) ? a : []).map(d => (p += Number(d))).filter(Number.isSafeInteger); };
async function packProgress(m) {
  const j = JSON.stringify({ v: 1, l: locale(), c: m.chapter, q: deltas(Object.keys(m.quests).map(Number)), m: deltas(Object.keys(m.missions).map(Number)), k: deltas(m.know),
    o: deltas(Object.keys(m.own).map(Number)), a: m.achievements, p: Object.fromEntries(Object.entries(m.points).map(([c, i]) => [c, deltas(i)])) });
  let by = new TextEncoder().encode(j), kind = 'j';
  if (window.CompressionStream) { by = new Uint8Array(await new Response(new Blob([by]).stream().pipeThrough(new CompressionStream('deflate'))).arrayBuffer()); kind = 'z'; }
  let s = ''; for (let i = 0; i < by.length; i += 8192) s += String.fromCharCode(...by.subarray(i, i + 8192));
  return kind + btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
async function unpackProgress(s) {
  let by = Uint8Array.from(atob(s.slice(1).replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0));
  if (s[0] === 'z') by = new Uint8Array(await new Response(new Blob([by]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer());
  const j = JSON.parse(new TextDecoder().decode(by)), ones = a => Object.fromEntries(undeltas(a).map(k => [k, 1]));
  if (j.v !== 1) throw new Error('version');
  return { locale: j.l, chapter: j.c === 'done' ? 'done' : null, quests: ones(j.q), missions: ones(j.m), know: undeltas(j.k), own: ones(j.o),
    achievements: (Array.isArray(j.a) ? j.a : []).map(String), points: Object.fromEntries(Object.entries(j.p || {}).map(([c, i]) => [c, undeltas(i)])) };
}
function saveJSON(obj, name) {
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(obj, null, 1)], { type: 'application/json' })); a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}
function progressFile() { saveJSON({ app: 'pywel-codex', manual: progressOut() }, 'pywel-codex-progress.json'); }
/* a journal entry's check: a button when the marks are the player's own */
function knowCheck(x, on) {
  return isManual() ? `<button class="check btnlike ${on ? 'on' : ''}" data-mk="${x.key}" aria-pressed="${on}" title="${t(on ? 'mm_unmark' : 'mm_mark')}" aria-label="${esc(x.title)}: ${t(on ? 'mm_unmark' : 'mm_mark')}"></button>` : `<span class="check ${on ? 'on' : ''}"></span>`;
}

/* ---------- what to do next, without a save ---------- */
function manualNext() {
  const out = [];
  for (const c of S.view?.overview?.chapters || []) {  // the next story quests, in order
    for (const k of c.quests) { const q = quest(k); if (q && hasStepsLeft(q) && !q.meta) out.push({ q, why: t('cat_main') }); }
    if (out.length >= 3) break;
  }
  for (const f of S.view?.factions || []) {  // factions already begun come next
    if (!f.done || f.done >= f.total) continue;
    const k = (faction(f.key)?.quests || []).find(k => followable(quest(k)) && hasStepsLeft(quest(k)));
    if (k) out.push({ q: quest(k), why: f.title });
    if (out.length >= 7) break;
  }
  return out.slice(0, 7);
}

/* ---------- quick marks (everyone: consoles mark by hand, PC corrects its save) ---------- */
const corrected = (kind, k) => (manualData()[kind === 'q' ? 'overQ' : 'overM'] || {})[k] != null;
/* a witch's love story left optional because another was married: nothing to mark until the player asks for it */
const closedBy = qk => S.view?.closed?.[qk];
function manualQuestBtn(q) {
  if (!q || closedBy(q.key)) return '';
  const d = qDone(q.key);
  const fix = !isManual() && corrected('q', q.key);
  return `<button class="btn small ${d ? 'ghost' : 'primary'}" data-mq="${q.key}" aria-pressed="${d}">${IC.check}${t(d ? 'mm_unmark' : 'mm_mark')}</button>${fix ? `<button class="btn small ghost" data-mqreset="${q.key}" title="${t('fix_reset_d')}">${IC.refresh}${t('fix_reset')}</button>` : ''}`;
}
/* a map point that is one part of a quest (one nexus of them all): marks that part, not the quest */
function manualMissionBtn(mk, q) {
  if (q && closedBy(q.key)) return '';
  if (!mission(mk) || (q && (q.missions || []).length < 2)) return manualQuestBtn(q);
  const d = missionDone(mk, qDone(q?.key));
  return `<button class="btn small ${d ? 'ghost' : 'primary'}" data-mm="${mk}" aria-pressed="${d}">${IC.check}${t(d ? 'mm_unmark' : 'mm_mark')}</button>`;
}
/* a step's check: a button that marks it done / not done */
function stepCheck(m, done) {
  if (closedBy(m.quest ?? mission(m.parent)?.quest)) return '<span class="check on"></span>';
  const fix = !isManual() && corrected('m', m.key);
  return `<button class="check btnlike ${done ? 'on' : ''} ${fix ? 'fixed' : ''}" data-mm="${m.key}" aria-pressed="${done}" title="${t(done ? 'mm_unmark' : 'mm_mark')}${fix ? ' · ' + t('fix_badge') : ''}" aria-label="${esc((m.title || '') + ': ' + t(done ? 'mm_unmark' : 'mm_mark'))}"></button>`;
}
function confirmBox(title, text, yes) {
  return new Promise(res => {
    openModal(`<div class="confirm"><h3>${esc(title)}</h3><p>${esc(text)}</p><div class="wz-foot"><button class="btn ghost" id="cfNo">${t('cancel')}</button><span class="spacer"></span><button class="btn primary" id="cfYes">${esc(yes)}</button></div></div>`, 'confirm-modal');
    $('#cfNo').onclick = () => { closeModal(); res(false); };
    $('#cfYes').onclick = () => { closeModal(); res(true); };
    setTimeout(() => $('#cfYes')?.focus(), 30);
  });
}
async function toggleMark(kind, k) {
  const done = kind === 'q' ? qDone(k) : mState(k) === DONE || qDone(mission(k)?.quest);
  if (isManual()) return manualSave(kind === 'q' ? { quests: { [k]: !done } } : { missions: { [k]: !done } });
  // PC with a save: the save is the truth, so a change is a correction the player confirms
  const ok = await confirmBox(t('fix_title'), t(done ? 'fix_undone' : 'fix_done'), t(done ? 'fix_yes_undone' : 'fix_yes_done'));
  if (ok) manualSave(kind === 'q' ? { overQ: { [k]: !done } } : { overM: { [k]: !done } });
}
function manualPointBtn(it) {
  if (it.idx == null || !it.src || (REMOTE && !SITE_MODE && !isManual() && !S.view?.slot)) return '';
  return `<button class="btn small ${it.done ? 'ghost' : 'primary'}" data-mp="${esc(it.src)}|${it.idx}">${IC.check}${t(it.done ? 'mm_unmark' : 'mm_found')}</button>`;
}
function manualAchBtn(a) {
  if (!isManual()) return '';
  return `<button class="btn small ${a.unlocked ? 'ghost' : 'primary'}" data-ma="${esc(a.id)}">${IC.trophy}${t(a.unlocked ? 'mm_unmark' : 'mm_ach')}</button>`;
}
function manualBanner() {
  if (!isManual()) return '';
  const m = manualData();
  if (!SITE_MODE && S.status?.slot) return `<div class="manual-bar found">${IC.save}<div class="grow"><b>${t('mm_found_t')}</b><span>${t('mm_found_d')}</span></div>
    <button class="btn primary" data-usesave>${IC.check}${t('mm_use_save')}</button></div>`;
  return `<div class="manual-bar">${IC.flag}<div class="grow"><b>${t('mm_on', { p: t('plat_' + (m.platform || 'ps5')) })}</b><span>${t('mm_on_d')}</span></div>
    <button class="btn small" data-wizard>${IC.refresh}${t('mm_redo')}</button></div>`;
}
document.addEventListener('click', e => {
  const q = e.target.closest('[data-mq]');
  if (q) { e.preventDefault(); e.stopPropagation(); toggleMark('q', +q.dataset.mq); return; }
  const mm = e.target.closest('[data-mm]');
  if (mm) { e.preventDefault(); e.stopPropagation(); toggleMark('m', +mm.dataset.mm); return; }
  const lv = e.target.closest('[data-love]');
  if (lv) { e.preventDefault(); e.stopPropagation(); manualSave({ loveOpen: lv.dataset.love === '1' }); return; }
  const mk = e.target.closest('[data-mk]');
  if (mk) { e.preventDefault(); e.stopPropagation(); const k = +mk.dataset.mk; manualSave({ know: { [k]: (S.view?.learned || []).includes(k) ? 0 : 1 } }); return; }
  const rs = e.target.closest('[data-mqreset]');
  if (rs) { e.preventDefault(); e.stopPropagation(); const k = +rs.dataset.mqreset, q2 = quest(k); const om = {}; (q2?.missions || []).forEach(m => { om[m] = null; (mission(m)?.steps || []).forEach(s => om[s] = null); }); manualSave({ overQ: { [k]: null }, overM: om }); return; }
  const p = e.target.closest('[data-mp]');
  if (p) {
    e.preventDefault(); e.stopPropagation();
    const [src, idx] = p.dataset.mp.split('|'), cur = new Set(S.view?.pointsDone?.[src] || []), i = +idx;
    cur.has(i) ? cur.delete(i) : cur.add(i);
    if (S.mapSel) S.mapSel.done = cur.has(i);
    // with a save: a correction over it, kept by the point's place (its number changes with the guide)
    const at = S.cat.points?.[src]?.[i]?.pos;
    if (!isManual()) { if (at) manualSave({ overP: { [src]: { [Math.round(at[0]) + ',' + Math.round(at[2])]: cur.has(i) } } }); return; }
    manualSave({ points: { [src]: [...cur] } });
    return;
  }
  const a = e.target.closest('[data-ma]');
  if (a) {
    e.preventDefault(); e.stopPropagation();
    const on = new Set((S.view?.achievements || []).filter(x => x.unlocked).map(x => x.id));
    on.has(a.dataset.ma) ? on.delete(a.dataset.ma) : on.add(a.dataset.ma);
    manualSave({ achievements: [...on] });
    return;
  }
  if (e.target.closest('[data-usesave]')) { e.preventDefault(); manualSave({ enabled: false, asked: true }); return; }
  if (e.target.closest('[data-wizard]')) { e.preventDefault(); openWizard(); }
}, true);
