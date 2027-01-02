/* Pywel Codex: world map. Leaflet tiles + one canvas for markers, names and region labels. */
'use strict';

/* Glyphs on a 24×24 grid, drawn as white strokes on a coloured badge. */
const GLYPH = {
  pin: 'M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11zM12 10h.01',
  tracked: 'M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.8L12 16.8l-5.2 2.8 1-5.8-4.3-4.1 5.9-.8z',
  active: 'M12 4a8 8 0 1 0 .01 0M12 9a3 3 0 1 0 .01 0M12 2v3M12 19v3M2 12h3M19 12h3',
  quests: 'M12 5v9M12 18.2v.3',
  sealed_artifact: 'M12 3l6.5 9L12 21l-6.5-9zM5.5 12h13',
  treasure: 'M4 10h16v9H4zM4 10l2-4h12l2 4M11 12h2v3h-2z',
  abyss_treasure: 'M4 10h16v9H4zM4 10l2-4h12l2 4M11 12h2v3h-2z',
  camp_treasure: 'M4 10h16v9H4zM4 10l2-4h12l2 4M11 12h2v3h-2z',
  abyss_ruins: 'M3 12s3.4-6 9-6 9 6 9 6-3.4 6-9 6-9-6-9-6zM12 9.5a2.5 2.5 0 1 0 .01 0',
  hidden_place: 'M3 19l6-9 4 6 2-3 6 6zM15 4v6M15 4h4l-1 1.5 1 1.5h-4',
  ancient_ruins: 'M5 20h14M6.5 20V10M10 20V10M14 20V10M17.5 20V10M4 10l8-5.5L20 10z',
  ocean_ruins: 'M5 16h14M6.5 16V9M10 16V9M14 16V9M17.5 16V9M4 9l8-5 8 5zM3 20c1.5-1.4 3-1.4 4.5 0s3 1.4 4.5 0 3-1.4 4.5 0 3 1.4 4.5 0',
  maze: 'M4 4h16v16H4zM8 8h8v8H8zM12 4v4M12 16v4M4 12h4',
  constellation: 'M6 7h.01M17 5h.01M12 12h.01M7 18h.01M18 17h.01M6 7l6 5 5-7M12 12l-5 6M12 12l6 5',
  sanctum: 'M12 3c3 4 5 6 5 10a5 5 0 0 1-10 0c0-2 1-3.2 2-4 0 2 1 3 2 3 0-3-1-6 1-9z',
  community: 'M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM3 19c0-3 2.7-5 6-5s6 2 6 5M16 5.5a3 3 0 0 1 0 5.5M17.5 14.5c2 .6 3.5 2.2 3.5 4.5',
  bell: 'M6 16.5h12l-1.6-2.2V10a4.4 4.4 0 0 0-8.8 0v4.3zM10.4 19.3a1.6 1.6 0 0 0 3.2 0M12 4v1.6',
  cave_pt: 'M3 20c0-8 4-13 9-13s9 5 9 13M8.5 20c0-3 1.6-5.5 3.5-5.5s3.5 2.5 3.5 5.5',
  visione: 'M12 2.5l4 6.5-4 12.5L8 9zM8 9h8',
  wanted: 'M6 3h12v18H6zM9.5 7.5h5M12 10.5a2.2 2.2 0 1 0 .01 0M9 17h6',
  mine: 'M5 20l8.5-8.5M10.5 4.5c4.5-1.5 8 1 9 4.5M10.5 4.5l9 9M19.5 9c1 2.5.5 4.5-.5 5',
  vein: 'M3 18l2.5-6h5L13 18zM11 18l2.5-6h5L21 18zM7 11l2.2-5h5.6L17 11z',
  island: 'M12 21v-9M12 12c-2-4-6-4-8-2M12 12c2-4 6-4 8-2M12 12c0-4-2-6-5-7M3 21h18',
  abyss_island: 'M5 10h14l-3 5H8zM9.5 15l2.5 5 2.5-5M12 3v4M9.5 5h5',
  gates: 'M7 21V10a5 5 0 0 1 10 0v11M4 21h16M12 13v.01',
  castle: 'M4 21V8l3 2V6l3 2V4l2 1 2-1v4l3-2v4l3-2v13zM10 21v-4h4v4',
  city: 'M3 21h18M5 21V9h5v12M10 21V4h9v17M13 8h3M13 12h3M13 16h3',
  village: 'M4 11l8-7 8 7v9H4zM10 20v-5h4v5',
  camp: 'M3 20L12 4l9 16zM12 4v16M9 20l3-5 3 5',
  tower: 'M8 21V8h8v13M7 8V4h2v2h2V4h2v2h2V4h2v4M11 12h2',
  ruins: 'M5 21h14M7.5 21V9l2-2M16.5 21v-9M12 21v-6M6.5 9h4',
  cave: 'M3 20c0-8 4-13 9-13s9 5 9 13M8.5 20c0-3 1.6-5.5 3.5-5.5s3.5 2.5 3.5 5.5',
  farm: 'M12 21V8M12 8c-3 0-4-3-4-5 2 0 4 2 4 5zM12 8c3 0 4-3 4-5-2 0-4 2-4 5zM12 14c-3 0-4-3-4-5 2 0 4 2 4 5zM12 14c3 0 4-3 4-5-2 0-4 2-4 5z',
  port: 'M12 7a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM12 7v14M5 14a7 7 0 0 0 14 0M8.5 10.5h7',
  outpost: 'M6 21V4M6 4h11l-3 4 3 4H6',
  trade: 'M7.5 8h9l2.5 12h-14zM9 8a3 3 0 0 1 6 0',
  place: 'M12 20s-6-5.3-6-10a6 6 0 0 1 12 0c0 4.7-6 10-6 10zM12 10h.01',
  gear_weapon: 'M14.5 17.5 3 6V3h3l11.5 11.5M13 19l6-6M16 16l4 4M19 21l2-2',
  gear_armor: 'M12 3 5 6v5c0 4.4 3 8 7 10 4-2 7-5.6 7-10V6zM9 11l2 2 4-4',
  gear_shield: 'M12 3 4 6v6c0 4.5 3.4 7.7 8 9 4.6-1.3 8-4.5 8-9V6zM12 3v18M4 11h16',
  gear_accessory: 'M12 21a6 6 0 1 0 0-12 6 6 0 0 0 0 12zM9 9 7 3h10l-2 6M12 12v6M9 15h6',
  gear_abyss: 'M12 2.5l5 6-5 13-5-13zM7 8.5h10',
  gear_other: 'M5 8h14v12H5zM9 8V5h6v3M5 13h14',
};

/* Categories: group, colour, glyph and where the items come from. style 'pin' = coloured badge, 'place' = dark badge. */
const MAPCATS = [
  { id: 'tracked', group: 'progress', color: '#f2c14e', on: true },
  { id: 'pin', group: 'progress', color: '#ff5fa2', on: true },
  { id: 'community', group: 'progress', color: '#4fc3a1', on: true },
  { id: 'active', group: 'progress', color: '#e5484d', on: true },
  { id: 'quests', group: 'progress', color: '#f0a04b', on: true },
  { id: 'hidden_place', group: 'explore', color: '#43b892', quest: 'Challenge_Standstone_Adventure', on: true },
  { id: 'ancient_ruins', group: 'explore', color: '#c49a6c', quest: 'Challenge_Standstone_Puzzle', on: true },
  { id: 'sanctum', group: 'explore', color: '#ef6b4a', quest: 'Challenge_ShadowTemple', on: true },
  { id: 'maze', group: 'explore', color: '#86b94a', quest: 'Challenge_Maze', on: true },
  { id: 'constellation', group: 'explore', color: '#5aa9e6', quest: 'Challenge_Anamorphic', on: true },
  { id: 'abyss_ruins', group: 'explore', color: '#6d78f0', on: true },
  { id: 'sealed_artifact', group: 'explore', color: '#a77ddb', on: true },
  { id: 'treasure', group: 'explore', color: '#dcb43c', on: true },
  { id: 'abyss_treasure', group: 'explore', color: '#c9a64a', on: true },
  { id: 'camp_treasure', group: 'explore', color: '#b8893a', on: true },
  { id: 'gates', group: 'explore', color: '#8e6fd0', on: false },
  { id: 'visione', group: 'explore', color: '#22b8cc', on: false },
  { id: 'bell', group: 'explore', color: '#caa233', on: true },
  { id: 'cave_pt', group: 'explore', color: '#8d7f6a', src: 'cave', on: false },
  { id: 'mine', group: 'explore', color: '#86685a', on: false },
  { id: 'vein', group: 'explore', color: '#c9932e', on: true },
  { id: 'wanted', group: 'explore', color: '#c0392b', on: true },
  { id: 'island', group: 'dlc', color: '#22a8b5', on: true },
  { id: 'ocean_ruins', group: 'dlc', color: '#3f9fb0', quest: 'Challenge_Standstone_Puzzle_II', on: true },
  { id: 'abyss_island', group: 'dlc', color: '#7b54c0', on: true },
  { id: 'gear_weapon', group: 'gear', color: '#d9534f', on: false },
  { id: 'gear_armor', group: 'gear', color: '#5b8def', on: false },
  { id: 'gear_shield', group: 'gear', color: '#7d9bb8', on: false },
  { id: 'gear_accessory', group: 'gear', color: '#e0b84a', on: false },
  { id: 'gear_abyss', group: 'gear', color: '#9b6ee0', on: false },
  { id: 'gear_other', group: 'gear', color: '#8fae6b', on: false },
  { id: 'castle', group: 'places', color: '#e9e1cf', kind: 'castle', on: true },
  { id: 'city', group: 'places', color: '#f4efe4', kind: 'city', on: true },
  { id: 'village', group: 'places', color: '#d9cfb8', kind: 'village', on: true },
  { id: 'port', group: 'places', color: '#6cc3ee', kind: 'port', on: true },
  { id: 'camp', group: 'places', color: '#c9a582', kind: 'camp', on: false },
  { id: 'tower', group: 'places', color: '#bfc8cf', kind: 'tower', on: false },
  { id: 'outpost', group: 'places', color: '#f0b25a', kind: 'outpost', on: false },
  { id: 'trade', group: 'places', color: '#f2cf5b', kind: 'trade', on: true },
  { id: 'farm', group: 'places', color: '#a8cf73', kind: 'farm', on: false },
  { id: 'ruins', group: 'places', color: '#c8b5a6', kind: 'ruins', on: false },
  { id: 'cave', group: 'places', color: '#9fb0ba', kind: 'cave', on: false },
  { id: 'place', group: 'places', color: '#b5b5b5', kind: 'place', on: false },
];
/* categories the save itself tells about: with none done yet they are still followed, not just a list of places */
const FROM_SAVE = new Set(['sealed_artifact', 'treasure', 'abyss_treasure', 'camp_treasure', 'cave_pt', 'vein']);
const CATBY = Object.fromEntries(MAPCATS.map(c => [c.id, c]));
const MAPGROUPS = ['progress', 'explore', 'dlc', 'gear', 'places'];
function catLabel(c) {
  if (typeof c === 'string') c = CATBY[c];
  if (!c) return '';
  if (c.quest) { const q = Object.values(S.cat?.quests || {}).find(x => x.name === c.quest); if (q?.title) return q.title; }
  return t('cat_map_' + c.id);
}

/* ---------- layers: Pywel (surface) and the Abyss above it ---------- */
function abyssY() { return S.mapMeta?.abyssY || 1500; }
function inAbyss(pos) { return (pos?.[1] || 0) >= abyssY(); }
function layerOf(style) { return style === 'abyss' ? 'abyss' : 'surface'; }
function onLayer(it, style) { return (layerOf(style) === 'abyss') === inAbyss(it.pos); }
function surfaceStyle() { const s = mapPrefs().style; return s === 'relief' ? 'relief' : 'game'; }

