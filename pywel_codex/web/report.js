/* Pywel Codex: "Report a mistake". A step or an item says what is wrong; it opens a filled-in form on GitHub,
   where the player reads it and sends it with their own account. Nothing leaves the app before that.
   tools/reports.py reads what arrives. */
'use strict';

const RP_KINDS = ['place', 'none', 'text', 'other'];
const RP_EN = { place: 'Wrong place on the map', none: 'No place shown', text: 'Wrong text or item', other: 'Something else' };

function reportBtn(kind, key) {
  return `<button class="btn small ghost rp-btn" data-report="${kind}:${key}" title="${t('rp_title')}">${IC.flag}<span>${t('rp_btn')}</span></button>`;
}
function reportPlace(p) { return p ? nearestNode(p, 2500)?.title || regionAt(p[0], p[2])?.title || '' : ''; }
/* what the report says by itself: internal names, which are the same in every language */
function reportAbout(kind, key) {
  const base = { v: 1, app: S.status?.version || (SITE_MODE ? 'web' : ''), lang: locale(), kind };
  if (kind === 'item') {
    const it = itemBy(key), g = it && gearPoints().find(x => x.item === it.key);
    return it && { ...base, name: it.name, title: it.title, shown: g ? g.pos.map(Math.round) : null, near: (it.at || []).map(nodeBy).find(n => n?.pos)?.title || (g ? reportPlace(g.pos) : '') };
  }
  const m = mission(key), q = m && (quest(m.quest) || questOfMission(m.key));
  if (!m) return null;
  const pos = (wantedPoint(m.key) || stepPlace(m, q)).pos;
  return { ...base, name: m.name, title: missionTitle(m) || '', quest: q?.name || '', questTitle: q?.title || '',
    shown: pos ? pos.map(Math.round) : null, from: S.view?.missionPos?.[m.key] ? 'save' : m.posFrom || '', near: reportPlace(pos) };
}
function reportURL(about, what, right, here) {
  const data = { ...about, what, ...(here ? { here } : {}) };
  const p = new URLSearchParams({
    template: 'wrong-place.yml',
    title: `[${what}] ${[about.questTitle, about.title].filter(Boolean).join(' › ')}`.slice(0, 200),
    what: RP_EN[what], right: right.slice(0, 1000), data: JSON.stringify(data),
  });
  return `${REPO_URL}/issues/new?${p}`;
}
function openReport(kind, key) {
  const a = reportAbout(kind, Number(key)); if (!a) return;
  const pl = S.view?.player, here = pl && Number.isFinite(pl.x) && Number.isFinite(pl.z) ? [pl.x, pl.y || 0, pl.z].map(Math.round) : null;
  openModal(`<button class="icon-btn close" id="rpClose" aria-label="${t('close')}">${IC.close}</button>
    <h2>${t('rp_title')}</h2>
    <p class="muted">${esc([a.questTitle, a.title].filter(Boolean).join(' › '))}</p>
    ${a.near ? `<div class="d where">${IC.pin}<span>${esc(a.near)}</span></div>` : ''}
    <fieldset class="rp-kinds"><legend>${t('rp_what')}</legend>${RP_KINDS.map((k, i) => `<label><input type="radio" name="rpk" value="${k}" ${(a.shown ? 0 : 1) === i ? 'checked' : ''}>${t('rp_' + k)}</label>`).join('')}</fieldset>
    <label class="rp-right">${t('rp_right')}<textarea id="rpText" rows="3" maxlength="1000"></textarea></label>
    ${here ? `<label class="toggle rp-here"><input type="checkbox" id="rpHere">${t('rp_here')}</label>` : ''}
    <p class="faint small">${t('rp_note')}</p>
    <div class="rp-acts"><button class="btn primary" id="rpSend">${t('rp_send')}</button><button class="btn" id="rpCopy">${t('rp_copy')}</button></div>`, 'small');
  const url = () => reportURL(a, document.querySelector('[name=rpk]:checked').value, $('#rpText').value.trim(), $('#rpHere')?.checked ? here : null);
  $('#rpClose').onclick = closeModal;
  $('#rpSend').onclick = () => { openExternal(url()); closeModal(); };
  $('#rpCopy').onclick = async () => {
    const p = new URL(url()).searchParams, text = [p.get('title'), p.get('what'), p.get('right'), p.get('data')].filter(Boolean).join('\n');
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
const NEWS = 'report';
function news() {
  if (!S.cat || !S.view || S.page === 'overlay' || !$('#modal').classList.contains('hidden') || new URLSearchParams(location.search).has('static')) return;
  if (S.status?.settings?.news === NEWS) return;
  try { if (REMOTE && !SITE_MODE && localStorage.getItem('pywel.news') === JSON.stringify(NEWS)) return; } catch { /* no storage: shown */ }
  openModal(`<div class="confirm"><h3>${t('nw_title')}</h3><p>${t('nw_text', { b: `<b>${t('rp_btn')}</b>` })}</p><p>${t('nw_note')}</p>
    <div class="wz-foot"><span class="spacer"></span><button class="btn primary" id="nwOk">${IC.check}${t('nw_ok')}</button></div></div>`, 'small');
  $('#nwOk').onclick = closeModal; $('#nwOk').focus();
  setSetting('news', NEWS).catch(() => {});
}
