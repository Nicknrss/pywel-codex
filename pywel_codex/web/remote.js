/* Pywel Codex: this PC and the devices around it. A phone or another PC that opened the app by its address can drive the
   window of the PC (when the player allows it there), and a save can be handed from one device to another.
   The key in the address is what the PC asks for; without it a device only looks. */
'use strict';

const RC_SET = ['mapLayers', 'pins', 'hero', 'livePosition', 'theme', 'palette', 'trackedOpen'];
const rcKey = () => { try { return localStorage.getItem('pywel.key') || ''; } catch { return ''; } };
const rcCan = () => REMOTE && !SITE_MODE && !!S.status?.settings?.lanControl && !!rcKey();
const rcOn = () => { try { return rcCan() && localStorage.getItem('pywel.ctl') === '1'; } catch { return false; } };
function rcTakeKey() {
  const u = new URL(location.href), k = u.searchParams.get('key'); if (!REMOTE || SITE_MODE || !k) return;
  try { localStorage.setItem('pywel.key', k); localStorage.setItem('pywel.ctl', '1'); } catch { /* until closed */ }
  u.searchParams.delete('key'); history.replaceState(null, '', u);
}
async function rcPost(path, body) {
  const r = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Pywel-Key': rcKey() }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(r.status); return r.json();
}
/* on the device: what is opened and where the map is go to the PC */
let rcT = 0;
function rcSend(view) {
  if (!rcOn()) return;
  clearTimeout(rcT); rcT = setTimeout(() => rcPost('/api/control', { hash: location.hash || '#/overview', ...(view && S.map ? { view: [S.map.getCenter().lat, S.map.getCenter().lng, S.map.getZoom()] } : {}) }).catch(() => {}), 150);
}
/* on the PC: does what the device did */
function rcDo(c) {
  if (REMOTE || S.page === 'overlay') return;
  if (typeof c.hash === 'string' && c.hash.startsWith('#/') && !c.hash.startsWith('#/overlay') && location.hash !== c.hash) location.hash = c.hash;
  if (c.view) setTimeout(() => { if (!S.map) return; S.follow = false; $('#tFollow')?.classList.remove('on'); S.map.setView([c.view[0], c.view[1]], c.view[2]); }, 60);
}
function openControl() {
  const can = rcCan(), s = S.status?.settings || {};
  openModal(`<div class="phone"><h2>${t('rc_btn')}</h2>${can ? `
      <label class="side-now"><span class="grow">${t('rc_mirror')}</span><input type="checkbox" class="switch" id="rcM" ${rcOn() ? 'checked' : ''}></label>
      ${S.status.platform === 'windows' ? `<label class="side-now"><span class="grow">${t('live_pos')}</span><input type="checkbox" class="switch" id="rcL" ${s.livePosition ? 'checked' : ''}></label>` : ''}`
    : `<p class="muted">${t('rc_scan')}</p>`}
    ${rcKey() ? `<a class="btn" href="/api/save.save?key=${encodeURIComponent(rcKey())}" download="save.save">${IC.download}${t('ts_get')}</a>` : ''}</div>`, 'small');
  if (!can) return;
  $('#rcM').onchange = e => { localStorage.setItem('pywel.ctl', e.target.checked ? '1' : '0'); rcSend(true); };
  if ($('#rcL')) $('#rcL').onchange = e => rcPost('/api/settings', { livePosition: e.target.checked }).then(x => { S.status = { ...S.status, ...x }; }).catch(() => toast(t('rc_scan')));
}
/* on the PC: the save, for a phone or another PC nearby, and the way back */
function openTransfer() {
  const s = S.status?.settings || {}, u = s.lan && S.status?.lan?.[0], link = u && `${u}api/save.save?key=${s.lanKey}`;
  openModal(`<div class="phone"><h2>${t('ts_title')}</h2><p class="muted">${t('ts_d')}</p>
    ${link ? `<div class="qr">${qrSVG(link)}</div><div class="urls"><code>${esc(link)}</code></div>` : `<button class="btn primary" id="tsLan">${IC.phone}${t('phone_on')}</button>`}
    <hr><label>${t('ts_from')}<input class="select wide" id="tsUrl" dir="ltr" placeholder="http://192.168.0.10:47261/api/save.save?key=…"></label>
    <button class="btn" id="tsGo">${IC.save}${t('ts_go')}</button><div id="tsMsg" role="status"></div></div>`, 'small');
  const l = $('#tsLan'); if (l) l.onclick = async () => { await setSetting('lan', true); S.status = await api('/api/status'); openTransfer(); };
  $('#tsGo').onclick = async () => {
    const m = $('#tsMsg'); m.innerHTML = '<span class="spinner"></span>';
    let r; try { r = await api('/api/savefile/fetch', { url: $('#tsUrl').value.trim() }); } catch { r = {}; }
    if (r.ok) { S.status = r.status; await loadView(); m.innerHTML = `<div class="note ok">${t('sv_done')}</div>`; render(); }
    else m.innerHTML = `<div class="note warn">${t('ts_bad')}</div>`;
  };
}