/* ---------- what the tracked mission is about: the map categories that help with it ---------- */
const CTX_RULES = [
  [/wanted|bounty|police|criminal|thief/i, ['wanted']],
  [/treasure|strongbox/i, ['treasure', 'abyss_treasure', 'camp_treasure']],
  [/sealedartifact|sealed_artifact/i, ['sealed_artifact']],
  [/abyssruins|abyss_ruins/i, ['abyss_ruins']],
  [/standstone_adventure|hidden_?place/i, ['hidden_place']],
  [/standstone_puzzle_ii|standstone_ocean/i, ['ocean_ruins']],
  [/standstone_puzzle|standstone/i, ['ancient_ruins']],
  [/shadowtemple|sanctum/i, ['sanctum']],
  [/maze/i, ['maze']],
  [/anamorphic|constellation/i, ['constellation']],
  [/_bell|bell_/i, ['bell']],
  [/dungeon_mine|_mine_|mining/i, ['mine']],
  [/abyssisland|abyss_island|challenge_abyss$/i, ['abyss_island']],
  [/construction|island/i, ['island']],
  [/visione/i, ['visione']],
  [/abyss.?gate|nexus/i, ['gates']],
];
function questContext() {
  const tr = S.view?.tracked; if (!tr || !S.cat) return null;
  const q = quest(tr.quest), m = mission(tr.mission), st = tr.step && mission(tr.step);
  const text = [q?.name, m?.name, st?.name].filter(Boolean).join(' ');
  const cats = new Set();
  for (const [re, cs] of CTX_RULES) if (re.test(text)) cs.forEach(c => cats.add(c));
  // a challenge quest that owns map points: its own category
  for (const c of MAPCATS) if (c.quest && q?.name === c.quest) cats.add(c.id);
  return cats.size ? { cats: [...cats], quest: q } : null;
}
/* the nearest remaining items of the given categories (on the player's layer) */
function nearestOf(cats, n = 5) {
  const p = S.view?.player; if (!p || !cats?.length) return [];
  const want = new Set(cats), ab = inAbyss([p.x, p.y, p.z]);
  return (S.mapAll || mapItems()).filter(it => want.has(it.cat) && !it.done && inAbyss(it.pos) === ab)
    .map(it => [it, Math.hypot(it.pos[0] - p.x, it.pos[2] - p.z)]).sort((a, b) => a[1] - b[1]).slice(0, n);
}
/* compass direction from the player to a point, in degrees clockwise from north */
function bearing(pos) {
  const p = S.view?.player; if (!p) return null;
  return (Math.atan2(pos[0] - p.x, pos[2] - p.z) * 180 / Math.PI + 360) % 360;
}
function arrowHTML(pos) {
  const b = bearing(pos); if (b == null) return '';
  return `<span class="dir" style="transform:rotate(${b.toFixed(0)}deg)"><svg viewBox="0 0 24 24"><path d="M12 3l6 16-6-4-6 4z"/></svg></span>`;
}

/* ---------- items ---------- */
/* the Ancient Ruins' level files also hold the expansion's Ocean Ruins and the stone at the end of each maze.
   Each goes to its own layer, tied to its challenge; the list keeps its order, which the marks made by hand use */
function sortRuins(cat) {
  const pts = cat?.points?.ancient_ruins, q = n => Object.values(cat.quests || {}).find(x => x.name === n);
  if (!pts || cat.ruinsSorted) return;
  cat.ruinsSorted = true;
  const has = new Set((cat.points.maze || []).map(p => p.mission));
  for (const [re, name, layer] of [[/^puzzle_ocean_/, 'Challenge_Standstone_Puzzle_II', 'ocean_ruins'], [/^puzzle_maze_/, 'Challenge_Maze', 'maze']]) {
    const c = q(name), ms = (c?.missions || []).map(k => cat.missions[k]).filter(m => m?.pos);
    for (const p of pts) {
      if (p.mission || !re.test(p.src || '')) continue;
      const far = m => Math.hypot(m.pos[0] - p.pos[0], m.pos[2] - p.pos[2]), m = ms.slice().sort((a, b) => far(a) - far(b))[0];
      if (!m || far(m) > 100) continue;
      if (has.has(m.key)) { p.layer = ''; continue; }  // the maze already has its point, at the entrance
      Object.assign(p, { mission: m.key, quest: c.key, title: m.title, layer }); has.add(m.key);
    }
  }
}
function mapItems() {
  const out = [];
  const v = S.view || {}, cat = S.cat;
  if (!cat) return out;
  const learned = new Set(v.learned || []);
  const tr = v.tracked;
  if (tr && tr.pos) {
    const q = quest(tr.quest), m = mission(tr.step || tr.mission);
    out.push({ cat: 'tracked', pos: tr.pos, title: q?.title || '', sub: missionTitle(m) || missionTitle(mission(tr.mission)), quest: tr.quest, done: false });
  }
  for (const p of (S.status?.settings?.pins || [])) out.push({ cat: 'pin', pos: p.pos, title: p.label || t('cat_map_pin'), sub: t('cat_map_pin'), done: false, pin: true });
  for (const p of CM.places) out.push({ cat: 'community', pos: p.pos, title: cmText(p.title), sub: cmCatName(cmCat(p)), cm: p.id, done: !!p.know && learned.has(p.know), trackable: false });
  for (const [mk, pos] of Object.entries(v.missionPos || {})) {
    if (tr && (+mk === tr.mission || +mk === tr.step)) continue;
    const m = mission(mk); if (!m) continue;
    const top = topMission(mk) || m, q = quest(top.quest);
    out.push({ cat: 'active', pos, title: missionTitle(m) || missionTitle(top) || q?.title || '', sub: q?.title || '', quest: q?.key, done: false });
  }
  const activeQ = new Set(out.map(i => i.quest));
  for (const q of Object.values(cat.quests)) {
    if (!q.title || q.meta || !q.pos || (q.missions.length < 2 && !followable(q)) || questCategory(q) === 'challenge' || activeQ.has(q.key)) continue;
    if (tr && tr.quest === q.key) continue;
    const st = qStatus(q.key);
    out.push({ cat: 'quests', pos: q.pos, title: q.title, sub: [t('cat_' + questCategory(q)), t('st_' + st)].join(' · '), quest: q.key, done: st === 'done' });
  }
  const pd = v.pointsDone || {};
  for (const c of MAPCATS) {
    const src = c.src || c.id;
    if (c.group === 'explore' || c.group === 'dlc') {
      if (c.id === 'gates') { cat.gates.forEach(g => out.push({ cat: 'gates', pos: g.pos, title: t('cat_map_gates'), done: false, generic: true })); continue; }
      const doneSet = new Set(pd[src] || []);
      /* the 100% counts the categories whose completion the game records (its points have a mission):
         the same total for every save, in the app and on the site */
      const counts = (cat.points?.[src] || []).some(p => p.mission);
      (cat.points?.[src] || []).forEach((p, i) => {
        if (p.layer === '') return;
        const m = p.mission && mission(p.mission);
        const name = c.id === 'vein' ? t(/_gold_/.test(p.src) ? 'vein_gold' : 'vein_silver') : p.title;
        const sub = c.id === 'wanted' ? wantedSub(p) : name ? catLabel(c) : '';
        out.push({ cat: p.layer || c.id, pos: p.pos, title: name || catLabel(c), sub, generic: !name, desc: m?.desc || '', quest: p.quest, mission: p.mission, done: doneSet.has(i) || (!!p.mission && missionDone(p.mission, qDone(p.quest))), counts, trackable: counts || FROM_SAVE.has(c.id) || (pd[src] != null) || isManual(), src, idx: i });
      });
    }
  }
  for (const g of gearPoints()) out.push(owns(g.item) ? { ...g, done: true } : g);  // cached per catalog; hidden until its layer is on
  for (const n of cat.nodes) {
    if (!n.title || !CATBY[n.kind]) continue;
    const known = n.knowledge ? learned.has(n.knowledge) : false;
    out.push({ cat: n.kind, pos: n.pos, title: n.title, sub: known ? t('known') : t('unknown'), done: known, knowledge: n.knowledge });
  }
  cmMapItems(out);
  return out;
}

/* a point's name in lists: generic points (a chest, a gate…) are named after the place they are at */
const PLACE_CACHE = new Map();
function placeName(pos) {
  const k = Math.round(pos[0]) + ',' + Math.round(pos[2]) + (inAbyss(pos) ? '^' : '');
  if (!PLACE_CACHE.has(k)) PLACE_CACHE.set(k, nearestNode(pos, 2500)?.title || regionAt(pos[0], pos[2])?.title || '');
  return PLACE_CACHE.get(k);
}
function rowText(it) {
  if (it.generic) return [placeName(it.pos) || it.title, catLabel(it.cat)];
  return [it.title, it.sub && it.sub !== it.title ? it.sub : (placeName(it.pos) || catLabel(it.cat))];
}

/* gear: a point where each weapon / armour / accessory comes from (quest reward, found at, recipe) */
let GEAR = null, GEAR_FOR = null;
function gearCat(it) {
  if (it.cat === 'weapon') return 'gear_weapon';
  if (it.cat === 'armor') return 'gear_armor';
  if (it.cat === 'shield') return 'gear_shield';
  if (it.cat === 'accessory') return 'gear_accessory';
  if (it.cat === 'abyss') return 'gear_abyss';
  return 'gear_other';
}
function gearPoints() {
  if (GEAR && GEAR_FOR === S.cat) return GEAR;
  GEAR_FOR = S.cat; GEAR = [];
  const seen = new Set();
  for (const it of S.cat.items || []) {
    if (it.cat === 'home' || it.cat === 'steed') continue;  // not gear
    let pos = null, how = '', q = null;
    for (const mk of it.src || []) {
      const m = mission(mk), top = m && (topMission(mk) || m), qq = top && quest(top.quest);
      const p = m?.pos || top?.pos || qq?.pos;
      if (p) { pos = p; q = qq; how = t('reward_of') + ': ' + (qq?.title || missionTitle(m) || ''); break; }
    }
    if (it.at) { const n = it.at.map(nodeBy).find(x => x?.pos); if (n) { pos = n.pos; how = t('found_at') + ': ' + n.title; } }
    if (!pos && it.know) { const kn = S.cat.knowledge[it.know]; const n = kn && (kn.at || []).map(nodeBy).find(x => x?.pos); if (n) { pos = n.pos; how = t('found_at') + ': ' + n.title; } }
    if (!pos && it.recipe) { const kn = S.cat.knowledge[it.recipe]; const n = kn && (kn.at || []).map(nodeBy).find(x => x?.pos); if (n) { pos = n.pos; how = t('it_craft') + ': ' + (kn.title || '') + ' · ' + n.title; } }
    if (!pos) continue;
    const k = it.title + '|' + pos.join(',');
    if (seen.has(k)) continue; seen.add(k);
    GEAR.push({ cat: gearCat(it), pos, title: it.title, sub: how, item: it.key, quest: q?.key, done: false, trackable: true });
  }
  return GEAR;
}

/* Tiles drawn 1px larger so neighbours overlap: no hairline seams at fractional zoom. */
const SeamlessTiles = L.TileLayer.extend({
  // open sea is not stored: the PC server answers with the style's plain tile, a static site with a 404
  createTile(coords, done) {
    const tile = L.TileLayer.prototype.createTile.call(this, coords, done);
    tile.addEventListener('error', () => { const e = this._url.replace(/\{z\}.*$/, 'empty.jpg'); if (!tile.src.includes('empty.jpg')) tile.src = e; }, { once: true });
    return tile;
  },
  _initTile(tile) {
    L.TileLayer.prototype._initTile.call(this, tile);
    const s = this.getTileSize();
    tile.style.width = (s.x + 1) + 'px'; tile.style.height = (s.y + 1) + 'px';
  },
});

/* ---------- regional quest series ----------
   Wanted posters, townsfolk and merchant tales, frontier stories…: series a region offers that only
   show up in the game once you pick them up from a board or an NPC. The catalog has them all, and
   the save says, mission by mission, whether it was picked up (a step done), finished, or not yet. */
const SERIES = ['Wanted', 'CitizenStory', 'MerchantStory', 'Daily', 'FinaleStory', 'FriendStory', 'Research'];
/* the kingdom a series belongs to comes from its name (Quest_Node_Her_…): the positions the
   catalog has for these quests come from stage rows and are not reliable */
