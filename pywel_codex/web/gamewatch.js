/* How the last runs of the game ended, and a report ready for GitHub when it closed by itself (gamewatch.py). */
const GW_URL = `${REPO_URL}/issues/new`;
function gwURL(what, r) {
  const make = log => `${GW_URL}?${new URLSearchParams({ template: 'game-closed.yml', title: '[game closed] ' + (r.runs.find(x => x.state === 'crash' || x.state === 'sudden')?.errors[0] || 'the game closed by itself'), what: what.slice(0, 800), log })}`;
  const l = r.text.split('\n');
  for (const log of [gwLog(r), r.text, l.slice(0, 7).join('\n')]) if (make(log).length < 7500) return make(log);
  return make(l.slice(0, 4).join('\n').slice(0, 1500));
}
const gwLog = r => r.text + (r.tail ? `\n\nLast lines of the game's log:\n${r.tail}` : '');
const gwText = (what, r) => `### What were you doing\n\n${what || '_No response_'}\n\n### Record\n\n\`\`\`text\n${gwLog(r)}\n\`\`\``;
async function openGameRuns() {
  openModal(`<h2>${t('gw_title')}</h2><p class="muted">…</p>`, 'small');
  const r = await api('/api/gameruns').catch(() => null), min = s => Math.max(1, Math.round(s / 60));
  if ($('#modal').classList.contains('hidden')) return;
  if (!r?.runs?.length) { openModal(`<h2>${t('gw_title')}</h2><p>${t('gw_none')}</p>`, 'small'); return; }
  const bad = x => x.state === 'crash' || x.state === 'sudden';
  const row = x => `<div class="gw-run ${bad(x) ? 'bad' : ''}"><div><b>${dateTime(x.start)}</b> <span class="badge ${bad(x) ? 'acc' : ''}">${t('gw_' + x.state)}</span></div>
    <small>${min(x.end - x.start)} min · ${x.app == null ? t('gw_noapp') : t('gw_app', { n: min(x.app) }) + (x.live ? ' · ' + t('gw_live', { n: min(x.live) }) : '')}</small>
    ${[...x.errors, ...x.pc].map(e => `<code dir="ltr">${esc(e)}</code>`).join('')}</div>`;
  const live = S.status?.settings?.livePosition;
  openModal(`<h2>${t('gw_title')}</h2><p class="muted">${t('gw_d')}</p><div class="gw-runs">${r.runs.slice(0, 12).map(row).join('')}</div>
    ${live ? `<p><button class="btn small" id="gwLive">${t('gw_off')}</button></p>` : ''}
    <label class="rp-right">${t('gw_what')}<textarea id="gwWhat" rows="2" maxlength="800"></textarea></label>
    <details class="gw-log"><summary>${IC.chev}${t('gw_log')}</summary><pre dir="ltr">${esc(gwLog(r))}</pre></details>
    <p class="faint small">${t('gw_note')}</p>
    <div class="rp-acts"><button class="btn primary" id="gwSend">${t('rp_send')}</button><button class="btn" id="gwCopy">${t('rp_copy')}</button></div>`, 'small');
  if ($('#gwLive')) $('#gwLive').onclick = async e => { await setSetting('livePosition', false); e.target.closest('p').remove(); if (S.page === 'settings') S.stale = true; };
  const copy = () => navigator.clipboard.writeText(gwText($('#gwWhat').value.trim(), r));
  $('#gwSend').onclick = async () => {
    const u = gwURL($('#gwWhat').value.trim(), r);
    try { await copy(); toast(t('rp_pasted'), { ms: 12000 }); } catch { /* no clipboard here */ }
    openExternal(u); closeModal();
  };
  $('#gwCopy').onclick = async () => {
    try { await copy(); toast(t('rp_copied')); }
    catch { $('.gw-log').open = true; getSelection().selectAllChildren($('.gw-log pre')); }
  };
}
function gameClosed(e) {
  let off = false; try { off = !!JSON.parse(e.data).liveOff; } catch { /* nothing more to say */ }
  if (off && S.status?.settings) S.status.settings.livePosition = false;
  if (REMOTE || S.page === 'overlay') return;
  toast(`${IC.flag}<div><b>${t('gw_told')}</b><span>${off ? t('gw_live_off') + ' ' : ''}${t('gw_told_d')}</span></div>`, { ms: 60000, action: t('gw_btn'), onAction: openGameRuns });
}
