/* Pywel Codex: manual progress for PlayStation / Xbox players (or a PC without its save).
   A short questionnaire fills in the big picture; quick marks (quest dots, the map card,
   achievement cards) fix the details. Everything is stored on the PC, so a phone on the
   local network marks the same progress. */
'use strict';

const isManual = () => !!S.view?.manual;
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
      ${w.platform === 'pc' ? `<div class="note">${t('wz_pc_note')}</div>` : ''}`;
  } else if (step === 'story') {
    body = `<h2>${t('wz_story')}</h2><p class="muted">${t('wz_story_d')}</p>
      <div class="wz-opts two"><button class="wz-opt ${w.finished ? 'on' : ''}" data-fin="1">${IC.crown}<span><b>${t('wz_story_yes')}</b><small>${t('wz_story_yes_d')}</small></span></button>
        <button class="wz-opt ${!w.finished && w.chapter ? 'on' : ''}" data-fin="0">${IC.book}<span><b>${t('wz_story_no')}</b><small>${t('wz_story_no_d')}</small></span></button></div>
      ${!w.finished ? `<div class="eyebrow" style="margin-top:14px">${t('wz_which_ch')}</div><div class="wz-chs">${MAIN_CH.map(n => { const c = S.cat.chapters.find(x => x.name === n); return c ? `<button class="chip ${w.chapter === n ? 'on' : ''}" data-ch="${n}">${esc(chapterLabel(c))}</button>` : ''; }).join('')}</div>` : ''}`;
  } else if (step === 'factions') {
    const fs = (S.view?.factions || []).filter(f => f.total);
    body = `<h2>${t('wz_factions')}</h2><p class="muted">${t('wz_factions_d')}</p>
      <div class="wz-tools"><button class="link" data-all="factions">${t('show_all')}</button><button class="link" data-none="factions">${t('wz_none')}</button></div>
      <div class="wz-list">${fs.map(f => `<label class="wz-row"><input type="checkbox" data-fac="${f.key}" ${w.factions.has(f.key) ? 'checked' : ''}><span class="grow"><b>${esc(f.title)}</b><small>${t('wz_n_quests', { n: f.total })}</small></span></label>`).join('')}</div>`;
  } else if (step === 'challenges') {
    const cs = (S.view?.challenges || []).filter(c => c.total);
    body = `<h2>${t('wz_challenges')}</h2><p class="muted">${t('wz_challenges_d')}</p>
      <div class="wz-tools"><button class="link" data-all="challenges">${t('show_all')}</button><button class="link" data-none="challenges">${t('wz_none')}</button></div>
      <div class="wz-list">${cs.map(c => `<label class="wz-row"><input type="checkbox" data-chal="${c.key}" ${w.challenges.has(c.key) ? 'checked' : ''}><span class="grow"><b>${esc(c.title)}</b><small>${esc(c.subtitle || t('wz_n_parts', { n: c.total }))}</small></span></label>`).join('')}</div>`;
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
  $$('[data-plat]', box).forEach(b => b.onclick = () => { w.platform = b.dataset.plat; renderWizard(); });
  $$('[data-fin]', box).forEach(b => b.onclick = () => { w.finished = b.dataset.fin === '1'; if (w.finished) w.chapter = 'done'; else if (w.chapter === 'done') w.chapter = null; renderWizard(); });
  $$('[data-ch]', box).forEach(b => b.onclick = () => { w.chapter = b.dataset.ch; renderWizard(); });
  $$('[data-fac]', box).forEach(c => c.onchange = () => { c.checked ? w.factions.add(+c.dataset.fac) : w.factions.delete(+c.dataset.fac); });
  $$('[data-chal]', box).forEach(c => c.onchange = () => { c.checked ? w.challenges.add(+c.dataset.chal) : w.challenges.delete(+c.dataset.chal); });
  $$('[data-ach]', box).forEach(b => b.onclick = () => { const id = b.dataset.ach; w.achievements.has(id) ? w.achievements.delete(id) : w.achievements.add(id); renderWizard(); });
  $$('[data-all]', box).forEach(b => b.onclick = () => { const k = b.dataset.all; (k === 'factions' ? (S.view.factions || []) : (S.view.challenges || [])).forEach(x => w[k].add(x.key)); renderWizard(); });
  $$('[data-none]', box).forEach(b => b.onclick = () => { w[b.dataset.none].clear(); renderWizard(); });
  const sk = $('#wzSkip'); if (sk) sk.onclick = () => { manualSave({ asked: true }); closeModal(); };
  const bk = $('#wzBack'); if (bk) bk.onclick = () => { w.step--; renderWizard(); };
  const pc = $('#wzPc'); if (pc) pc.onclick = () => { manualSave({ asked: true }); closeModal(); location.hash = '#/settings'; };
  $('#wzNext').onclick = async () => {
    if (!last) { w.step++; renderWizard(); $('#modalBody')?.scrollTo?.(0, 0); return; }
    await manualSave({ enabled: true, asked: true, platform: w.platform, chapter: w.finished ? 'done' : w.chapter,
      factions: [...w.factions], challenges: [...w.challenges], achievements: [...w.achievements] });
    closeModal();
    toast(`${IC.check}<div><b>${t('wz_saved')}</b><span>${t('wz_saved_d')}</span></div>`, { ms: 6000 });
    location.hash = '#/overview';
  };
}

/* ---------- what to do next, without a save ---------- */
function manualNext() {
  const out = [];
  for (const c of S.view?.overview?.chapters || []) {  // the next story quests, in order
    for (const k of c.quests) { const q = quest(k); if (q && q.title && !qDone(k)) out.push({ q, why: t('cat_main') }); }
    if (out.length >= 3) break;
  }
  for (const f of S.view?.factions || []) {  // factions already begun come next
    if (!f.done || f.done >= f.total) continue;
    const k = (faction(f.key)?.quests || []).find(k => quest(k)?.title && !qDone(k));
    if (k) out.push({ q: quest(k), why: f.title });
    if (out.length >= 7) break;
  }
  return out.slice(0, 7);
}

/* ---------- quick marks ---------- */
function manualQuestBtn(q) {
  if (!isManual() || !q) return '';
  const d = qDone(q.key);
  return `<button class="btn small ${d ? 'ghost' : 'primary'}" data-mq="${q.key}">${IC.check}${t(d ? 'mm_unmark' : 'mm_mark')}</button>`;
}
function manualPointBtn(it) {
  if (!isManual() || it.idx == null || !it.src) return '';
  return `<button class="btn small ${it.done ? 'ghost' : 'primary'}" data-mp="${esc(it.src)}|${it.idx}">${IC.check}${t(it.done ? 'mm_unmark' : 'mm_found')}</button>`;
}
function manualAchBtn(a) {
  if (!isManual()) return '';
  return `<button class="btn small ${a.unlocked ? 'ghost' : 'primary'}" data-ma="${esc(a.id)}">${IC.trophy}${t(a.unlocked ? 'mm_unmark' : 'mm_ach')}</button>`;
}
function manualBanner() {
  if (!isManual()) return '';
  const m = manualData();
  return `<div class="manual-bar">${IC.flag}<div class="grow"><b>${t('mm_on', { p: t('plat_' + (m.platform || 'ps5')) })}</b><span>${t('mm_on_d')}</span></div>
    <button class="btn small" data-wizard>${IC.refresh}${t('mm_redo')}</button></div>`;
}
document.addEventListener('click', e => {
  const q = e.target.closest('[data-mq]');
  if (q) { e.preventDefault(); e.stopPropagation(); const k = +q.dataset.mq; manualSave({ quests: { [k]: !qDone(k) } }); return; }
  const p = e.target.closest('[data-mp]');
  if (p) {
    e.preventDefault(); e.stopPropagation();
    const [src, idx] = p.dataset.mp.split('|'), cur = new Set(S.view?.pointsDone?.[src] || []), i = +idx;
    cur.has(i) ? cur.delete(i) : cur.add(i);
    if (S.mapSel) S.mapSel.done = cur.has(i);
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
  if (e.target.closest('[data-wizard]')) { e.preventDefault(); openWizard(); }
}, true);