const SERIES_KINGDOM = { Crim: [3, 17], Her: [4], Cal: [4], Del: [5], Dem: [6], Kwe: [2, 12] };
function seriesKind(q) {
  if (!q?.name || !/^Quest_(Node|Faction)_/.test(q.name)) return null;
  const k = q.name.split('_').pop();
  return SERIES.includes(k) ? k : null;
}
function seriesKingdoms(q) {
  for (const part of q.name.split('_')) if (SERIES_KINGDOM[part]) return SERIES_KINGDOM[part];
  return [];
}
function seriesState(mk, qk) {
  const v = S.view || {}, m = mission(mk);
  if (v.missions?.[mk] === DONE || v.quests?.[qk] === DONE) return 'done';
  return (m?.steps || []).some(s => v.missions?.[s] === DONE) ? 'doing' : 'todo';
}
/* wanted posters: read the poster, capture, turn in. The first step done = the poster is in the bag */
function wantedState(p) {
  const s = seriesState(p.mission, p.quest);
  if (s !== 'doing') return s === 'done' ? 'done' : 'poster';
  return S.view.missions?.[mission(p.mission).steps?.[1]] === DONE ? 'turnin' : 'hunting';
}
let WANTED = null;  // the poster's mission -> where its criminal roams
function wantedPoint(mk) {
  if (WANTED?.cat !== S.cat) WANTED = { cat: S.cat, m: new Map((S.cat.points?.wanted || []).map(p => [p.mission, p])) };
  return WANTED.m.get(mk);
}
function wantedSub(p) {
  const q = quest(p.quest);
  return [q?.title, t('wanted_' + wantedState(p))].filter(Boolean).join(' · ');
}
/* every series quest with its kingdom and counts */
function seriesQuests() {
  const cat = S.cat; if (!cat) return [];
  const out = [];
  for (const q of Object.values(cat.quests)) {
    const kind = seriesKind(q); if (!kind || !q.title) continue;
    const g = { q, kind, ks: seriesKingdoms(q), todo: 0, doing: 0, done: 0 };
    if (!g.ks.length) continue;
    for (const mk of q.missions || []) {
      const m = mission(mk); if (!m || m.parent) continue;
      g[seriesState(mk, q.key)]++;
    }
    if (g.todo + g.doing + g.done) out.push(g);
  }
  return out;
}
/* The series of the kingdom the player (or, without a save, the map) is in that still have
   something to do: a hint on the map with how many, of which kind, and where to get them. */
function wantedHint() {
  const el = $('#mapHint'); if (!el || !S.map) return;
  const pl = S.view?.player, c = S.map.getCenter();
  const ref = pl ? [pl.x, pl.z] : [c.lng, c.lat];
  const hide = () => el.classList.add('hidden');
  if (S.map._style === 'abyss' || (pl && inAbyss([pl.x, pl.y, pl.z]))) return hide();
  const reg = regionAt(ref[0], ref[1]), kingdom = reg?.kingdom;
  if (!kingdom) return hide();
  const off = S.ui.wantedOff || (S.ui.wantedOff = new Set());
  const near = seriesQuests().filter(g => g.ks.includes(kingdom) && !off.has(g.q.key) && g.todo + g.doing > 0);
  if (!near.length) return hide();
  const by = {};
  for (const g of near) {
    const k = by[g.kind] || (by[g.kind] = { todo: 0, doing: 0, done: 0 });
    k.todo += g.todo; k.doing += g.doing; k.done += g.done;
  }
  const manual = isManual();
  const todo = near.reduce((n, g) => n + g.todo, 0), doing = near.reduce((n, g) => n + g.doing, 0);
  const kinds = SERIES.filter(k => by[k]);
  const place = reg.chain?.[reg.chain.length - 1] || '';
  const title = manual ? t('sh_title_manual', { n: todo + doing, r: place }) : todo ? t('sh_title', { n: todo, r: place }) : t('sh_title_doing', { n: doing, r: place });
  const rows = kinds.map(k => {
    const x = by[k], n = manual ? x.todo + x.doing : x.todo || x.doing;
    const extra = [!manual && x.todo && x.doing ? t('sh_doing', { n: x.doing }) : '', !manual && !x.todo ? t('sh_doing_only') : '', x.done ? t('sh_done', { n: x.done }) : ''].filter(Boolean).join(' · ');
    return `<li><b>${n}</b> ${t('ser_' + k)}${extra ? `<em> · ${extra}</em>` : ''}</li>`;
  }).join('');
  const tip = manual ? t('sh_tip_manual') : !todo ? t('sh_tip_doing') : by.Wanted?.todo ? t('sh_tip_wanted') : t('sh_tip');
  el.classList.remove('hidden');
  el.innerHTML = `${badgeHTML(kinds.length === 1 && kinds[0] === 'Wanted' ? 'wanted' : 'quests', 30)}<div class="grow"><b>${esc(title)}</b>
    <ul class="mh-list">${rows}</ul><small>${tip}</small></div>
    <div class="mh-actions">${by.Wanted ? `<button class="btn small primary" id="whShow">${IC.target}${t('wh_show')}</button>` : ''}<button class="icon-btn small" id="whOff" title="${t('close')}">${IC.close}</button></div>`;
  $('#whOff').onclick = () => { near.forEach(g => off.add(g.q.key)); hide(); };
  const sh = $('#whShow');
  if (sh) sh.onclick = () => {
    // the wanted criminals of this kingdom: their routes are the one reliable place of a series
    const qs = new Set(near.filter(g => g.kind === 'Wanted').map(g => g.q.key));
    const pts = (S.cat.points?.wanted || []).filter(p => qs.has(p.quest) && wantedState(p) !== 'done');
    if (!pts.length) return;
    if (!catOn('wanted')) { saveMapPrefs({ cats: { ...mapPrefs().cats, wanted: true } }); S.mapLayer.setItems(filteredItems()); renderMapSide(); }
    followOff();
    S.map.fitBounds(L.latLngBounds(pts.map(p => [p.pos[2], p.pos[0]])).pad(0.2), { maxZoom: 5 });
  };
}

/* Warm the browser cache with the next zoom level of what is on screen, once the map rests:
   zooming in then shows sharp tiles at once. */
const PREF = { timer: 0, done: new Set() };
function prefetchTiles(map, P) {
  clearTimeout(PREF.timer);
  PREF.timer = setTimeout(() => {
    if (!map._loaded || !map._tiles) return;
    const z = map.getZoom(), n = Math.min(P.maxZoom, Math.round(z) + 1);
    if (n <= Math.round(z)) return;
    const b = map.getPixelBounds(), f = Math.pow(2, n - z), ts = P.tile;
    const x0 = Math.floor(b.min.x * f / ts), x1 = Math.floor(b.max.x * f / ts), y0 = Math.floor(b.min.y * f / ts), y1 = Math.floor(b.max.y * f / ts);
    if ((x1 - x0 + 1) * (y1 - y0 + 1) > 80) return;
    for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) {
      const u = `map/${map._style}/${n}/${x}_${y}.jpg?v=${P.version}`;
      if (PREF.done.has(u)) continue;
      PREF.done.add(u);
      const im = new Image(); im.decoding = 'async'; im.src = u;
    }
  }, 350);
}

/* ---------- regions (from map.json + regions.png) ---------- */
const REG = { img: null, w: 0, subs: {}, masks: {} };
function loadRegions() {
  const R = S.mapMeta?.regions;
  REG.img = null; REG.subs = {}; REG.masks = {};
  if (!R || !R.px) return;
  for (const s of R.subs) REG.subs[s.i] = s;
  const im = new Image();
  im.onload = () => {
    const c = document.createElement('canvas'); c.width = im.width; c.height = im.height;
    const g = c.getContext('2d'); g.drawImage(im, 0, 0);
    REG.img = g.getImageData(0, 0, im.width, im.height).data; REG.w = im.width;
  };
  im.src = 'map/regions.png?v=' + S.mapMeta.version;
}
/* the game's place titles: map/titles/<i>.png, w x h world units centred on `at` (world x, z).
   Tier 1 (kingdoms, domains, seas) reads zoomed out, tier 2 (forests, rivers, hills) zoomed in,
   tier 3 is the Abyss's. */
const TIT = {};
function titleAlpha(tier, z) {
  if (tier === 1) return Math.max(0, Math.min(1, (6.5 - z) / 0.7));
  if (tier === 2) return 0.7 * Math.max(0, Math.min(1, (z - 5.6) / 0.5, (7.2 - z) / 0.5));
  return 1;
}
function drawTitles(g, map, z, surface, size, redraw) {
  const T = S.mapMeta.titles, v = S.mapMeta.version;
  const o = map.latLngToContainerPoint([0, 0]), k = (map.latLngToContainerPoint([0, 1000]).x - o.x) / 1000;
  g.imageSmoothingEnabled = true;
  for (const t of T) {
    if ((t.tier === 3) === surface) continue;
    const f = t.tier === 2 ? 0.55 : 1;  // the land's feature names are written small
    const a = titleAlpha(t.tier, z), w = t.w * k * f, h = t.h * k * f;
    if (a <= 0.02 || w < 28 || w > 1400) continue;
    const p = map.latLngToContainerPoint([t.at[1], t.at[0]]);
    if (p.x + w / 2 < 0 || p.y + h / 2 < 0 || p.x - w / 2 > size.x || p.y - h / 2 > size.y) continue;
    let im = TIT[t.i];
    if (!im) { im = TIT[t.i] = new Image(); im.decoding = 'async'; im.onload = redraw; im.src = `map/titles/${t.i}.png?v=${v}`; }
    if (!im.complete || !im.naturalWidth) continue;
    g.globalAlpha = a; g.drawImage(im, p.x - w / 2, p.y - h / 2, w, h);
  }
  g.globalAlpha = 1;
}
/* region borders: world-space polylines (map/borders.json), stroked with the map's own transform */
const BORD = { paths: null };
function loadBorders() {
  BORD.paths = null;
  if (!S.mapMeta?.regions) return;
  fetch('map/borders.json?v=' + S.mapMeta.version).then(r => r.ok ? r.json() : null).then(j => {
    if (!j?.lines) return;
    // grouped by class and by 4096-unit cell (with each cell's bounds), so a frame only strokes
    // the borders on screen
    const paths = {};
    for (const [cls, f] of j.lines) {
      let x0 = 1e9, z0 = 1e9, x1 = -1e9, z1 = -1e9;
      for (let i = 0; i < f.length; i += 2) { x0 = Math.min(x0, f[i]); x1 = Math.max(x1, f[i]); z0 = Math.min(z0, f[i + 1]); z1 = Math.max(z1, f[i + 1]); }
      const key = Math.floor((x0 + x1) / 8192) + ',' + Math.floor((z0 + z1) / 8192);
      const byCell = paths[cls] || (paths[cls] = {});
      const c = byCell[key] || (byCell[key] = { p: new Path2D(), x0, z0, x1, z1 });
      c.x0 = Math.min(c.x0, x0); c.x1 = Math.max(c.x1, x1); c.z0 = Math.min(c.z0, z0); c.z1 = Math.max(c.z1, z1);
      c.p.moveTo(f[0], f[1]);
      for (let i = 2; i < f.length; i += 2) c.p.lineTo(f[i], f[i + 1]);
    }
    BORD.paths = paths;
    S.mapLayer?.schedule();
  }).catch(() => {});
}
/* "as you progress": areas the save's map fog has not touched are greyed like the game's locked land */
const FOG_FRAME = [-23579, 16410, 11301, -18470];  // the grid of the save's map fog in the world; a map from the website does not carry it
const VEIL = { key: null, img: null, tinted: {} };
function veilCanvas(style) {
  const key = S.view?.fog;
  if (!key) return null;
  if (VEIL.key !== key) {
    VEIL.key = key; VEIL.img = null; VEIL.tinted = {};
    if (SITE_MODE) { siteVeil().then(c => { if (c && VEIL.key === key) { VEIL.img = c; S.mapLayer?.schedule(); } }).catch(console.error); return null; }
    const im = new Image();
    im.onload = () => { if (VEIL.key === key) { VEIL.img = im; S.mapLayer?.schedule(); } };
    im.src = 'api/fog.png?k=' + encodeURIComponent(key);
  }
  if (!VEIL.img) return null;
  if (!VEIL.tinted[style]) {
    const c = document.createElement('canvas'); c.width = VEIL.img.width; c.height = VEIL.img.height;
    const g = c.getContext('2d'); g.drawImage(VEIL.img, 0, 0);
    g.globalCompositeOperation = 'source-in';
    g.fillStyle = style === 'relief' ? 'rgba(20,22,24,.5)' : 'rgba(118,122,122,.34)';  // the game: unexplored land a shade darker
    g.fillRect(0, 0, c.width, c.height);
    VEIL.tinted[style] = c;
  }
  return VEIL.tinted[style];
}
/* 1 kingdom … 4: [width px, alpha, min zoom] */
const BORD_STYLE = { 1: [0.8, 0.45, 3.4], 2: [1.15, 0.8, 0], 3: [1.7, 0.95, 0] };
function drawBorders(g, map, dpr) {
  if (!BORD.paths) return;
  const z = map.getZoom();
  const p0 = map.latLngToContainerPoint([0, 0]), p1 = map.latLngToContainerPoint([1000, 1000]);
  const sx = (p1.x - p0.x) / 1000, sz = (p1.y - p0.y) / 1000;
  g.save();
  g.setTransform(dpr * sx, 0, 0, dpr * sz, dpr * p0.x, dpr * p0.y);
  g.lineJoin = 'round'; g.lineCap = 'round';
  const size = map.getSize(), a0 = map.containerPointToLatLng([0, 0]), a1 = map.containerPointToLatLng([size.x, size.y]);
  const vx0 = Math.min(a0.lng, a1.lng), vx1 = Math.max(a0.lng, a1.lng), vz0 = Math.min(a0.lat, a1.lat), vz1 = Math.max(a0.lat, a1.lat);
  for (const [cls, cells] of Object.entries(BORD.paths)) {
    const [w, a, zmin] = BORD_STYLE[cls] || BORD_STYLE[2];
    if (z < zmin) continue;
    g.lineWidth = w * (z > 6 ? 1.25 : 1) / Math.abs(sx);
    g.strokeStyle = map._style === 'relief' ? `rgba(240,226,190,${a * 0.8})` : `rgba(150,132,98,${a})`;
    for (const c of Object.values(cells)) if (c.x1 >= vx0 && c.x0 <= vx1 && c.z1 >= vz0 && c.z0 <= vz1) g.stroke(c.p);
  }
  g.restore();
}
function regionIndex(x, z) {
  if (!REG.img || !S.mapMeta) return 0;
  const B = S.mapMeta.bounds, span = B[1][1] - B[0][1];
  const px = Math.floor((x - B[0][1]) / span * REG.w), py = Math.floor((B[1][0] - z) / span * REG.w);
  if (px < 0 || py < 0 || px >= REG.w || py >= REG.w) return 0;
  const o = (py * REG.w + px) * 4;
  return REG.img[o] + REG.img[o + 1] * 256;
}
/* Where a region's name is written. A region named after its settlement (Pailune, Beighen,
   Odeck…) gets its name on the settlement itself, like the game's map, not in the middle of
   the region's area, which can lie far from the town. */
