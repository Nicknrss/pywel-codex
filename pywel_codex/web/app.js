/* Pywel Codex: data loading, live updates and start-up. */
'use strict';

async function loadStatus() {
  S.status = await api('/api/status');
  document.body.classList.toggle('offline', !!S.status.offline);  // the edition without internet access: app.css
  if (REMOTE && !SITE_MODE) {  // a phone keeps its own look; it cannot change the PC's settings
    for (const k of ['palette', 'theme', 'mapLayers']) { try { const v = localStorage.getItem('pywel.' + k); if (v) S.status.settings[k] = JSON.parse(v); } catch {} }
  }
  await loadLang();
  const qp = new URLSearchParams(location.search);  // ?palette=gold&mode=light previews a theme without saving it
  if (qp.get('palette')) S.status.settings.palette = qp.get('palette');
  if (qp.get('mode')) S.status.settings.theme = qp.get('mode');
  applyTheme();
}
async function loadCatalog() {
  if (!S.status?.catalog) { S.cat = null; return; }
  S.cat = await api('/api/catalog');
  sortRuins(S.cat);
  cmFix();
  try { S.guides = await api('/api/guides?locale=' + encodeURIComponent(locale())); } catch { S.guides = null; }
  await fixPins().catch(console.error);
}
async function loadMapMeta() {
  if (!S.status?.map) { S.mapMeta = null; return; }
  try { S.mapMeta = await (await fetch('map/map.json?t=' + Date.now())).json(); loadRegionsOnce(); } catch { S.mapMeta = null; }
}
async function loadView() { try { S.view = await api('/api/view'); } catch (e) { console.error(e); S.view = S.view || {}; } }

/* When the player starts following another mission in game, bring its guide up. */
function checkTracked(prev) {
  const now = S.view?.tracked;
  if (!now || (prev && prev.mission === now.mission)) return;
  if (prev === undefined) return;  // first load
  const q = quest(now.quest); if (!q) return;
  const m = mission(now.mission);
  const open = () => { location.hash = '#/quests/' + q.key; };
  if (S.status?.settings?.trackedOpen !== false && !['map', 'overlay'].includes(S.page) && $('#modal').classList.contains('hidden')) {
    open();
    toast(`${IC.target}<div><b>${t('new_tracked')}</b><span>${esc(q.title)}${m && missionTitle(m) ? ' · ' + esc(missionTitle(m)) : ''}</span></div>`);
  } else {
    toast(`${IC.target}<div><b>${t('new_tracked')}</b><span>${esc(q.title)}</span></div>`, { action: t('open_guide'), onAction: open });
  }
}

let viewTimer = null;
function scheduleView() {
  clearTimeout(viewTimer);
  viewTimer = setTimeout(async () => {
    const prev = S.view && !S.status?.loadingSave ? (S.view.tracked || null) : undefined;  // the save's first reading is not a change
    try { await loadView(); await loadStatus(); } catch { return; }
    if (S.page === 'map' && S.map) { refreshMap(); renderLive(); }
    else if (S.page === 'overlay') pageOverlay($('#main'));
    else if (!$('#modal').classList.contains('hidden')) { S.stale = true; renderLive(); }  // drawn when the window closes
    else if (isTyping()) renderLive();
    else { S.keepScroll = true; render(); }
    checkTracked(prev);
  }, 250);
}
/* The running game streams where the character is (several times a second): move the arrow
   and follow it right away; lists that depend on the position refresh at a calmer pace. */
