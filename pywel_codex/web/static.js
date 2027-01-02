/* Pywel Codex on the web: the same app with no PC behind it, for phones and for PlayStation /
   Xbox players. The data (catalog, guides, achievements, map tiles) are static files next to
   this page; progress is the manual one (questionnaire + quick marks), kept in this browser.
   This replaces the PC server's /api: the Model and the manual progress are ported from
   compute.py and manual.py. Loaded after core.js, only in the site build. */
'use strict';

const SITE = window.PYWEL_SITE || {};
const DONE_STATE = 5;
const LSK = 'pywel.site.';
const lsGet = (k, d) => { try { const v = localStorage.getItem(LSK + k); return v == null ? d : JSON.parse(v); } catch { return d; } };
const lsSet = (k, v) => { try { localStorage.setItem(LSK + k, JSON.stringify(v)); } catch {} };

const SITE_LOCALES = SITE.locales || ['pt-BR', 'en'];
function siteLocale() {
  const s = lsGet('settings', {});
  if (s.locale && SITE_LOCALES.includes(s.locale)) return s.locale;
  const nav = (navigator.language || 'en');
  return SITE_LOCALES.find(l => l === nav) || SITE_LOCALES.find(l => l.slice(0, 2) === nav.slice(0, 2)) || 'en';
}
const SITE_DEFAULTS = { theme: 'dark', palette: 'stone', trackedOpen: true, spoilers: false, mapLayers: {}, overlay: {}, followPlayer: false, smartView: false, nearbyRadius: 1500 };
function siteSettings() { return { ...SITE_DEFAULTS, ...lsGet('settings', {}), locale: siteLocale() }; }

const MANUAL_EMPTY = { enabled: true, asked: false, platform: null, chapter: null, factions: [], challenges: [], quests: {}, missions: {}, points: {}, achievements: [], achAt: {}, know: [], own: {}, loveSkip: false, updated: 0 };
function siteManual() { return { ...MANUAL_EMPTY, ...lsGet('manual', {}), enabled: true }; }

/* ---------- compute.py ---------- */
const MAIN_CHAPTERS = ['Prologue', ...Array.from({ length: 12 }, (_, i) => `Chapter_${i + 1}`), 'Epilogue'];
const EXPLORATION = ['Challenge_Abyss', 'Challenge_Standstone_Adventure', 'Challenge_Standstone_Puzzle', 'Challenge_Maze',
  'Challenge_ShadowTemple', 'Challenge_Discover', 'Challenge_Anamorphic', 'Challenge_LegendAnimal', 'Challenge_WildBeasts_Boss_Reward'];
const MASTERY = ['OneHandSword', 'Shield', 'Bow', 'Spear', 'TwohandWeapon', 'Cannon', 'Rapier', 'Gun', 'SpecialWeapon']
  .map(w => 'Challenge_SealedArtifact_Mastery_' + w).concat(['Challenge_SealedArtifact_Vehicle']);