function labelAt(s) {
  if (s._anchor !== undefined && s._anchorFor === S.cat) return s._anchor;
  let at = s.at;
  const want = (s.title || '').toLowerCase();
  if (S.cat?.nodes && REG.img && want) {
    let best = null, bd = 4000;
    for (const n of S.cat.nodes) {
      if (!n.pos || (n.title || '').toLowerCase() !== want) continue;
      const d = Math.hypot(n.pos[0] - s.at[0], n.pos[2] - s.at[1]);
      if (d < bd && regionIndex(n.pos[0], n.pos[2]) === s.i) { bd = d; best = n; }
    }
    if (best) at = [best.pos[0], best.pos[2]];
  }
  if (REG.img && S.cat) { s._anchor = at; s._anchorFor = S.cat; }
  return at;
}
const regTitle = b => S.cat?.regions?.[b.key]?.title || b.title;
/* the map's regions are drawn once; their names follow the catalog's language */
let REG_LOC = { cat: null, m: {} };
function regionAt(x, z) {
  return regionSub(regionIndex(x, z));
}
function regionSub(i) {
  const s = i ? REG.subs[i] : null;
  if (!s) return null;
  const R = S.cat?.regions;
  if (!R || !R[s.key]?.title) return s;
  if (REG_LOC.cat !== S.cat) REG_LOC = { cat: S.cat, m: {} };
  if (!REG_LOC.m[i]) {
    const chain = [];
    for (let k = s.key, n = 0; R[k] && R[k].level >= 4 && n < 6; k = R[k].parent, n++) if (R[k].title && chain[chain.length - 1] !== R[k].title) chain.push(R[k].title);
    REG_LOC.m[i] = { ...s, title: R[s.key].title, chain: chain.length ? chain : s.chain };
  }
  return REG_LOC.m[i];
}
function regionMask(i, color) {
  const key = i + color;
  if (REG.masks[key]) return REG.masks[key];
  const w = REG.w, c = document.createElement('canvas'); c.width = w; c.height = w;
  const g = c.getContext('2d'), id = g.createImageData(w, w), d = id.data, src = REG.img;
  const [r, gg, b] = [parseInt(color.slice(1, 3), 16), parseInt(color.slice(3, 5), 16), parseInt(color.slice(5, 7), 16)];
  for (let p = 0; p < w * w; p++) {
    const o = p * 4;
    if (src[o] + src[o + 1] * 256 === i) { d[o] = r; d[o + 1] = gg; d[o + 2] = b; d[o + 3] = 70; }
  }
  g.putImageData(id, 0, 0);
  REG.masks = { [key]: c };  // keep one
  return c;
}

/* ---------- the game's own map icons (cut from its UI atlases into the map cache) ---------- */
const ICONS = {};
let iconsFor = null;
function loadIcons() {
  const v = S.mapMeta?.version;
  if (!S.mapMeta?.icons || iconsFor === v) return;
  iconsFor = v;
  fetch('map/icons/icons.json?v=' + v).then(r => r.ok ? r.json() : {}).then(meta => {
    for (const [id, info] of Object.entries(meta || {})) {
      for (const k of info.done ? [id, id + '_done'] : [id]) {
        const im = new Image();
        im.onload = () => { ICONS[k] = im; for (const key in SPR) delete SPR[key]; S.mapLayer?.schedule(); };
        im.src = `map/icons/${k}.png?v=${v}`;
      }
    }
  }).catch(() => {});
}
function iconURL(catId) { return S.mapMeta?.icons && !CATBY[catId]?.group?.startsWith('gear') && !['pin', 'community', 'ocean_ruins', 'vein'].includes(catId) ? `map/icons/${catId}.png?v=${S.mapMeta.version}` : null; }

/* ---------- sprites ---------- */
const SPR = {};
function sprite(catId, done, size) {
  const key = catId + (done ? 'd' : '') + size;
  if (SPR[key]) return SPR[key];
  const c = CATBY[catId], dpr = window.devicePixelRatio || 1;
  if (ICONS[catId]) {
    const px = Math.round(size * dpr), cv = document.createElement('canvas');
    cv.width = cv.height = px + 4 * dpr;
    const g = cv.getContext('2d'); g.scale(dpr, dpr);
    const open = done && ICONS[catId + '_done'];
    g.shadowColor = 'rgba(0,0,0,.35)'; g.shadowBlur = 3; g.shadowOffsetY = 1;
    if (done && !open) { g.globalAlpha = 0.5; g.filter = 'grayscale(1)'; }
    g.drawImage(open || ICONS[catId], 2, 2, size, size);
    g.filter = 'none'; g.globalAlpha = 1; g.shadowColor = 'transparent';
    if (done) {
      const r = size / 2, cx = r + 2, cy = r + 2;
      g.beginPath(); g.arc(cx + r * .62, cy + r * .62, r * .36, 0, Math.PI * 2); g.fillStyle = '#4caf50'; g.fill();
      g.lineWidth = 1.3; g.strokeStyle = '#fff'; g.beginPath();
      g.moveTo(cx + r * .47, cy + r * .63); g.lineTo(cx + r * .58, cy + r * .74); g.lineTo(cx + r * .78, cy + r * .5); g.stroke();
    }
    SPR[key] = cv;
    return cv;
  }
  const px = Math.round(size * dpr), cv = document.createElement('canvas');
  cv.width = cv.height = px + 2 * dpr;
  const g = cv.getContext('2d'); g.scale(dpr, dpr);
  const r = size / 2, cx = r + 1, cy = r + 1, place = c.group === 'places';
  g.beginPath(); g.arc(cx, cy, r, 0, Math.PI * 2);
  g.fillStyle = done ? (place ? '#2a2a2a' : '#555') : (place ? '#1d1a16' : c.color);
  g.fill();
  g.lineWidth = 1.5; g.strokeStyle = done ? 'rgba(255,255,255,.35)' : place ? c.color : 'rgba(0,0,0,.55)'; g.stroke();
  if (catId === 'tracked') { g.lineWidth = 2; g.strokeStyle = '#fff'; g.stroke(); }
  const s = size * 0.6 / 24;
  g.save(); g.translate(cx - 12 * s, cy - 12 * s); g.scale(s, s);
  g.lineWidth = 2.2; g.lineCap = 'round'; g.lineJoin = 'round';
  g.strokeStyle = done ? 'rgba(255,255,255,.55)' : place ? c.color : '#fff';
  g.stroke(new Path2D(GLYPH[catId] || GLYPH.place));
  g.restore();
  if (done) {
    g.beginPath(); g.arc(cx + r * .62, cy + r * .62, r * .42, 0, Math.PI * 2); g.fillStyle = '#4caf50'; g.fill();
    g.lineWidth = 1.4; g.strokeStyle = '#fff'; g.beginPath();
    g.moveTo(cx + r * .45, cy + r * .63); g.lineTo(cx + r * .58, cy + r * .76); g.lineTo(cx + r * .8, cy + r * .48); g.stroke();
  }
  SPR[key] = cv;
  return cv;
}
function badgeHTML(catId, size = 22) {
  const c = CATBY[catId]; if (!c) return '';
  const u = iconURL(catId);
  if (u) return `<img class="mbadge-img" src="${u}" alt="" width="${size}" height="${size}" onerror="this.replaceWith(document.createElement('span'))">`;
  const place = c.group === 'places';
  return `<span class="mbadge ${place ? 'place' : ''}" style="--c:${c.color};width:${size}px;height:${size}px"><svg viewBox="0 0 24 24"><path d="${GLYPH[catId] || GLYPH.place}"/></svg></span>`;
}

