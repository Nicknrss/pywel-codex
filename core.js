/* Pywel Codex: shared state, helpers, theme, shell and routing. Plain JS, no build step. */
'use strict';

const S = { status: null, view: null, cat: null, guides: null, mapMeta: null, page: 'overview', arg: null, ui: {}, maps: [], follow: true };
const DONE = 5;
const SITE_MODE = !!window.PYWEL_SITE;  // the web version (phones, consoles): no PC app behind it
const WEB_URL = 'https://nicknrss.github.io/pywel-codex/';
const AUTHOR_URL = 'https://github.com/Nicknrss';
/* the PC app, always the newest release: each release also carries the files under these fixed names */
const DL_BASE = 'https://github.com/Nicknrss/pywel-codex/releases/latest';
const DL = { win: DL_BASE + '/download/PywelCodex-Setup.exe', linux: DL_BASE + '/download/PywelCodex-linux-x86_64.tar.gz',
  mac: DL_BASE + '/download/PywelCodex-macOS-AppleSilicon.dmg', macIntel: DL_BASE + '/download/PywelCodex-macOS-Intel.dmg', page: DL_BASE };
function downloadTarget() {
  const ua = navigator.userAgent || '';
  if (/Windows/i.test(ua)) return { href: DL.win, os: 'win' };
  if (/Linux/i.test(ua) && !/Android/i.test(ua)) return { href: DL.linux, os: 'linux' };
  if (/Macintosh/i.test(ua) && !(navigator.maxTouchPoints > 1)) return { href: DL.mac, os: 'mac' };  // an iPad says it is a Mac
  return { href: DL.page, os: /Android|iPhone|iPad|Mobile/i.test(ua) ? 'phone' : 'other' };
}
/* the author's signature: the footer of the main pages */
const GH_ICON = '<svg viewBox="0 0 24 24" class="gh"><path fill="currentColor" stroke="none" d="M12 2a10 10 0 0 0-3.16 19.49c.5.09.68-.22.68-.48v-1.7c-2.78.6-3.37-1.34-3.37-1.34-.45-1.16-1.11-1.47-1.11-1.47-.91-.62.07-.6.07-.6 1 .07 1.53 1.03 1.53 1.03.9 1.52 2.34 1.08 2.91.83.09-.65.35-1.09.63-1.34-2.22-.25-4.55-1.11-4.55-4.94 0-1.09.39-1.98 1.03-2.68-.1-.25-.45-1.27.1-2.65 0 0 .84-.27 2.75 1.02a9.6 9.6 0 0 1 5 0c1.91-1.29 2.75-1.02 2.75-1.02.55 1.38.2 2.4.1 2.65.64.7 1.03 1.59 1.03 2.68 0 3.84-2.34 4.69-4.57 4.93.36.31.68.92.68 1.85v2.75c0 .27.18.58.69.48A10 10 0 0 0 12 2z"/></svg>';
const REPO_URL = AUTHOR_URL + '/pywel-codex';
const signHTML = () => {
  const ext = (href, label) => `<a href="${href}" target="_blank" rel="noopener" data-ext>${label}</a>`;
  const nav = [['overview', 'overview'], ['map', 'map'], ['guide', 'guide'], ['items', 'items'], ['achievements', 'achievements'], ['settings', 'settings']];
  return `<footer class="app-sign"><div class="fs-in">
    <div class="fs-id"><span class="logo-mini">${logoSVG('logo sm')}</span><div><b>Pywel Codex</b><p>${t('foot_what')}</p></div></div>
    <nav aria-label="${t('foot_go')}"><b>${t('foot_go')}</b>${nav.map(([p, k]) => `<a href="#/${p}">${t('nav_' + k)}</a>`).join('')}</nav>
    <div class="fs-proj"><b>${t('foot_proj')}</b>${ext(REPO_URL, t('foot_code'))}${ext(REPO_URL, t('nw_star'))}${ext(REPO_URL + '/issues', t('foot_bug'))}${SITE_MODE ? ext(DL.page, t('foot_app')) : ext(WEB_URL, t('foot_site'))}</div>
    <div class="fs-end"><span>${esc([S.status?.version && t('version') + ' ' + S.status.version].filter(Boolean).join(''))}</span><span>${t('foot_legal')}</span>${ext(AUTHOR_URL, `${GH_ICON}made by Nicknrss`)}</div>
  </div></footer>`;
};
const REMOTE = SITE_MODE || !['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname);
const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => Array.from(el.querySelectorAll(sel));
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
/* the start of a text, ending at a word */
const short = (x, n) => { x = String(x ?? '').split('\n')[0]; if (x.length <= n) return x; const c = x.slice(0, n), i = c.lastIndexOf(' '); return (i > n / 2 ? c.slice(0, i) : c).replace(/[\s.,;:]+$/, '') + '…'; };
const nl = s => esc(s).replace(/\n/g, '<br>');

function locale() { return S.status?.settings?.locale || 'pt-BR'; }
/* pt-BR and en come with the app (i18n.js); the other languages are one file each, read when chosen */
const LANG_BUILD = new URL(document.currentScript?.src || location.href).search;
const langFiles = {};
function loadLang(l = locale()) {
  if (I18N[l] || !(window.LOCALES || []).some(([k]) => k === l)) return Promise.resolve();
  return langFiles[l] ||= new Promise(done => {
    const s = document.createElement('script');
    s.src = `lang/${l}.js${LANG_BUILD}`;
    s.onload = done; s.onerror = () => { delete langFiles[l]; s.remove(); done(); };  // no file: English
    document.head.appendChild(s);
  });
}
const RTL = l => /^(ar|he|fa|ur)\b/.test(l);
function dict() { const l = locale(); return I18N[l] || (l.startsWith('pt') ? I18N['pt-BR'] : I18N.en); }
function t(key, vars) {
  let s = dict()[key] ?? I18N.en[key] ?? key;
  if (vars) for (const k in vars) s = s.replaceAll('{' + k + '}', vars[k]);
  return s;
}
const fmtN = n => Number(n || 0).toLocaleString(locale());
const pct = (d, tot) => tot ? Math.round(d / tot * 1000) / 10 : 0;
const pctI = (d, tot) => tot ? Math.floor(d / tot * 100) : 0;

function relTime(sec) {
  if (!sec) return '—';
  const rtf = new Intl.RelativeTimeFormat(locale(), { numeric: 'auto' });
  let v = sec - Date.now() / 1000;
  for (const [unit, size] of [['second', 60], ['minute', 60], ['hour', 24], ['day', 30], ['month', 12], ['year', Infinity]]) {
    if (Math.abs(v) < size) return rtf.format(Math.round(v), unit);
    v /= size;
  }
  return '—';
}
function duration(min) {
  const h = Math.floor(min / 60), m = Math.round(min % 60);
  const f = (n, unit) => new Intl.NumberFormat(locale(), { style: 'unit', unit, unitDisplay: 'narrow' }).format(n);
  return h > 0 ? `${f(h, 'hour')} ${m ? f(m, 'minute') : ''}`.trim() : f(m, 'minute');
}
const dateTime = sec => new Date(sec * 1000).toLocaleString(locale(), { dateStyle: 'medium', timeStyle: 'short' });
function distLabel(d) { return d == null ? '' : d >= 1000 ? `${(d / 1000).toLocaleString(locale(), { maximumFractionDigits: 1 })} km` : `${fmtN(d)} m`; }

async function api(path, body) {
  if (!body) {  // reading is safe to repeat: a busy PC can refuse a request, and the first ones build the page
    for (let i = 0; i < 5; i++) {
      try { const r = await fetch(path); if (r.ok) return await r.json(); if (r.status < 500) throw Object.assign(new Error(r.status + ' ' + path), { final: true }); }
      catch (e) { if (e.final) throw e; }
      await new Promise(done => setTimeout(done, 300 * 2 ** i));
    }
  }
  const r = await fetch(path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
  if (!r.ok) throw new Error(r.status + ' ' + path);
  return r.json();
}

/* ---------------- icons ---------------- */
const IC = {
  star: '<svg viewBox="0 0 24 24"><path d="M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.8L12 16.8l-5.2 2.8 1-5.8-4.3-4.1 5.9-.8z"/></svg>',
  overview: '<svg viewBox="0 0 24 24"><path d="M3 11.5 12 4l9 7.5"/><path d="M5.5 9.5V20h13V9.5"/><path d="M10 20v-5h4v5"/></svg>',
  map: '<svg viewBox="0 0 24 24"><path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2z"/><path d="M9 4v14M15 6v14"/></svg>',
  guide: '<svg viewBox="0 0 24 24"><path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2V5z"/><path d="M4 19a2 2 0 0 1 2-2h13v4H6a2 2 0 0 1-2-2zM9 8l2 2 4-4"/></svg>',
  community: '<svg viewBox="0 0 24 24"><path d="M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM3 19c0-3 2.7-5 6-5s6 2 6 5M16 5.5a3 3 0 0 1 0 5.5M17.5 14.5c2 .6 3.5 2.2 3.5 4.5"/></svg>',
  quests: '<svg viewBox="0 0 24 24"><path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4M9 11h7M9 15h7M9 19h4"/></svg>',
  achievements: '<svg viewBox="0 0 24 24"><path d="M8 4h8v5a4 4 0 0 1-8 0V4z"/><path d="M8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13v4M8 21h8M9 17h6"/></svg>',
  items: '<svg viewBox="0 0 24 24"><path d="M14.5 3.5l6 6-9 9-6-6z"/><path d="M5.5 12.5 3 21l8.5-2.5M16 8l-6 6"/></svg>',
  person: '<svg viewBox="0 0 24 24"><circle cx="12" cy="8" r="4"/><path d="M4 21c.6-4.600 3.600-7 8-7s7.400 2.400 8 7"/></svg>',
  collection: '<svg viewBox="0 0 24 24"><path d="M12 3 3 8l9 5 9-5-9-5z"/><path d="m3 13 9 5 9-5M3 17l9 5 9-5"/></svg>',
  settings: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg>',
  chev: '<svg class="chev" viewBox="0 0 24 24"><path d="m9 6 6 6-6 6"/></svg>',
  back: '<svg class="ic-back" viewBox="0 0 24 24"><path d="m15 6-6 6 6 6"/></svg>',
  pin: '<svg viewBox="0 0 24 24"><path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/></svg>',
  target: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/></svg>',
  refresh: '<svg viewBox="0 0 24 24"><path d="M21 12a9 9 0 1 1-2.6-6.4L21 8"/><path d="M21 3v5h-5"/></svg>',
  phone: '<svg viewBox="0 0 24 24"><rect x="7" y="2.5" width="10" height="19" rx="2.2"/><path d="M11 18.5h2"/></svg>',
  overlay: '<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="14" rx="2"/><rect x="12" y="10" width="7" height="6" rx="1"/></svg>',
  moon: '<svg viewBox="0 0 24 24"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>',
  sun: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
  palette: '<svg viewBox="0 0 24 24"><path d="M12 3a9 9 0 0 0 0 18c1.4 0 2-1 2-2 0-1.5-1.2-1.6-1.2-3 0-1 .8-1.8 1.8-1.8H17a4 4 0 0 0 4-4C21 6.4 17 3 12 3z"/><circle cx="7.5" cy="11" r="1.2"/><circle cx="10" cy="7" r="1.2"/><circle cx="15" cy="7" r="1.2"/></svg>',
  search: '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/></svg>',
  close: '<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  check: '<svg viewBox="0 0 24 24"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg>',
  lock: '<svg viewBox="0 0 24 24"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>',
  clock: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
  save: '<svg viewBox="0 0 24 24"><path d="M5 3h11l3 3v15H5z"/><path d="M8 3v5h7V3M8 21v-7h8v7"/></svg>',
  trophy: '<svg viewBox="0 0 24 24"><path d="M8 4h8v5a4 4 0 0 1-8 0V4z"/><path d="M8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13v4M8 21h8M9 17h6"/></svg>',
  book: '<svg viewBox="0 0 24 24"><path d="M4 4.5A1.5 1.5 0 0 1 5.5 3H20v15H5.5A1.5 1.5 0 0 0 4 19.5z"/><path d="M4 19.5A1.5 1.5 0 0 0 5.5 21H20v-3"/></svg>',
  flag: '<svg viewBox="0 0 24 24"><path d="M6 21V4M6 4h11l-3 4 3 4H6"/></svg>',
  crown: '<svg viewBox="0 0 24 24"><path d="M3 8l4 4 5-7 5 7 4-4-2 11H5z"/></svg>',
  shield: '<svg viewBox="0 0 24 24"><path d="M12 3 4 6v6c0 4.6 3.4 8.4 8 9 4.6-.6 8-4.4 8-9V6z"/></svg>',
  compass: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/></svg>',
  spark: '<svg viewBox="0 0 24 24"><path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6"/></svg>',
  download: '<svg viewBox="0 0 24 24"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>',
  layers: '<svg viewBox="0 0 24 24"><path d="M12 3 3 8l9 5 9-5-9-5z"/><path d="m3 13 9 5 9-5"/></svg>',
  play: '<svg viewBox="0 0 24 24"><path d="M7 4.5v15l12-7.5z"/></svg>',
  eye: '<svg viewBox="0 0 24 24"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>',
  linkOut: '<svg viewBox="0 0 24 24"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>',
};
const PAGES = ['overview', 'map', 'guide', 'search', 'items', 'quests', 'achievements', 'collection', 'community', 'settings'];
const NAV_PAGES = ['overview', 'map', 'guide', 'items', 'achievements', 'community', 'search', 'settings'];  // quests and the journal live inside the guide
const navOf = p => (p === 'quests' || p === 'collection') ? 'guide' : p;

/* The emblem: a compass seal (gold ring, crimson rose). Colours follow the theme. */
function logoSVG(cls = 'logo') {
  return `<svg class="${cls}" viewBox="0 0 64 64" aria-hidden="true">
    <circle cx="32" cy="32" r="29" fill="var(--logo-bg)" stroke="var(--gold)" stroke-width="2.5"/>
    <circle cx="32" cy="32" r="23.5" fill="none" stroke="var(--gold)" stroke-width="1" stroke-dasharray="1.6 3.2" opacity=".8"/>
    <path d="M32 6 36.2 27.8 58 32 36.2 36.2 32 58 27.8 36.2 6 32 27.8 27.8z" fill="var(--logo-rose)"/>
    <path d="M32 6 36.2 27.8 32 32zM58 32 36.2 36.2 32 32zM32 58 27.8 36.2 32 32zM6 32 27.8 27.8 32 32z" fill="#000" opacity=".28"/>
    <path d="M32 15 34 30 49 32 34 34 32 49 30 34 15 32 30 30z" fill="var(--gold)" opacity=".9" transform="rotate(45 32 32)"/>
    <circle cx="32" cy="32" r="4.2" fill="var(--logo-bg)" stroke="var(--gold)" stroke-width="2"/></svg>`;
}

/* ---------------- themes: palettes × dark/light ---------------- */
const PALETTES = [
  { id: 'stone', sw: ['#1c1d1a', '#ecbe72', '#c47b3c'] },
  { id: 'graphite', sw: ['#1b1b1b', '#d9534a', '#c8a45a'] },
  { id: 'gold', sw: ['#0e0c09', '#d4a64a', '#8c2f22'] },
  { id: 'forest', sw: ['#0d1510', '#7cc16a', '#d2b46a'] },
  { id: 'crimson', sw: ['#160d0c', '#e0563c', '#e3b25b'] },
  { id: 'ocean', sw: ['#09131a', '#3cb9c6', '#e2c37a'] },
  { id: 'abyss', sw: ['#0d0a17', '#9b7cf0', '#3fd0c8'] },
  { id: 'pailune', sw: ['#0b1016', '#8fb8e8', '#d6c08a'] },
  { id: 'sunset', sw: ['#140e09', '#f0954a', '#6b3fa0'] },
  { id: 'rose', sw: ['#140b10', '#e06c95', '#e3bf7a'] },
  { id: 'parchment', sw: ['#15110c', '#c79a55', '#8c5a2a'] },
];
function themeMode() {
  const m = S.status?.settings?.theme || 'dark';
  if (m === 'system') return matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
  return m === 'light' ? 'light' : 'dark';
}
function applyTheme() {
  const b = document.body;
  b.dataset.palette = S.status?.settings?.palette || 'stone';
  setScene();
  b.dataset.mode = themeMode();
  const mb = $('#modeBtn'); if (mb) mb.innerHTML = themeMode() === 'light' ? IC.sun : IC.moon;
}
function setSetting(k, v) {
  if (S.status?.settings) S.status.settings[k] = v;
  if (REMOTE && !SITE_MODE && RC_SET.includes(k) && rcOn()) return rcPost('/api/settings', { [k]: v }).then(x => { S.status = { ...S.status, ...x }; return x; }).catch(() => S.status);
  if (REMOTE) { try { localStorage.setItem('pywel.' + k, JSON.stringify(v)); } catch {} return Promise.resolve(S.status); }
  return api('/api/settings', { [k]: v }).then(async x => { S.status = { ...S.status, ...x }; if (k === 'locale') await loadLang(); return x; });
}

/* ---------------- model helpers ---------------- */
const qState = k => S.view?.quests?.[k];
const mState = k => S.view?.missions?.[k];
const qDone = k => qState(k) === DONE;
function qStatus(k) { const s = qState(k); return s === DONE ? 'done' : s != null ? 'active' : 'locked'; }
const quest = k => S.cat?.quests?.[k];
const mission = k => S.cat?.missions?.[k];
function chapterLabel(c) {
  if (!c) return '';
  if (c.title) return c.title;
  const m = /^Chapter_(\d+)$/.exec(c.name);
  if (m) return t('chapter') + ' ' + m[1];
  return { Prologue: t('prologue'), Epilogue: t('epilogue') }[c.name] || '';
}
const chapterName = g => chapterLabel(S.cat?.chapters?.find(c => c.key === g));
const faction = k => S.cat?.factions?.find(f => f.key === k);
function questCategory(q) {
  if (q.name.startsWith('Challenge_') || q.name.startsWith('Contents_MiniGame_')) return 'challenge';
  if (q.dlc) return 'dlc';
  if (q.group >= 1000 && q.group <= 1013) return 'main';
  if (q.faction) return 'faction';
  return 'other';
}
const missionDone = (mk, questDone) => questDone || mState(mk) === DONE;
function missionTitle(m) {
  if (!m) return '';
  if (m.title) return m.title;
  const s = (m.steps || []).map(mission).find(x => x?.title);
  return s?.title || '';
}
const placeholder = s => /^[.?…\s]+$/.test(s || '') && !!s;  // steps the game titles "." or "???": placeholders, not steps
const questMissions = q => (q.missions || []).map(mission).filter(m => m && !m.spare && !placeholder(m.title) && (m.title || m.steps?.some(s => mission(s)?.title)));
function questProgress(q) {
  const ms = questMissions(q).filter(m => !m.endless);
  if (!ms.length) return [qDone(q.key) ? 1 : 0, 1];
  if (qDone(q.key)) return [ms.length, ms.length];
  return [ms.filter(m => mState(m.key) === DONE).length, ms.length];
}
function topMission(mk) { let m = mission(mk), n = 0; while (m?.parent && mission(m.parent) && n++ < 10) m = mission(m.parent); return m; }
function questPos(q) {
  if (!q) return null;
  const tr = S.view?.tracked;
  if (tr && tr.quest === q.key && tr.pos) return tr.pos;
  for (const m of questMissions(q)) { if (!missionDone(m.key, qDone(q.key))) { const p = S.view?.missionPos?.[m.key] || m.pos; if (p) return p; } }
  return q.pos || null;
}
function distTo(pos) {
  const p = S.view?.player; if (!p || !pos) return null;
  return Math.round(Math.hypot(pos[0] - p.x, pos[2] - p.z));
}
function trackedQuest() { const tr = S.view?.tracked; return tr ? quest(tr.quest) : null; }
function statusBadge(k) {
  const s = qStatus(k);
  return `<span class="badge ${s === 'done' ? 'ok' : s === 'active' ? 'warn' : ''}">${t('st_' + s)}</span>`;
}
function checkFor(d, tot) { return `<span class="check ${d >= tot && tot ? 'on' : d > 0 ? 'half' : ''}"></span>`; }
function bar(d, tot, cls = '') { const p = pct(d, tot); return `<div class="progress ${p >= 100 ? 'done' : cls}"><i style="width:${Math.min(100, p)}%"></i></div>`; }
function ring(p, size = 120, stroke = 10) {
  const r = (size - stroke) / 2, C = 2 * Math.PI * r;
  return `<svg class="ring-svg" viewBox="0 0 ${size} ${size}" width="${size}" height="${size}"><circle class="ring-bg" cx="${size / 2}" cy="${size / 2}" r="${r}" stroke-width="${stroke}"/><circle class="ring-fg" cx="${size / 2}" cy="${size / 2}" r="${r}" stroke-width="${stroke}" stroke-dasharray="${C}" stroke-dashoffset="${C * (1 - Math.min(100, p) / 100)}" transform="rotate(-90 ${size / 2} ${size / 2})"/></svg>`;
}
function whereText() {
  const p = S.view?.player; if (!p) return '';
  const reg = typeof regionAt === 'function' ? regionAt(p.x, p.z) : null;
  const n = S.view?.nearby?.nodes?.[0];
  const near = n ? (n.dist > 80 ? t('near_place', { p: n.title }) : n.title) : '';
  return [near, reg?.chain?.slice(-2).reverse().join(' · ')].filter(Boolean).join(' — ') || `${Math.round(p.x)}, ${Math.round(p.z)}`;
}

/* ---------------- toast ---------------- */
function toast(html, opts = {}) {
  const el = document.createElement('div');
  el.className = 'toast';
  el.innerHTML = `<div class="toast-body">${html}</div>${opts.action ? `<button class="btn small primary">${esc(opts.action)}</button>` : ''}<button class="icon-btn small" aria-label="${t('close')}">${IC.close}</button>`;
  $('#toasts').appendChild(el);
  const close = () => { el.classList.add('out'); setTimeout(() => el.remove(), 250); };
  el.querySelector('.icon-btn').onclick = close;
  if (opts.action) el.querySelector('.btn').onclick = () => { opts.onAction?.(); close(); };
  setTimeout(close, opts.ms || 9000);
}

/* ---------------- modal ---------------- */
function openModal(html, cls = '') {
  $('#modalBody').innerHTML = html;
  $('#modal .modal').className = 'modal ' + cls;
  $('#modal').classList.remove('hidden');
}
function closeModal() {
  $('#modal').classList.add('hidden'); destroyMinis($('#modalBody'));
  if (S.stale) { S.stale = false; if (S.page !== 'map' && S.page !== 'overlay') { S.keepScroll = true; render(); } }
}

/* the steps of the game reading are written in Portuguese by the server: other languages get the general line */
const jobStep = j => (j?.step && locale().startsWith('pt') ? j.step : t('building'));

/* ---------------- shell ---------------- */
/* tightens the top bar only as much as this language and this window need */
function fitTop() {
  const b = $('.topbar'); if (!b) return;
  b.classList.remove('tight', 'tighter');
  if (innerWidth <= 900) return;  // a phone has the tabs in a row of their own
  for (const c of ['tight', 'tighter']) if (b.scrollWidth > b.clientWidth + 1) b.classList.add(c);
}
let fitWait = 0;
addEventListener('resize', () => { cancelAnimationFrame(fitWait); fitWait = requestAnimationFrame(fitTop); });
document.fonts?.ready.then(fitTop);
function renderNav() {
  $('#nav').innerHTML = NAV_PAGES.filter(p => !(REMOTE && !SITE_MODE && p === 'settings')).map(p => {
    const on = navOf(S.page) === p;
    return `<a class="nav-item ${on ? 'active' : ''}" href="#/${p}" title="${t('nav_' + p)}" ${on ? 'aria-current="page"' : ''}>${IC[p] || ''}<span class="nav-label">${t('nav_' + p)}</span></a>`;
  }).join('');
  document.body.dataset.page = S.page || 'overview';
  fitTop();
  const nav = $('#nav'), cur = nav.querySelector('.active');  // phones: keep the open tab in sight
  if (cur && nav.scrollWidth > nav.clientWidth) nav.scrollLeft = cur.offsetLeft - (nav.clientWidth - cur.offsetWidth) / 2;
  document.documentElement.lang = locale(); document.documentElement.dir = RTL(locale()) ? 'rtl' : 'ltr';
  const sk = document.getElementById('skipLink'); if (sk) sk.textContent = t('skip_main');
  $$('[data-i18n]').forEach(e => e.textContent = t(e.dataset.i18n));
  $$('[data-i18n-title]').forEach(e => { e.title = t(e.dataset.i18nTitle); e.setAttribute('aria-label', e.title); });
}
function renderLive() {
  const el = $('#live'), sl = S.status?.slot;
  el.classList.toggle('on', !!(sl && S.view?.player));
  $('#liveText').textContent = S.livePos ? t('live_game') : sl ? t('live_on') : t('live_off');
  el.classList.toggle('game', !!S.livePos);
  el.title = sl ? `${t('slot')} ${sl.slot} · ${t('updated')} ${relTime(sl.mtime)}` : t('no_save');
  const tq = trackedQuest(), tp = $('#trackPill');
  if (tq && S.page !== 'overlay') {
    const m = mission(S.view.tracked.mission);
    tp.classList.remove('hidden');
    tp.innerHTML = `${IC.target}<span><small>${t('tracking')}</small><b>${esc(tq.title)}</b>${m && missionTitle(m) && missionTitle(m) !== tq.title ? `<em>${esc(missionTitle(m))}</em>` : ''}</span>`;
    tp.onclick = () => { location.hash = '#/quests/' + tq.key; };
  } else tp.classList.add('hidden');
  fitTop();
}
const jobError = e => ({ 'game-not-found': t('no_game'), 'site-version': t('site_version'), offline: t('xb_e_net') })[e] || e;
function renderJob() {
  const j = S.status?.job, on = j && j.running;
  const wait = on && j.waiting; $('#job').classList.toggle('waiting', !!wait);
  if (wait) { $('#job').classList.remove('hidden'); $('#jobText').innerHTML = `${t('wait_game')} ${REMOTE ? '' : `<button class="link-btn" data-readnow>${t('wait_now')}</button>`}`; $('#jobBar').style.width = '0'; return; }
  $('#job').classList.toggle('hidden', !on && !j?.error);
  if (on) {
    const mapping = /^(Mapa|Map)\b/.test(j.step || '');  // drawing the map: say it takes a while
    $('#jobText').textContent = jobStep(j) + (mapping ? ' — ' + t(S.mapMeta ? 'map_wait_old' : 'map_wait_new') : '');
    $('#jobBar').style.width = Math.round((j.pct || 0) * 100) + '%';
  }
  else if (j?.error) { $('#jobText').textContent = jobError(j.error); $('#jobBar').style.width = '0'; }
}
function renderUpdate() {
  const u = S.status?.update, el = $('#updateBar');
  const show = u && u.available && !REMOTE && S.status?.settings?.skipVersion !== u.latest && !S.ui.updDismissed;
  el.classList.toggle('hidden', !show);
  if (!show) return;
  const inst = u.installing;
  el.innerHTML = `${IC.download}<span><b>${t('upd_available', { v: esc(u.latest) })}</b> ${inst ? t('upd_installing', { p: Math.round((u.progress || 0) * 100) }) : t('upd_text')}</span>
    <span class="spacer"></span>${inst ? '<div class="spinner"></div>' : `<button class="btn small primary" id="updGo">${u.frozen && u.hasAsset && !u.manual ? t('upd_install') : t('upd_open')}</button>
    <button class="btn small ghost" id="updLater">${t('later')}</button>`}`;
  const go = $('#updGo');
  if (go) go.onclick = () => {
    if (u.frozen && u.hasAsset && !u.manual) api('/api/update/install', {}).then(r => { if (!r.ok && r.url) openExternal(r.url); });
    else openExternal(u.url);
  };
  const later = $('#updLater'); if (later) later.onclick = () => { S.ui.updDismissed = true; renderUpdate(); };
}
function openExternal(url) {
  if (window.pywebview?.api?.open_external) window.pywebview.api.open_external(url);
  else window.open(url, '_blank', 'noopener');
}

/* ---------------- routing ---------------- */
/* where you have been in the app: going back returns to the same scroll position */
/* the guide scrolls inside its own panel, every other page in #main */
function scroller() { return $('#main .guide-body:not(.qbody)') || $('#main'); }
function trackHistory() {
  const h = location.hash || '#/overview', main = scroller();
  S.hist = S.hist || [];
  const top = S.hist[S.hist.length - 1];
  if (top && top.hash === h) return null;
  if (top) top.scroll = main.scrollTop;
  if (S.hist.length > 1 && S.hist[S.hist.length - 2].hash === h) { S.hist.pop(); return S.hist[S.hist.length - 1].scroll || 0; }
  S.hist.push({ hash: h, scroll: 0 });
  if (S.hist.length > 80) S.hist.shift();
  return 0;
}
function route() {
  const restore = trackHistory();
  const h = location.hash.replace(/^#\/?/, '');
  const [page, ...rest] = h.split('/');
  const prev = S.page;
  if (page === 'overlay') { document.body.classList.add('overlay'); S.page = 'overlay'; S.arg = null; }
  else { S.page = PAGES.includes(page) ? page : 'overview'; S.arg = rest.length ? rest.map(decodeURIComponent) : null; }
  if (REMOTE && !SITE_MODE && S.page === 'settings') S.page = 'overview';
  if (S.page !== 'map' && S.placing) startMark(false);  // left without marking: the map does not wait for a point for ever
  if (restore === null) { if (prev !== S.page) $('#main').scrollTop = 0; render(); return; }
  $('#main').scrollTop = 0;
  render();
  if (restore) { const m = scroller(); m.scrollTop = restore; requestAnimationFrame(() => { scroller().scrollTop = restore; }); }
}
/* the scene behind the menus, dimmed: the game's artwork on Home, a picture of the realm elsewhere */
function setScene() {
  const sc = $('#scene'), i = sc?.firstElementChild; if (!i) return;
  const home = S.page === 'overview' || !S.page, k = S.arg?.[1] === 'k' && S.arg[2];
  const real = !home && S.cat && S.view ? (() => { const r = factionCards(); const x = r.find(y => y.k === k) || r.find(y => y.k === 'hernand') || r[0]; return x && kdImg(x.cards); })() : null;
  const url = home ? (S.status?.art?.hero ? artUrl('hero') : '') : real ? imgUrl(real) : '';
  if (i.dataset.url !== url) { i.dataset.url = url; i.style.backgroundImage = url ? `url('${url}')` : ''; }
  i.classList.toggle('far', !home); sc.classList.toggle('on', !!url);
}
/* the same page drawn again (a new save, a mark): every panel stays where it was scrolled, every fold as it was */
const PANELS = ['.guide-body', '#qdetail', '#qlist', '.qg-side', '.qg-main'];
function keepPlace(main) {
  const tops = [[null, main.scrollTop], ...PANELS.map(s => [s, main.querySelector(s)?.scrollTop])];
  const name = (d, i) => d.dataset.id || i + '|' + (d.querySelector('summary b')?.textContent || d.querySelector('summary')?.textContent || '').slice(0, 60);
  const folds = new Map([...main.querySelectorAll('details')].map((d, i) => [name(d, i), d.open])), hash = location.hash;
  return () => {
    if (location.hash !== hash) return;
    main.querySelectorAll('details').forEach((d, i) => { const o = folds.get(name(d, i)); if (o != null && o !== d.open) d.open = o; });
    for (const [s, y] of tops) { const el = s ? main.querySelector(s) : main; if (el && y) el.scrollTop = y; }
  };
}
function render() {
  window.PYWEL_BOOTED = true;  // index.html and window.py start over when this never comes
  renderNav(); renderLive(); renderJob(); renderUpdate();
  const main = $('#main');
  main.classList.toggle('full', S.page === 'map' || S.page === 'overlay');
  if (S.page !== 'map' && S.page !== 'overlay') destroyMap();
  destroyMinis(main);
  const loading = (S.status?.catalog && !S.cat) || (S.cat && !S.view && S.page !== 'settings');
  if (loading) { main.innerHTML = `<div class="loading">${logoSVG('logo xl spin')}<p>${t(SITE_MODE ? 'loading_site' : 'loading')}</p><p class="sig">made by <b>Nicknrss</b></p></div>`; return; }
  if (!S.cat) { S.blankSig = blankSig(); main.innerHTML = firstRun(); const ng = $('#ngBtn'); if (ng) ng.onclick = () => useSite(true); if (S.page === 'settings' && S.status) pageSettings(main); return; }
  const fn = { overview: pageOverview, map: pageMap, guide: pageGuide, quests: pageQuests, achievements: pageAchievements, collection: pageCollection, search: pageSearch, items: pageItems, community: pageCommunity, settings: pageSettings, overlay: pageOverlay }[S.page];
  const keep = S.keepScroll ? keepPlace(main) : null;
  try { fn(main); } catch (e) { console.error(e); main.innerHTML = `<div class="page"><div class="empty"><h2>⚠</h2><p>${esc(e.message)}</p></div></div>`; }
  if (!['map', 'quests', 'overlay'].includes(S.page)) {
    const pg = main.querySelector(':scope > .page, .guide-body.page:not(.qbody)'); if (pg) pg.insertAdjacentHTML('beforeend', signHTML());
  }
  main.querySelectorAll('[data-ext]').forEach(a => { a.onclick = e => { e.preventDefault(); openExternal(a.href); }; });
  setScene();
  if (keep) keep();
  S.keepScroll = false;
}
/* with no game data yet: drawn again only when something other than the percentage changes, never under someone typing */
const blankSig = () => { const j = S.status?.job || {}; return JSON.stringify([j.running, j.waiting, j.error, S.page, S.status?.game?.found, S.status?.settings?.siteData]); };
function renderBlank() {
  if (S.blankSig !== blankSig()) { if (!isTyping()) render(); return; }
  const bar = $('.first-bar i'), step = $('#firstStep'), j = S.status?.job;
  if (bar) bar.style.width = Math.round((j?.pct || 0) * 100) + '%';
  if (step) step.textContent = j?.running && !j.waiting ? jobStep(j) : '';
}
document.addEventListener('click', async e => {
  if (!e.target.closest?.('[data-readnow]')) return;
  S.status = await api('/api/rebuild', { now: true }); renderJob(); if (!S.cat) render();
});
function firstRun() {
  const st = S.status, err = st?.job?.error;
  return `<div class="page narrow"><div class="empty first">${logoSVG('logo xl')}
    <h2>${err === 'game-not-found' ? 'Pywel Codex' : err ? t('first_err') : t('first_title')}</h2><p>${err ? esc(jobError(err)) : t(S.status?.settings?.siteData && !st?.game?.found ? 'ng_d' : 'first_text')}</p>
    ${!err && st?.job?.waiting ? `<div class="note first-wait"><span>${t('wait_game')}</span>${REMOTE ? '' : `<button class="btn small" data-readnow>${t('wait_now')}</button>`}</div>` : ''}
    ${!err ? `<div class="first-bar"><i style="width:${Math.round((st?.job?.pct || 0) * 100)}%"></i></div><p class="faint" id="firstStep">${esc(st?.job?.running && !st.job.waiting ? jobStep(st.job) : '')}</p>` : ''}
    ${err && !REMOTE ? `<div class="row-btns first-btns"><a class="btn primary" href="#/settings">${IC.settings}${t('nav_settings')}</a>
      ${st?.game?.found ? '' : `<button class="btn" id="ngBtn">${IC.download}${t('ng_btn')}</button>`}</div>${st?.game?.found ? '' : `<p class="faint">${t('ng_d')}</p>`}` : ''}</div></div>`;
}
/* no game on this PC: the guide and the map come from the web version */
async function useSite(on) {
  await setSetting('siteData', on);
  if (on) S.status = await api('/api/rebuild', {});
  render();
}
function bindRows(root) {
  $$('[data-quest]', root).forEach(el => el.addEventListener('click', e => { e.stopPropagation(); e.preventDefault(); location.hash = '#/quests/' + el.dataset.quest; }));
  $$('[data-goto]', root).forEach(el => el.addEventListener('click', e => { e.stopPropagation(); e.preventDefault(); const [x, y, z] = el.dataset.goto.split(',').map(Number); gotoMap([x, y, z], el.dataset.label || ''); }));
}
function gotoMap(pos, label, cat) { S.pendingGoto = { pos, label, cat }; closeModal(); if (S.page === 'map' && S.map) { mapGoto(S.pendingGoto); S.pendingGoto = null; } else location.hash = '#/map'; }
function mapBtn(pos, label = '', small = true) {
  return pos ? `<button class="btn ${small ? 'small' : ''} ghost" data-goto="${pos.join(',')}" data-label="${esc(label)}" title="${t('show_on_map')}">${IC.pin}<span>${t('show_on_map')}</span></button>` : '';
}

/* Achievement icons: Steam's fastly CDN has every icon (the expansion's too); fall back to the
   older akamai mirror once, then hide the image. */
function achImgErr(img) {
  const m = img.src.match(/\/images\/apps\/(\d+)\/([^/?#]+)$/);
  if (m && !img.dataset.alt) { img.dataset.alt = 1; img.src = `https://cdn.akamai.steamstatic.com/steamcommunity/public/images/apps/${m[1]}/${m[2]}`; return; }
  img.style.visibility = 'hidden';
}