const Q = (...n) => ({ quests: n });
const ACH_RULES = {
  NoviceAdventurer: { chapters: ['Chapter_1'] }, MasterCamper: Q('Quest_Faction_Graymane_BaseCamp'), MazeHunter: Q('Challenge_Maze'),
  TowerBreaker: Q('Challenge_Discover'), StarpathNavigator: Q('Challenge_Anamorphic'),
  Swordmaster: Q('Challenge_SealedArtifact_Mastery_OneHandSword'), Shieldmaster: Q('Challenge_SealedArtifact_Mastery_Shield'),
  Bowmaster: Q('Challenge_SealedArtifact_Mastery_Bow'), Spearmaster: Q('Challenge_SealedArtifact_Mastery_Spear'),
  GreatWeaponMaster: Q('Challenge_SealedArtifact_Mastery_TwohandWeapon'), SiegeMaster: Q('Challenge_SealedArtifact_Mastery_Cannon'),
  RapierMaster: Q('Challenge_SealedArtifact_Mastery_Rapier'), Gunmaster: Q('Challenge_SealedArtifact_Mastery_Gun'),
  UnbreakableFighter: Q('Challenge_SealedArtifact_Mastery_Battle'), BattlefieldWarlord: Q('Challenge_SealedArtifact_Mastery_Skirmish'),
  BrilliantTactician: Q('Challenge_SealedArtifact_Mastery_Operation'), GoldenMerchant: Q('Challenge_SealedArtifact_Trust'),
  BeastButcherer: Q('Challenge_WildBeasts_Boss_Reward'), ShadowRuler: Q('Challenge_SealedArtifact_Crime'),
  HonorarySovereign: Q('Challenge_SealedArtifact_ChallengeAndChange'), ConfidentReturnee: Q('Quest_Graymane_BaseCamp_Pailune'),
  SceneryPilgrim: Q('Challenge_Standstone_Adventure'), PuzzleSolver: Q('Challenge_Standstone_Puzzle'), LightLeader: Q('Challenge_ShadowTemple'),
  UltimateWeaponCollector: Q('Challenge_SealedArtifact_Mastery_SpecialWeapon'), LegendaryTrainer: Q('Challenge_SealedArtifact_Vehicle'),
  GameConqueror: Q('Contents_MiniGame_PistolShot_Mission', 'Contents_MiniGame_Armwrest_Mission', 'Contents_MiniGame_Duel_Unarmed_Mission',
    'Contents_MiniGame_Race_Mission', 'Contents_MiniGame_Seotda_Mission'),
  PailuneseGuardian: { chapters: ['Chapter_7'] }, UltimateHunter: Q('Challenge_SealedArtifact_Hunting'),
  NaturalGatherer: Q('Challenge_SealedArtifact_Living'), ExpertStoryteller: { chapters: MAIN_CHAPTERS },
  ConqueroroftheAbysses: Q('Challenge_Abyss'), ExpertExplorer: { quests: EXPLORATION }, TheUltimateWarrior: { quests: MASTERY },
  35: Q('Quest_PoliticianStory_Damian'), 36: Q('Quest_MapmakerStory_Kliff'), 37: Q('Quest_EngineerStory_Oongka'), 38: Q('Challenge_Beyond_The_Horizon'),
  39: Q('Challenge_Underwater_Voyager'), 40: Q('Challenge_Management'), 41: Q('Contents_BossRush'),
};