/* ---------- canvas layer ---------- */
const MarkerCanvas = L.Layer.extend({
  initialize(opts) { this.o = opts; this.items = []; this.drawn = []; this.hover = null; this.hoverReg = 0; },
  onAdd(map) {
    this._map = map; map._mk = this;
    const c = this.c = L.DomUtil.create('canvas', 'mk-canvas');
    map.getContainer().appendChild(c);
    this._raf = null;
    map.on('move', this.drawNow, this);  // same frame as the tiles: markers never trail the map
    map.on('zoom resize viewreset', this.schedule, this);
    map.on('zoomstart', () => { c.style.opacity = 0; }, this);
    map.on('zoomend', () => { c.style.opacity = 1; this.schedule(); }, this);
    map.on('mousemove', this._move, this);
    map.on('mouseout', () => { this.hover = null; this.hoverReg = 0; this.o.onHoverRegion?.(null); this.schedule(); }, this);
    map.on('click', this._click, this);
    this.schedule();
  },
  onRemove(map) { map.off(null, null, this); this.c.remove(); },
  setItems(items) { this.items = items; this.schedule(); },
  schedule() { if (!this._raf) this._raf = requestAnimationFrame(() => { this._raf = null; this.draw(); }); },
  drawNow() { if (this._map?._animatingZoom) return; if (this._raf) { cancelAnimationFrame(this._raf); this._raf = null; } this.draw(); },
  draw() {
    const map = this._map; if (!map) return;
    const size = map.getSize(), dpr = window.devicePixelRatio || 1, c = this.c;
    if (c.width !== size.x * dpr || c.height !== size.y * dpr) { c.width = size.x * dpr; c.height = size.y * dpr; c.style.width = size.x + 'px'; c.style.height = size.y + 'px'; }
    const g = c.getContext('2d');
    g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, size.x, size.y);
    const z = map.getZoom(), o = this.o, pref = o.prefs();
    const surface = map._style !== 'abyss';
    if (surface && pref.reveal === 'progress' && !this.o.noBorders) {
      const vc = veilCanvas(map._style), F = S.mapMeta?.fogFrame || FOG_FRAME;
      if (vc && F) {  // F: [x0, z0, x1, z1] of the game's region bitmap
        const a = map.latLngToContainerPoint([F[1], F[0]]), b = map.latLngToContainerPoint([F[3], F[2]]);
        g.imageSmoothingEnabled = true; g.drawImage(vc, a.x, a.y, b.x - a.x, b.y - a.y);
      }
    }
    // hovered region
    if (this.hoverReg && REG.img && pref.regions !== false && surface) {
      const B = S.mapMeta.bounds;
      const a = map.latLngToContainerPoint([B[1][0], B[0][1]]), b = map.latLngToContainerPoint([B[0][0], B[1][1]]);
      g.imageSmoothingEnabled = true;
      g.drawImage(regionMask(this.hoverReg, getComputedStyle(document.body).getPropertyValue('--map-hl').trim() || '#f2c14e'), a.x, a.y, b.x - a.x, b.y - a.y);
    }
    if (pref.regions !== false && surface && map._wantBorders !== false && !this.o.noBorders) drawBorders(g, map, dpr);
    // the game's own place titles (its images, where its map puts them), under the markers
    if (pref.regions !== false && S.mapMeta?.titles?.length) drawTitles(g, map, z, surface, size, () => this.schedule());
    // markers: higher priority claims space first; crowded ones become small dots
    const sz = z < 1.5 ? 14 : z < 2.5 ? 16 : z < 3.5 ? 19 : z < 4.5 ? 23 : 27;
    const pad = 20, drawn = [], dots = [];
    // the player is drawn last, on top; markers right under the arrow are faded so it always reads
    const pl = o.player !== false && S.view?.player ? S.view.player : null;
    const pp = pl ? map.latLngToContainerPoint([pl.z, pl.x]) : null;
    const nearPl = (x, y) => pp && Math.abs(x - pp.x) < 22 && Math.abs(y - pp.y) < 22;
    const PRI = { progress: 0, explore: 1, dlc: 1, places: 2 };
    // tracked first; then collectibles and active objectives alike; places last
    // cities and castles are landmarks: they keep their icon (never a dot); villages and ports
    // come right after the collectibles, other places last
    const LAND = { city: -0.6, castle: -0.5, village: 1.5, port: 1.6 };
    const pri = it => it.cat === 'tracked' || it.cat === 'pin' ? -1 : it.cat === 'active' ? 1 : LAND[it.cat] ?? PRI[CATBY[it.cat].group];
    // Which markers get an icon and which become a dot is decided once per zoom level, in world
    // pixels, over every marker: panning never changes it, so icons do not flicker while dragging
    // and each frame only draws what is on screen.
    let L0 = this._lay;
    if (!L0 || L0.items !== this.items || L0.z !== z) {
      const list = this.items.slice().sort((a, b) => pri(a) - pri(b) || a.done - b.done);
      const cell = sz + 8, grid = new Map(), declutter = z < 5.75, all = [];
      const near = (x, y, r) => {
        const cx = Math.floor(x / cell), cy = Math.floor(y / cell);
        for (let i = cx - 1; i <= cx + 1; i++) for (let j = cy - 1; j <= cy + 1; j++) {
          const arr = grid.get(i * 65536 + j); if (!arr) continue;
          for (const o of arr) if (Math.abs(o.X - x) < r && Math.abs(o.Y - y) < r) return true;
        }
        return false;
      };
      for (const it of list) {
        const P = map.project([it.pos[2], it.pos[0]], z);
        const s = it.cat === 'tracked' ? sz + 8 : it.cat === 'active' ? sz - 2 : CATBY[it.cat].group === 'places' && it.cat !== 'castle' && it.cat !== 'city' ? sz - 3 : sz;
        if (declutter && it.cat !== 'tracked' && it.cat !== 'city' && it.cat !== 'castle' && near(P.x, P.y, s * 0.92)) { all.push({ it, X: P.x, Y: P.y, dot: true }); continue; }
        const d = { it, X: P.x, Y: P.y, r: s / 2 + 3, s };
        all.push(d);
        const k = Math.floor(P.x / cell) * 65536 + Math.floor(P.y / cell);
        (grid.get(k) || grid.set(k, []).get(k)).push(d);
      }
      L0 = this._lay = { items: this.items, z, all };
    }
    const org = map.project(map.containerPointToLatLng([0, 0]), z);
    for (const d0 of L0.all) {
      const x = d0.X - org.x, y = d0.Y - org.y;
      if (x < -pad || y < -pad || x > size.x + pad || y > size.y + pad) continue;
      if (d0.dot) dots.push({ it: d0.it, x, y });
      else drawn.push({ it: d0.it, x, y, r: d0.r, s: d0.s });
    }
    for (const d of dots) {
      if (nearPl(d.x, d.y)) continue;
      g.beginPath(); g.arc(d.x, d.y, z < 2.5 ? 2.6 : 3.4, 0, Math.PI * 2);
      g.fillStyle = d.it.done ? 'rgba(120,120,120,.8)' : CATBY[d.it.cat].color; g.fill();
      g.lineWidth = 1; g.strokeStyle = 'rgba(0,0,0,.6)'; g.stroke();
    }
    for (let i = drawn.length - 1; i >= 0; i--) {
      const d = drawn[i], sp = sprite(d.it.cat, d.it.done, d.s), w = sp.width / dpr;
      g.globalAlpha = nearPl(d.x, d.y) && d.it.cat !== 'tracked' ? 0.3 : d.it.done ? 0.8 : 1;
      g.drawImage(sp, d.x - w / 2, d.y - w / 2, w, w);
    }
    g.globalAlpha = 1;
    for (const d of drawn) if (d.it.help && !d.it.done) {  // someone wrote how to do this one
      g.beginPath(); g.arc(d.x + d.s * .36, d.y - d.s * .36, Math.max(3.5, d.s * .15), 0, Math.PI * 2); g.fillStyle = CATBY.community.color; g.fill(); g.lineWidth = 1.5; g.strokeStyle = '#111'; g.stroke();
    }
    // selected / hovered ring
    for (const sel of [this.o.selected?.(), this.hover?.it]) {
      if (!sel) continue;
      const p = map.latLngToContainerPoint([sel.pos[2], sel.pos[0]]);
      g.beginPath(); g.arc(p.x, p.y, sz / 2 + 6, 0, Math.PI * 2); g.lineWidth = 2.5; g.strokeStyle = '#fff'; g.stroke();
    }
    // region names above the markers, so the map always reads
    this._regionBoxes = [];
    if (pref.regions !== false && S.mapMeta?.regions && surface) this.drawRegions(g, z, size);
    // names (with collision avoidance)
    if (pref.names !== false && z >= 4.5) this.drawNames(g, drawn, z, size, pp);
    if (pl) for (const h of otherHeroes()) if (inAbyss([h.x, h.y, h.z]) === (layerOf(map._style) === 'abyss')) this.drawHero(g, map.latLngToContainerPoint([h.z, h.x]), t('char_' + h.id));
    if (pp && pp.x > -30 && pp.y > -30 && pp.x < size.x + 30 && pp.y < size.y + 30) this.drawPlayer(g, pp, pl.yaw || 0);
    this.drawn = drawn;
  },
  /* the other playable characters: a small dot with the name */
  drawHero(g, p, name) {
    g.save();
    g.beginPath(); g.arc(p.x, p.y, 6, 0, Math.PI * 2);
    g.fillStyle = getComputedStyle(document.body).getPropertyValue('--player').trim() || '#3fd0ff'; g.fill();
    g.lineWidth = 2; g.strokeStyle = '#fff'; g.stroke();
    g.font = '600 12px "Segoe UI",system-ui,sans-serif'; g.textAlign = 'center'; g.textBaseline = 'bottom';
    g.lineWidth = 3; g.lineJoin = 'round'; g.strokeStyle = 'rgba(10,12,16,.9)'; g.strokeText(name, p.x, p.y - 9);
    g.fillStyle = '#fff'; g.fillText(name, p.x, p.y - 9);
    g.restore();
  },
  drawPlayer(g, p, yaw) {
    const css = getComputedStyle(document.body);
    const col = css.getPropertyValue('--player').trim() || '#3fd0ff';
    g.save();
    g.beginPath(); g.arc(p.x, p.y, 17, 0, Math.PI * 2);
    const grd = g.createRadialGradient(p.x, p.y, 4, p.x, p.y, 17);
    grd.addColorStop(0, col + 'aa'); grd.addColorStop(1, col + '00');
    g.fillStyle = grd; g.fill();
    g.beginPath(); g.arc(p.x, p.y, 10.5, 0, Math.PI * 2);
    g.fillStyle = 'rgba(10,14,20,.85)'; g.fill(); g.lineWidth = 2; g.strokeStyle = '#fff'; g.stroke();
    g.translate(p.x, p.y); g.rotate(yaw * Math.PI / 180);  // yaw: compass heading, clockwise from north (+z), 90 = east (+x)
    g.beginPath(); g.moveTo(0, -8.5); g.lineTo(6, 6); g.lineTo(0, 3); g.lineTo(-6, 6); g.closePath();
    g.fillStyle = col; g.fill(); g.lineWidth = 1; g.strokeStyle = 'rgba(0,0,0,.6)'; g.stroke();
    g.restore();
  },
  drawRegions(g, z, size) {
    const map = this._map, R = S.mapMeta.regions, boxes = [];
    if (S.mapMeta.titles?.length) { this._regionBoxes = boxes; return; }  // the game's titles name the map
    const game = map._style === 'game';  // the game's map: spaced grey capitals, no outline
    const put = (txt, at, font, color, spacing, alpha) => {
      const p = map.latLngToContainerPoint([at[1], at[0]]);
      if (p.x < -200 || p.y < -50 || p.x > size.x + 200 || p.y > size.y + 50) return;
      g.font = font; g.letterSpacing = spacing + 'px';
      const w = g.measureText(txt).width, h = 16, box = [p.x - w / 2 - 4, p.y - h / 2, w + 8, h];
      if (box[0] < 2 || box[1] < 2 || box[0] + box[2] > size.x - 2 || box[1] + box[3] > size.y - 2) return;
      if (boxes.some(b => b[0] < box[0] + box[2] && box[0] < b[0] + b[2] && b[1] < box[1] + box[3] && box[1] < b[1] + b[3])) return;
      boxes.push(box);
      g.globalAlpha = alpha; g.textAlign = 'center'; g.textBaseline = 'middle';
      if (game) { g.lineWidth = 3; g.lineJoin = 'round'; g.strokeStyle = 'rgba(214,213,208,.55)'; g.strokeText(txt, p.x, p.y); }
      else { g.lineWidth = 4.5; g.lineJoin = 'round'; g.strokeStyle = 'rgba(20,14,8,.9)'; g.strokeText(txt, p.x, p.y); }
      g.fillStyle = color; g.fillText(txt, p.x, p.y);
      g.globalAlpha = 1; g.letterSpacing = '0px';
    };
    const serif = '"Cinzel","Trajan Pro","Palatino Linotype","Book Antiqua",Georgia,serif';
    const ink = game ? ['#6f6e67', '#6f6e67', '#5d5c56'] : ['#f4dc9c', '#efe3c6', '#f2ead6'];
    if (z < 3.2) for (const b of R.big.filter(b => b.level === 4)) put(regTitle(b).toUpperCase(), b.at, `${game ? 500 : 700} ${z < 2 ? 15 : 18}px ${serif}`, ink[0], game ? 7 : 3, game ? .9 : 1);
    if (z >= 2.4 && z < 4) for (const b of R.big.filter(b => b.level === 5)) put(game ? regTitle(b).toUpperCase() : regTitle(b), b.at, `600 ${game ? 12 : 14}px ${serif}`, ink[1], game ? 3 : 1, z < 2.8 ? .75 : 1);
    if (z >= 3.4 && z < 5.3) for (const s of R.subs) put(s.title, labelAt(s), `600 ${z < 4.2 ? 12 : 13.5}px ${serif}`, ink[2], .6, .95);
    this._regionBoxes = boxes;
  },
  drawNames(g, drawn, z, size, pp) {
    const boxes = (this._regionBoxes || []).slice();
    if (pp) boxes.push([pp.x - 20, pp.y - 20, 40, 40]);
    g.font = '600 11.5px "Segoe UI Variable Text","Segoe UI",system-ui,sans-serif'; g.textBaseline = 'middle'; g.textAlign = 'left';
    const order = drawn.slice().sort((a, b) => (a.it.cat === 'tracked' ? -1 : 0) - (b.it.cat === 'tracked' ? -1 : 0));
    let n = 0;
    for (const d of order) {
      if (n > 220) break;
      const txt = d.it.generic ? '' : d.it.title; if (!txt) continue;  // a chest is a chest: its icon says it
      const w = g.measureText(txt).width;
      const cands = [[d.x + d.r + 3, d.y], [d.x - d.r - 3 - w, d.y], [d.x - w / 2, d.y + d.r + 8], [d.x - w / 2, d.y - d.r - 8]];
      for (const [x, y] of cands) {
        const box = [x - 2, y - 8, w + 4, 16];
        if (box[0] < 0 || box[0] + box[2] > size.x) continue;
        if (boxes.some(b => b[0] < box[0] + box[2] && box[0] < b[0] + b[2] && b[1] < box[1] + box[3] && box[1] < b[1] + b[3])) continue;
        if (drawn.some(o => o !== d && Math.abs(o.x - (x + w / 2)) < w / 2 + o.r && Math.abs(o.y - y) < 8 + o.r)) continue;
        boxes.push(box); n++;
        g.lineWidth = 3; g.strokeStyle = 'rgba(15,12,9,.85)'; g.strokeText(txt, x, y);
        g.fillStyle = d.it.done ? 'rgba(235,235,235,.6)' : '#fff'; g.fillText(txt, x, y);
        break;
      }
    }
  },
  _pick(pt) {
    let best = null, bd = 1e9;
    for (const d of this.drawn) { const dd = Math.hypot(d.x - pt.x, d.y - pt.y); if (dd < d.r && dd < bd) { bd = dd; best = d; } }
    return best;
  },
  _move(e) {
    const h = this._pick(e.containerPoint);
    if ((h?.it) !== (this.hover?.it)) { this.hover = h; this._map.getContainer().style.cursor = h ? 'pointer' : ''; this.schedule(); }
    const ri = regionIndex(e.latlng.lng, e.latlng.lat);
    if (ri !== this.hoverReg) { this.hoverReg = ri; this.o.onHoverRegion?.(ri ? regionSub(ri) : null); this.schedule(); }
    this.o.onMove?.(e.latlng, h?.it);
  },
  _click(e) { const h = this._pick(e.containerPoint); this.o.onPick?.(h ? h.it : null, e); },
});