let liveSide = 0, liveView = 0, liveAt = [0, 0];
function onLive(p) {
  const was = !!S.livePos;
  S.livePos = !!p;
  if (!p) { if (was) scheduleView(); renderLive(); return; }
  if (!S.view?.ready) return;
  S.view.player = { ...(S.view.player || {}), ...p };
  if (!was) renderLive();
  const now = Date.now();
  if (S.page === 'map' && S.map) {
    updatePlayer(S.map, S.follow, true);
    if (now - liveSide > 1500) { liveSide = now; if (S.ui.mapTab === 'near' && document.activeElement !== $('#mapQ')) renderMapSide(); }
  } else if (S.page === 'overlay' && S.map) {
    const paused = S.ovPause && Date.now() - S.ovPause < 15000;
    updatePlayer(S.map, !paused, true);
    if (now - liveSide > 1500) { liveSide = now; renderOvInfo(); }
  } else if (S.page === 'overview' && now - liveView > 5000) { liveView = now; scheduleView(); }
  else if (['quests', 'guide'].includes(S.page) && now - liveView > 4000 && Math.hypot(p.x - liveAt[0], p.z - liveAt[1]) > 20 && !isTyping() && $('#modal').classList.contains('hidden')) {
    liveView = now; liveAt = [p.x, p.z]; S.keepScroll = true; render();  // the distances on the page follow the player too
  }
}
const isTyping = () => { const a = document.activeElement; return a && (a.tagName === 'INPUT' || a.tagName === 'SELECT' || a.tagName === 'TEXTAREA'); };

/* an update installs itself, but never while the game is open */
function autoUpdate() {
  const u = S.status?.update;
  if (!u?.available || S.status.settings.autoUpdate === false || !u.frozen || !u.hasAsset || u.manual || u.installing || REMOTE || S.autoTried || S.status.gameRunning) return;
  S.autoTried = true;
  toast(`${IC.download}<div><b>${t('upd_available', { v: esc(u.latest) })}</b><span>${t('upd_auto_now')}</span></div>`, { ms: 6000 });
  api('/api/update/install', { auto: true }).then(r => { if (r?.error === 'game') S.autoTried = false; });
}
/* behind the running game the window stays still: no animation asks the graphics card for work */
function quiet() { document.body.classList.toggle('quiet', !REMOTE && !!S.status?.gameRunning && !document.hasFocus()); }
/* live position used to be on: say once why it is off, and offer it back */
function liveNotice() {
  if (REMOTE || !S.status?.liveWasOn || S.status.platform !== 'windows' || S.status.settings.livePosition || S.liveTold) return;
  S.liveTold = true;
  toast(`${IC.target}<div><b>${t('live_gone')}</b><span>${t('live_gone_d')}</span></div>`, { ms: 30000, action: t('live_on_btn'), onAction: () => setSetting('livePosition', true).then(() => { if (S.page === 'settings') render(); }) });
}

function connect() {
  const es = new EventSource('/api/events');
  es.addEventListener('progress', scheduleView);
  es.addEventListener('control', e => { try { rcDo(JSON.parse(e.data)); } catch (err) { console.error(err); } });
  es.addEventListener('settings', async () => { await loadStatus(); applyTheme(); scheduleView(); });
  es.addEventListener('live', e => { try { onLive(JSON.parse(e.data).player); } catch (err) { console.error(err); } });
  es.addEventListener('status', e => { try { S.status = { ...S.status, job: JSON.parse(e.data).job }; } catch {} renderJob(); if (!S.cat) renderBlank(); });
  es.addEventListener('gameclosed', gameClosed);
  es.addEventListener('game', e => { try { S.status.gameRunning = JSON.parse(e.data).running; } catch {} quiet(); autoUpdate(); });
  es.addEventListener('catalog', async () => { await loadStatus(); await loadCatalog(); await loadView(); render(); maybeAskManual(); news(); });
  es.addEventListener('map', async () => { await loadStatus(); await loadMapMeta(); destroyMap(); render(); });
  es.addEventListener('update', e => {
    try { S.status.update = JSON.parse(e.data); } catch {}
    autoUpdate();
    renderUpdate();
  });
  es.onerror = () => { es.close(); setTimeout(connect, 3000); };
}