/* one wife at a time: once one love story is done, the other three are optional (compute.py one_wedding) */
function oneWedding(model, p) {
  const love = Object.values(model.quests).filter(q => q.name.includes('_LoveStory_')), chosen = love.find(q => p.quests[q.key] === DONE_STATE)?.key, closed = {};
  if (chosen) for (const q of love) {
    if (p.quests[q.key] === DONE_STATE) continue;
    closed[q.key] = chosen; p.quests[q.key] = DONE_STATE;
    for (const m of q.missions) for (const k of [m, ...(model.missions[m]?.steps || [])]) p.missions[k] = DONE_STATE;
  }
  return closed;
}
class SiteModel {
  constructor(cat) {
    this.cat = cat;
    this.quests = cat.quests; this.missions = cat.missions;
    this.knowledge = cat.knowledge; this.kgroups = cat.knowledgeGroups;
    this.questByName = {}; for (const q of Object.values(this.quests)) this.questByName[q.name] = q;
    this.groupByName = {}; for (const c of cat.chapters) this.groupByName[c.name] = c.key;
    this.chapterQuests = {};
    /* JavaScript sorts numeric keys: the site build sends the app's own order */
    const inOrder = (o, ks) => ks ? ks.map(k => o[k]).filter(Boolean) : Object.values(o);
    this.questList = inOrder(cat.quests, cat.order?.quests); this.groupList = inOrder(cat.knowledgeGroups, cat.order?.knowledgeGroups);
    for (const q of this.questList) (this.chapterQuests[q.group] ||= []).push(q.key);
  }
  questDone(p, qk) { return p.quests[qk] === DONE_STATE; }
  missionDone(p, mk) { return p.missions[mk] === DONE_STATE; }
  questProgress(p, qk) {
    const q = this.quests[qk]; if (!q) return [0, 0];
    const live = q.missions.filter(m => !this.missions[m]?.endless && !this.missions[m]?.spare);
    let ms = live.filter(m => (this.missions[m]?.title || '').replace(/^[ .?…]+$/, '')); if (!ms.length) ms = live;
    if (!ms.length) return this.questDone(p, qk) ? [1, 1] : [0, 1];
    if (this.questDone(p, qk)) return [ms.length, ms.length];
    return [ms.filter(m => this.missionDone(p, m)).length, ms.length];
  }
  storyQuests(g) { return (this.chapterQuests[g] || []).filter(q => this.quests[q].title && !this.quests[q].meta && this.quests[q].missions?.length); }
  chapterProgress(p, name) { const qs = this.storyQuests(this.groupByName[name]); return [qs.filter(q => this.questDone(p, q)).length, qs.length]; }
  achievements(p, st) {
    return st.items.map(a => {
      const rule = ACH_RULES[a.id] || {};
      let done = 0, total = 0; const parts = [];
      for (const qn of rule.quests || []) {
        const q = this.questByName[qn]; if (!q) continue;
        const [d, t] = this.questProgress(p, q.key); done += d; total += t;
        parts.push({ quest: q.key, title: q.title, done: d, total: t });
      }
      for (const cn of rule.chapters || []) { const [d, t] = this.chapterProgress(p, cn); done += d; total += t; }
      return { ...a, progress: total ? [done, total] : null, parts, quests: (rule.quests || []).filter(q => this.questByName[q]).map(q => this.questByName[q].key) };
    });
  }
  chapters(p) {
    return this.cat.chapters.filter(c => MAIN_CHAPTERS.includes(c.name)).map(c => {
      const qs = this.storyQuests(c.key);
      return { key: c.key, name: c.name, title: c.title, quests: qs, done: qs.filter(q => this.questDone(p, q)).length, total: qs.length };
    });
  }
  dlcStory(p) {
    const qs = this.questList.filter(q => q.dlc && q.title).map(q => q.key);
    return { key: 'dlc', name: 'DLC', title: '', dlc: true, quests: qs, done: qs.filter(q => this.questDone(p, q)).length, total: qs.length };
  }
  challenges(p) {
    const out = [];
    for (const q of this.questList) {
      if (!(q.name.startsWith('Challenge_') || (q.name.startsWith('Contents_MiniGame_') && q.name.endsWith('_Mission'))) || !q.title) continue;
      const [d, t] = this.questProgress(p, q.key);
      out.push({ key: q.key, name: q.name, title: q.title, subtitle: q.subtitle, group: q.group, done: d, total: t });
    }
    return out.sort((a, b) => a.group - b.group || (a.title < b.title ? -1 : a.title > b.title ? 1 : 0));
  }
  factions(p) {
    const out = [];
    for (const f of this.cat.factions || []) {
      const qs = f.quests.filter(q => this.quests[q]?.title && !this.quests[q].meta);
      if (!qs.length || !f.title) continue;
      out.push({ key: f.key, title: f.title, desc: f.desc, quests: qs, done: qs.filter(q => this.questDone(p, q)).length, total: qs.length,
        kingdom: f.kingdom || 'other', kind: f.kind || 'house', order: f.order ?? 999 });
    }
    return out.sort((a, b) => a.order - b.order);
  }
  knowledgeSummary(p) {
    const learned = new Set(p.know || []);
    const collect = (gk, seen) => {
      if (seen.has(gk)) return new Set(); seen.add(gk);
      const g = this.kgroups[gk]; const s = new Set(g.items);
      for (const c of g.children) for (const x of collect(c, seen)) s.add(x);
      return s;
    };
    const out = [];
    for (const g of this.groupList) {
      if (this.kgroups[g.parent] || !g.title || !g.children.length) continue;
      const items = [...collect(g.key, new Set())].filter(k => this.knowledge[k]?.title);
      out.push({ key: g.key, title: g.title, desc: g.desc, done: items.filter(k => learned.has(+k)).length, total: items.length });
    }
    return out;
  }
  overview(p, st) {
    const ach = this.achievements(p, st), chs = this.chapters(p), chal = this.challenges(p), know = this.knowledgeSummary(p), dlc = this.dlcStory(p);
    const sum = (a, k) => a.reduce((s, x) => s + x[k], 0);
    const achD = ach.filter(a => a.unlocked).length, mainD = sum(chs, 'done'), mainT = sum(chs, 'total');
    const parts = [[achD, ach.length || 1], [mainD, mainT || 1], [sum(chal, 'done'), sum(chal, 'total') || 1], [sum(know, 'done'), sum(know, 'total') || 1]];
    const pct = parts.reduce((s, [d, t]) => s + d / t, 0) / parts.length * 100;
    return {
      percent: Math.round(pct * 10) / 10, achievements: [achD, ach.length], main: [mainD, mainT], dlc: [dlc.done, dlc.total], dlcStory: dlc,
      challenges: [sum(chal, 'done'), sum(chal, 'total')], knowledge: [sum(know, 'done'), sum(know, 'total')],
      chapters: chs, currentChapter: chs.find(c => c.done < c.total) || chs[chs.length - 1] || null,
    };
  }
}