/* ---------- map creation ---------- */
function mapPrefs() {
  const ml = S.status?.settings?.mapLayers || {};
  return { cats: ml.cats || {}, style: ml.v4 && ml.style ? ml.style : 'game',  /* v4: the game-drawn map replaced the old styles */ names: ml.names !== false, regions: ml.regions !== false, status: ml.status || 'remaining', onlyNow: ml.onlyNow === true, reveal: ml.reveal === 'all' ? 'all' : 'progress' };  /* like the game: what you have walked is lit */
}
function saveMapPrefs(p) { const ml = { ...(S.status?.settings?.mapLayers || {}), ...p, v4: true }; setSetting('mapLayers', ml); }
function catOn(id) { const p = mapPrefs().cats; return p[id] ?? CATBY[id].on; }

function makeMap(el, opts = {}) {
  const P = S.mapMeta;
  const CRS = L.extend({}, L.CRS.Simple, { transformation: new L.Transformation(P.a, P.b, P.c, P.d) });
  const lim = L.latLngBounds(P.limits || P.bounds);
  const map = L.map(el, { crs: CRS, minZoom: 0, maxZoom: P.maxZoom + 1.5, zoomSnap: 0.25, zoomDelta: 0.5, wheelPxPerZoomLevel: 90,
    attributionControl: false, zoomControl: false, fadeAnimation: false, maxBounds: lim.pad(0.04), maxBoundsViscosity: 1, inertia: true,
    dragging: !opts.mini, scrollWheelZoom: !opts.mini, doubleClickZoom: !opts.mini, touchZoom: !opts.mini, boxZoom: false, keyboard: !opts.mini });
  const style = opts.style || mapPrefs().style;
  map._style = style;
  map._tiles = new SeamlessTiles(`map/${style}/{z}/{x}_{y}.jpg?v=${P.version}`, { className: 'map-tiles', tileSize: P.tile, maxNativeZoom: P.maxZoom, maxZoom: P.maxZoom + 1.5, bounds: P.bounds, noWrap: true, keepBuffer: 3, updateWhenZooming: false }).addTo(map);
  map._wantBorders = !opts.mini && !opts.noBorders;  // borders are drawn by the marker canvas
  if (!opts.mini) map.on('moveend', () => prefetchTiles(map, P));
  if (style === 'abyss') el.classList.add('abyss');
  // never zoom out past the playable world; the overlay always stays filled with map
  const setMin = () => {
    if (opts.mini) return;
    const z = map.getBoundsZoom(lim, !opts.cover);
    map.setMinZoom(Math.max(0, Math.floor(z * 4) / 4));
  };
  setMin(); map.on('resize', setMin);
  const p = S.view?.player;
  if (opts.center) map.setView([opts.center[2], opts.center[0]], opts.zoom ?? 4);
  else if (p) map.setView([p.z, p.x], opts.zoom ?? 4);
  else map.fitBounds(lim);
  // the container may still be laying out: keep Leaflet's size (and tiles) in step with it
  if (window.ResizeObserver) { const ro = new ResizeObserver(() => map.invalidateSize({ pan: false })); ro.observe(el); map.on('unload', () => ro.disconnect()); }
  return map;
}
function setMapStyle(map, style) {
  if (map._style === style) return;
  map._style = style;
  map._tiles.setUrl(`map/${style}/{z}/{x}_{y}.jpg?v=${S.mapMeta.version}`);
  map.getContainer().classList.toggle('abyss', style === 'abyss');
  map._mk?.schedule();
}
/* Kliff, Damiane and Oongka each stand somewhere: the map follows one (who the save says is played, or the one chosen here) */
function otherHeroes() { const p = S.view?.player; return p?.id ? (S.view.heroes || []).filter(h => h.id !== p.id) : []; }
function heroChoices() {
  const hs = S.view?.heroes || [], p = S.view?.player;
  return hs.length < 2 || !p?.id || p.live || (REMOTE && !SITE_MODE) ? [] : hs;  // in real time it is the one being played
}
/* the follow button opens the choice of who to follow, beside it; picking the one being followed stops following */
const smartOn = () => S.status?.settings?.smartView === true;
function followOff() { S.follow = false; $('#tFollow')?.classList.remove('on'); $('#tSmart')?.classList.remove('on'); }
function setFollow(on) { S.follow = on; $('#tFollow')?.classList.toggle('on', on); $('#tSmart')?.classList.toggle('on', on && smartOn()); drawHeroPick(); if (on) updatePlayer(S.map, true); }
function openHeroPick(open) {
  const box = $('#heroPop'); if (!box) return;
  box.classList.toggle('hidden', !open); $('#tFollow')?.setAttribute('aria-expanded', String(open));
  drawHeroPick();
}
function drawHeroPick() {
  const box = $('#heroPop'); if (!box || box.classList.contains('hidden')) return;
  const hs = heroChoices(), me = S.view?.player?.id;
  if (!hs.length) { box.classList.add('hidden'); return; }
  box.innerHTML = `<small>${t('follow')}</small>` + hs.map(h => { const on = S.follow && h.id === me; return `<button data-hero="${h.id}" class="${on ? 'on' : ''}" aria-pressed="${on}">${esc(t('char_' + h.id))}</button>`; }).join('')
    + (S.status?.platform === 'windows' && !S.status.settings?.livePosition && !REMOTE ? `<p>${t('hero_save')}</p><button id="heroLive">${t('hero_live')}</button>` : '');
  if ($('#heroLive')) $('#heroLive').onclick = () => { openHeroPick(false); location.hash = '#/settings'; setTimeout(() => $('#sLive')?.scrollIntoView({ block: 'center' }), 400); };
  $$('#heroPop [data-hero]').forEach(b => b.onclick = () => pickHero(b.dataset.hero));
}
async function pickHero(id) {
  const same = S.view?.player?.id === id;
  openHeroPick(false);
  if (same) return setFollow(!S.follow);
  await setSetting('hero', null); await loadView();  // the one being played is not a choice: it changes with the save
  if (S.view?.player?.id !== id) { await setSetting('hero', id); await loadView(); }
  setFollow(true); refreshMap();
}
document.addEventListener('pointerdown', e => { if (!e.target.closest?.('#heroPop, #tFollow')) openHeroPick(false); }, true);
document.addEventListener('keydown', e => { if (e.key !== 'Escape') return; openHeroPick(false); if (innerWidth <= 900 && $('.map-wrap:not(.side-off)')) setSide(true); });
/* The player is drawn by the marker canvas (on top of every icon). Following also switches
   between Pywel and the Abyss when the player flies up or comes back down. */
function updatePlayer(map, follow, live) {
  const p = S.view?.player; if (!p || !map) return;
  map._mk?.schedule();
  if (!follow) return;
  const up = inAbyss([p.x, p.y, p.z]);
  if (up !== (map._style === 'abyss') && map._autoLayer !== false) {
    setMapStyle(map, up ? 'abyss' : surfaceStyle());
    map.fire('layerchange');
  }
  if (smartOn() && !(Date.now() - S.smartHold < 15000) && smartFit(map, p, up)) return;
  // live updates come every ~0.2 s: short linear pans read as a smooth glide
  map.panTo([p.z, p.x], live ? { animate: true, duration: 0.22, easeLinearity: 1, noMoveStart: true } : { animate: true, duration: 0.6 });
}
/* where the player is going: the place of the tracked quest, or else the nearest of their own destinations */
function smartDest() {
  const tr = S.view?.tracked, m = tr && mission(tr.mission), pos = tr && (tr.pos || S.view?.missionPos?.[tr.mission] || m?.pos);
  if (pos) return pos;
  return (S.status?.settings?.pins || []).map(x => x.pos).filter(x => x?.length === 3).sort((a, b) => distTo(a) - distTo(b))[0];
}
/* Smart view: character and destination both on screen, closer as they get closer. The map stays still while both
   fit well: it only moves when one reaches the edge or there is a clearly better zoom. False: nowhere to go. */
function smartFit(map, p, up) {
  const d = smartDest(); if (!d || inAbyss(d) !== up) return false;
  const b = L.latLngBounds([[p.z, p.x], [d[2], d[0]]]), want = Math.max(map.getMinZoom(), Math.min(6.5, map.getBoundsZoom(b.pad(0.3))));
  const now = Date.now(); if (now - map._smartAt < 700) return true;  // still gliding to the last one
  if (map.getBounds().pad(-0.1).contains(b) && want - map.getZoom() < 0.5) return true;
  map._smartAt = now;
  map.setView(b.getCenter(), want, { animate: true, duration: 0.5 });
  return true;
}
const smartHold = () => { if (smartOn()) S.smartHold = Date.now(); };  // zoomed by hand: leave it so for a while
async function setSmart(on) { S.smartHold = 0; await setSetting('smartView', on); }
function destroyMap() {
  if (S.map) { try { S.map.remove(); } catch {} }
  S.map = null; S.mapLayer = null; S.mapSel = null;
}
function destroyMinis(root) {
  S.maps = S.maps.filter(m => {
    if (!root || root.contains(m.getContainer()) || !document.body.contains(m.getContainer())) { try { m.remove(); } catch {} return false; }
    return true;
  });
}

/* Small static map: objective (and the player when close). */
function mountMinis(root) {
  if (!S.mapMeta) { $$('[data-mini]', root).forEach(e => e.remove()); return; }
  $$('[data-mini]', root).forEach(el => {
    const pos = el.dataset.mini.split(',').map(Number);
    const cat = el.dataset.cat || 'active';
    const map = makeMap(el, { mini: true, center: pos, zoom: +(el.dataset.zoom || 4), style: inAbyss(pos) ? 'abyss' : surfaceStyle() });
    const layer = new MarkerCanvas({ prefs: () => ({ names: true, regions: !inAbyss(pos) }), selected: () => null, player: !!S.view?.player && inAbyss([S.view.player.x, S.view.player.y, S.view.player.z]) === inAbyss(pos) });
    layer.addTo(map);
    layer.setItems([{ cat, pos, title: el.dataset.label || '', done: false }]);
    const p = S.view?.player;
    if (p && inAbyss([p.x, p.y, p.z]) === inAbyss(pos)) {
      const d = Math.hypot(pos[0] - p.x, pos[2] - p.z);
      if (d > 30 && d < 6000) { map.options.zoomSnap = 1; map.fitBounds(L.latLngBounds([[pos[2], pos[0]], [p.z, p.x]]).pad(0.35), { maxZoom: 5 }); }
    }
    el.addEventListener('click', () => gotoMap(pos, el.dataset.label || ''));
    S.maps.push(map);
  });
}