/* A greeting for everyone, in the app and on the website, for as long as the website has notice.json. */
const NOTICES = { xmas: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" aria-hidden="true"><path d="M12 2.5 7.5 9h2L6 14h2.5L4.5 19h15l-4-5H18l-3.5-5h2zM12 19v3"/></svg>' };
async function notice() {
  if (S.page === 'overlay' || S.status?.offline) return;
  let id;
  try { const r = await fetch((SITE_MODE ? '' : WEB_URL) + 'notice.json', { cache: 'no-store' }); id = r.ok && (await r.json()).id; } catch { return; }
  if (!Object.hasOwn(NOTICES, id) || document.querySelector('.notice-bar')) return;
  const K = 'pywel.notice.' + id;
  try { if (localStorage.getItem(K)) return; } catch { /* no storage: shown */ }
  const bar = document.createElement('div');
  bar.className = 'notice-bar'; bar.setAttribute('role', 'status');
  bar.innerHTML = `${NOTICES[id]}<p><b data-i18n="${id}">${t(id)}</b><span data-i18n="${id}_d">${t(id + '_d')}</span></p><button class="icon-btn small" data-i18n-title="close" title="${t('close')}" aria-label="${t('close')}">${IC.close}</button>`;
  bar.querySelector('button').onclick = () => { bar.remove(); try { localStorage.setItem(K, '1'); } catch { /* until reopened */ } S.map?.invalidateSize(); };
  $('#updateBar').before(bar);
  S.map?.invalidateSize();
}

async function boot() {
  if (new URLSearchParams(location.search).has('static')) document.body.classList.add('static');  // screenshots: no entrance animations
  $('#brand').innerHTML = logoSVG('logo') + $('#brand').innerHTML;
  $('#modalClose').onclick = closeModal;
  $('#modal').addEventListener('click', e => { if (e.target.id === 'modal') closeModal(); });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') closeModal();
    if (e.key === '/' && !isTyping()) { const s = $('#qs, #mapQ, #aq, #kq'); if (s) { e.preventDefault(); s.focus(); } }
  });
  $('#modeBtn').onclick = () => { const m = themeMode() === 'light' ? 'dark' : 'light'; setSetting('theme', m); applyTheme(); if (S.page === 'settings') render(); };
  $('#paletteBtn').onclick = e => { e.stopPropagation(); togglePalettePop(); };
  $('#phoneBtn').onclick = openPhone;
  $('#overlayBtn').onclick = () => { if (window.pywebview?.api?.toggle_overlay) window.pywebview.api.toggle_overlay(); else window.open('#/overlay', 'pywel-overlay', 'width=400,height=640'); };
  rcTakeKey();
  if (REMOTE) { if (SITE_MODE) $('#phoneBtn').remove(); else $('#phoneBtn').onclick = openControl; $('#overlayBtn').remove(); }
  window.addEventListener('hashchange', () => rcSend());
  matchMedia('(prefers-color-scheme: light)').addEventListener('change', applyTheme);
  window.addEventListener('hashchange', route);
  document.getElementById('skipLink')?.addEventListener('click', e => { e.preventDefault(); $('#main').focus(); });
  await loadStatus();
  if (SITE_MODE) {  // the web version offers the PC app, newest release
    $('#paletteBtn').insertAdjacentHTML('beforebegin', `<a class="icon-btn gh-top" href="${AUTHOR_URL}" target="_blank" rel="noopener" title="GitHub · Nicknrss" aria-label="GitHub · Nicknrss">${GH_ICON}</a>`);
    $('#paletteBtn').insertAdjacentHTML('beforebegin', `<button class="btn small primary dl-top" data-cs="how" title="${t('dl_app')}">${IC.download}<span>${t('dl_app')}</span></button>`);
  }
  route();
  await Promise.all([loadCatalog(), loadMapMeta(), loadCommunity()]);
  cmFix();
  if (S.cat) await loadView();
  // opened by "take my progress to the web version": go there with the progress in the address
  if (!SITE_MODE && S.view?.ready && new URLSearchParams(location.search).has('toweb')) { location.replace(WEB_URL + '#import=' + await packProgress(progressOut())); return; }
  route();
  if (!new URLSearchParams(location.search).has('static')) notice();
  if (!(SITE_MODE && await siteIncoming())) { maybeAskManual(); news(); }
  if (new URLSearchParams(location.search).has('static') || SITE_MODE) return;  // screenshots / printing, the web version
  connect();
  setInterval(async () => { if (await loadCommunity() && !isTyping() && $('#modal').classList.contains('hidden')) { S.keepScroll = true; render(); } }, 30 * 60e3);
  // a phone that slept lost the stream: read everything again when it wakes up
  document.addEventListener('visibilitychange', () => { if (!document.hidden && REMOTE) scheduleView(); });
  quiet(); window.addEventListener('focus', quiet); window.addEventListener('blur', quiet);
  liveNotice();
  setInterval(async () => {
    if (!(S.status?.job?.running || !S.cat || !S.mapMeta)) return;
    try { await loadStatus(); } catch { return; }
    renderJob();
    if (S.status.catalog && !S.cat) { await loadCatalog(); await loadView(); await loadMapMeta(); render(); maybeAskManual(); news(); }
    else if (S.status.map && !S.mapMeta) { await loadMapMeta(); render(); }
    else if (!S.cat) renderBlank();
  }, 2000);
}
function togglePalettePop() {
  let pop = $('#palPop');
  if (pop) { pop.remove(); return; }
  pop = document.createElement('div'); pop.id = 'palPop'; pop.className = 'pal-pop';
  const cur = S.status?.settings?.palette || 'stone';
  pop.innerHTML = `<div class="eyebrow">${t('theme')}</div>${PALETTES.map(p => `<button class="${p.id === cur ? 'on' : ''}" data-pal="${p.id}"><span class="sw3">${p.sw.map(c => `<i style="background:${c}"></i>`).join('')}</span>${t('pal_' + p.id)}</button>`).join('')}
    <div class="seg full">${['dark', 'light', 'system'].map(m => `<button data-m="${m}" class="${(S.status?.settings?.theme || 'dark') === m ? 'on' : ''}">${t('mode_' + m)}</button>`).join('')}</div>`;
  document.body.appendChild(pop);
  const r = $('#paletteBtn').getBoundingClientRect();
  pop.style.top = (r.bottom + 8) + 'px'; pop.style.right = Math.max(8, innerWidth - r.right) + 'px';
  $$('[data-pal]', pop).forEach(b => b.onclick = () => { setSetting('palette', b.dataset.pal); applyTheme(); pop.remove(); if (S.page === 'settings') render(); });
  $$('[data-m]', pop).forEach(b => b.onclick = () => { setSetting('theme', b.dataset.m); applyTheme(); pop.remove(); if (S.page === 'settings') render(); });
  setTimeout(() => document.addEventListener('click', function off(e) { if (!pop.contains(e.target)) { pop.remove(); document.removeEventListener('click', off); } }), 0);
}
boot();
/*DBG*/ if (new URLSearchParams(location.search).has('debug')) { const show = m => { const d = document.createElement('pre'); d.style.cssText = 'position:fixed;left:0;bottom:0;z-index:9999;background:#300;color:#fff;font:12px monospace;padding:8px;max-width:100%;white-space:pre-wrap'; d.textContent = m; document.body.appendChild(d); }; window.addEventListener('error', e => show('ERR ' + e.message + ' @' + e.lineno + ' ' + (e.filename || ''))); window.addEventListener('unhandledrejection', e => show('REJ ' + (e.reason?.stack || e.reason))); const ce = console.error; console.error = (...a) => { show('CE ' + a.map(x => x?.stack || x).join(' ')); ce(...a); }; }