/* ---------- manual.py ---------- */
function manualProgress(model, d) {
  const done = new Set();
  if (d.chapter) {
    for (const name of MAIN_CHAPTERS) { if (name === d.chapter) break; for (const q of model.chapterQuests[model.groupByName[name]] || []) done.add(q); }
  }
  const fs = new Set(d.factions || []);
  for (const f of model.cat.factions || []) if (fs.has(f.key)) f.quests.forEach(q => done.add(q));
  (d.challenges || []).forEach(q => done.add(+q));
  for (const [qk, on] of Object.entries(d.quests || {})) on ? done.add(+qk) : done.delete(+qk);
  const quests = {}, missions = {};
  for (const qk of done) {
    const q = model.quests[qk]; if (!q) continue;
    quests[qk] = DONE_STATE;
    for (const mk of q.missions) { missions[mk] = DONE_STATE; for (const sk of model.missions[mk]?.steps || []) missions[sk] = DONE_STATE; }
  }
  for (const [mk, on] of Object.entries(d.missions || {})) {
    const m = model.missions[mk]; if (!m) continue;
    for (const k of [m.key, ...(m.steps || [])]) { if (on) missions[k] = DONE_STATE; else delete missions[k]; }
    if (!on) { delete quests[m.quest]; if (m.parent) delete missions[m.parent]; }
  }
  return { quests, missions, know: d.know || [] };
}
function manualUpdate(patch) {
  const d = siteManual();
  for (const [k, v] of Object.entries(patch || {})) {
    if (!(k in MANUAL_EMPTY) || k === 'updated') continue;
    if ((k === 'quests' || k === 'missions' || k === 'own') && v && typeof v === 'object') {
      const q = { ...(d[k] || {}) };
      for (const [qk, on] of Object.entries(v)) { if (on == null) delete q[qk]; else q[qk] = on ? 1 : 0; }
      d[k] = q;
    } else if (k === 'points' && v && typeof v === 'object') {
      const p = { ...d.points };
      for (const [cid, idx] of Object.entries(v)) p[cid] = [...new Set((idx || []).map(Number))].sort((a, b) => a - b);
      d.points = p;
    } else if (k === 'know' && v && !Array.isArray(v)) {
      const s = new Set(d.know || []);
      for (const [kk, on] of Object.entries(v)) on ? s.add(+kk) : s.delete(+kk);
      d.know = [...s].sort((a, b) => a - b);
    } else if (k === 'factions' || k === 'challenges' || k === 'know') d[k] = [...new Set((v || []).map(Number))].sort((a, b) => a - b);
    else if (k === 'achievements') {
      const old = new Set(d[k] || []), at = d.achAt || {};
      d[k] = [...new Set((v || []).map(String))].sort();
      d.achAt = Object.fromEntries(d[k].map(a => [a, at[a] || (old.has(a) ? 0 : Date.now() / 1000)]));
    }
    else if (k === 'enabled' || k === 'asked' || k === 'loveSkip') d[k] = !!v;
    else if (k === 'platform' || k === 'chapter') d[k] = v ? String(v) : null;
  }
  d.updated = Date.now() / 1000;
  lsSet('manual', d);
}