/* ---------- map page ---------- */
/* "only what is available now": hides what belongs to a story chapter still ahead, or to a quest whose requirements are open */
const chapterNo = key => (S.cat?.chapters || []).findIndex(c => c.key === key && /^(Prologue|Chapter_\d+|Epilogue)$/.test(c.name));
function availableNow(it) {
  if (it.pin || it.cm || it.done || it.cat === 'tracked' || it.cat === 'active') return true;
  const q = it.quest ? quest(it.quest) : it.mission ? quest(mission(it.mission)?.quest) : null;
  if (!q || ['active', 'tracking', 'done'].includes(qKind(q))) return true;
  const at = chapterNo(q.group), now = chapterNo(S.view?.overview?.currentChapter?.key);
  return !(at >= 0 && now >= 0 && at > now) && qKind(q) !== 'blocked';
}
function nowItems() { const all = S.mapAll || []; return mapPrefs().onlyNow ? all.filter(availableNow) : all; }
function filteredItems() {
  const pr = mapPrefs();
  const items = nowItems();
  const style = S.map?._style || pr.style;
  return items.filter(it => catOn(it.cat) && onLayer(it, style) && (pr.status === 'all' || (pr.status === 'done' ? it.done : !it.done)));
}
function pageMap(main) {
  if (!S.mapMeta) { main.innerHTML = firstRun(); return; }
  S.mapAll = mapItems();
  if (S.map && $('#map')) { S.mapLayer.setItems(filteredItems()); updatePlayer(S.map, S.follow); drawHeroPick(); renderMapSide(); renderCard(); return; }
  destroyMap();
  const pr = mapPrefs();
  main.innerHTML = `<div class="map-wrap ${S.ui.sideHidden ? 'side-off' : ''}">
    <aside class="map-side" id="side"></aside><button class="side-shade" id="sideShade" aria-label="${t('close')}"></button>
    <div class="map-area"><div id="map"></div>
      <div class="map-top">
        <button class="icon-btn solid" id="sideBtn" title="${t('layers')}">${IC.layers}</button>
        <div class="seg" id="styleSeg">${['game', 'relief', 'abyss'].map(s => `<button data-s="${s}" class="${pr.style === s ? 'on' : ''}" title="${t('style_' + s + '_d')}">${t('style_' + s)}</button>`).join('')}</div>
        <div class="map-where" id="mapWhere"></div>
      </div>
      <div class="map-tools">
        <button class="tool ${S.follow ? 'on' : ''}" id="tFollow" title="${t('follow')}">${IC.target}</button>
        <button class="tool ${S.follow && smartOn() ? 'on' : ''}" id="tSmart" title="${t('smart_view')}. ${t('smart_view_d')}" aria-label="${t('smart_view')}">${IC.smart}</button>
        <div class="hero-pop hidden" id="heroPop"></div>
        <button class="tool ${pr.names ? 'on' : ''}" id="tNames" title="${t('names')}"><b>Aa</b></button>
        <button class="tool ${pr.regions ? 'on' : ''}" id="tRegions" title="${t('regions')}">${IC.compass}</button>
        ${SITE_MODE && !S.view?.fog ? '' : `<button class="tool ${pr.reveal === 'progress' ? 'on' : ''}" id="tReveal" title="${t('reveal_progress')}">${IC.eye}</button>`}
        <span class="tool-sep"></span>
        <button class="tool" id="tIn" title="+"><b>+</b></button>
        <button class="tool" id="tOut" title="−"><b>−</b></button>
        <button class="tool" id="tFit" title="${t('fit')}"><svg viewBox="0 0 24 24"><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/></svg></button>
      </div>
      <button class="btn primary map-mark" id="mapMark">${IC.pin}<span>${t('mk_btn')}</span></button>
      <div class="map-coords" id="coords"></div>
      <div class="map-hint hidden" id="mapHint"></div>
      <div class="map-card hidden" id="mapCard"></div>
    </div></div>`;
  const map = S.map = makeMap($('#map'));
  loadRegionsOnce(); drawHeroPick();
  S.mapLayer = new MarkerCanvas({
    prefs: mapPrefs,
    selected: () => S.mapSel,
    onPick: it => { if (S.placing) return; S.mapSel = it; renderCard(); S.mapLayer.schedule(); },
    onHoverRegion: r => { const el = $('#mapWhere'); if (el) el.innerHTML = r ? `<b>${esc(r.title)}</b>${r.chain.length > 1 ? `<span>${esc(r.chain.slice(1).join(' · '))}</span>` : ''}` : ''; },
    onMove: ll => { const c = $('#coords'); if (c) c.textContent = `X ${fmtN(Math.round(ll.lng))} · Z ${fmtN(Math.round(ll.lat))}`; },
  }).addTo(map);
  S.mapLayer.setItems(filteredItems());
  updatePlayer(map, false);
  map.on('moveend', wantedHint); wantedHint();
  map.on('contextmenu', e => markHere(e.latlng));  // right click / long press: mark a point here
  map.on('click', e => { if (S.placing) markHere(e.latlng); });
  $('#mapMark').onclick = () => startMark(!S.placing);
  startMark(!!S.placing);
  map.on('dragend zoomend', () => rcSend(true));
  map.on('dragstart', () => { if (S.follow) { followOff(); } });
  $('#sideBtn').onclick = () => setSide(!S.ui.sideHidden);
  $('#sideShade').onclick = () => setSide(true);
  const syncSeg = () => $$('#styleSeg button').forEach(x => x.classList.toggle('on', x.dataset.s === map._style));
  map.on('layerchange', () => { syncSeg(); S.mapLayer.setItems(filteredItems()); renderMapSide(); });
  $$('#styleSeg button').forEach(b => b.onclick = () => {
    // picking a layer by hand stops the automatic switch until the player changes layer again
    const p = S.view?.player; map._autoLayer = !p || (b.dataset.s === 'abyss') === inAbyss([p.x, p.y, p.z]);
    setMapStyle(map, b.dataset.s); saveMapPrefs({ style: b.dataset.s }); syncSeg(); S.mapLayer.setItems(filteredItems()); renderMapSide();
  });
  $('#tFollow').onclick = () => { if (heroChoices().length) openHeroPick($('#heroPop').classList.contains('hidden')); else setFollow(!S.follow); };
  $('#tSmart').onclick = () => { const on = !(S.follow && smartOn()); setSmart(on); if (on) { setFollow(true); if (S.view?.player && !smartDest()) toast(t('smart_none')); } else $('#tSmart').classList.remove('on'); };
  map.getContainer().addEventListener('wheel', smartHold, { passive: true }); $('#tIn').addEventListener('click', smartHold); $('#tOut').addEventListener('click', smartHold);
  $('#tNames').onclick = () => { const v = !mapPrefs().names; saveMapPrefs({ names: v }); $('#tNames').classList.toggle('on', v); S.mapLayer.schedule(); };
  if ($('#tReveal')) $('#tReveal').onclick = () => {
    const v = mapPrefs().reveal === 'progress' ? 'all' : 'progress';
    saveMapPrefs({ reveal: v }); $('#tReveal').classList.toggle('on', v === 'progress');
    toast(v === 'progress' ? (S.view?.fog ? t('reveal_on') : t('reveal_nosave')) : t('reveal_off'));
    S.mapLayer.schedule();
  };
  $('#tRegions').onclick = () => { const v = !mapPrefs().regions; saveMapPrefs({ regions: v }); $('#tRegions').classList.toggle('on', v); S.mapLayer.schedule(); };
  $('#tIn').onclick = () => map.zoomIn(0.5);
  $('#tOut').onclick = () => map.zoomOut(0.5);
  $('#tFit').onclick = () => map.fitBounds(L.latLngBounds(S.mapMeta.limits || S.mapMeta.bounds));
  if (innerWidth <= 900 && S.ui.sideHidden == null) { S.ui.sideHidden = true; $('.map-wrap').classList.add('side-off'); }
  renderMapSide();
  if (S.pendingGoto) { mapGoto(S.pendingGoto); S.pendingGoto = null; }
  const at = new URLSearchParams(location.search).get('at');  // deep link: ?at=x,z[,zoom]
  if (at && !S.atDone) { S.atDone = true; const [x, z, zm] = at.split(',').map(Number); if (isFinite(x) && isFinite(z)) { S.follow = false; map.setView([z, x], isFinite(zm) ? zm : 5.5); } }
  else { const at = new URLSearchParams(location.search).get('at'); if (at) { const [x, z, zz] = at.split(',').map(Number); map.setView([z, x], zz || 5, { animate: false }); } }  // screenshots / shared links
  setTimeout(() => map.invalidateSize(), 60);
}
/* jump to the layer (Pywel or the Abyss) a point is on */
function showLayerOf(pos) {
  const want = inAbyss(pos) ? 'abyss' : surfaceStyle();
  if (!S.map || layerOf(S.map._style) === layerOf(want)) return;
  S.map._autoLayer = false;
  setMapStyle(S.map, want);
  S.map.fire('layerchange');
}
let regionsLoadedFor = null;
function loadRegionsOnce() { if (regionsLoadedFor !== S.mapMeta?.version) { regionsLoadedFor = S.mapMeta?.version; loadRegions(); loadBorders(); loadIcons(); } }
/* the next tap on the map marks a point: for the player, or for everyone (community.js asks which) */
function startMark(on) {
  S.placing = on; $('.map-wrap')?.classList.toggle('placing', on);
  const b = $('#mapMark'); if (b) { b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); b.querySelector('span').textContent = t(on ? 'mk_tip' : 'mk_btn'); }
  if (!on) CMPICK = false;
}
function markHere(ll) {
  const y = layerOf(S.map._style) === 'abyss' ? abyssY() + 200 : 0, pos = [Math.round(ll.lng), y, Math.round(ll.lat)], pick = CMPICK;
  startMark(false);
  if (pick && CMD) { CMD.pos = pos; drawContribute(); return; }
  S.mapSel = { cat: 'pin', pos, title: t('pin_new'), sub: '', done: false, temp: true, ask: true };
  renderCard(); S.mapLayer.schedule();
}
function mapGoto(g) {
  if (!S.map) return;
  followOff();
  if (g.cat && !catOn(g.cat)) { const cats = { ...mapPrefs().cats, [g.cat]: true }; saveMapPrefs({ cats }); S.mapLayer.setItems(filteredItems()); renderMapSide(); }
  showLayerOf(g.pos);
  S.map.setView([g.pos[2], g.pos[0]], Math.max(S.map.getZoom(), 4.75));
  const all = S.mapAll || [];
  let best = null, bd = 40;
  for (const it of all) { const d = Math.hypot(it.pos[0] - g.pos[0], it.pos[2] - g.pos[2]); if (d < bd) { bd = d; best = it; } }
  S.mapSel = best || { cat: g.cat || 'active', pos: g.pos, title: g.label || '', done: false, temp: true };
  renderCard(); S.mapLayer?.schedule();
}
function renderCard() {
  const el = $('#mapCard'); if (!el) return;
  const it = S.mapSel;
  if (!it) { el.classList.add('hidden'); return; }
  const c = CATBY[it.cat], reg = regionAt(it.pos[0], it.pos[2]), d = distTo(it.pos);
  const q = it.quest && quest(it.quest);
  const desc = it.desc || (q && it.cat !== 'active' && it.cat !== 'tracked' ? (q.desc || '').split('\n')[0] : '');
  const gi = it.item && itemBy(it.item);
  // gear that comes from this very spot (a quest reward sits on the quest's own marker)
  const gearHere = it.temp ? [] : gearPoints().filter(g => g.item !== it.item && Math.hypot(g.pos[0] - it.pos[0], g.pos[2] - it.pos[2]) < 30).map(g => itemBy(g.item)).filter(Boolean).slice(0, 8);
  const why = c && (t('cx_' + it.cat) !== 'cx_' + it.cat ? t('cx_' + it.cat) : t('exd_' + it.cat) !== 'exd_' + it.cat ? t('exd_' + it.cat) : '');
  // no quest of its own: the quests that happen right here
  const near = !q && !it.temp ? Object.values(S.cat.quests).filter(x => followable(x) && x.pos && questCategory(x) !== 'challenge' && Math.hypot(x.pos[0] - it.pos[0], x.pos[2] - it.pos[2]) < 260)
    .sort((a, b) => Math.hypot(a.pos[0] - it.pos[0], a.pos[2] - it.pos[2]) - Math.hypot(b.pos[0] - it.pos[0], b.pos[2] - it.pos[2])).slice(0, 3) : [];
  el.classList.remove('hidden');
  el.innerHTML = `<button class="icon-btn small close" id="cardClose">${IC.close}</button>
    <div class="mc-head">${badgeHTML(it.cat, 34)}<div><div class="eyebrow">${esc(catLabel(c))}${reg ? ' · ' + esc(reg.title) : ''}</div><h3>${esc(it.generic ? (placeName(it.pos) || catLabel(c)) : (it.title || catLabel(c)))}</h3>${it.sub && it.sub !== it.title && it.sub !== catLabel(c) ? `<div class="muted">${esc(it.sub)}</div>` : ''}</div></div>
    ${gi ? `<a class="mc-item" href="#/items/${gi.key}">${itemIcon(gi)}<span><b>${esc(gi.title)}</b><small>${esc(typeT(gi))} · ${esc(gradeT(gi.grade))}</small></span>${IC.chev}</a>` : ''}
    ${desc ? `<p class="mc-desc">${esc(short(desc.replace(/\n+/g, ' '), 320))}</p>` : ''}
    ${!it.done && it.mission && S.view?.nexusFound?.includes(it.mission) ? `<p class="mc-found"><b>${t('nx_found')}</b> ${t('nx_found_d')}</p>` : ''}
    ${it.temp && it.cat === 'pin' && !it.ask ? `<label class="mc-pinlabel"><span>${t('pin_name')}</span><input id="pinLabel" maxlength="60" placeholder="${t('pin_name_ph')}"></label>` : ''}
    ${cmCard(it)}
    ${why && !it.temp ? `<details class="mc-why"><summary>${IC.book}${t('what_is_this')}</summary><p>${esc(why)}</p></details>` : ''}
    ${gearHere.length ? `<div class="mc-near"><div class="eyebrow">${t('gear_here')}</div><div class="mc-gear">${gearHere.map(x => `<a href="#/items/${x.key}" title="${esc(x.title)}" aria-label="${esc(x.title)}">${itemIcon(x)}<span>${esc(x.title)}</span></a>`).join('')}</div></div>` : ''}
    ${near.length ? `<div class="mc-near"><div class="eyebrow">${t('quests_here')}</div>${near.map(x => `<button class="mc-q" data-quest="${x.key}">${IC.quests}<span class="grow">${esc(x.title)}<small>${esc(t('cat_' + questCategory(x)))} · ${esc(t('st_' + qStatus(x.key)))}</small></span>${IC.chev}</button>`).join('')}</div>` : ''}
    <div class="mc-meta">${it.temp ? '' : it.done ? `<span class="badge ok">${IC.check}${t(c.group === 'places' ? 'known' : gi ? 'own_on' : 'st_done')}</span>` : c.group === 'places' ? `<span class="badge">${t('unknown')}</span>` : it.trackable === false ? '' : `<span class="badge warn">${t('remaining_one')}</span>`}
      ${d != null ? `<span class="badge">${IC.compass}${distLabel(d)}</span>` : ''}${reg?.chain?.length > 1 ? `<span class="faint">${esc(reg.chain.slice(1).join(' · '))}</span>` : ''}</div>
    <div class="mc-actions ${it.ask ? 'hidden' : ''}">${gi ? ownBtn(gi, true) : it.mission ? manualMissionBtn(it.mission, q) : manualPointBtn(it)}${!it.mission && it.cat === 'quests' ? manualQuestBtn(q) : ''}${q ? `<button class="btn small primary" data-quest="${q.key}">${IC.quests}${t('open_guide')}</button>` : ''}
      ${pinBtn(it.pos, it.title, it.temp && it.cat === 'pin')}<button class="btn small" id="cardCenter">${IC.target}${t('center')}</button>${it.cat === 'pin' ? '' : reportBtn('map', 0)}</div>`;
  $('#cardClose').onclick = () => { S.mapSel = null; renderCard(); S.mapLayer?.schedule(); };
  const pl = $('#pinLabel'); if (pl) { pl.oninput = () => { const b = el.querySelector('[data-pin]'); if (b) b.dataset.label = pl.value.trim() || t('cat_map_pin'); }; setTimeout(() => pl.focus(), 30); }
  $('#cardCenter').onclick = () => S.map.setView([it.pos[2], it.pos[0]], Math.max(S.map.getZoom(), 5));
  bindRows(el);
}
/* on a narrow screen the side menu lies over the map, and over the button that opened it: it has its own ways out */
function setSide(hidden) {
  S.ui.sideHidden = hidden; $('.map-wrap')?.classList.toggle('side-off', hidden);
  setTimeout(() => S.map?.invalidateSize(), 220);
}
function renderMapSide() {
  const el = $('#side'); if (!el) return;
  const pr = mapPrefs(), style = S.map?._style || pr.style;
  const every = nowItems(), all = every.filter(it => onLayer(it, style));  // counts follow the layer on screen
  const tab = S.ui.mapTab || 'layers';
  const counts = {};
  for (const it of all) { const k = counts[it.cat] || (counts[it.cat] = [0, 0]); k[1]++; if (it.done) k[0]++; }
  const shown = all.filter(it => catOn(it.cat));
  const sd = shown.filter(i => i.done).length;
  const q = (S.ui.mapQ || '').trim().toLowerCase();
  let body = '';
  if (q) {
    const res = every.filter(it => it.title && it.title.toLowerCase().includes(q)).slice(0, 80);  // every layer
    body = `<div class="side-list">${res.map((it, i) => `<button class="side-row" data-res="${i}">${badgeHTML(it.cat, 22)}<span class="grow"><b>${esc(it.title)}</b><small>${esc(catLabel(it.cat))}</small></span>${it.done ? `<span class="ok-dot">${IC.check}</span>` : ''}<span class="dist">${distLabel(distTo(it.pos))}</span></button>`).join('') || `<div class="faint pad">${t('no_results')}</div>`}</div>`;
    S.ui.mapRes = res;
  } else if (tab === 'near') {
    const p = S.view?.player;
    const ab = p && inAbyss([p.x, p.y, p.z]);
    const ctx = questContext(), cn = (ctx ? nearestOf(ctx.cats, 5) : []);
    const pn = (S.mapAll || []).filter(it => it.cat === 'pin').map(it => [it, distTo(it.pos)]).sort((a, b) => (a[1] ?? 1e9) - (b[1] ?? 1e9));
    cn.unshift(...pn);
    const near = p ? all.filter(it => catOn(it.cat) && !it.done && inAbyss(it.pos) === ab).map(it => [it, distTo(it.pos)]).filter(x => x[1] != null && x[1] < 4000).sort((a, b) => a[1] - b[1]).slice(0, 60) : [];
    S.ui.mapRes = cn.map(x => x[0]).concat(near.map(x => x[0]));
    const row = ([it, d], i) => `<button class="side-row" data-res="${i}">${badgeHTML(it.cat, 22)}<span class="grow"><b>${esc(rowText(it)[0])}</b><small>${esc(rowText(it)[1])}</small></span>${arrowHTML(it.pos)}<span class="dist">${distLabel(d)}</span></button>`;
    body = `<div class="side-where"><div class="eyebrow">${t('where')}${ab ? ' · ' + t('style_abyss') : ''}</div><b>${esc(whereText() || '—')}</b></div>
      ${cn.length ? `<div class="side-ctx"><div class="eyebrow gold">${IC.target}${t('for_mission')}</div><small>${esc(ctx.quest?.title || '')}</small><div class="side-list">${cn.map((x, i) => row(x, i)).join('')}</div></div>` : ''}
      <div class="side-list">${near.map((x, i) => row(x, i + cn.length)).join('') || `<div class="faint pad">${p ? t('none_near') : t('no_save')}</div>`}</div>`;
  } else {
    body = MAPGROUPS.map(g => {
      const cats = MAPCATS.filter(c => c.group === g && counts[c.id]?.[1]);
      if (!cats.length) return '';
      const allOn = cats.every(c => catOn(c.id));
      return `<div class="side-group"><div class="side-gh"><span>${t('grp_' + g)}</span><button class="link" data-grp="${g}">${allOn ? t('hide_all') : t('show_all')}</button></div>
        ${cats.map(c => { const [d, tt] = counts[c.id]; const on = catOn(c.id); const trackable = c.group !== 'progress' && (c.group === 'places' || all.some(i => i.cat === c.id && i.trackable !== false)); return `<label class="side-cat ${on ? 'on' : ''}"><input type="checkbox" data-cat="${c.id}" ${on ? 'checked' : ''}>${badgeHTML(c.id, 24)}<span class="grow">${esc(catLabel(c))}</span><span class="cnt">${trackable ? `${d}/${tt}` : tt}</span></label>`; }).join('')}</div>`;
    }).join('');
  }
  const sb = $('.side-body', el), kept = sb && sb.dataset.v === tab + '|' + q ? sb.scrollTop : 0;  // drawn again after every save: stay where the player was
  el.innerHTML = `<div class="side-head"><button class="icon-btn side-close" id="sideClose" title="${t('close')}" aria-label="${t('close')}">${IC.close}</button><div class="side-prog"><div><span class="eyebrow">${t('shown_progress')}</span><b>${fmtN(sd)} / ${fmtN(shown.length)}</b></div>${bar(sd, shown.length)}</div>
    <div class="searchbox">${IC.search}<input id="mapQ" placeholder="${t('map_search')}" value="${esc(S.ui.mapQ || '')}"></div>
    <div class="seg full" id="statusSeg">${['all', 'remaining', 'done_f'].map(s => `<button data-st="${s}" class="${(pr.status === s || (s === 'done_f' && pr.status === 'done') || (s === 'remaining' && pr.status === 'remaining')) ? 'on' : ''}">${t('mf_' + s)}</button>`).join('')}</div>
    <label class="side-now"><span class="grow">${t('only_now')}</span><input type="checkbox" class="switch" id="onlyNow" ${pr.onlyNow ? 'checked' : ''}></label>
    ${q ? '' : `<div class="tabs mini"><button class="tab ${tab === 'layers' ? 'on' : ''}" data-tab="layers">${IC.layers}${t('layers')}</button><button class="tab ${tab === 'near' ? 'on' : ''}" data-tab="near">${IC.compass}${t('nearby')}</button></div>`}</div>
    <div class="side-body" data-v="${esc(tab + '|' + q)}">${body}${!q && tab === 'layers' ? `<p class="faint small pad">${t('map_rclick')}</p>` : ''}</div>
    ${!q && tab === 'layers' ? `<div class="side-foot"><button class="btn small ghost" id="allOn">${t('show_all')}</button><button class="btn small ghost" id="allOff">${t('hide_all')}</button></div>` : ''}`;
  $('#sideClose').onclick = () => setSide(true);
  if (kept) $('.side-body', el).scrollTop = kept;
  $('#onlyNow').onchange = e => { saveMapPrefs({ onlyNow: e.target.checked }); S.mapLayer.setItems(filteredItems()); renderMapSide(); };
  const inp = $('#mapQ');
  inp.oninput = e => { S.ui.mapQ = e.target.value; const pos = e.target.selectionStart; renderMapSide(); const n = $('#mapQ'); n.focus(); n.setSelectionRange(pos, pos); };
  $$('#statusSeg button').forEach(b => b.onclick = () => { const st = b.dataset.st === 'done_f' ? 'done' : b.dataset.st; saveMapPrefs({ status: st }); S.mapLayer.setItems(filteredItems()); renderMapSide(); });
  $$('[data-tab]', el).forEach(b => b.onclick = () => { S.ui.mapTab = b.dataset.tab; renderMapSide(); });
  $$('[data-cat]', el).forEach(cb => cb.onchange = () => { const cats = { ...mapPrefs().cats, [cb.dataset.cat]: cb.checked }; saveMapPrefs({ cats }); S.mapLayer.setItems(filteredItems()); renderMapSide(); });
  $$('[data-grp]', el).forEach(b => b.onclick = () => { const cats = { ...mapPrefs().cats }; const cs = MAPCATS.filter(c => c.group === b.dataset.grp); const v = !cs.every(c => catOn(c.id)); cs.forEach(c => cats[c.id] = v); saveMapPrefs({ cats }); S.mapLayer.setItems(filteredItems()); renderMapSide(); });
  const setAll = v => { const cats = {}; MAPCATS.forEach(c => cats[c.id] = v); saveMapPrefs({ cats }); S.mapLayer.setItems(filteredItems()); renderMapSide(); };
  if ($('#allOn')) { $('#allOn').onclick = () => setAll(true); $('#allOff').onclick = () => setAll(false); }
  $$('[data-res]', el).forEach(b => b.onclick = () => {
    const it = S.ui.mapRes[+b.dataset.res];
    followOff();
    showLayerOf(it.pos);
    S.map.setView([it.pos[2], it.pos[0]], Math.max(S.map.getZoom(), 5));
    S.mapSel = it; renderCard(); S.mapLayer.schedule();
    if (innerWidth <= 900) setSide(true);
  });
}
function refreshMap() {
  if (!S.map) return;
  S.mapAll = mapItems();
  const sel = S.mapSel;  // the open card shows the point as it is now
  if (sel && !sel.temp) S.mapSel = S.mapAll.find(i => i.cat === sel.cat && i.title === sel.title && i.mission === sel.mission && i.idx === sel.idx && i.pos.join() === sel.pos.join()) || sel;
  S.mapLayer?.setItems(filteredItems());
  updatePlayer(S.map, S.follow);
  drawHeroPick();
  if (S.page === 'map') { if (!$('#mapQ') || document.activeElement !== $('#mapQ')) renderMapSide(); renderCard(); wantedHint(); }
}