/* ---------- the /api the pages call ---------- */
const SITE_DATA = {};
async function siteJSON(path) {
  if (!SITE_DATA[path]) SITE_DATA[path] = fetch(path + '?v=' + (SITE.build || '')).then(r => { if (!r.ok) throw new Error(r.status + ' ' + path); return r.json(); });
  return SITE_DATA[path];
}
let siteModel = null;
function siteStatus() {
  return {
    version: SITE.version || '', site: true, game: { dir: null, found: true }, catalog: true, map: true,
    job: { running: false, step: '', pct: 1, error: null }, slot: null, slots: [], settings: siteSettings(),
    saveError: null, manual: siteManual(), lan: [], update: {}, platform: 'web', windowed: false, art: window.PYWEL_SITE?.art || {},
  };
}
async function siteView() {
  const loc = siteLocale();
  const [cat, achs] = await Promise.all([siteJSON(`data/catalog_${loc}.json`), siteJSON(`data/achievements_${loc}.json`).catch(() => ({ items: [] }))]);
  if (!siteModel || siteModel.cat !== cat) siteModel = new SiteModel(cat);
  const m = siteManual(), on = new Set(m.achievements || []);
  const items = (achs.items || []).map(a => ({ ...a, unlocked: on.has(a.id), time: m.achAt?.[a.id] || 0 }));
  const st = { available: true, items, unlocked: items.filter(i => i.unlocked).length, total: items.length, manual: true };
  const prog = manualProgress(siteModel, m), closed = m.loveSkip ? oneWedding(siteModel, prog) : {};
  const pts = {}; for (const [k, v] of Object.entries(m.points || {})) if (v?.length) pts[k] = v;
  const place = lsGet('place', {}), heroes = place.heroes || [], hero = lsGet('settings', {}).hero;
  return {
    ready: true, slot: null, mtime: 0, manual: true, closed, play: {},
    overview: siteModel.overview(prog, st), achievements: siteModel.achievements(prog, st), challenges: siteModel.challenges(prog),
    factions: siteModel.factions(prog), knowledge: siteModel.knowledgeSummary(prog),
    steam: { available: true, unlocked: st.unlocked, total: st.total },
    player: heroes.find(h => h.id === hero) || heroes[0] || null, heroes, fog: place.fog ? 'site:' + place.at : null, character: null, nearby: { nodes: [], missions: [] }, quests: prog.quests, missions: prog.missions,
    missionPos: {}, learned: prog.know, owned: [], discovered: [], nexusFound: place.nexus || [], tracked: null, pointsDone: pts,
  };
}
/* the veil over what the save has not walked yet: server.py veil_png() */
async function siteVeil() {
  const text = lsGet('place', {}).fog; if (!text) return null;
  const im = new Image(); im.src = 'map/regions.png?v=' + S.mapMeta.version; await im.decode();
  const g0 = Object.assign(document.createElement('canvas'), { width: im.width, height: im.height }).getContext('2d', { willReadFrequently: true });
  g0.drawImage(im, 0, 0);
  const land = g0.getImageData(0, 0, im.width, im.height).data, N = SaveFile.FOG_N, walked = SaveFile.fogCells(text), B = S.mapMeta.bounds;
  // grown by 5 cells (100 units), as the game clears around the trail: along the rows, then down the columns
  const grow = (src, a, b) => { const out = new Uint8Array(N * N); for (let i = 0; i < N; i++) { let last = -99; for (let k = 0; k < N + 5; k++) { if (k < N && src[i * b + k * a]) last = k; const j = k - 5; if (j >= 0 && last >= j - 5) out[i * b + j * a] = 1; } } return out; };
  const near = grow(grow(walked, 1, N), N, 1), [x0, z0] = FOG_FRAME, W = im.width, H = im.height;
  const c = Object.assign(document.createElement('canvas'), { width: N, height: N }), g = c.getContext('2d'), d = g.createImageData(N, N);
  for (let y = 0; y < N; y++) {
    const py = Math.floor((B[1][0] - (z0 - (y + .5) * 20)) / (B[1][0] - B[0][0]) * H); if (py < 0 || py >= H) continue;
    for (let x = 0; x < N; x++) {
      const i = y * N + x; if (near[i]) continue;
      const px = Math.floor((x0 + (x + .5) * 20 - B[0][1]) / (B[1][1] - B[0][1]) * W), k = (py * W + px) * 4;
      if (px >= 0 && px < W && (land[k] || land[k + 1])) d.data[i * 4 + 3] = 255;
    }
  }
  g.putImageData(d, 0, 0);
  // soft edges without canvas filters, which Safari lacks: half the size and back
  const s = Object.assign(document.createElement('canvas'), { width: N / 2, height: N / 2 }); s.getContext('2d').drawImage(c, 0, 0, N / 2, N / 2);
  g.clearRect(0, 0, N, N); g.imageSmoothingEnabled = true; g.drawImage(s, 0, 0, N, N);
  return c;
}
api = async function (path, body) {
  const url = new URL(path, location.href), p = url.pathname.replace(/^.*\/api\//, '/api/');
  if (p === '/api/status') return siteStatus();
  if (p === '/api/view') return siteView();
  if (p === '/api/catalog') return siteJSON(`data/catalog_${siteLocale()}.json`);
  if (p === '/api/names') return siteJSON('data/search_names.json');
  if (p === '/api/guides') return siteJSON(`data/guides_${url.searchParams.get('locale') || siteLocale()}.json`).catch(() => siteJSON('data/guides_pt-BR.json'));
  if (p === '/api/manual') { manualUpdate(body); return siteStatus(); }
  if (p === '/api/settings') {
    const s = { ...lsGet('settings', {}), ...(body || {}) };
    lsSet('settings', s);
    return siteStatus();
  }
  if (p === '/api/update/check') return {};
  throw new Error('404 ' + p);
};
setSetting = function (k, v) {
  if (S.status?.settings) S.status.settings[k] = v;
  const s = { ...lsGet('settings', {}), [k]: v }; lsSet('settings', s);
  if (k === 'locale') location.reload();
  return Promise.resolve(S.status);
};

/* backup: the progress lives in this browser only */
function siteExport() {
  saveJSON({ app: 'pywel-codex', manual: siteManual(), settings: lsGet('settings', {}) }, 'pywel-codex-progress.json');
}
/* what the browser kept at the site's old address, sent by the page left there (site.py moved_page) with the page asked for */
let SITE_MOVED = null;
{ const m = location.hash.match(/^#moved=([\w-]+);?(.*)$/); if (m) { SITE_MOVED = m[1]; history.replaceState(null, '', location.pathname + location.search + '#' + (m[2] || '/overview')); } }
/* progress sent by the PC app in the address (#import=…): read once, then taken out of the address bar */
let SITE_IN = (location.hash.match(/^#import=([\w-]+)$/) || [])[1];
if (SITE_IN) history.replaceState(null, '', location.pathname + location.search + '#/overview');
window.addEventListener('hashchange', e => { if (/#(import|moved)=/.test(e.newURL)) location.reload(); });
const siteHasMarks = m => !!(m.chapter || ['factions', 'challenges', 'achievements', 'know'].some(k => m[k]?.length) || ['quests', 'missions', 'points', 'own'].some(k => Object.keys(m[k] || {}).length));
/* a save.save chosen on this device: read here, in the browser */
async function siteSave(bytes) {
  const cat = await siteJSON(`data/catalog_${siteLocale()}.json`), p = await SaveFile.read(bytes);
  if (!siteModel || siteModel.cat !== cat) siteModel = new SiteModel(cat);
  const inc = SaveFile.marks(p, cat, siteModel), items = (await siteJSON(`data/achievements_${siteLocale()}.json`).catch(() => ({}))).items || [];
  inc.achievements = siteModel.achievements(p, { items }).filter(a => a.progress && a.progress[1] && a.progress[0] >= a.progress[1]).map(a => a.id);
  if (!siteHasMarks(siteManual())) { closeModal(); await siteTake(inc, false); } else siteAsk({ ...inc, save: true });
  if (p.partial.length) toast(`${IC.flag}<div><span>${t('sv_part')}</span></div>`, { ms: 30000, action: t('rp_btn'), onAction: () => openReport('page', 0) });
}
async function siteTake(inc, add) {
  const now = siteManual(), out = { ...MANUAL_EMPTY, platform: now.platform, loveSkip: now.loveSkip, asked: true, enabled: true };
  for (const k of ['quests', 'missions', 'own']) out[k] = add ? { ...now[k], ...inc[k] } : inc[k];
  for (const k of ['achievements', 'know']) out[k] = [...new Set([...(add ? now[k] || [] : []), ...inc[k]])];
  for (const k of ['factions', 'challenges']) out[k] = add ? now[k] : [];
  out.points = { ...inc.points };
  // a save tells nothing about points that belong to no quest: the ones marked by hand stay
  const own = add ? now.points : inc.save ? Object.fromEntries(Object.entries(now.points || {}).map(([c, i]) => [c, i.filter(k => S.cat?.points?.[c]?.[k] && !S.cat.points[c][k].mission)]).filter(([, i]) => i.length)) : {};
  for (const [c, i] of Object.entries(own || {})) out.points[c] = [...new Set([...i, ...(inc.points[c] || [])])];
  out.achAt = add ? now.achAt : {};
  out.chapter = inc.chapter || (add ? now.chapter : null);
  out.updated = Date.now() / 1000;
  lsSet('manual', out);
  if (inc.fog || inc.heroes?.length || !add) lsSet('place', { fog: inc.fog || null, heroes: inc.heroes || [], nexus: inc.nexusFound || [], at: Date.now() });
  const st = lsGet('settings', {});
  if (!st.locale && SITE_LOCALES.includes(inc.locale)) { lsSet('settings', { ...st, locale: inc.locale }); location.reload(); return; }
  await loadStatus(); await loadView(); render();
  toast(`${IC.check}<div><b>${t('web_in_done')}</b><span>${t('web_in_done_d')}</span></div>`, { ms: 9000 });
}
/* taken in once. Nothing done here is lost: both are added up, and what was chosen here wins */
async function siteMoved(s) {
  if (lsGet('moved')) return false;
  let by = Uint8Array.from(atob(s.slice(1).replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0));
  if (s[0] === 'z') by = new Uint8Array(await new Response(new Blob([by]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer());
  const obj = x => x && typeof x === 'object' && !Array.isArray(x) ? x : {}, arr = x => Array.isArray(x) ? x : [];
  const j = obj(JSON.parse(new TextDecoder().decode(by))), old = obj(j.manual), now = obj(lsGet('manual', {})), out = { ...MANUAL_EMPTY, ...old };
  for (const [k, d] of Object.entries(MANUAL_EMPTY)) {
    if (k === 'points') out[k] = Object.fromEntries([...new Set([...Object.keys(obj(old[k])), ...Object.keys(obj(now[k]))])].map(c => [c, [...new Set([...arr(obj(old[k])[c]), ...arr(obj(now[k])[c])])]]));
    else if (Array.isArray(d)) out[k] = [...new Set([...arr(old[k]), ...arr(now[k])])];
    else if (d && typeof d === 'object') out[k] = { ...obj(old[k]), ...obj(now[k]) };
    else out[k] = now[k] || old[k] || d;
  }
  if (j.manual) lsSet('manual', out);
  lsSet('settings', { ...obj(j.settings), ...obj(lsGet('settings', {})) });
  if (j.place && !lsGet('place')) lsSet('place', obj(j.place));
  lsSet('moved', 1);
  return true;
}
async function siteIncoming() {
  if (SITE_MOVED) {
    const s = SITE_MOVED; SITE_MOVED = null;
    try { if (await siteMoved(s)) { if (SITE_IN) history.replaceState(null, '', location.pathname + location.search + '#import=' + SITE_IN); location.reload(); return true; } }
    catch (e) { console.error(e); toast(t('site_import_bad')); }
  }
  if (!SITE_IN) return false;
  const s = SITE_IN; SITE_IN = null;
  let inc; try { inc = await unpackProgress(s); } catch (e) { console.error(e); toast(t('site_import_bad')); return false; }
  if (!siteHasMarks(siteManual())) { await siteTake(inc, false); return true; }
  siteAsk(inc);
  return true;
}
function siteAsk(inc) {
  openModal(`<div class="confirm"><h3>${t('web_in_title')}</h3><p>${t('web_in_text')}</p>${inc.save ? `<p class="muted">${t('sv_keep')}</p>` : ''}<div class="wz-foot"><button class="btn ghost" id="siNo">${t('cancel')}</button><span class="spacer"></span><button class="btn" id="siRep">${t('web_in_replace')}</button><button class="btn primary" id="siAdd">${t('web_in_add')}</button></div></div>`, 'small');
  $('#siNo').onclick = closeModal;
  $('#siRep').onclick = () => { closeModal(); siteTake(inc, false); };
  $('#siAdd').onclick = () => { closeModal(); siteTake(inc, true); };
}
function siteImport() {
  const inp = document.createElement('input'); inp.type = 'file'; inp.accept = 'application/json,.json';
  inp.onchange = async () => {
    try {
      const j = JSON.parse(await inp.files[0].text());
      const m = j.manual || j;
      if (typeof m !== 'object' || !('chapter' in m || 'quests' in m)) throw new Error('bad');
      lsSet('manual', { ...MANUAL_EMPTY, ...m, asked: true, enabled: true });
      if (j.settings) lsSet('settings', j.settings);
      location.reload();
    } catch { toast(t('site_import_bad')); }
  };
  inp.click();
}

if ('serviceWorker' in navigator && location.protocol === 'https:') navigator.serviceWorker.register('sw.js').catch(() => {});
window.LOCALES = (window.LOCALES || []).filter(([k]) => SITE_LOCALES.includes(k));
