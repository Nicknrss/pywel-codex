/* Pywel Codex: pages. */
'use strict';

/* ================= quest guide (used by Quests, Guide, Overview, Overlay) ================= */
function currentMissionKey(q) {
  const tr = S.view?.tracked;
  if (tr && tr.quest === q.key) return tr.mission;
  if (qStatus(q.key) !== 'active') return null;
  return questMissions(q).find(m => !missionDone(m.key, false))?.key ?? null;
}
/* ---- where and with whom, for every step ---- */
function nearestNode(pos, max = 3500) {
  if (!pos) return null;
  // the islands of the sky lie over the kingdoms: a place on the ground below is not where the step is
  const up = inAbyss(pos); if (up) max = Math.min(max, 350);
  let best = up ? { title: t('layer_abyss'), pos } : null, bd = max * max;
  for (const n of S.cat.nodes || []) {
    if (!n.title || !n.pos || inAbyss(n.pos) !== up) continue;
    const d = (n.pos[0] - pos[0]) ** 2 + (n.pos[2] - pos[2]) ** 2;
    if (d < bd) { bd = d; best = n; }
  }
  return best;
}
const KN = k => S.cat.knowledge?.[k];
const NODE = k => (S.cat.nodes || []).find(n => n.key === k);
/* the top group of a journal entry (characters, creatures, quests…) */
function knTop(k) { const K = S.cat.knowledgeGroups || {}; let g = K[k?.group], n = 0; while (g && K[g.parent] && n++ < 8) g = K[g.parent]; return g; }
/* someone you can talk to: a journal entry among the characters (not a creature, a quest or a place) */
function isPerson(k) { return /^KnowledgeGroup_Character(_NonAnimal)?$/.test(knTop(k)?.name || ''); }
function stepHints(m) {
  let l = m?.loc;
  // a "talk" step with no named person: the person another step of the same mission names
  if (m && !l?.who && /^(Convers|Fal[ea]r?\b|Talk|Speak)/i.test(m.title || '')) {
    const par = m.parent ? mission(m.parent) : null;
    const sib = (par?.steps || []).map(mission).find(x => x?.loc?.who && isPerson(KN(x.loc.who)));
    if (sib) l = { ...(l || {}), who: sib.loc.who, guess: true };
  }
  if (!l) return '';
  const out = [];
  if (l.who && KN(l.who)?.title && isPerson(KN(l.who))) {
    // where to find the person: the place they stand nearest this step (or nearest you)
    const k = KN(l.who), at = stepPlace(m).pos;
    const ns = knowWhere(k).nodes.filter(n => !at || Math.hypot(n.pos[0] - at[0], n.pos[2] - at[2]) < 1500);
    // the person's own places, nearest this step; else the step's spot, which is where you meet them
    const n = at ? (ns.slice().sort((a, b) => Math.hypot(a.pos[0] - at[0], a.pos[2] - at[2]) - Math.hypot(b.pos[0] - at[0], b.pos[2] - at[2]))[0]
      || { pos: at, title: nearestNode(at, 900)?.title || regionAt(at[0], at[2])?.title || '' }) : ns[0];
    const inner = `${IC.user || IC.quests}${t('h_talk', { n: esc(k.title) })}${n ? `<span class="hint-at">${IC.pin}${esc(n.title)}</span>` : ''}${l.guess ? ` <small>(${t('h_guess')})</small>` : ''}`;
    out.push(n ? `<button class="hint who go" data-goto="${n.pos.join(',')}" data-label="${esc(k.title)}" title="${t('h_who_map', { n: esc(k.title), p: esc(n.title) })}">${inner}</button>` : `<span class="hint who" title="${t('h_who')}">${inner}</span>`);
  }
  if (l.itemName) { const it = itemBy(l.item); out.push(`<span class="hint item">${it ? itemIcon(it, 'hint-ic') : IC.items}${esc(l.itemName)}</span>`); }
  if (l.mini && (l.at || []).length) out.push(`<span class="hint mini">${IC.flag}${t('h_venue')}: ${(l.at || []).map(NODE).filter(Boolean).map(n => esc(n.title)).join(' · ')}</span>`);
  else if ((l.at || []).length && !l.mini) { const ns = l.at.map(NODE).filter(n => n?.title); if (ns.length) out.push(`<span class="hint at">${IC.pin}${ns.slice(0, 2).map(n => esc(n.title)).join(' · ')}</span>`); }
  return out.length ? `<div class="hints">${out.join('')}</div>` : '';
}
/* Where a step happens. Exact when the game (or the save) places it; else a place its title names;
   else one of its sub-steps; else, said as approximate, the nearest step of the same quest that has
   a place, or where the quest itself is. Every step gets a spot on the map. */
let KN_TITLE = null;
function knByTitle(title) {
  if (!title) return null;
  if (!KN_TITLE || KN_TITLE.cat !== S.cat) { const m = new Map(); for (const k of Object.values(S.cat.knowledge || {})) if (k.title && (k.at || []).length) { const n = normU(k.title); if (!m.has(n)) m.set(n, k); } KN_TITLE = { cat: S.cat, m }; }
  return KN_TITLE.m.get(normU(title)) || null;
}
let KN_ANY = null;
function knAnyByTitle(title) {
  if (!title) return null;
  if (!KN_ANY || KN_ANY.cat !== S.cat) { const m = new Map(); for (const k of Object.values(S.cat.knowledge || {})) if (k.title) { const n = normU(k.title); if (!m.has(n)) m.set(n, k); } KN_ANY = { cat: S.cat, m }; }
  return KN_ANY.m.get(normU(title)) || null;
}
function stepPlace(m, q, hint) {
  const own = S.view?.missionPos?.[m.key] || m.pos || hint;
  if (own) return { pos: own, approx: m.posFrom === 'name' || m.posFrom === 'near' };
  const subs = (m.steps || []).map(mission).filter(Boolean);
  const wh = whereByTitle(missionTitle(m)) || subs.map(x => whereByTitle(x.title)).find(Boolean);
  if (wh?.length) return { pos: wh[0].pos, wh };
  const sp = subs.find(x => x.pos || S.view?.missionPos?.[x.key]);
  if (sp) return { pos: sp.pos || S.view.missionPos[sp.key] };
  // a creature or person the step is named after (a legendary animal…): where the game spawns it
  const kn = knByTitle(missionTitle(m));
  if (kn) { const ns = knowWhere(kn).nodes; if (ns.length) return { pos: ns[0].pos, wh: ns.slice(0, 3), approx: true }; }
  const kn2 = knAnyByTitle(missionTitle(m));
  for (const mk of kn2?.src || []) { const o = mission(mk); const op = o && o.key !== m.key && (S.view?.missionPos?.[o.key] || o.pos); if (op) return { pos: op, approx: true }; }
  q = q || quest(m.quest) || questOfMission(m.key);
  // a collection (tales of a region, legendary animals, mini-games…): the others are somewhere else entirely
  if (q && (seriesKind(q) || /^(Challenge_|Contents_)/.test(q.name) || (q.missions || []).length > 12)) return { pos: null };
  if (q) {
    const ms = (q.missions || []).map(mission).filter(Boolean), i = ms.findIndex(x => x.key === m.key);
    const at = x => { if (!x) return null; const o = S.view?.missionPos?.[x.key] || x.pos; if (o) return o; const subs = (x.steps || []).map(mission).filter(Boolean);
      return (whereByTitle(missionTitle(x)) || subs.map(y => whereByTitle(y.title)).find(Boolean))?.[0]?.pos || subs.map(y => y.pos || S.view?.missionPos?.[y.key]).find(Boolean) || null; };
    for (let d = 1; d < ms.length; d++) { const a = at(ms[i - d]) || at(ms[i + d]); if (a) return { pos: a, approx: true }; }
    const qp = questPos(q); if (qp) return { pos: qp, approx: true };
  }
  return { pos: null };
}
/* how a quest that hasn't started yet is picked up */
/* what the game asks before a quest (or one of its parts) unlocks */
function reqBox(keys, small) {
  const seen = new Set();
  const list = (keys || []).map(quest).filter(r => r && r.title && !seen.has(r.title) && seen.add(r.title));
  if (!list.length) return '';
  const open = list.filter(r => !qDone(r.key));
  if (small && !open.length) return '';  // inside a step: only what still blocks it
  const row = r => { const d = qDone(r.key); return `<li class="${d ? 'done' : ''}"><span class="check ${d ? 'on' : ''}" aria-hidden="true"></span><a href="#/quests/${r.key}">${esc(r.title)}</a><small>${esc(questCatLabel(r))}</small></li>`; };
  return `<div class="reqbox ${open.length ? '' : 'ok'} ${small ? 'small' : ''}" role="note">
    <div class="rq-h">${open.length ? IC.lock : IC.check}<b>${t(open.length ? (small ? 'req_step' : 'req_title') : 'req_ok')}</b>${open.length ? `<small>${t('req_n', { d: list.length - open.length, t: list.length })}</small>` : ''}</div>
    ${open.length || !small ? `<ul>${list.map(row).join('')}</ul>` : ''}${open.length && !small ? `<p class="faint">${t('req_note')}</p>` : ''}</div>`;
}
function questCatLabel(r) { const c = questCategory(r); return c === 'faction' ? (faction(r.faction)?.title || t('cat_faction')) : t('cat_' + c); }
/* the witches' love stories: what the game never says before it is too late */
const WITCH = { Lyseleah: 'Quest_Node_Dem_HiddenCave_Witch_Normal', Bari: 'Quest_Node_Kwe_RedLake_Witch_Normal', Areciel: 'Quest_Node_Crimson_Desert_Witch_Normal', Elowen: 'Quest_Node_Her_WitchHouse_Witch_Normal' };
const WITCH_KNOW = { Lyseleah: 'Knowledge_Demeniss_Witch', Bari: 'Knowledge_Unique_Eloria', Areciel: 'Knowledge_Power_Witch', Elowen: 'Knowledge_Blynhilde' };
function loveBox(q) {
  const who = /_LoveStory_(\w+)$/.exec(q.name)?.[1]; if (!WITCH[who]) return '';
  const called = w => Object.values(S.cat.knowledge).find(k => k.name === WITCH_KNOW[w])?.title || w;
  const by = quest(closedBy(q.key));
  if (by) return `<div class="startbox" role="note"><p>${t('lv_closed', { p: `<b>${esc(called(/_LoveStory_(\w+)$/.exec(by.name)?.[1]))}</b>` })}</p><button class="btn small" data-love="1">${t('lv_open')}</button></div>`;
  if (qDone(q.key)) return '';
  const wed = Object.values(S.cat.quests).find(x => x.name.includes('_LoveStory_') && qDone(x.key));
  const first = Object.values(S.cat.quests).find(x => x.name === WITCH[who]), name = called(who);
  const link = first?.title ? `<a href="#/quests/${first.key}">${esc(first.title)}</a>` : '';
  return `<div class="startbox" role="note"><p><b>${t('lv_one')}</b></p>${wed ? `<p>${t('lv_divorce', { p: `<b>${esc(called(/_LoveStory_(\w+)$/.exec(wed.name)?.[1]))}</b>` })}</p>` : ''}${mState(q.missions[0]) === DONE || !link ? '' : `<p>${t('lv_before', { q: link, p: `<b>${esc(name)}</b>` })}</p>`}${wed ? `<button class="btn small ghost" data-love="0">${t('lv_close')}</button>` : ''}</div>`;
}
/* mini-games: where they are played or taught (race tracks, the Greymane camp…) */
function whereBox(q) {
  const rows = (q.where || []).map(w => {
    if (w.node) { const n = nodeBy(w.node); return n?.pos && { pos: n.pos, title: n.title, sub: regionAt(n.pos[0], n.pos[2])?.title || '' }; }
    const m = mission(w.mission), oq = m && quest(m.quest);
    return m?.pos && { pos: m.pos, title: missionTitle(m), sub: [oq?.title, nearestNode(m.pos, 3000)?.title].filter(Boolean).join(' · '), q: oq };
  }).filter(Boolean);
  if (!rows.length) return '';
  return `<div class="startbox where-box" role="note"><div class="eyebrow">${IC.pin}${t('where_play')}</div><p class="faint small">${t('where_play_d')}</p>
    ${rows.map(r => `<div class="row"><span class="grow"><b>${esc(r.title)}</b>${r.sub ? `<small class="d">${esc(r.sub)}</small>` : ''}</span><span class="dist">${distLabel(distTo(r.pos))}</span>${mapBtn(r.pos, r.title)}${pinBtn(r.pos, r.title)}${r.q ? `<a class="btn small ghost" href="#/quests/${r.q.key}">${t('open_quest')}</a>` : ''}</div>`).join('')}</div>`;
}
function questStart(q) {
  if (qDone(q.key) || questProgress(q)[0] > 0) return '';  // started for real: the steps say the rest
  const ms = questMissions(q), m0 = ms[0]; if (!m0) return '';
  const s0 = (m0.steps || []).map(mission).find(x => x && x.title);
  const pos = s0?.pos || m0.pos || questPos(q);
  const node = nearestNode(pos);
  const isNode = /^Quest_Node_.*_(Block|Boss)/.test(q.name) || /^Quest_Faction_.*_Block/.test(q.name);
  const lines = [];
  lines.push(`<p>${isNode ? t('start_node', { p: `<b>${esc(node?.title || t('the_place'))}</b>` }) : t('start_step', { s: `<b>${esc(missionTitle(m0))}${s0 ? ' → ' + esc(s0.title) : ''}</b>` })}</p>`);
  const hint = stepHints(s0) || stepHints(m0);
  return `<div class="startbox" role="note"><div class="eyebrow">${IC.flag}${t('how_start')}</div>${lines.join('')}${hint}
    ${pos ? `<div class="row">${(() => { const w = node?.title || regionAt(pos[0], pos[2])?.title || ''; return hint && w && hint.includes(esc(w)) ? '<span class="grow"></span>' : `<span class="grow d where">${IC.pin}<span>${esc(w)}</span></span>`; })()}<span class="dist">${distLabel(distTo(pos))}</span>${mapBtn(pos, q.title)}${pinBtn(pos, q.title)}</div>` : ''}
    <p class="faint small">${t(isNode ? 'start_node_note' : 'start_note')}</p></div>`;
}
/* the achievements still locked that any of these quests counts toward */
function achsOf(keys) { const ks = new Set((keys || []).map(Number)); return ks.size ? (S.view?.achievements || []).filter(a => !a.unlocked && (a.quests || []).some(k => ks.has(+k))) : []; }
let Q_NAME = null;
function questByName(n) { if (!Q_NAME || Q_NAME.cat !== S.cat) { const m = new Map(); for (const q of Object.values(S.cat.quests || {})) m.set(q.name, q); Q_NAME = { cat: S.cat, m }; } return Q_NAME.m.get(n) || null; }
/* the trophy on a card: what it helps to unlock */
function achMark(keys) {
  const as = achsOf(keys); if (!as.length) return '';
  const tip = `${t('helps_ach_short')}: ${as.map(a => a.name).join(', ')}`;
  return `<span class="gc-ach" title="${esc(tip)}">${IC.achievements}${as.length > 1 ? `<i>${as.length}</i>` : ''}</span>`;
}
/* the same as a banner on a page that gathers several quests */
function achBannerKeys(keys) {
  const as = achsOf(keys); if (!as.length) return '';
  const G = S.guides?.achievements || {};
  return `<div class="ach-help" role="note"><h3>${t('helps_ach')}</h3>${as.map(a => `<a class="ach-help-row" href="#/achievements" data-ach="${esc(a.id)}"><img src="${esc(a.icon_gray || a.icon)}" alt="" loading="lazy" onerror="achImgErr(this)"><span class="grow"><b>${esc(a.name)}</b>${G[a.id]?.how ? `<span class="d">${esc(G[a.id].how)}</span>` : ''}</span></a>`).join('')}</div>`;
}
function achievementsFor(qk) {
  return (S.view?.achievements || []).filter(a => !a.unlocked && (a.quests || []).includes(qk));
}
function achBanner(q) {
  const as = achievementsFor(q.key);
  if (!as.length) return '';
  const G = S.guides?.achievements || {};
  return `<div class="ach-help" role="note"><h3>${t('helps_ach')}</h3>${as.map(a => `<a class="ach-help-row" href="#/achievements" data-ach="${esc(a.id)}"><img src="${esc(a.icon_gray || a.icon)}" alt="" loading="lazy" onerror="achImgErr(this)"><span class="grow"><b>${esc(a.name)}</b>${G[a.id]?.missable ? `<span class="badge err">${t('missable')}</span>` : ''}<span class="d">${esc(G[a.id]?.how || a.desc || '')}</span></span></a>`).join('')}</div>`;
}
/* a quest of wanted posters: how many can be hunted now and how many still need the poster */
function wantedSum(q) {
  const ps = (q.missions || []).map(wantedPoint).filter(Boolean); if (!ps.length) return '';
  const n = { poster: 0, hunting: 0, turnin: 0, done: 0 }; ps.forEach(p => n[wantedState(p)]++);
  return t('wp_sum', { h: n.hunting + n.turnin, p: n.poster, d: n.done });
}
function questGuide(q, opts = {}) {
  const done = qDone(q.key), st = qStatus(q.key);
  const wanted = questMissions(q).some(m => wantedPoint(m.key)), rank = { turnin: 0, hunting: 1, poster: 2, done: 3 };
  const wst = m => { const p = wantedPoint(m.key); return p && wantedState(p); };
  const ms = wanted ? questMissions(q).sort((a, b) => (rank[wst(a)] ?? 2) - (rank[wst(b)] ?? 2)) : questMissions(q);  // what can be hunted now comes first
  const [d, tot] = questProgress(q);
  const fac = q.faction && faction(q.faction);
  const tr = S.view?.tracked, isTracked = tr && tr.quest === q.key;
  const cur = currentMissionKey(q);
  const pos = questPos(q);
  const G = fac && S.guides?.factions?.[fac.key];
  const steps = ms.map((m, i) => {
    const md = missionDone(m.key, done);
    const isCur = !md && !m.endless && m.key === cur;
    const subs = (m.steps || []).map(mission).filter(s => s && s.title);
    let subCur = null;
    if (isCur) subCur = (isTracked && tr.step) || subs.find(s => !missionDone(s.key, false))?.key;
    const wp = !md && wst(m), pl = wp ? { pos: wantedPoint(m.key).pos } : stepPlace(m, q, isCur && isTracked ? tr.pos : null);
    const mp = pl.pos, wh = md ? null : pl.wh;
    const approx = !md && pl.approx && mp ? (nearestNode(mp, 900) || { title: '' }) : null;
    return `<li class="tl ${md ? 'done' : isCur ? 'cur' : ''}" ${isCur ? 'data-cur' : ''}>
      <div class="tl-dot">${m.endless ? '∞' : md ? IC.check : i + 1}</div>
      <div class="tl-body"><div class="tl-title">${m.endless ? '' : stepCheck(m, md)}<b>${esc(missionTitle(m) || '—')}</b>${m.endless ? `<span class="badge endless" title="${t('endless_text')}">∞ ${t('endless')}</span>` : ''}${wp ? `<span class="badge ${wp === 'poster' ? 'warn' : 'ok'}">${wp === 'poster' ? '' : IC.check}${t('wanted_' + wp)}</span>` : isCur ? `<span class="badge acc">${isTracked ? t('now_tracking') : t('next_step')}</span>` : ''}<span class="spacer"></span>${!md && mp ? `<span class="dist">${distLabel(distTo(mp))}</span>` : ''}${!md && mp && !opts.noMap ? mapBtn(mp, missionTitle(m)) + pinBtn(mp, missionTitle(m)) : ''}</div>
        ${wh?.length ? `<div class="d where">${IC.pin}<span>${wh.map(n => esc(n.title)).join(' · ')}</span></div>` : ''}
        ${approx && mp ? `<div class="d where approx">${IC.pin}<span>${t('approx_at', { p: esc(approx.title || regionAt(mp[0], mp[2])?.title || '') })}</span></div>` : ''}
        ${wp ? `<div class="d wp-tip">${t('wp_' + wp)}</div>` : ''}
        ${!md ? reqBox(m.req, true) + stepHints(m) : ''}
        ${m.desc ? `<p class="tl-desc">${nl(m.desc)}</p>` : ''}
        ${opts.compact ? '' : reportBtn('mission', m.key)}
        ${subs.length ? `<ul class="substeps">${subs.map(s => { const sd = missionDone(s.key, md); const sc = !sd && s.key === subCur; return `<li class="${sd ? 'done' : sc ? 'cur' : ''}">${stepCheck(s, sd)}<span class="grow">${esc(s.title)}${sc ? `<span class="here">${t('you_are_here')}</span>` : ''}${!sd ? stepHints(s) : ''}</span>${!sd && s.pos && !opts.noMap ? `<span class="dist">${distLabel(distTo(s.pos))}</span>${mapBtn(s.pos, s.title)}` : ''}</li>`; }).join('')}</ul>` : ''}
      </div></li>`;
  }).join('');
  const meta = [t('cat_' + questCategory(q)), fac?.title, chapterName(q.group)].filter(Boolean).map(esc).join(' · ');
  const two = !opts.compact && !opts.embedded;
  return `<article class="qg ${opts.compact ? 'compact' : ''}">
    ${opts.compact ? '' : `<header class="qg-head">
      ${opts.embedded ? '' : `<h2>${esc(q.title)}</h2><div class="under">${meta}</div>${q.subtitle ? `<div class="muted">${esc(q.subtitle)}</div>` : ''}`}
      <div class="qg-status">${opts.embedded ? '' : closedBy(q.key) ? `<span class="badge">${t('lv_closed_b')}</span>` : statusBadge(q.key)}${isTracked ? `<span class="badge gold">${IC.target}${t('tracking')}</span>` : ''}<span class="qg-count">${t('mission_count', { d, t: tot })}</span>${pos ? `<span class="dist">${distLabel(distTo(pos))}</span>` : ''}<span class="spacer"></span>${manualQuestBtn(q)}${pos && !opts.noMap ? mapBtn(pos, q.title, false) : ''}</div>
      ${bar(d, tot, 'accent')}
    </header>`}
    ${opts.compact ? '' : reportBar(q)}
    ${two ? '<div class="qg-cols"><aside class="qg-side">' : ''}${!opts.compact && (q.img || (cur && mission(cur)?.img)) ? `<figure class="qg-img"><img src="${imgUrl((cur && mission(cur)?.img) || q.img)}" alt="" loading="lazy" onerror="this.parentNode.remove()"></figure>` : ''}
    ${!opts.compact && q.desc ? `<p class="qg-desc">${nl(q.desc)}</p>` : ''}
    ${!opts.compact && !opts.embedded && G ? `<div class="tipbox">${IC.book}<div><b>${esc(fac.title)}</b><p>${esc(G.intro)}</p>${G.tip ? `<p><b>${t('reward_hint')}:</b> ${esc(G.tip)}</p>` : ''}</div></div>` : ''}
    ${pos && !opts.noMini && st !== 'done' ? `<div class="mini-map" data-mini="${pos.join(',')}" data-cat="${isTracked ? 'tracked' : 'active'}" data-label="${esc(q.title)}"><span class="mini-cap">${IC.map}${t('open_in_map')}</span></div>` : ''}
    ${two ? '</aside><div class="qg-main">' : ''}${!opts.compact ? achBanner(q) + (qDone(q.key) ? '' : reqBox(q.req)) + loveBox(q) + cmQuestBox(q) + questStart(q) + whereBox(q) : ''}
    ${wanted ? `<p class="wp-sum">${wantedSum(q)}</p>` : ''}
    ${steps ? `<div class="qg-sec">${t('step_by_step')}</div><ol class="timeline">${steps}</ol>` : q.where?.length ? '' : `<p class="faint">${t('no_steps')}</p>`}${two ? '</div></div>' : ''}
  </article>`;
}

/* ================= overview ================= */
function pageOverview(main) {
  const v = S.view, ov = v?.overview;
  if (!ov) { main.innerHTML = firstRun(); return; }
  const st = S.status, sl = st?.slot, play = v.play || {}, art = st?.art || {};
  const ach = v.achievements || [];
  const unlocked = ach.filter(a => a.unlocked);
  const latest = unlocked.filter(a => a.time || isManual()).sort((a, b) => b.time - a.time).slice(0, 4);
  const tq = trackedQuest();
  const metrics = overviewMetrics();
  const totD = metrics.reduce((a, m) => a + m.d, 0), totT = metrics.reduce((a, m) => a + m.t, 0);
  const overall = overallPercent(metrics);
  const lastSave = sl?.mtime;
  const [place, region] = whereParts();
  const next = nextObjectives().filter(o => !tq || o.q.key !== tq.key).slice(0, 7);
  const lead = !tq && next.length ? next.shift().q : null;
  const fact = (k, val, sub = '') => `<div><dt>${k}</dt><dd>${val}${sub ? `<small>${sub}</small>` : ''}</dd></div>`;
  main.innerHTML = `<div class="page home">
    <header class="camp">
      <div><h1>${esc(place || 'Crimson Desert')}</h1>
        <p>${region ? `${esc(region)}<br>` : ''}${play.lastPlayed ? t('ov_last_played', { when: relTime(play.lastPlayed), time: play.lastSession ? duration(play.lastSession / 60) : '—' }) : t(isManual() ? 'ov_welcome_manual' : 'ov_welcome')}</p></div>
      <div class="hero-actions">${tq ? `<a class="btn primary big" href="#/quests/${tq.key}">${t('continue_quest')}</a>` : `<a class="btn primary big" href="#/guide">${t('open_guide100')}</a>`}
        <a class="btn big" href="#/map">${t('open_map')}</a>
        ${SITE_MODE ? `<button class="btn big" data-cs="how">${IC.download}${t('dl_app')}</button>` : ''}</div>
    </header>
    ${SITE_MODE ? consoleNote() : ''}
    ${st?.saveError ? `<div class="note warn">${esc(t('save_err', { e: st.saveError }))}</div>` : ''}
    ${st?.savePartial && !isManual() ? `<div class="note warn"><span class="grow">${t('sv_part')}</span> ${reportBtn('page', 0)}</div>` : ''}
    ${isManual() && !SITE_MODE && sl ? manualBanner() : ''}
    ${!sl && !isManual() ? `<div class="note">${t('no_save')}</div>` : ''}
    ${S.status?.loadingSave ? `<div class="note" role="status">${IC.refresh}<span>${t('loading_save')}</span></div>` : ''}
    ${v.steam && !v.steam.available ? `<div class="note">${t('steam_off')}</div>` : ''}

    <div class="home-grid"><div class="home-main">
      ${tq ? `<div class="section-title lit"><div><h3>${t('tracking_now')}</h3></div></div>${trackedCard(tq)}` : ''}
      <div class="section-title ${tq ? '' : 'lit'}"><div><h3>${t('next_steps')}</h3></div></div>
      ${lead ? featureQuest(lead) : ''}
      ${next.length ? `<div class="gcard-grid qcards">${next.map(o => questCard(o)).join('')}</div>` : lead ? '' : `<p class="muted">${t('all_done')}</p>`}

      <div class="section-title"><div><h3>${t('progress_by_area')}</h3></div></div>
      ${areaCards(metrics)}
      ${cmHome()}

      <div class="section-title"><div><h3>${t('main_story')}</h3></div></div>
      <div class="chapters">${ov.chapters.map(c => `<a class="chapter ${c.done >= c.total ? 'done' : ov.currentChapter?.key === c.key ? 'cur' : ''}" href="#/guide/story"><span class="story-dot"></span><b>${esc(chapterLabel(c))}</b><small>${c.done}/${c.total}</small></a>`).join('')}</div>
    </div>
    <aside class="tablet">
      <h2>${t('ov_journey')}</h2>
      <a href="#/guide" style="display:block;text-decoration:none"><div class="tb-total"><span>${t('total_progress')}</span><b>${Math.floor(overall)}%</b></div>
        ${bar(overall, 100, 'accent')}<div class="tb-count">${fmtN(totD)}<span>/${fmtN(totT)}</span></div>${pctLine(metrics)}</a>
      <dl class="tb-facts">
        ${ov.currentChapter ? fact(t('current_chapter'), esc(chapterLabel(ov.currentChapter))) : ''}
        ${play.minutes ? fact(t('playtime'), duration(play.minutes), play.lastSession ? t('last_session', { d: duration(play.lastSession / 60) }) : '') : ''}
        ${isManual() ? fact(t('mm_last_mark'), manualData().updated ? relTime(manualData().updated) : '—', t('plat_' + (manualData().platform || 'ps5')))
          : fact(t('last_save'), lastSave ? relTime(lastSave) : '—', lastSave ? `${dateTime(lastSave)} · ${esc(sl.slot)}` : t('no_save_short'))}
      </dl>
      ${isManual() ? `<button class="link-btn tb-redo" data-wizard>${t('mm_redo')}</button>` : ''}
      <h2>${t('latest_ach')}</h2>
      ${latest.length ? `<ul class="ov-latest">${latest.map(a => `<li><img src="${esc(a.icon)}" alt="" loading="lazy" onerror="achImgErr(this)"><div><strong>${esc(a.name)}</strong>${a.time ? `<small>${relTime(a.time)}</small>` : ''}</div></li>`).join('')}</ul>` : `<p class="faint">${t('no_latest')}</p>`}
      <a class="link-btn" href="#/achievements">${t('see_all')} (${unlocked.length}/${ach.length})</a>
      <h2 class="tb-near">${t('nearby')}</h2>
      <div class="near-list">${nearbyRows(7) || `<p class="muted">${v.player ? t('none_near') : t(isManual() ? 'mm_no_near' : 'no_save')}</p>`}</div>
      <a class="link-btn" href="#/map">${t('open_map')}</a>
    </aside></div>
  </div>`;
  bindRows(main); mountMinis(main);
}
/* Steam achievements of the story DLC (one per hero): outside the base game's 100%. */
const DLC_ACH = new Set(['35', '36', '37']);
function overviewMetrics(withDlc = true) {
  const v = S.view, ov = v.overview, all = mapItems();
  const ex = all.filter(i => CATBY[i.cat].group === 'explore' && i.counts);
  const exd = all.filter(i => CATBY[i.cat].group === 'dlc' && i.counts);
  const fac = (v.factions || []).reduce((a, f) => [a[0] + f.done, a[1] + f.total], [0, 0]);
  const ach = v.achievements || [];
  const achB = ach.filter(a => !DLC_ACH.has(String(a.id))), achX = ach.filter(a => DLC_ACH.has(String(a.id)));
  const achT = ach.length ? [achB.filter(a => a.unlocked).length, achB.length] : ov.achievements;
  const dl = ov.dlc || [0, 0];
  const dlc = { label: t('dlc_area'), icon: IC.spark, dlc: true, href: '#/guide/story',
    d: dl[0] + exd.filter(i => i.done).length + achX.filter(a => a.unlocked).length, t: dl[1] + exd.length + achX.length };
  return [
    { label: t('main_story'), icon: IC.book, d: ov.main[0], t: ov.main[1], href: '#/guide/story' },
    { label: t('factions'), icon: IC.flag, d: fac[0], t: fac[1], href: '#/guide/factions' },
    { label: t('challenges'), icon: IC.crown, d: ov.challenges[0], t: ov.challenges[1], href: '#/guide/challenges' },
    { label: t('exploration'), icon: IC.compass, d: ex.filter(i => i.done).length, t: ex.length, href: '#/guide/explore' },
    { label: t('knowledge'), icon: IC.collection, d: ov.knowledge[0], t: ov.knowledge[1], href: '#/guide/knowledge' },
    { label: t('achievements'), icon: IC.trophy, d: achT[0], t: achT[1], href: '#/achievements' },
  ].concat(withDlc && dlc.t ? [dlc] : []);
}
function basePercent(metrics = overviewMetrics()) { return overallPercent(metrics.filter(m => !m.dlc)); }
function pctLine(metrics) {
  const b = basePercent(metrics), a = overallPercent(metrics);
  return `<small class="pct-split"><b>${t('base_game')}:</b> ${Math.floor(b)}% · <b>${t('with_dlc')}:</b> ${Math.floor(a)}%</small>`;
}
/* Overall 100%: every area weighs the same (the journal alone has thousands of entries). */
function overallPercent(metrics = overviewMetrics()) {
  const ms = metrics.filter(m => m.t);
  return ms.length ? Math.round(ms.reduce((a, m) => a + m.d / m.t, 0) / ms.length * 1000) / 10 : 0;
}
function trackedCard(q) {
  const tr = S.view.tracked, m = mission(tr.mission), step = tr.step && mission(tr.step);
  const ms = questMissions(q), idx = ms.findIndex(x => x.key === tr.mission);
  return `<section class="tracked-card">
    <div class="tc-main">
      <h2>${esc(q.title)}</h2>
      <div class="tc-step"><span class="tc-num">${idx >= 0 ? idx + 1 : '•'}</span><div><b>${esc(missionTitle(m) || q.title)}</b>${step?.title ? `<div class="tc-sub">${IC.chev}${esc(step.title)}</div>` : ''}${m?.desc ? `<p>${esc(m.desc)}</p>` : ''}</div></div>
      <div class="tc-actions"><a class="btn primary" href="#/quests/${q.key}">${IC.quests}${t('full_guide')}</a>${tr.pos ? mapBtn(tr.pos, q.title, false) : ''}${tr.pos ? `<span class="dist">${distLabel(distTo(tr.pos))}</span>` : ''}</div>
    </div>
    ${tr.pos && S.mapMeta ? `<div class="mini-map tall" data-mini="${tr.pos.join(',')}" data-cat="tracked" data-label="${esc(missionTitle(m) || q.title)}"><span class="mini-cap">${IC.map}${t('open_in_map')}</span></div>` : ''}
  </section>`;
}
/* the areas of the 100% as picture cards, each with a picture of its own */
function areaCards(ms) {
  const kd = factionCards(), qi = qs => qs.map(quest).find(q => q?.img)?.img, KG = S.cat.knowledgeGroups || {};
  const ch = challengeGroups(), hern = kd.find(r => r.k === 'hernand') || kd[0], sea = kd.find(r => r.k === 'ocean');
  const pics = [qi((S.view.overview.chapters || []).flatMap(c => c.quests).slice().reverse()), hern && kdImg(hern.cards), (ch.find(x => x.id === 'combat') || ch[0])?.cs.map(c => quest(c.key)?.img).find(Boolean),
    MAPCATS.filter(c => c.group === 'explore').map(exImg).find(Boolean), (S.view.knowledge || []).map(k => knImg(KG[k.key])).find(Boolean), (ch.find(x => x.id === 'minigames') || ch[0])?.cs.map(c => quest(c.key)?.img).find(Boolean), sea && kdImg(sea.cards)];
  return `<div class="gcard-grid areas">${ms.map((m, i) => cardShell({ href: m.href, title: m.label, d: m.d, t: m.t, img: pics[i], emb: m.icon, color: '#6b6a64', sub: pctI(m.d, m.t) + '%' })).join('')}</div>`;
}
/* the next thing to do, given room: its picture, the step and where it is */
function featureQuest(q) {
  const [d, tot] = questProgress(q), cm = mission(currentMissionKey(q)), pos = questPos(q), f = q.faction && faction(q.faction);
  const img = cm?.img || q.img || (cm?.steps || []).map(k => mission(k)?.img).find(Boolean) || f?.img, sub = (cm?.steps || []).map(mission).find(x => x?.title && mState(x.key) !== DONE);
  const txt = cm?.desc || q.desc || '';
  return `<section class="feature">${img ? `<a class="ft-pic" href="#/quests/${q.key}" tabindex="-1" aria-hidden="true"><img src="${imgUrl(img)}" alt="" onerror="this.parentNode.remove()"></a>` : ''}
    <div class="ft-text"><h2><a href="#/quests/${q.key}">${esc(q.title)}</a></h2><p class="ft-meta">${[f?.title || t('cat_' + questCategory(q)), t('steps_count', { d, t: tot }), pos ? distLabel(distTo(pos)) : ''].filter(Boolean).map(esc).join(' · ')}</p>
      ${cm && missionTitle(cm) !== q.title ? `<p class="ft-step">${esc(missionTitle(cm))}${sub ? `<span>${esc(sub.title)}</span>` : ''}</p>` : ''}${txt ? `<p class="ft-desc">${esc(txt.split('\n')[0])}</p>` : ''}
      <div class="tc-actions"><a class="btn primary" href="#/quests/${q.key}">${t('full_guide')}</a>${pos ? mapBtn(pos, q.title, false) + pinBtn(pos, q.title) : ''}</div></div></section>`;
}
/* where the player is: the place, then its region */
function whereParts() {
  const p = S.view?.player; if (!p) return ['', ''];
  const chain = (regionAt(p.x, p.z)?.chain || []).slice(-2).reverse(), n = S.view?.nearby?.nodes?.[0];
  return n?.title ? [n.title, chain.join(', ')] : [chain[0] || '', chain[1] || ''];
}
/* a quest as the game's journal shows it: its picture, name, distance and steps */
function questCard({ q }, sub = null) {
  const [d, tot] = questProgress(q), cm = mission(currentMissionKey(q)), pos = questPos(q), f = q.faction && faction(q.faction);
  const img = cm?.img || q.img || (cm?.steps || []).map(k => mission(k)?.img).find(Boolean) || f?.img;
  return cardShell({ href: `#/quests/${q.key}`, title: q.title, d, t: tot, img, emb: f ? facEmblem(f.name) : IC.book, color: '#6b6a64', sub: sub ?? (pos ? distLabel(distTo(pos)) : ''), attrs: `data-k="${q.key}"`,
    ach: isManual() ? `<span class="gc-mark" data-mq="${q.key}" role="button" tabindex="0" aria-label="${t(qDone(q.key) ? 'mm_unmark' : 'mm_mark')}">${checkFor(d, tot)}</span>` : '' });
}
/* a quest the player can follow: the game's files also hold internal ones, with no step to show */
const followable = q => !!q?.title && !q.meta && (stepList(q).length > 0 || (q.missions || []).some(k => mission(k)?.endless));
function hasStepsLeft(q) { const ms = stepList(q); return ms.length > 0 && !qDone(q.key) && ms.some(m => mState(m.key) !== DONE); }
function nextObjectives() {
  const out = [], seen = new Set();
  const tq = trackedQuest(); if (tq) { out.push({ q: tq, why: t('tracking') }); seen.add(tq.key); }
  if (isManual()) return manualNext();  // no save: what comes next in the story and in the factions already begun
  const active = Object.values(S.cat.quests).filter(q => q.title && !q.meta && qStatus(q.key) === 'active' && !seen.has(q.key) && hasStepsLeft(q));
  const main = active.filter(q => questCategory(q) === 'main');
  main.forEach(q => { out.push({ q, why: t('cat_main') }); seen.add(q.key); });
  active.filter(q => !seen.has(q.key) && questCategory(q) !== 'challenge').map(q => [q, distTo(questPos(q)) ?? 1e9]).sort((a, b) => a[1] - b[1]).slice(0, 6)
    .forEach(([q]) => { out.push({ q, why: t('cat_' + questCategory(q)) }); seen.add(q.key); });
  return out.slice(0, 7);
}
function objRow(o) {
  const q = o.q, [d, tot] = questProgress(q), pos = questPos(q), cm = mission(currentMissionKey(q));
  return `<div class="row click" data-quest="${q.key}">${checkFor(d, tot)}<div class="grow"><div class="t">${esc(q.title)}</div><div class="d">${esc(o.why)}${cm ? ` · ${esc(missionTitle(cm))}` : ''}</div></div>${pos ? `<span class="dist">${distLabel(distTo(pos))}</span>` : ''}${IC.chev}</div>`;
}
function nearbyRows(n) {
  const p = S.view?.player; if (!p) return '';
  const ab = inAbyss([p.x, p.y, p.z]);
  const items = mapItems().filter(it => !it.done && it.cat !== 'tracked' && CATBY[it.cat].group !== 'places' && it.cat !== 'gates' && inAbyss(it.pos) === ab).map(it => [it, distTo(it.pos)]).filter(x => x[1] < (S.status?.settings?.nearbyRadius || 1500) * 2).sort((a, b) => a[1] - b[1]);
  // several of the same thing at the same place (a mine's veins) are one line: the nearest, and how many
  const by = new Map();
  for (const [it, d] of items) { const k = it.cat + '|' + rowText(it).join('|'), o = by.get(k); if (o) o.n++; else by.set(k, { it, d, n: 1 }); }
  return [...by.values()].slice(0, n).map(({ it, d, n: many }) => `<div class="row click" ${it.quest ? `data-quest="${it.quest}"` : `data-goto="${it.pos.join(',')}" data-label="${esc(it.title)}"`}>${badgeHTML(it.cat, 26)}<div class="grow"><div class="t">${esc(rowText(it)[0])}</div><div class="d">${esc(rowText(it)[1])}${many > 1 ? ` ×${many}` : ''}</div></div><span class="dist">${distLabel(d)}</span></div>`).join('');
}

/* ================= quests ================= */
const QS = p => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg>`;
const QST_IC = {
  tracking: QS('<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2.4" fill="currentColor"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/>'),
  active: QS('<path d="M6 3h12M6 21h12"/><path d="M7.5 3v2.5a4.5 4.5 0 0 0 9 0V3M7.5 21v-2.5a4.5 4.5 0 0 1 9 0V21"/><path d="M10 19.5h4" stroke-width="2.6"/>'),
  new: QS('<path d="M6 3h9l3 3v15H6z"/><path d="M12 8v5M12 16.5v.2" stroke-width="2.4"/>'),
  blocked: QS('<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>'),
  done: QS('<circle cx="12" cy="12" r="9"/><path d="m8 12.5 3 3 5-6"/>'),
  open: QS('<circle cx="12" cy="12" r="8.5" stroke-dasharray="3.2 3"/><path d="M12 8v4l2.5 2"/>'),
  all: QS('<rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/>'),
};
const QST_ORDER = ['tracking', 'active', 'new', 'blocked', 'done'];
/* a quest's state as the list shows it: tracked, in progress, not started, waiting on other quests, done */
function qKind(q) {
  if (qDone(q.key)) return 'done';
  if (S.view?.tracked?.quest === q.key) return 'tracking';
  if (qStatus(q.key) === 'active') return 'active';
  return (q.req || []).some(r => !qDone(r)) ? 'blocked' : 'new';
}
function questRow(q, sel) {
  const [d, tot] = questProgress(q), k = qKind(q), pos = questPos(q), fac = q.faction && faction(q.faction), cat = questCategory(q);
  const cm = k === 'active' || k === 'tracking' ? mission(currentMissionKey(q)) : null;
  const next = cm && missionTitle(cm) && missionTitle(cm) !== q.title ? missionTitle(cm) : '';
  return `<a class="qcard k-${k} ${sel ? 'sel' : ''}" href="#/quests/${q.key}" data-k="${q.key}" aria-label="${esc(q.title)} · ${t('qk_' + k)}">
    <span class="qst" ${isManual() ? `data-mq="${q.key}" role="button" aria-label="${t(k === 'done' ? 'mm_unmark' : 'mm_mark')}"` : ''} title="${t('qk_' + k)}">${QST_IC[k]}</span>
    <span class="qc-main"><span class="qc-title">${esc(q.title)}${achievementsFor(q.key).length ? `<span class="ach-dot" title="${t('helps_ach_short')}">${IC.achievements}</span>` : ''}</span>
      <span class="qc-meta"><span class="qc-cat">${QCAT_IC[cat] || ''}${esc(t('cat_' + cat))}</span>${fac?.title || chapterName(q.group) ? `<span>${esc(fac?.title || chapterName(q.group))}</span>` : ''}</span>
      ${next ? `<span class="qc-next">${IC.play}<span>${esc(next)}</span></span>` : k === 'blocked' ? `<span class="qc-next blk">${IC.lock}<span>${t('qk_blocked_d')}</span></span>` : ''}
      ${tot > 0 ? `<span class="qc-prog"><span class="qbar"><i style="width:${pct(d, tot)}%"></i></span><small>${t('steps_short', { d, t: tot })}</small></span>` : ''}</span>
    ${pos && k !== 'done' ? `<span class="qc-dist">${IC.pin}${distLabel(distTo(pos))}</span>` : ''}</a>`;
}
const QCAT_IC = {
  all: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg>',
  main: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M14.5 17.5 3 6V3h3l11.5 11.5"/><path d="m13 19 6-6"/><path d="m16 16 4 4"/><path d="m19 21 2-2"/></svg>',
  dlc: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 2.7 5.5 6 .9-4.4 4.2 1 6L12 16.8 6.6 19.6l1-6L3.3 9.4l6-.9z"/></svg>',
  faction: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 22V4"/><path d="M4 4h13l-2.5 4L17 12H4"/></svg>',
  challenge: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3"/></svg>',
  other: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/></svg>',
};
function pageQuests(main) {
  const f = S.ui.qf || (S.ui.qf = { q: '', cat: 'all', sort: 'smart', st: 'open' });
  if (!f.st) f.st = 'open';
  if (S.arg?.[0] && isNaN(+S.arg[0]) && ['all', 'main', 'dlc', 'faction', 'challenge', 'other'].includes(S.arg[0])) f.cat = S.arg[0];  // #/quests/faction
  const sel = S.arg && !isNaN(+S.arg[0]) ? +S.arg[0] : null, selQ = sel && quest(sel);
  const all = Object.values(S.cat.quests).filter(q => q.title && !q.meta && q.missions?.length && (stepList(q).length > 0 || q.missions.some(k => mission(k)?.endless)));
  const counts = { all: 0, main: 0, dlc: 0, faction: 0, challenge: 0, other: 0 }, totals = { ...counts };
  all.forEach(q => { const c = questCategory(q); totals.all++; totals[c]++; if (qStatus(q.key) !== 'done') { counts.all++; counts[c]++; } });
  const QCATS = ['all', 'main', 'dlc', 'faction', 'challenge', 'other'];
  const catLbl = x => x === 'all' ? t('all') : t('cat_' + x);
  // how many quests of the chosen category are in each state
  const inCat = all.filter(q => f.cat === 'all' || questCategory(q) === f.cat);
  const kc = { tracking: 0, active: 0, new: 0, blocked: 0, done: 0 }; inCat.forEach(q => kc[qKind(q)]++);
  const ST = [['open', 'open'], ['active', 'active'], ['new', 'new'], ['blocked', 'blocked'], ['done', 'done'], ['all', 'all']];
  const stN = x => x === 'open' ? inCat.length - kc.done : x === 'all' ? inCat.length : x === 'active' ? kc.active + kc.tracking : kc[x];
  const near = inCat.filter(q => !qDone(q.key) && questPos(q) && qKind(q) !== 'blocked').sort((a, b) => (QST_ORDER.indexOf(qKind(a)) - QST_ORDER.indexOf(qKind(b))) || (distTo(questPos(a)) ?? 1e9) - (distTo(questPos(b)) ?? 1e9)).slice(0, 8);
  const tq = trackedQuest();
  const overview = `<div class="qov"><div class="section-title"><div><h3>${t('qov_title')}</h3></div></div>
      ${tq ? `<div class="eyebrow">${t('tracking_now')}</div><div class="qov-list">${questRow(tq, false)}</div>` : ''}
      ${near.length ? `<div class="eyebrow">${t('qov_near')}</div><div class="gcard-grid">${near.map(q => questCard({ q })).join('')}</div>` : ''}
      <div class="qov-legend" aria-label="${t('qov_legend')}">${QST_ORDER.map(x => `<span class="k-${x}"><span class="qst">${QST_IC[x]}</span>${t('qk_' + x)}</span>`).join('')}</div></div>`;
  main.innerHTML = `<div class="guide">${guideNavHTML('quests')}<div class="guide-body qbody"><div class="split ${selQ ? 'has-sel' : ''}">
    <aside class="split-list">
      <div class="split-head">
        <div class="searchbox">${IC.search}<input id="qs" placeholder="${t('search_quests')}" value="${esc(f.q)}" aria-label="${t('search_quests')}"></div>
        <div class="split-tools">
          <select id="qst" class="select" aria-label="${t('qov_legend')}">${ST.map(([x]) => `<option value="${x}" ${f.st === x ? 'selected' : ''}>${t('qf_' + x)} (${fmtN(stN(x))})</option>`).join('')}</select>
          <select id="qcat" class="select" aria-label="${t('pick_category')}">${QCATS.filter(x => x === 'all' || totals[x] || f.cat === x).map(x => `<option value="${x}" ${f.cat === x ? 'selected' : ''}>${esc(catLbl(x))} (${fmtN(counts[x])})</option>`).join('')}</select>
          <select id="qsort" class="select" aria-label="${t('sort_by')}">${['smart', 'near', 'name'].map(s => `<option value="${s}" ${f.sort === s ? 'selected' : ''}>${t('sort_' + s)}</option>`).join('')}</select></div>
      </div>
      <div class="split-body" id="qlist"></div>
    </aside>
    <section class="split-detail" id="qdetail">${selQ ? `<div class="detail-top ${(S.hist?.length || 0) > 1 && !/^#\/quests\/?\d*$/.test(S.hist[S.hist.length - 2]?.hash || '') ? 'from-away' : ''}"><button class="btn small ghost back" data-back="#/quests">${IC.back}${t('back')}</button></div>${questGuide(selQ)}` : f.cat === 'faction' ? questsFactionCards(f) : overview}</section>
  </div></div></div>`;
  const draw = () => {
    const needle = f.q.trim().toLowerCase();
    let qs = all.filter(q => (f.cat === 'all' || questCategory(q) === f.cat) && (!needle || (q.title + ' ' + (q.subtitle || '') + ' ' + (faction(q.faction)?.title || '')).toLowerCase().includes(needle)));
    const want = k => f.st === 'all' || (f.st === 'open' ? k !== 'done' : f.st === 'active' ? k === 'active' || k === 'tracking' : k === f.st) || (needle && f.st === 'open');
    if (f.cat === 'faction' && !needle) { $('#qlist').innerHTML = questsByCard(f, sel, want); bindCardList(); return; }
    const groups = QST_ORDER.map(k => [k, []]);
    for (const q of qs) { const k = qKind(q); if (want(k)) groups[QST_ORDER.indexOf(k)][1].push(q); }
    const story = new Map((S.view?.overview?.chapters || []).flatMap(c => c.quests).map((k, i) => [k, i + 1]));  // the story in the game's own order
    const sorter = f.sort === 'name' ? (a, b) => a.title.localeCompare(b.title, locale())
      : f.sort === 'near' ? (a, b) => (distTo(questPos(a)) ?? 1e9) - (distTo(questPos(b)) ?? 1e9)
      : (a, b) => (questCategory(a) === 'main' ? 0 : 1) - (questCategory(b) === 'main' ? 0 : 1) || (story.get(a.key) ?? 0) - (story.get(b.key) ?? 0) || (distTo(questPos(a)) ?? 1e9) - (distTo(questPos(b)) ?? 1e9);
    let html = '';
    for (const [k, list] of groups) {
      if (!list.length) continue;
      list.sort(sorter);
      const open = S.ui['qg_' + k] !== false;
      html += `<div class="qgroup k-${k}"><button class="qgroup-h" data-g="${k}" aria-expanded="${open}">${IC.chev.replace('class="chev"', `class="chev ${open ? 'open' : ''}"`)}<span class="qst">${QST_IC[k]}</span><span>${t('qk_' + k + '_pl')}</span><span class="n">${list.length}</span></button>
        ${open ? list.slice(0, 300).map(q => questRow(q, q.key === sel)).join('') : ''}</div>`;
    }
    $('#qlist').innerHTML = html || `<div class="empty small">${f.st === 'open' && !needle ? t('all_done') : t('no_results')}</div>`;
    $$('.qgroup-h', $('#qlist')).forEach(b => b.onclick = () => { S.ui['qg_' + b.dataset.g] = S.ui['qg_' + b.dataset.g] === false; draw(); });
  };
  function bindCardList() {
    $$('.qgroup-h', $('#qlist')).forEach(b => b.onclick = () => { S.ui['qg_' + b.dataset.g] = !(S.ui['qg_' + b.dataset.g] ?? (b.dataset.g === f.fcard)); draw(); });
  }
  $$('[data-fcard]', main).forEach(a => a.onclick = e => { e.preventDefault(); f.fcard = a.dataset.fcard; S.ui['qg_' + f.fcard] = true; draw(); $(`.qgroup-h[data-g="${f.fcard}"]`)?.scrollIntoView({ block: 'start' }); });
  $('#qs').oninput = e => { f.q = e.target.value; draw(); };
  const pickCat = v => { f.cat = v; S.keepScroll = true; render(); };
  $('#qcat').onchange = e => pickCat(e.target.value);
  $('#qst').onchange = e => { f.st = e.target.value; S.keepScroll = true; render(); };
  $$('.qcat-card').forEach(b => b.onclick = () => pickCat(b.dataset.v));
  $('#qsort').onchange = e => { f.sort = e.target.value; draw(); };
  $$('[data-st]', main).forEach(b => b.onclick = () => { f.st = b.dataset.st; S.keepScroll = true; render(); });
  draw();
  const d = $('#qdetail'); bindRows(d); mountMinis(d);
  if (selQ && !S.keepScroll) {
    d.scrollTop = 0;
    const cur = $('[data-cur]', d); if (cur) setTimeout(() => cur.scrollIntoView({ block: 'center', behavior: 'smooth' }), 120);
    const r = $(`.qrow[data-k="${sel}"]`); if (r) r.scrollIntoView({ block: 'nearest' });
  }
}

/* ================= guide 100% ================= */
const GUIDE_TABS = [['roadmap', 'spark'], ['story', 'book'], ['factions', 'flag'], ['challenges', 'crown'], ['explore', 'compass'], ['knowledge', 'collection'], ['honorary', 'person'], ['quests', 'quests']];
const guideTabs = () => GUIDE_TABS.filter(([x]) => x !== 'honorary' || S.cat?.honorary?.people?.length);
const GUIDE_HREF = { quests: '#/quests' };
/* the guide's tabs as a strip, on the full-width pages that belong to the guide (all quests, the journal) */
function guideStrip(on) {
  return `<nav class="gstrip" aria-label="${t('nav_guide')}">${guideTabs().map(([x, ic]) => `<a class="${x === on ? 'on' : ''}" href="${GUIDE_HREF[x] || '#/guide/' + x}" ${x === on ? 'aria-current="page"' : ''}>${IC[ic]}<span>${t('tab_' + x)}</span></a>`).join('')}</nav>`;
}
function guideNavHTML(tab, tot = guideTotals()) {
  return `<nav class="guide-nav" aria-label="${t('nav_guide')}">${guideTabs().map(([x, ic]) => { const [d, tt] = tot[x] || [0, 0]; return `<a class="gtab ${x === tab ? 'on' : ''}" href="${GUIDE_HREF[x] || '#/guide/' + x}" ${x === tab ? 'aria-current="page"' : ''}>${IC[ic]}<span class="grow"><b>${t('tab_' + x)}</b><small>${x === 'roadmap' ? t('pct_complete', { p: Math.floor(d) }) : `${pctI(d, tt)}% · ${t('remaining', { n: fmtN(tt - d) })}`}</small></span></a>`; }).join('')}</nav>`;
}
function guideTotals() {
  const v = S.view, ov = v.overview, m = overviewMetrics();
  const op = overallPercent(m);
  const qs = Object.values(S.cat.quests).filter(q => q.title && !q.meta && q.missions?.length && stepList(q).length > 0);
  return { roadmap: [op, 100], story: ov.main, factions: [m[1].d, m[1].t], challenges: ov.challenges, explore: [m[3].d, m[3].t], knowledge: ov.knowledge, honorary: [honPeople().filter(p => owns(p.key)).length, HON_MAX], quests: [qs.filter(q => qDone(q.key)).length, qs.length] };
}
function totalBar(label, d, tt) {
  return `<div class="gtotal"><div><span>${esc(label)}</span> <b>${pctI(d, tt)}%</b></div>${bar(d, tt, 'accent')}<small>${fmtN(d)}<span>/${fmtN(tt)}</span></small></div>`;
}
function guideHead(tab, tot) { return `<div class="ghead"><p>${t('tabd_' + tab)}</p>${totalBar(t('tab_' + tab), ...tot[tab])}</div>`; }
function pageGuide(main) {
  const want = { journal: 'knowledge', missions: 'quests' }[S.arg?.[0]] || S.arg?.[0];
  const tab = guideTabs().some(([x]) => x === want) ? want : 'roadmap';
  const showDone = !!S.ui.showDone;
  const tot = guideTotals();
  let body = '';
  if (tab === 'roadmap') body = guideRoadmap(tot);
  else if (tab === 'story') body = guideStory(showDone);
  else if (tab === 'factions') body = S.arg?.[1] === 'k' ? guideKingdom(S.arg[2], showDone) : S.arg?.[1] ? guideFaction(S.arg[1], showDone) : guideFactions(showDone);
  else if (tab === 'challenges') body = S.arg?.[1] === 'g' ? guideChallengeGroup(S.arg[2], showDone) : guideChallenges(showDone);
  else if (tab === 'explore') body = S.arg?.[1] ? guideExploreCat(S.arg[1], showDone) : guideExplore(showDone);
  else if (tab === 'honorary') body = guideHonorary();
  else body = S.arg?.[1] ? guideKnowledgeGroup(+S.arg[1], showDone) : guideKnowledge(showDone);
  main.innerHTML = `<div class="guide">${guideNavHTML(tab, tot)}
    <div class="guide-body page">
      <h1 class="sr-only">${t('tab_' + tab)}</h1>
      ${S.arg?.[1] || tab === 'roadmap' ? '' : guideHead(tab, tot)}
      ${S.arg?.[1] ? `<label class="toggle done-toggle"><input type="checkbox" id="showDone" ${showDone ? 'checked' : ''}>${t('show_done')}</label>` : ''}
      ${body}${guideFoot(tab, tot)}</div></div>`;
  const sd = $('#showDone'); if (sd) sd.onchange = e => { S.ui.showDone = e.target.checked; S.keepScroll = true; render(); };
  const kq = $('#kq'); if (kq) kq.oninput = e => { S.ui.kq = e.target.value; const p = e.target.selectionStart; S.keepScroll = true; render(); const n = $('#kq'); n.focus(); n.setSelectionRange(p, p); };
  if (tab === 'honorary') bindHonorary(main);
  bindRows(main);
  bindFolds(main);
  mountMinis(main);
}
function bindFolds(root) {
  $$('details.fold', root).forEach(d => {
    const id = d.dataset.id;
    const fill = () => {
      const b = $('.body[data-lazy]', d);
      if (b && d.open) { const q = quest(+b.dataset.lazy); if (q) { b.innerHTML = questGuide(q, { noMini: true, embedded: true }); b.removeAttribute('data-lazy'); bindRows(b); } }
    };
    if (S.ui.open?.[id]) { d.open = true; fill(); }
    d.addEventListener('toggle', () => { S.ui.open = S.ui.open || {}; S.ui.open[id] = d.open; fill(); });
  });
}
function fold(id, head, inner, d, tot, extra = '') {
  return `<details class="fold" data-id="${esc(id)}"><summary>${IC.chev}${checkFor(d, tot)}<div class="grow">${head}</div>${extra}<span class="cnt">${d}/${tot}</span></summary><div class="body">${inner}</div></details>`;
}
function questFold(q) {
  const [d, tot] = questProgress(q), pos = questPos(q), cm = mission(currentMissionKey(q));
  return `<details class="fold quest" data-id="q${q.key}"><summary>${IC.chev}${isManual() ? `<span data-mq="${q.key}" class="mq-check">${checkFor(d, tot)}</span>` : checkFor(d, tot)}<div class="grow"><b>${esc(q.title)}</b>${achievementsFor(q.key).length ? `<span class="ach-dot" title="${esc(t('helps_ach_short') + ': ' + achievementsFor(q.key).map(a => a.name).join(', '))}">${IC.achievements}</span>` : ''}<div class="fsub">${statusBadge(q.key)}${cm && missionTitle(cm) !== q.title ? `<span>${t('next')}: ${esc(missionTitle(cm))}</span>` : ''}</div></div>
    ${pos && !qDone(q.key) ? `<span class="dist">${distLabel(distTo(pos))}</span>` : ''}<span class="cnt">${d}/${tot}</span></summary><div class="body" data-lazy="${q.key}"></div></details>`;
}
/* one next objective as a wide row: picture, name, what to do now, how far, how much is done */
function roadRow(o) {
  const q = o.q, [d, tot] = questProgress(q), cm = mission(currentMissionKey(q)), pos = questPos(q), f = q.faction && faction(q.faction);
  const img = cm?.img || q.img || (cm?.steps || []).map(k => mission(k)?.img).find(Boolean) || f?.img;
  const now = cm && missionTitle(cm) !== q.title ? missionTitle(cm) : o.why;
  return `<a class="rn" href="#/quests/${q.key}" data-k="${q.key}"><span class="rn-pic">${img ? `<img src="${imgUrl(img)}" alt="" loading="lazy" decoding="async" onerror="this.remove()">` : f ? facEmblem(f.name) : IC.book}</span>
    <span class="grow"><b>${esc(q.title)}</b><small>${[now, pos && distLabel(distTo(pos))].filter(Boolean).map(esc).join(' · ')}</small></span>
    ${isManual() ? `<span class="rn-mark" data-mq="${q.key}" role="button" tabindex="0" aria-label="${t('mm_mark')}">${checkFor(d, tot)}</span>` : ''}<span class="rn-n">${d}/${tot}</span></a>`;
}
/* the foot of every guide tab: the tab before it and the one that follows */
function guideFoot(tab, tot) {
  const tabs = guideTabs(), i = tabs.findIndex(([x]) => x === tab), left = tabs.slice(i + 1).find(([x]) => (tot[x]?.[0] || 0) < (tot[x]?.[1] || 0)), next = left || tabs[i + 1];
  const link = (e, k, c) => { if (!e) return ''; const [d, tt] = tot[e[0]] || [0, 0];
    return `<a class="gf ${c}" href="${GUIDE_HREF[e[0]] || '#/guide/' + e[0]}"><small>${t(k)}</small><b>${t('tab_' + e[0])}</b><span>${e[0] === 'roadmap' ? t('pct_complete', { p: Math.floor(d) }) : `${pctI(d, tt)}% · ${t('remaining', { n: fmtN(tt - d) })}`}</span></a>`; };
  return `<nav class="guide-foot" aria-label="${t('nav_guide')}">${link(tabs[i - 1], 'guide_prev', 'prev')}${link(next, 'guide_next', 'next')}</nav>`;
}
function guideRoadmap(tot) {
  const v = S.view, m = overviewMetrics();
  const g = S.guides?.roadmap || [];
  const d = m.reduce((a, x) => a + x.d, 0), tt = m.reduce((a, x) => a + x.t, 0);
  const nxt = nextObjectives().slice(0, 6);
  const op = overallPercent(m);
  return `<div class="ghead"><div><h2>${t('road_title')}</h2><p>${t(isManual() ? 'road_text_m' : 'road_text', { d: fmtN(d), t: fmtN(tt) })}</p></div>${totalBar(t('total_progress'), op, 100).replace(/<small>.*<\/small>/, pctLine(m))}</div>
    ${areaCards(m)}
    <div class="road-now ${nxt.length && g.length ? '' : 'one'}">
      ${nxt.length ? `<section><div class="section-title lit"><div><h3>${t('next_steps')}</h3></div></div><div class="rn-list">${nxt.map(roadRow).join('')}</div></section>` : ''}
      ${g.length ? `<section><div class="section-title"><div><h3>${t('road_order')}</h3></div></div>
      <ol class="road-steps">${g.map(s => `<li><b>${esc(s.title.replace(/^\d+\.\s*/, ''))}</b><p>${esc(s.text)}</p></li>`).join('')}</ol></section>` : ''}
    </div>`;
}
function guideStory() {
  const ov = S.view?.overview || {}, chs = ov.chapters || [], dl = ov.dlcStory;
  // what is left comes first, then the finished ones in the story's order
  const cards = (qs, sub) => [...qs.filter(q => !qDone(q.key)), ...qs.filter(q => qDone(q.key))].map(q => questCard({ q }, sub(q))).join('');
  const inCh = new Map(); chs.forEach(c => c.quests.forEach(k => inCh.set(+k, c)));
  const base = [...inCh.keys()].map(quest).filter(q => q && q.title), dlc = (dl?.quests || []).map(quest).filter(q => q && q.title);
  const pic = qs => (qs.find(q => q.img && !qDone(q.key)) || qs.find(q => q.img))?.img;
  return cardRow(t('story_base'), ov.main?.[0] || 0, ov.main?.[1] || 0, cards(base, q => chapterLabel(inCh.get(+q.key))), '#c47b3c', pic(base), IC.book)
    + (dl?.total ? cardRow(t('dlc_story'), dl.done, dl.total, cards(dlc, heroOf), '#3a8fb7', pic(dlc), EMB.dlc, '', 'DLC') : '')
    + `<p class="faint small">${t('story_base_text', { d: ov.main?.[0] || 0, t: ov.main?.[1] || 0 })}</p>`;
}
function heroOf(q) { return /_Kliff$/.test(q.name) ? 'Kliff' : /_Damian$/.test(q.name) ? 'Damiane' : /_Oongka$/.test(q.name) ? 'Oongka' : ''; }
const KINGDOMS = ['graymane', 'hernand', 'demeniss', 'delesyia', 'pailune', 'crimson', 'ocean', 'other'];
/* ---------- factions, laid out like the game's journal ----------
   One row per kingdom (the Greymanes first), one card per faction; a faction the game splits
   into tabs (the Greymanes: Scattered Embers, Sunrise Lands, Greymane missions, Charting the
   Unknown) shows one card per tab. Cards count steps (titled missions), as the game does. */
const DLC_PACK_NAME = 'Charting the Unknown';
function questsFactionCards(f) {
  return `<div class="qcat-pick"><div class="section-title"><div><h3>${t('cat_faction')}</h3><p>${t('fac_steps_note')}</p></div><button class="btn small ghost" data-v="all" onclick="S.ui.qf.cat='all';render()">${IC.back}${t('all')}</button></div>
    ${factionCards().map(({ k, cards }) => cardRow(t('kd_' + k), cards.reduce((a, c) => a + c.d, 0), cards.reduce((a, c) => a + c.t, 0),
      cards.map(c => facCard(c, k).replace('<a class="gcard', `<a data-fcard="${c.id}" class="gcard`)).join(''), KD_COLOR[k] || KD_COLOR.other, kdImg(cards))).join('')}</div>`;
}
function questsByCard(f, sel, want = k => k !== 'done') {
  return factionCards().map(({ k, cards }) => `<div class="qg-kd">${esc(t('kd_' + k))}</div>` + cards.map(c => {
    const qs = c.quests.filter(q => want(qKind(q)) || q.key === sel);
    const open = S.ui['qg_' + c.id] ?? (c.id === f.fcard);
    return `<div class="qgroup"><button class="qgroup-h" data-g="${c.id}">${IC.chev.replace('class="chev"', `class="chev ${open ? 'open' : ''}"`)}<span>${c.dlc ? '<span class="badge acc sm">DLC</span> ' : ''}${esc(c.title)}</span><span class="n">${c.d}/${c.t}</span></button>
      ${open ? qs.map(q => questRow(q, q.key === sel)).join('') || `<div class="empty small">${t('all_done')}</div>` : ''}</div>`;
  }).join('')).join('');
}  // the DLC's name is not translated in the game
function stepList(q) { return (q.missions || []).map(mission).filter(m => m && m.title && !placeholder(m.title) && !m.endless && !m.spare); }
function stepsOf(q) { const ms = stepList(q), all = qDone(q.key); return [all ? ms.length : ms.filter(m => mState(m.key) === DONE).length, ms.length]; }
function cardStats(qs) {
  let d = 0, tt = 0, act = 0;
  for (const q of qs) { const [a, b] = stepsOf(q); d += a; tt += b; if (qStatus(q.key) === 'active' && a < b) act++; }
  return { d, t: tt, act };
}
function factionCards() {
  const all = S.view?.factions || [], cat = S.cat.factions || [];
  return KINGDOMS.map(k => {
    const cards = [];
    for (const f of all.filter(x => (x.kingdom || 'other') === k)) {
      const cf = cat.find(x => x.key === f.key);
      const real = q => q && q.title && !q.meta && stepList(q).length > 0;
      if (cf?.tabs?.length) cf.tabs.forEach((tb, i) => cards.push({ id: `${f.key}-${i}`, fac: f, title: tb.dlc ? DLC_PACK_NAME : tb.title, desc: tb.desc, dlc: tb.dlc, quests: tb.quests.map(quest).filter(real) }));
      else cards.push({ id: String(f.key), fac: f, title: f.title, desc: f.desc, quests: f.quests.map(quest).filter(real) });
    }
    cards.forEach(c => Object.assign(c, cardStats(c.quests)));
    // the Great Ocean's quests come with the expansion pack: said on the card
    cards.forEach(c => { if (!c.dlc && c.quests.length && c.quests.filter(q => q.dlcPack || q.dlc).length * 2 > c.quests.length) c.pack = true; });
    return { k, cards: cards.filter(c => c.t > 0 || c.quests.length) };
  }).filter(r => r.cards.length);
}
const KD_COLOR = { graymane: '#b9c2cc', hernand: '#4ea6e6', demeniss: '#c9a227', delesyia: '#e07a3a', pailune: '#7fc4d8', crimson: '#d0473f', ocean: '#3a8fb7', other: '#8b8b8b' };
function cardRow(label, d, tt, cardsHTML, color, img, emb, href = '', note = '') {
  const tag = href ? 'a' : 'div';
  return `<section class="kd-row" style="--kd:${color}" aria-label="${esc(label)}"><${tag} class="kd-card ${img ? 'has-img' : ''}" ${href ? `href="${href}"` : ''}>${img ? `<img class="gc-bg" src="${imgUrl(img)}" alt="" loading="lazy" onerror="this.remove()">` : ''}${emb ? `<span class="kd-emb">${emb}</span>` : ''}
      <span class="kd-text"><b>${esc(label)}</b><span class="kd-pct">${pctI(d, tt)}%</span>${bar(d, tt, 'accent')}<small>${fmtN(d)}/${fmtN(tt)}${note ? ` · ${esc(note)}` : ''}</small></span></${tag}>
    <div class="gcard-grid">${cardsHTML || `<p class="faint">${t('all_done')}</p>`}</div></section>`;
}
const artUrl = k => SITE_MODE ? `art/${k}.webp` : `/api/art/${k}`;
/* emblems: one symbol per kind of faction / card */
const SV = p => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg>`;
const EMB = {
  house: SV('<path d="M12 3 4 6v6c0 4.5 3.4 7.7 8 9 4.6-1.3 8-4.5 8-9V6z"/><path d="M9 10h6M12 7v9"/>'),
  daily: SV('<path d="M3 11 12 4l9 7"/><path d="M5 10v10h14V10"/><path d="M10 20v-5h4v5"/>'),
  request: SV('<path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4M9 12h7M9 16h5"/>'),
  situation: SV('<path d="M12 3v18M5 7h14"/><path d="m5 7-3 6a3 3 0 0 0 6 0zM19 7l-3 6a3 3 0 0 0 6 0z"/>'),
  church: SV('<circle cx="12" cy="12" r="4"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2"/>'),
  witch: SV('<path d="M3 19h18"/><path d="M6 19c1-5 3-9 6-14 1 3 3 5 6 6-2 1-3 3-3 8"/>'),
  guild: SV('<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v6c0 1.7 3.1 3 7 3s7-1.3 7-3V6M5 12v6c0 1.7 3.1 3 7 3s7-1.3 7-3v-6"/>'),
  tribe: SV('<path d="M12 3 3 20h18z"/><path d="m12 3 3 17M12 3 9 20"/>'),
  military: SV('<path d="m14.5 17.5-11-11V3h3.5l11 11"/><path d="m13 19 6-6M16 16l4 4"/><path d="M9.5 17.5l11-11V3H17L6 14"/><path d="m11 19-6-6M8 16l-4 4"/>'),
  science: SV('<path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3"/><path d="M7 15h10"/>'),
  beast: SV('<path d="M4 8c2-4 5-5 8-5s6 1 8 5l-2 3 1 5-4 3h-6l-4-3 1-5z"/><path d="M9 11h.01M15 11h.01M10 15h4"/>'),
  ocean: SV('<path d="M2 18c2 0 2-1.5 4-1.5S8 18 10 18s2-1.5 4-1.5 2 1.5 4 1.5 2-1.5 4-1.5"/><path d="M5 14V9l7-6 7 6v5"/><path d="M12 3v11"/>'),
  graymane: SV('<path d="M6 9c0-3 2.7-6 6-6s6 3 6 6c0 4-2 6-2 9H8c0-3-2-5-2-9z"/><path d="M4 7c-1 2-1 5 1 7M20 7c1 2 1 5-1 7M10 11h.01M14 11h.01M10 15c1 .7 3 .7 4 0"/>'),
  dlc: SV('<path d="M3 17h18l-2 4H5z"/><path d="M12 3v14M12 4l7 9h-7M12 6 6 13h6"/>'),
};
function facEmblem(name = '', kingdom = '', dlc = false) {
  if (dlc) return EMB.dlc;
  if (kingdom === 'graymane') return EMB.graymane;
  const n = name.toLowerCase();
  if (/_daily$/.test(n)) return EMB.daily;
  if (/_request$/.test(n)) return EMB.request;
  if (/_situation$/.test(n)) return EMB.situation;
  if (/church|solumen|temple|monastery/.test(n)) return EMB.church;
  if (/witch|tariv|antumbra|sage/.test(n)) return EMB.witch;
  if (/trade|merchant|oil|rail|chocolate|guild|troll|redwind|silvermoon/.test(n)) return EMB.guild;
  if (/beighen|skoghorn|odeck|longleaf|tribe|nobility|stjar|knytlingar|muiquun|urdavah/.test(n)) return EMB.tribe;
  if (/knight|militia|outpost|airlab|forge|gorthak|dewhaven|pailune$/.test(n)) return EMB.military;
  if (/institute|lab|scholar/.test(n)) return EMB.science;
  if (/ocean|island/.test(n)) return EMB.ocean;
  if (/aeserion|serpent|god/.test(n)) return EMB.beast;
  return EMB.house;
}
const imgUrl = stem => stem ? `images/${stem}.webp?v=512` : '';
function cardShell({ href, title, d, t: tt, act, img, emb, color, attrs, cls = '', sub, count, icons, ach = '' }) {
  if (count != null) return cardShell({ href, title, d: 0, t: 0, img, emb, color, attrs, cls, sub, icons, ach }).replace('<span class="gc-n">0/0</span>', `<span class="gc-n">${esc(count)}</span>`).replace(`${esc(title)}: 0/0`, `${esc(title)}: ${esc(count)}`);
  const ok = tt > 0 && d >= tt;
  return `<a class="gcard ${img ? 'has-img' : ''} ${ok ? 'ok' : ''} ${cls}" ${href ? `href="${href}"` : ''} ${attrs || ''} style="--kd:${color || '#8b8b8b'}" aria-label="${esc(title)}: ${d}/${tt}${ok ? ' · ' + t('st_done') : ''}${ach ? ' · ' + t('helps_ach_short') : ''}">${ach}
    ${img ? `<img class="gc-bg" src="${imgUrl(img)}" alt="" loading="lazy" decoding="async" onerror="this.remove()">` : icons?.length ? `<span class="gc-icons">${icons.map(i => `<img src="itemicons/${esc(i)}.webp" alt="" loading="lazy" decoding="async" onerror="this.remove()">`).join('')}</span>` : `<span class="gc-ghost" aria-hidden="true">${emb || EMB.house}</span>`}
    <span class="gc-emb">${emb || EMB.house}</span>
    <span class="gc-text"><b class="gc-title">${esc(title)}</b>${sub ? `<small>${esc(sub)}</small>` : ''}</span>
    <div class="gc-foot">${ok ? `<span class="gc-ok">${IC.check}</span>` : act ? `<span class="gc-act" title="${t('n_active', { n: act })}">${IC.quests}${act}</span>` : '<span></span>'}<span class="gc-n">${d}/${tt}</span></div>
    ${tt ? `<i class="gc-bar" style="--p:${Math.round(100 * d / tt)}%"></i>` : ''}</a>`;
}
function plainCard({ href, title, d, t: tt, act, flag, badge, attrs, img, emb, color }) {
  if (img || emb) return cardShell({ href, title, d, t: tt, act, img, emb: emb || badge, color, attrs });
  const ok = tt > 0 && d >= tt;
  return `<a class="gcard ${ok ? 'ok' : ''}" ${href ? `href="${href}"` : ''} ${attrs || ''}>${badge || `<span class="gc-flag">${esc(flag || (title || '?').slice(0, 1))}</span>`}
    <b class="gc-title">${esc(title)}</b>
    <div class="gc-foot">${ok ? `<span class="gc-ok">${IC.check}</span>` : act ? `<span class="gc-act">${IC.quests}${act}</span>` : '<span></span>'}<span class="gc-n">${d}/${tt}</span></div></a>`;
}
function facCard(c, k) {
  const ff = (S.cat.factions || []).find(x => x.key === c.fac.key);
  const tab = c.id.includes('-') ? ff?.tabs?.[+c.id.split('-')[1]] : null;
  return cardShell({ href: `#/guide/factions/${c.id}`, title: c.title, d: c.d, t: c.t, act: c.act, img: (tab || ff)?.img, emb: facEmblem(ff?.name, k, c.dlc), color: KD_COLOR[k] || KD_COLOR.other, cls: c.dlc || c.pack ? 'dlc' : '', sub: c.dlc || c.pack ? 'DLC' : '', attrs: `data-peek="fc:${c.id}"`, ach: achMark(c.quests.map(q => q.key)) });
}
const sumBy = (xs, f) => xs.reduce((a, x) => a + f(x), 0);
function kdImg(cards) { return (S.cat.factions || []).find(x => x.key === cards[0]?.fac.key)?.img || cards.map(c => (S.cat.factions || []).find(x => x.key === c.fac.key)?.img).find(Boolean); }
/* one row per kingdom (Greymanes, Hernand… the Crimson Desert, the Great Ocean, others), its factions beside it */
function guideFactions() {
  const rows = factionCards();
  if (!rows.length) return `<div class="empty">${t('all_done')}</div>`;
  return rows.map(({ k, cards }) => cardRow(t('kd_' + k), sumBy(cards, c => c.d), sumBy(cards, c => c.t), cards.map(c => facCard(c, k)).join(''), KD_COLOR[k] || KD_COLOR.other, kdImg(cards),
    k === 'graymane' ? EMB.graymane : k === 'ocean' ? EMB.ocean : EMB.house, `#/guide/factions/k/${k}`, cards.every(c => c.pack || c.dlc) ? 'DLC' : '')).join('') + `<p class="faint small">${t('fac_steps_note')}</p>`;
}
/* a kingdom: its factions as cards, as the game's journal lays them out */
function guideKingdom(k) {
  const r = factionCards().find(x => x.k === k);
  const trail = [[t('nav_guide'), '#/guide'], [t('tab_factions'), '#/guide/factions'], [t('kd_' + k)]];
  if (!r) return backBar(trail) + `<div class="empty">—</div>`;
  const d = sumBy(r.cards, c => c.d), tt = sumBy(r.cards, c => c.t);
  return backBar(trail) + `<div class="fac-head" style="--kd:${KD_COLOR[k] || KD_COLOR.other}"><h2>${esc(t('kd_' + k))}</h2>
      ${bar(d, tt, 'accent')}<small>${t('steps_count', { d, t: tt })} · ${t('remaining', { n: tt - d })} · ${t('n_factions', { n: r.cards.length })}</small></div>
    <div class="gcard-grid">${r.cards.map(c => facCard(c, k)).join('')}</div>`;
}
function stepRowHTML(m, qd, label) {
  const md = qd || mState(m.key) === DONE;
  const pl = stepPlace(m), pos = pl.pos, wh = md ? null : pl.wh;
  const subs = (m.steps || []).map(mission).filter(x => x && x.title);
  const cur = !md && subs.find(x => mState(x.key) !== DONE);
  return `<div class="row step ${md ? 'done' : ''} ${m.endless ? 'endless' : ''}">${m.endless ? '<span class="inf">∞</span>' : `<span class="check ${md ? 'on' : ''}"></span>`}
    <div class="grow"><div class="t">${esc(missionTitle(m))}${m.endless ? ` <span class="badge endless" title="${t('endless_text')}">∞ ${t('endless')}</span>` : ''}</div>
      ${cur ? `<div class="d">${t('next')}: ${esc(cur.title)}</div>` : ''}${wh?.length ? `<div class="d where">${IC.pin}<span>${wh.map(n => esc(n.title)).join(' · ')}</span></div>` : ''}${!md && pl.approx && pos ? `<div class="d where approx">${IC.pin}<span>${t('approx_at', { p: esc(nearestNode(pos, 900)?.title || regionAt(pos[0], pos[2])?.title || '') })}</span></div>` : ''}</div>
    ${!md && pos ? `<span class="dist">${distLabel(distTo(pos))}</span>${mapBtn(pos, label || missionTitle(m))}${pinBtn(pos, missionTitle(m))}` : ''}</div>`;
}
function questSection(q) {
  const [d, tt] = stepsOf(q), qd = qDone(q.key);
  const ms = (q.missions || []).map(mission).filter(m => m && m.title);
  const open = S.ui.open?.['fq' + q.key] ?? (qStatus(q.key) === 'active' || ms.some(m => m.endless && !qd));
  const ach = achievementsFor(q.key);
  return `<details class="fold qsec ${qd ? 'done' : ''}" data-id="fq${q.key}" data-q="${q.key}" ${open ? 'open' : ''}><summary>${IC.chev}<div class="grow"><b>${esc(q.title)}</b><div class="fsub">${statusBadge(q.key)}${wantedSum(q) ? `<span class="faint">${wantedSum(q)}</span>` : ''}${ach.length ? `<span class="badge gold" title="${esc(ach.map(a => a.name).join(', '))}">${IC.achievements}${t('helps_ach_short')}</span>` : ''}</div></div>
      <a class="link small" href="#/quests/${q.key}">${t('open_quest')}</a><span class="cnt">${d}/${tt}</span></summary>
    <div class="body">${open ? questGuide(q, { embedded: true, noMini: true }) : ''}</div></details>`;
}
function guideFaction(id, showDone) {
  let c = null, kd = 'other';
  for (const r of factionCards()) { const x = r.cards.find(cc => cc.id === String(id)); if (x) { c = x; kd = r.k; break; } }
  if (!c) return backBar([[t('nav_guide'), '#/guide'], [t('tab_factions'), '#/guide/factions'], ['—']]) + `<div class="empty">—</div>`;
  const G = S.guides?.factions?.[c.fac.key];
  const qs = c.quests.filter(q => showDone || c.d >= c.t || !qDone(q.key) || q.missions?.some(m => mission(m)?.endless));  // in the game's order
  return backBar([[t('nav_guide'), '#/guide'], [t('tab_factions'), '#/guide/factions'], [t('kd_' + kd), `#/guide/factions/k/${kd}`], [c.title]]) + `
    <div class="fac-head"><h2>${esc(c.title)}${c.dlc || c.pack ? ` <span class="badge acc">DLC</span>` : ''}</h2><div class="under">${esc(t('kd_' + kd))}${c.title !== c.fac.title && c.fac.title !== t('kd_' + kd) ? ' · ' + esc(c.fac.title) : ''}${c.dlc ? ' · DLC' : ''}</div>
      ${c.desc && c.desc !== c.title ? `<p class="muted">${nl(c.desc)}</p>` : c.fac.desc && c.title === c.fac.title ? `<p class="muted">${nl(c.fac.desc)}</p>` : ''}
      ${bar(c.d, c.t, 'accent')}<small>${t('steps_count', { d: c.d, t: c.t })} · ${t('remaining', { n: c.t - c.d })}</small></div>
    ${achBannerKeys(c.quests.map(q => q.key))}${G ? `<div class="tipbox">${IC.book}<div><p>${esc(G.intro)}</p>${G.tip ? `<p><b>${t('reward_hint')}:</b> ${esc(G.tip)}</p>` : ''}</div></div>` : ''}
    ${qs.map(questSection).join('') || `<p class="faint">${t('all_done')}</p>`}`;
}
document.addEventListener('toggle', e => {
  const d = e.target;
  if (d?.matches?.('details.qsec')) {
    S.ui.open = S.ui.open || {}; S.ui.open[d.dataset.id] = d.open;
    const b = d.querySelector(':scope > .body');
    if (d.open && b && !b.children.length && quest(+d.dataset.q)) { b.innerHTML = questGuide(quest(+d.dataset.q), { embedded: true, noMini: true }); bindRows(b); }
  }
}, true);
function autoOpen(keys) {
  S.ui.open = S.ui.open || {};
  if (keys.some(k => S.ui.open['q' + k] != null)) return;
  const first = keys.find(k => qStatus(k) === 'active') ?? keys.find(k => !qDone(k));
  if (first != null) S.ui.open['q' + first] = true;
}
const CH_CATS = [[6002, 'exploration'], [6005, 'proficiency'], [6006, 'combat'], [7700, 'activities'], [6007, 'minigames'], [6008, 'ongoing']];
const CH_EMB = { exploration: SV('<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>'), proficiency: SV('<path d="m14.5 17.5-11-11V3h3.5l11 11"/><path d="m13 19 6-6M16 16l4 4"/>'),
  combat: SV('<path d="M12 3 4 6v6c0 4.5 3.4 7.7 8 9 4.6-1.3 8-4.5 8-9V6z"/>'), activities: SV('<circle cx="12" cy="8" r="4"/><path d="M6 21v-2a6 6 0 0 1 12 0v2"/>'),
  minigames: SV('<rect x="3" y="7" width="18" height="11" rx="3"/><path d="M8 11v3M6.5 12.5h3M15 12h.01M17 14h.01"/>'), ongoing: SV('<path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/>') };
const CH_COLOR = { exploration: '#4ea6e6', proficiency: '#c9a227', combat: '#d0473f', activities: '#62c36f', minigames: '#b07ad8', ongoing: '#8b8b8b' };
/* the game's challenge groups (exploration, proficiency, combat…), each with its challenges;
   anything outside them (the Abyss nexus run) belongs with exploration */
function challengeGroups() {
  const all = S.view?.challenges || [];
  const known = new Set(CH_CATS.map(c => c[0]));
  const grp = c => known.has(c.group) ? c.group : c.group === 5200 ? 6007 : 6002;
  return CH_CATS.map(([g, id]) => {
    const seen = new Map();
    for (const c of all.filter(c => grp(c) === g)) { const o = seen.get(c.title); if (!o || c.done > o.done || (c.done === o.done && c.total > o.total)) seen.set(c.title, c); }
    const cs = [...seen.values()];
    return { g, id, cs, d: sumBy(cs, c => c.done), t: sumBy(cs, c => c.total), act: cs.filter(c => qStatus(c.key) === 'active' && c.done < c.total).length };
  }).filter(x => x.cs.length);
}
function chCard(c, id) {
  const mc = MAPCATS.find(x => x.quest === quest(c.key)?.name);
  return cardShell({ href: `#/guide/challenges/${c.key}`, title: c.title, d: c.done, t: c.total, act: qStatus(c.key) === 'active' && c.done < c.total ? 1 : 0,
    img: quest(c.key)?.img, emb: mc ? badgeHTML(mc.id, 22) : CH_EMB[id] || EMB.house, color: CH_COLOR[id], attrs: `data-peek="ch:${c.key}"`, ach: achMark([c.key]) });
}
function guideChallenges(showDone) {
  const groups = challengeGroups();
  const one = S.arg?.[1] ? (S.view?.challenges || []).find(c => String(c.key) === S.arg[1]) : null;
  if (one) {
    const gr = groups.find(x => x.cs.some(c => c.key === one.key)) || groups.find(x => x.cs.some(c => c.title === one.title));
    S.ui.open = S.ui.open || {}; if (S.ui.open['c' + one.key] == null) S.ui.open['c' + one.key] = true;
    return backBar([[t('nav_guide'), '#/guide'], [t('tab_challenges'), '#/guide/challenges'], ...(gr ? [[t('chc_' + gr.id), `#/guide/challenges/g/${gr.id}`]] : []), [one.title]]) + `
      <div class="fac-head" style="--kd:${CH_COLOR[gr?.id] || '#8b8b8b'}"><h2>${esc(one.title)}</h2><div class="under">${esc(gr ? t('chc_' + gr.id) : t('tab_challenges'))}</div>${bar(one.done, one.total, 'accent')}<small>${one.done}/${one.total} · ${t('remaining', { n: one.total - one.done })}</small></div>
      ${achBannerKeys([one.key])}${guideChallengeList([one], true)}`;
  }
  if (!groups.length) return `<div class="empty">${t('all_done')}</div>`;
  return groups.map(x => cardRow(t('chc_' + x.id), x.d, x.t, x.cs.map(c => chCard(c, x.id)).join(''), CH_COLOR[x.id] || '#8b8b8b',
    x.cs.map(c => quest(c.key)?.img).find(Boolean), CH_EMB[x.id] || EMB.house, `#/guide/challenges/g/${x.id}`)).join('');
}
/* one group: its challenges as cards */
function guideChallengeGroup(id, showDone) {
  const x = challengeGroups().find(g => g.id === id);
  const trail = [[t('nav_guide'), '#/guide'], [t('tab_challenges'), '#/guide/challenges'], [x ? t('chc_' + x.id) : '—']];
  if (!x) return backBar(trail) + `<div class="empty">—</div>`;
  const cs = x.cs.filter(c => showDone || c.done < c.total);
  return backBar(trail) + `<div class="fac-head" style="--kd:${CH_COLOR[id] || '#8b8b8b'}"><h2>${esc(t('chc_' + id))}</h2>
      ${bar(x.d, x.t, 'accent')}<small>${x.d}/${x.t} · ${t('remaining', { n: x.t - x.d })} · ${t('n_challenges', { n: x.cs.length })}</small></div>
    ${achBannerKeys(x.cs.map(c => c.key))}${cs.length ? `<div class="gcard-grid">${cs.map(c => chCard(c, id)).join('')}</div>` : `<div class="empty">${t('all_done')}</div>`}`;
}
function guideChallengeList(list, showDone) {
  return list.filter(c => showDone || c.done < c.total).map(c => {
    const q = quest(c.key), qd = qDone(c.key);
    const mc = MAPCATS.find(x => x.quest === q?.name);
    const ms = questMissions(q).filter(m => showDone || !missionDone(m.key, qd));
    const pts = mc ? (S.cat.points?.[mc.src || mc.id] || []) : [];
    const ptBy = Object.fromEntries(pts.filter(p => p.mission).map(p => [p.mission, p.pos]));
    // parts that all carry the challenge's own name (every Abyss nexus is "Abyss Nexus") are told apart by place
    const same = ms.length > 6 && ms.filter(m => missionTitle(m) === c.title).length > ms.length / 2;
    const it = ms.map(m => {
      const md = missionDone(m.key, qd);
      let pl = ptBy[m.key] ? { pos: ptBy[m.key] } : stepPlace(m, q);
      // a later tier of the same contest (arm wrestling II, III…) is played where the first one is
      if (!pl.pos) { const sib = (q.missions || []).map(k => ptBy[k]).find(Boolean); if (sib && /\b(I{1,3}|IV|V)$|Queda de Bra|Wrestl|Duel|Duelo|Competi|Torneio|Tournament/i.test(missionTitle(m) + ' ' + (partGoal(m, q) || ''))) pl = { pos: sib, approx: true }; }
      const pos = pl.pos, wh = pl.wh, approx = pl.approx;
      const place = pos ? placeName(pos) : '';
      const ttl = same && missionTitle(m) === c.title ? (place || missionTitle(m)) : missionTitle(m) || '—';
      const goal = m.desc ? '' : partGoal(m, q);
      const html = `<div class="row ${md ? 'done' : ''}">${mc ? badgeHTML(mc.id, 24) : `<span class="check ${md ? 'on' : ''}"></span>`}<div class="grow"><div class="t">${esc(ttl)}</div>${m.desc ? `<div class="d">${esc(m.desc)}</div>` : goal ? `<div class="d goal">${IC.target || ''}<span>${esc(goal)}</span></div>` : ''}${wh?.length ? `<div class="d where">${IC.pin}${wh.map(n => esc(n.title)).join(' · ')}</div>` : pos && place && place !== ttl ? `<div class="d where">${IC.pin}<span>${esc(place)}</span></div>` : ''}${approx && pos ? `<div class="d where approx">${IC.pin}<span>${t('approx_at', { p: esc(place) })}</span></div>` : ''}${!pos ? `<div class="d faint">${t('no_map_spot')}</div>` : ''}</div>${md ? `<span class="badge ok">${t('st_done')}</span>` : ''}${pos ? `<span class="dist">${distLabel(distTo(pos))}</span>${mapBtn(pos, ttl)}${pinBtn(pos, ttl)}` : ''}</div>`;
      return { html, pos, md };
    });
    let rows;
    if (same) {  // grouped by kingdom (the Abyss above them), nearest group first
      const groups = new Map();
      for (const x of it) { const g = areaOf(x.pos); if (!groups.has(g)) groups.set(g, []); groups.get(g).push(x); }
      rows = [...groups.entries()].sort((a, b) => (a[0] === '—') - (b[0] === '—') || Math.min(...a[1].map(x => distTo(x.pos) ?? 1e9)) - Math.min(...b[1].map(x => distTo(x.pos) ?? 1e9)))
        .map(([g, xs]) => { xs.sort((a, b) => (distTo(a.pos) ?? 1e9) - (distTo(b.pos) ?? 1e9)); return fold(`cg${c.key}-${g}`, `<b>${esc(g === '—' ? t('no_map_spot_g') : g)}</b>`, `<div class="list">${xs.map(x => x.html).join('')}</div>`, xs.filter(x => x.md).length, xs.length); }).join('');
    } else rows = `<div class="list">${it.map(x => x.html).join('')}</div>`;
    return fold('c' + c.key, `<b>${esc(c.title)}</b>${c.subtitle ? `<div class="fsub">${esc(c.subtitle)}</div>` : ''}`, `${mc ? `<button class="btn small ghost" data-mapcat="${mc.id}">${IC.map}${t('see_all_on_map')}</button>` : ''}${q?.name === 'Challenge_Abyssruins' ? `<p class="faint small">${t('nexus_note')}</p>` : ''}${rows}`, c.done, c.total, mc ? badgeHTML(mc.id, 24) : '');
  }).join('') || `<div class="empty">${t('all_done')}</div>`;
}
/* where a spot is, for grouping long lists: its kingdom (the biggest region it lies in), or the Abyss */
function areaOf(pos) {
  if (!pos) return '—';
  if (inAbyss(pos)) return t('layer_abyss');
  const r = regionAt(pos[0], pos[2]);
  if (r) return (r.chain?.length ? r.chain[r.chain.length - 1] : r.title) || t('kd_other');
  const n = nearestNode(pos, 9000);  // the expansion's sea lies outside the kingdoms' region map
  return n && /Ocean|Island/i.test(n.name || '') ? t('kd_ocean') : t('kd_other');
}
function exItems(id) { return mapItems().filter(i => i.cat === id); }
/* a picture for an exploration category: its challenge's, else one of the game's pictures of a place it is at */
function exImg(c) {
  const q = c.quest ? Object.values(S.cat.quests).find(x => x.name === c.quest) : null;
  if (q?.img) return q.img;
  const ch = (S.view?.challenges || []).map(x => quest(x.key)).find(x => x?.img && MAPCATS.find(m => m.quest === x.name)?.id === c.id);
  return ch?.img || null;
}
function exNameOf(i, c) { return i.sub && i.title !== catLabel(c) ? i.title : (placeName(i.pos) || i.title); }
const exName = exNameOf;
function guideExplore() {
  const all = mapItems();
  const html = ['explore', 'dlc'].map(g => {
    const cards = MAPCATS.filter(c => c.group === g).map(c => {
      const items = all.filter(i => i.cat === c.id);
      if (!items.length) return '';
      const trackable = items.some(i => i.trackable), d = items.filter(i => i.done).length;
      return cardShell({ href: `#/guide/explore/${c.id}`, title: catLabel(c), d, t: items.length, img: exImg(c),
        emb: badgeHTML(c.id, 22), color: c.color, attrs: `data-peek="ex:${c.id}"`, ach: achMark([questByName(c.quest || EX_ACHQ[c.id])?.key].filter(Boolean)), sub: trackable ? t('n_places', { n: items.length }) : t('not_tracked_short'), count: trackable ? null : t('n_places', { n: items.length }), cls: g === 'dlc' ? 'dlc' : '' });
    }).join('');
    return cards ? `<section class="land-sec" aria-label="${esc(t('grp_' + g))}"><div class="section-title"><div><h3>${g === 'dlc' ? EMB.ocean : CH_EMB.exploration}${esc(t('grp_' + g))}${g === 'dlc' ? ' <span class="badge acc">DLC</span>' : ''}</h3><p>${esc(t('grpd_' + g))}</p></div></div><div class="gcard-grid wide">${cards}</div></section>` : '';
  }).join('');
  return html + `<p class="faint small">${t('explore_note')} ${t('peek_hint')}</p>`;
}
/* map categories whose places count toward a challenge quest (and so an achievement) without being that quest's list */
const EX_ACHQ = { abyss_ruins: 'Challenge_Abyss', abyss_island: 'Challenge_Abyss', cave_pt: 'Challenge_SealedArtifact_Living' };
/* one category: every place it has, by kingdom, nearest first */
function guideExploreCat(id, showDone) {
  const c = CATBY[id];
  const trail = [[t('nav_guide'), '#/guide'], [t('tab_explore'), '#/guide/explore'], [c ? catLabel(c) : '—']];
  if (!c) return backBar(trail) + `<div class="empty">—</div>`;
  const items = exItems(id), trackable = items.some(i => i.trackable), d = items.filter(i => i.done).length;
  const tc = {}; items.forEach(i => { tc[i.title] = (tc[i.title] || 0) + 1; });
  const exName = (i, c) => tc[i.title] > 3 ? (placeName(i.pos) || i.title) : exNameOf(i, c);
  const shown = items.filter(i => showDone || !i.done || !trackable);
  const groups = new Map();
  for (const i of shown) { const g = areaOf(i.pos); if (!groups.has(g)) groups.set(g, []); groups.get(g).push(i); }
  const row = i => `<div class="row ${i.done ? 'done' : ''}">${badgeHTML(c.id, 24)}<div class="grow"><div class="t">${esc(exName(i, c))}</div><div class="d">${esc([tc[i.title] > 3 && i.title !== exName(i, c) ? i.title : '', i.sub && i.sub !== catLabel(c) ? i.sub : '', placeName(i.pos) !== exName(i, c) ? placeName(i.pos) : ''].filter(Boolean).join(' · '))}</div>${i.desc ? `<div class="d faint">${esc(short(i.desc, 200))}</div>` : ''}</div>
    ${i.done ? `<span class="badge ok">${t('st_done')}</span>` : ''}${i.quest ? `<a class="btn small ghost" href="#/quests/${i.quest}">${t('open_quest')}</a>` : ''}<span class="dist">${distLabel(distTo(i.pos))}</span>${mapBtn(i.pos, exName(i, c))}${pinBtn(i.pos, exName(i, c))}</div>`;
  const body = [...groups.entries()].sort((a, b) => Math.min(...a[1].map(x => distTo(x.pos) ?? 1e9)) - Math.min(...b[1].map(x => distTo(x.pos) ?? 1e9))).map(([g, xs]) => {
    xs.sort((a, b) => (distTo(a.pos) ?? 1e9) - (distTo(b.pos) ?? 1e9));
    const gd = xs.filter(x => x.done).length;
    return `<details class="fold" data-id="ex${id}-${esc(g)}" open><summary>${IC.chev}<div class="grow"><b>${esc(g)}</b></div><span class="cnt">${trackable ? `${gd}/${xs.length}` : xs.length}</span></summary><div class="body"><div class="list">${xs.map(row).join('')}</div></div></details>`;
  }).join('');
  return backBar(trail) + `<div class="fac-head" style="--kd:${c.color}"><h2>${badgeHTML(c.id, 30)} ${esc(catLabel(c))}</h2><div class="under">${esc(t('grp_' + c.group))}</div><p class="muted">${t('exd_' + c.id)}</p>
      ${trackable ? `${bar(d, items.length, 'accent')}<small>${d}/${items.length} · ${t('remaining', { n: items.length - d })}</small>${items.some(i => i.counts) ? '' : `<p class="faint small">${t('not_counted')}</p>`}` : `<small class="faint">${t('n_places', { n: items.length })} · ${t('not_tracked')}</small>`}
      <div class="row-actions"><button class="btn small" data-mapcat="${c.id}">${IC.map}${t('see_all_on_map')}</button></div></div>
    ${achBannerKeys([questByName(c.quest || EX_ACHQ[c.id])?.key].filter(Boolean))}${body || `<div class="empty">${t('all_done')}</div>`}`;
}
const KN_COLOR = '#c9a227';
/* a journal group's entries (its sub-groups' included), learned and total */
function knCount(gs) {
  const K = S.cat.knowledgeGroups || {}, KN = S.cat.knowledge || {}, learned = new Set(S.view?.learned || []);
  const all = new Set(); const walk = (x, n = 0) => { if (!x || n > 6) return; (x.items || []).forEach(i => KN[i]?.title && all.add(+i)); (x.children || []).forEach(c => walk(K[c], n + 1)); };
  gs.forEach(g => walk(g)); let dd = 0; all.forEach(i => learned.has(i) && dd++); return [dd, all.size];
}
/* the game's picture for a journal group, or the first one among its sub-groups */
function knImg(g, n = 0) { const K = S.cat.knowledgeGroups || {}; if (!g || n > 4) return null; if (g.img) return g.img; for (const c of g.children || []) { const i = knImg(K[c], n + 1); if (i) return i; } return n ? null : knEntryImg(g); }
/* no picture for the group: the first of its entries that has one */
function knEntryImg(g, n = 0) { const K = S.cat.knowledgeGroups || {}; if (!g || n > 4) return null; for (const k of g.items || []) { const x = S.cat.knowledge[k]; if (x?.img) return x.img; } for (const c of g.children || []) { const i = knEntryImg(K[c], n + 1); if (i) return i; } return null; }
/* …or the items it holds (equipment, collectibles): a few of their icons */
function knIcons(g, out = [], n = 0) { const K = S.cat.knowledgeGroups || {}; if (!g || n > 4 || out.length >= 3) return out; for (const k of g.items || []) { const it = itemOfKnow(k); if (it?.icon && !out.includes(it.icon)) out.push(it.icon); if (out.length >= 3) return out; } for (const c of g.children || []) knIcons(K[c], out, n + 1); return out; }
function knSubs(g) { const K = S.cat.knowledgeGroups || {}; return (g?.children || []).map(c => K[c]).filter(x => x && x.title && !/ShowUI_False|_Faction_Pywel$/.test(x.name || '') && knCount([x])[1]); }
/* where a journal card leads: straight to the only sub-group when a group holds nothing else */
function knTarget(g) { let x = g, n = 0; while (x && n++ < 4 && !(x.items || []).length) { const ss = knSubs(x); if (ss.length !== 1) break; x = ss[0]; } return x || g; }
/* a group's sub-groups as cards, as in the game's journal (same-named ones merged) */
function knSubCards(g) {
  const K = S.cat.knowledgeGroups || {};
  const subs = knSubs(g);
  const byTitle = new Map(); subs.forEach(x => { if (!byTitle.has(x.title)) byTitle.set(x.title, []); byTitle.get(x.title).push(x); });
  return [...byTitle.values()].map(gs => { const [a, b] = knCount(gs); return b ? cardShell({ href: `#/guide/knowledge/${knTarget(gs[0]).key}`, title: gs[0].title, d: a, t: b, img: gs.map(x => knImg(x)).find(Boolean), icons: knIcons(gs[0]), emb: IC.collection, color: KN_COLOR, attrs: `data-peek="kn:${gs[0].key}"` }) : ''; }).filter(Boolean);
}
function guideKnowledge() {
  const ks = S.view?.knowledge || [];
  if (!ks.length) return `<div class="empty">—</div>`;
  const K = S.cat.knowledgeGroups || {}, single = [];
  const rows = ks.map(k => {
    const g = K[k.key], subs = knSubCards(g), href = `#/guide/knowledge/${knTarget(g)?.key || k.key}`;
    if (subs.length < 2) { single.push(cardShell({ href, title: k.title, d: k.done, t: k.total, img: knImg(g), icons: knIcons(g), emb: IC.collection, color: KN_COLOR, attrs: `data-peek="kn:${k.key}"` })); return ''; }
    return cardRow(k.title, k.done, k.total, subs.join(''), KN_COLOR, knImg(g), IC.collection, href);
  }).join('');
  return `<div class="kn-rows">${rows}</div>${single.length ? `<div class="gcard-grid" style="margin-top:28px">${single.join('')}</div>` : ''}`;
}
/* one journal group: its sub-groups as cards, then its own entries */
function guideKnowledgeGroup(gk, showDone) {
  const K = S.cat.knowledgeGroups || {}, KN = S.cat.knowledge || {}, g = K[gk];
  const crumbs = []; let p = g; while (p) { crumbs.unshift(p); p = K[p.parent]; }
  const trail = [[t('nav_guide'), '#/guide'], [t('tab_knowledge'), '#/guide/knowledge'], ...crumbs.slice(0, -1).filter(c => c.title).map(c => [c.title, `#/guide/knowledge/${c.key}`]), [g?.title || '—']];
  if (!g) return backBar(trail) + `<div class="empty">—</div>`;
  const learned = new Set(S.view?.learned || []);
  const needle = normU(S.ui.kq || '');
  const cards = knSubCards(g);
  const items = (g.items || []).map(k => KN[k]).filter(x => x && x.title).filter(x => (showDone || !learned.has(x.key)) && (!needle || normU(x.title).includes(needle)));
  const [gd, gt] = knCount([g]);
  return backBar(trail) + `<div class="fac-head" style="--kd:${KN_COLOR}"><h2>${esc(g.title)}</h2>${g.desc ? `<p class="muted">${esc(g.desc)}</p>` : ''}
      ${bar(gd, gt, 'accent')}<small>${gd}/${gt} ${t('learned')} · ${t('remaining', { n: gt - gd })}${cards.length ? ' · ' + t('n_groups', { n: cards.length }) : ''}</small></div>
    ${cards.length ? `<div class="gcard-grid">${cards.join('')}</div>` : ''}
    ${(g.items || []).length ? `<div class="kn-tools"><div class="searchbox">${IC.search}<input id="kq" placeholder="${t('search')}" value="${esc(S.ui.kq || '')}" aria-label="${t('search')}"></div></div>
      ${items.length ? `<div class="list">${items.map(x => knowRow(x, learned.has(x.key))).join('')}</div>` : `<div class="empty">${needle ? t('no_results') : t('all_done')}</div>`}` : ''}`;
}
/* ---------- Honorary Greymanes: who can join the camp at a festival ---------- */
const HON_MAX = 100;  // the game's own limit
const honPeople = () => S.cat?.honorary?.people || [];
/* what they do and where, from the journal's own grouping: "Goods Vendors · Duchy of Hernand" */
function honGroup(p) {
  const K = S.cat.knowledgeGroups || {}, g = K[S.cat.knowledge[p.know]?.group], up = g && K[g.parent];
  return { role: g?.title || '', region: up?.title || '' };
}
/* what each one does at the camp: "Smithing III" */
const honSkill = f => S.cat.honorary.skills?.[f] || f;
const ROMAN = ['', 'I', 'II', 'III'];
const honSkills = (p, sel) => p.skills?.length ? `<div class="hon-sk">${p.skills.map(([f, r]) => `<span class="${f === sel ? 'on' : ''}">${esc(honSkill(f))} <b>${ROMAN[r] || r}</b></span>`).join('')}</div>` : '';
function honRow(p) {
  const on = owns(p.key), k = S.cat.knowledge[p.know], g = honGroup(p), tr = S.view?.trust?.[p.char] || 0;
  const nodes = (p.at || k?.at || []).map(nodeBy).filter(n => n?.pos);
  // no place in the data: the quests that name them (not for short or shared names, which match anything)
  const pq = !nodes.length && p.quest && quest(p.quest);
  const seen = pq ? [{ q: pq, pos: questPos(pq) }] : !nodes.length && !k && p.title.length > 4 && honPeople().filter(x => x.title === p.title).length === 1 ? mentionsOf(p.title) : [];
  const step = p.mission && S.cat.missions[p.mission], atQ = step ? quest(step.quest) : p.quest && quest(p.quest);
  if (atQ && nodes.length) seen.splice(0, seen.length, { q: { key: atQ.key, title: step?.title || atQ.title }, pos: null });
  const img = k?.img || p.img;
  const pos = p.pos || nodes[0]?.pos || seen.map(o => o.pos).find(Boolean), tx = t(on ? 'hon_in' : 'hon_mark');
  return `<div class="row hon ${on ? 'done' : ''}"><button class="check btnlike ${on ? 'on' : ''}" data-own="${p.key}" aria-pressed="${on}" title="${tx}" aria-label="${esc(p.title)}: ${t('hon_mark')}"></button>
    <span class="hon-pic">${img ? `<img src="${imgUrl(img)}" alt="" loading="lazy" decoding="async" onerror="this.remove()">` : IC.person}</span>
    <div class="grow"><div class="t">${esc(p.title)}</div>${g.role ? `<div class="d hon-sub">${esc([g.role, g.region].filter(Boolean).join(' · '))}</div>` : ''}${honSkills(p, S.ui.hon?.skill)}${k?.desc ? `<div class="d">${esc(short(k.desc, 240))}</div>` : ''}
      ${nodes.length ? `<div class="d where">${IC.pin}<span>${nodes.slice(0, 3).map(n => `<a href="#" data-goto="${(p.pos || n.pos).join(',')}" data-label="${esc(p.title)}">${esc(n.title)}</a>`).join(' · ')}${p.near ? ` <em class="faint">${t(['', 'hon_near', 'hon_near2', 'hon_near3'][p.near])}</em>` : ''}</span></div>` : ''}
      ${seen.length ? `<div class="d where">${IC.quests}<span>${t('seen_in')}: ${seen.map(o => `<a href="#/quests/${o.q.key}">${esc(o.q.title)}</a>`).join(' · ')}</span></div>` : ''}
      ${!nodes.length && !seen.length && !g.region ? `<div class="d faint">${t('hon_nowhere')}</div>` : ''}</div>
    ${isManual() ? '' : `<div class="hon-tr"><small>${t('hon_trust')} <b>${tr}</b></small>${bar(tr, 100, 'accent')}</div>`}
    ${pos ? `<span class="dist">${distLabel(distTo(pos))}</span>${mapBtn(pos, p.title)}${pinBtn(pos, p.title)}` : ''}</div>`;
}
function guideHonorary() {
  const f = S.ui.hon || (S.ui.hon = { q: '', region: '', skill: '', show: 'all' }), all = honPeople(), tr = p => S.view?.trust?.[p.char] || 0;
  const rank = p => f.skill ? (p.skills || []).find(x => x[0] === f.skill)?.[1] || 0 : 0;  // the best at the chosen skill come first
  const skills = Object.entries(S.cat.honorary.skills || {}).sort((a, b) => a[1].localeCompare(b[1]));
  const regions = [...new Set(all.map(p => honGroup(p).region).filter(Boolean))].sort((a, b) => a.localeCompare(b));
  const q = normU(f.q), list = all.filter(p => (!q || normU(p.title).includes(q) || normU(honGroup(p).role).includes(q) || (p.skills || []).some(([f, r]) => normU(`${honSkill(f)} ${ROMAN[r]}`).includes(q))) && (!f.skill || rank(p)) && (!f.region || honGroup(p).region === f.region)
    && (f.show === 'all' || owns(p.key) === (f.show === 'in')));
  const byName = (a, b) => rank(b) - rank(a) || tr(b) - tr(a) || a.title.localeCompare(b.title), out = list.filter(p => !owns(p.key)).sort(byName);
  const groups = isManual() ? [['hon_out', out]] : [['hon_ready', out.filter(p => tr(p) >= 100)], ['hon_known', out.filter(p => tr(p) > 0 && tr(p) < 100)], ['hon_unknown', out.filter(p => !tr(p))]];
  groups.push(['hon_in', list.filter(p => owns(p.key)).sort(byName)]);
  const body = groups.filter(([, xs]) => xs.length).map(([k, xs]) => `<section class="hon-sec"><div class="section-title"><div><h3>${t(k)}</h3></div><span class="cnt">${xs.length}</span></div><div class="list">${xs.map(honRow).join('')}</div></section>`).join('');
  return `<div class="hon-how"><h3>${t('hon_how')}</h3><p>${nl(S.cat.honorary.text)}</p><p class="faint small">${t('hon_note', { n: all.length, m: HON_MAX })}</p></div>
    <div class="hon-tools"><div class="searchbox">${IC.search}<input id="honQ" placeholder="${t('search')}" value="${esc(f.q)}" aria-label="${t('search')}"></div>
      ${skills.length ? `<select class="select" id="honK" aria-label="${t('hon_skills')}"><option value="">${t('hon_skills')}</option>${skills.map(([k, n]) => `<option value="${k}" ${k === f.skill ? 'selected' : ''}>${esc(n)}</option>`).join('')}</select>` : ''}
      <select class="select" id="honR" aria-label="${t('hon_regions')}"><option value="">${t('hon_regions')}</option>${regions.map(r => `<option ${r === f.region ? 'selected' : ''}>${esc(r)}</option>`).join('')}</select>
      <select class="select" id="honS" aria-label="${t('own_filter')}">${[['all', 'all'], ['out', 'hon_out'], ['in', 'hon_in']].map(([v, l]) => `<option value="${v}" ${v === f.show ? 'selected' : ''}>${t(l)}</option>`).join('')}</select></div>
    ${body || `<div class="empty">${t('no_results')}</div>`}`;
}
function bindHonorary(main) {
  const f = S.ui.hon, re = () => { S.keepScroll = true; render(); };
  const hk = $('#honK', main); if (hk) hk.onchange = e => { f.skill = e.target.value; re(); };
  $('#honR', main).onchange = e => { f.region = e.target.value; re(); };
  $('#honS', main).onchange = e => { f.show = e.target.value; re(); };
  $('#honQ', main).oninput = e => { f.q = e.target.value; const p = e.target.selectionStart; re(); const n = $('#honQ'); n.focus(); n.setSelectionRange(p, p); };
}
document.addEventListener('click', e => {
  const b = e.target.closest('[data-mapcat]'); if (!b) return;
  e.preventDefault();
  const id = b.dataset.mapcat, cats = {}; MAPCATS.forEach(c => cats[c.id] = c.group === 'progress' ? catOn(c.id) : c.id === id);
  saveMapPrefs({ cats }); destroyMap(); location.hash = '#/map';
});

/* ================= achievements ================= */
function pageAchievements(main) {
  const list = S.view?.achievements || [];
  const G = S.guides?.achievements || {};
  const f = S.ui.af || 'all', needle = (S.ui.aq || '').toLowerCase();
  const prog = a => a.progress && a.progress[1] ? a.progress : null;
  const state = a => a.unlocked ? 'done' : prog(a) && prog(a)[0] > 0 ? 'progress' : 'todo';
  const counts = { done: 0, progress: 0, todo: 0 }; list.forEach(a => counts[state(a)]++);
  const missable = list.filter(a => !a.unlocked && G[a.id]?.missable);
  const missDetail = a => {
    const qs = (a.quests || []).map(quest).filter(Boolean);
    const rows = qs.flatMap(q => questMissions(q).filter(m => !missionDone(m.key, qDone(q.key))).map(m => {
      const pl = stepPlace(m, q), pos = pl.pos, wh = pl.wh;
      return `<div class="row"><span class="check"></span><div class="grow"><div class="t">${esc(missionTitle(m))}</div><div class="d">${esc(q.title)}${m.desc ? ' · ' + esc(m.desc.split('\n')[0]) : ''}</div>${!m.desc && partGoal(m, q) ? `<div class="d goal">${IC.target}<span>${esc(partGoal(m, q))}</span></div>` : ''}${wh?.length ? `<div class="d where">${IC.pin}<span>${wh.map(n => esc(n.title)).join(' · ')}</span></div>` : pos ? `<div class="d where">${IC.pin}<span>${esc(nearestNode(pos, 3000)?.title || regionAt(pos[0], pos[2])?.title || '')}${!inAbyss(pos) && regionAt(pos[0], pos[2])?.chain?.length > 1 ? ' · ' + esc(regionAt(pos[0], pos[2]).chain.slice(1).join(' · ')) : ''}</span></div>` : ''}${reqBox(q.req, true)}</div>${pos ? `<span class="dist">${distLabel(distTo(pos))}</span>${mapBtn(pos, missionTitle(m))}${pinBtn(pos, missionTitle(m))}` : ''}<a class="btn small ghost" href="#/quests/${q.key}">${t('open_quest')}</a></div>`;
    }));
    return rows.length ? `<div class="list miss-list">${rows.join('')}</div>` : '';
  };
  const missLeft = a => (a.quests || []).map(quest).filter(Boolean).reduce((n, q) => n + questMissions(q).filter(m => !missionDone(m.key, qDone(q.key))).length, 0);
  // the overview: everything about one achievement in a window, opened from its card
  const overview = a => {
    const g = G[a.id] || {}, p = prog(a), md = a.unlocked ? '' : missDetail(a);
    return `<div class="ach-ov"><div class="ach-ov-head"><div class="ach-img big"><img src="${esc(a.unlocked ? a.icon : (a.icon_gray || a.icon))}" alt="" onerror="achImgErr(this)">${a.unlocked ? `<span class="ach-ok">${IC.check}</span>` : ''}</div>
      <div><h2>${esc(a.name)}</h2><div class="ach-ov-badges">${g.missable && !a.unlocked ? `<span class="badge err">${t('missable')}</span>` : ''}${g.dlc ? `<span class="badge acc">${t('dlc')}</span>` : ''}<span class="badge ${a.unlocked ? 'ok' : ''}">${t('ach_st_' + state(a))}</span></div>
      <p class="muted">${esc(a.desc || '')}</p>${p && !a.unlocked ? `<div class="ach-prog">${bar(p[0], p[1], 'accent')}<span>${p[0]}/${p[1]}</span></div>` : ''}
      ${a.unlocked && a.time ? `<div class="ach-when">${IC.clock}${t('unlocked_on', { d: dateTime(a.time) })} · ${relTime(a.time)}</div>` : ''}</div></div>
      ${g.how ? `<div class="ach-how"><b>${t('what_to_do')}</b><p>${esc(g.how)}</p></div>` : ''}
      ${!a.unlocked && a.quests?.length ? `<div class="eyebrow">${t('ach_quests')}</div><div class="chips">${a.quests.map(k => { const q = quest(k); if (!q) return ''; const [x, y] = questProgress(q); return `<a class="chip ${x >= y ? 'on' : ''}" href="#/quests/${k}">${x >= y ? IC.check : ''}${esc(q.title)}${y > 1 ? ` · ${x}/${y}` : ''}</a>`; }).join('')}</div>` : ''}
      ${md ? `<div class="eyebrow">${t('still_to_do')}</div>${md}` : ''}
      ${isManual() || noSteam() && !a.fromSave ? `<div class="ach-manual">${manualAchBtn(a)}</div>` : ''}</div>`;
  };
  const latest = list.filter(a => a.unlocked && (a.time || isManual())).sort((a, b) => b.time - a.time).slice(0, 3);
  const card = a => {
    const g = G[a.id] || {}, p = prog(a), s = state(a);
    return `<article class="ach st-${s}" data-achov="${esc(a.id)}" tabindex="0" role="button" aria-haspopup="dialog" aria-label="${esc(a.name)}: ${t('see_details')}">
      <div class="ach-img"><img src="${esc(a.unlocked ? a.icon : (a.icon_gray || a.icon))}" alt="" loading="lazy" onerror="achImgErr(this)">${a.unlocked ? `<span class="ach-ok">${IC.check}</span>` : ''}</div>
      <div class="ach-body"><div class="ach-title"><h3>${esc(a.name)}</h3>${g.missable && !a.unlocked ? `<span class="badge err">${t('missable')}</span>` : ''}${g.dlc ? `<span class="badge acc">${t('dlc')}</span>` : ''}</div>
        <div class="ach-desc">${esc(a.desc || '')}</div>
        ${g.how ? `<div class="ach-how"><b>${t('what_to_do')}</b><p>${esc(g.how)}</p></div>` : ''}
        ${p && !a.unlocked ? `<div class="ach-prog">${bar(p[0], p[1], 'accent')}<span>${p[0]}/${p[1]}</span></div>` : ''}
        ${!a.unlocked && a.quests?.length ? `<div class="chips">${a.quests.slice(0, 10).map(k => { const q = quest(k); if (!q) return ''; const [x, y] = questProgress(q); return `<button class="chip ${x >= y ? 'on' : ''}" data-quest="${k}">${x >= y ? IC.check : ''}${esc(q.title)}${y > 1 ? ` · ${x}/${y}` : ''}</button>`; }).join('')}</div>` : ''}
        ${isManual() || noSteam() && !a.fromSave ? `<div class="ach-manual">${manualAchBtn(a)}</div>` : ''}
        ${a.unlocked && a.time ? `<div class="ach-when">${IC.clock}${t('unlocked_on', { d: dateTime(a.time) })} · ${relTime(a.time)}</div>` : ''}
      </div></article>`;
  };
  const shown = list.filter(a => !needle || (a.name + ' ' + a.desc).toLowerCase().includes(needle));
  const missSec = missable.length && (f === 'all' || f !== 'done') ? `<section class="miss-sec" aria-labelledby="missh"><div class="section-title"><div><h3 id="missh">${IC.warn || ''}${t('missable_first')} <span class="n">${missable.length}</span></h3><p>${t('missable_text')}</p></div></div>
    <div class="miss-grid">${missable.map(a => { const n = missLeft(a), p = prog(a);
      return `<button class="miss-card" data-achov="${esc(a.id)}" aria-haspopup="dialog"><span class="ach-img"><img src="${esc(a.icon_gray || a.icon)}" alt="" loading="lazy" onerror="achImgErr(this)"></span>
        <span class="mc-text"><span class="mc-name"><b>${esc(a.name)}</b><span class="badge err">${t('missable')}</span></span><span class="mc-desc">${esc(a.desc || '')}</span>
        ${p ? `<span class="ach-prog">${bar(p[0], p[1], 'accent')}<span>${p[0]}/${p[1]}</span></span>` : '<span class="ach-prog"></span>'}
        <span class="mc-more">${n ? t('see_missing', { n }) : t('see_details')}${IC.chev}</span></span></button>`; }).join('')}</div></section>` : '';
  const sec = (k, ttl) => { const xs = shown.filter(a => state(a) === k && !(missable.includes(a))); return xs.length && (f === 'all' || f === k) ? `<div class="section-title"><div><h3>${ttl} <span class="n">${xs.length}</span></h3></div></div><div class="ach-grid">${xs.map(card).join('')}</div>` : ''; };
  const pc = pctI(counts.done, list.length);
  main.innerHTML = `<div class="page">
    <section class="ach-hero"><div class="ach-hero-text"><h1>${t('achievements')}</h1><p class="muted">${isManual() ? t('mm_manual') : noSteam() ? t('ach_from_save') : 'Steam'} · ${counts.progress} ${t('ach_progress')} · ${counts.todo} ${t('ach_todo')}</p>
        ${totalBar(t('af_done'), counts.done, list.length)}</div>
      ${latest.length ? `<div class="ach-latest"><span class="ov-label">${t('latest_ach')}</span>${latest.map(a => `<div><img src="${esc(a.icon)}" alt="" onerror="achImgErr(this)"><span><b>${esc(a.name)}</b>${a.time ? `<small>${relTime(a.time)}</small>` : ''}</span></div>`).join('')}</div>` : ''}</section>
    ${manualBanner()}${S.view?.steam && !S.view.steam.available && !isManual() ? `<div class="note">${t('steam_off')}</div>` : ''}
    <div class="toolbar"><div class="seg" id="af">${['all', 'progress', 'todo', 'done'].map(x => `<button data-v="${x}" class="${f === x ? 'on' : ''}">${t('af_' + x)}${x !== 'all' ? ` <span class="n">${counts[x]}</span>` : ''}</button>`).join('')}</div>
      <div class="searchbox">${IC.search}<input id="aq" placeholder="${t('search')}" value="${esc(S.ui.aq || '')}"></div></div>
    ${missSec}${sec('progress', t('ach_progress_h'))}${sec('todo', t('ach_todo_h'))}${sec('done', t('ach_done_h'))}
  </div>`;
  const openOv = id => { const a = list.find(x => String(x.id) === id); if (!a) return; openModal(overview(a), 'ach-modal'); const b = $('#modalBody'); bindRows(b); $$('a[href^="#/"]', b).forEach(l => l.addEventListener('click', () => closeModal())); };
  $$('[data-achov]', main).forEach(el => {
    el.addEventListener('click', e => { if (e.target.closest('a, [data-quest], [data-goto], [data-pin], .ach-manual')) return; openOv(el.dataset.achov); });
    el.addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && e.target === el) { e.preventDefault(); openOv(el.dataset.achov); } });
  });
  $$('#af button').forEach(b => b.onclick = () => { S.ui.af = b.dataset.v; S.keepScroll = true; render(); });
  $('#aq').oninput = e => { S.ui.aq = e.target.value; const p = e.target.selectionStart; render(); const n = $('#aq'); n.focus(); n.setSelectionRange(p, p); };
  bindRows(main);
}

/* ================= journal ================= */
function pageCollection(main) {
  location.replace(S.arg?.[0] ? `#/guide/knowledge/${S.arg[0]}` : '#/guide/knowledge'); return;
  const learned = new Set(S.view?.learned || []);
  const K = S.cat.knowledgeGroups, KN = S.cat.knowledge;
  const gk = S.arg ? +S.arg[0] : null;
  if (!gk || !K[gk]) {
    main.innerHTML = `<div class="page"><div class="page-head"><div><h1>${t('knowledge')}</h1><p class="muted">${t('journal_text')}</p></div></div>
      <div class="ex-grid">${(S.view?.knowledge || []).map(k => `<a class="ex-card click" href="#/collection/${k.key}"><div class="rc-top"><span class="metric-ic">${IC.collection}</span><b>${esc(k.title)}</b><span class="spacer"></span><span class="cnt">${k.done}/${k.total}</span></div>${bar(k.done, k.total, 'accent')}<small>${pctI(k.done, k.total)}% · ${t('remaining', { n: k.total - k.done })}</small></a>`).join('')}</div></div>`;
    return;
  }
  const g = K[gk];
  const showDone = S.ui.kDone !== false;
  const allItems = gg => { const s = [...gg.items]; for (const c of gg.children) if (K[c]) s.push(...allItems(K[c])); return s; };
  const cnt = gg => { const it = allItems(gg).filter(k => KN[k]?.title); return [it.filter(k => learned.has(+k)).length, it.length]; };
  const crumbs = []; let p = g; while (p) { crumbs.unshift(p); p = K[p.parent]; }
  const needle = (S.ui.kq || '').toLowerCase();
  const items = g.items.map(k => KN[k]).filter(x => x && x.title).filter(x => (showDone || !learned.has(x.key)) && (!needle || x.title.toLowerCase().includes(needle)));
  const [gd, gt] = cnt(g);
  main.innerHTML = `<div class="page">${backBar([[t('nav_guide'), '#/guide'], [t('tab_knowledge'), '#/guide/knowledge'], ...crumbs.slice(0, -1).map(c => [c.title, `#/collection/${c.key}`]), [g.title]])}
    <div class="page-head"><div><h1>${esc(g.title)}</h1>${g.desc ? `<p class="muted">${esc(g.desc)}</p>` : ''}</div><div class="spacer"></div>
      <div class="searchbox">${IC.search}<input id="kq" placeholder="${t('search')}" value="${esc(S.ui.kq || '')}"></div>
      <label class="toggle"><input type="checkbox" id="kd" ${showDone ? 'checked' : ''}>${t('show_done')}</label></div>
    ${bar(gd, gt, 'accent')}<p class="faint small">${gd}/${gt} ${t('learned')}</p>
    ${g.children.length ? `<div class="ex-grid" style="margin:14px 0">${g.children.map(c => K[c]).filter(c => c && c.title).map(c => { const [d, tt] = cnt(c); return tt ? `<a class="ex-card click" href="#/collection/${c.key}"><div class="rc-top"><b>${esc(c.title)}</b><span class="spacer"></span><span class="cnt">${d}/${tt}</span></div>${bar(d, tt, 'accent')}</a>` : ''; }).join('')}</div>` : ''}
    ${items.length ? `<div class="list">${items.map(x => knowRow(x, learned.has(x.key))).join('')}</div>` : ''}</div>`;
  bindRows(main);
  $('#kd').onchange = e => { S.ui.kDone = e.target.checked; S.keepScroll = true; render(); };
  $('#kq').oninput = e => { S.ui.kq = e.target.value; const p = e.target.selectionStart; render(); const n = $('#kq'); n.focus(); n.setSelectionRange(p, p); };
}

/* ================= overlay ================= */
/* A small always-on-top window: the map follows the player, filled at every zoom, with the
   categories the player chose and, when the tracked mission is about something on the map
   (bounties, treasure, ruins…), the nearest of those first. */
const OV_DEFAULT = new Set(['tracked', 'hidden_place', 'ancient_ruins', 'ocean_ruins', 'sanctum', 'maze', 'constellation', 'treasure', 'bell', 'wanted', 'island', 'abyss_island', 'castle', 'city', 'port']);
const OV_TEXT = [60, 70, 80, 90, 100, 115, 130];
function ovPrefs() { const o = S.status?.settings?.overlay || {}; return { cats: o.cats || {}, smart: o.smart !== false, list: o.list !== false, text: OV_TEXT.includes(o.text) ? o.text : 90 }; }
function ovCatOn(id) { const v = ovPrefs().cats[id]; return v ?? OV_DEFAULT.has(id); }
function ovSave(p) { return setSetting('overlay', { ...(S.status?.settings?.overlay || {}), ...p }); }
function ovCtx() { return ovPrefs().smart ? questContext() : null; }
function ovItems(ctx) {
  const style = S.map?._style || surfaceStyle(), want = new Set(ctx?.cats || []);
  return (S.mapAll || []).filter(i => !i.done && i.cat !== 'active' && i.cat !== 'quests' && onLayer(i, style) && (ovCatOn(i.cat) || want.has(i.cat) || i.cat === 'tracked' || i.cat === 'pin'));
}
/* On the game (Windows): no frame, see-through, and the clicks go to the game. The app's window does it; the key brings it back. */
const OV_KEY = 'Ctrl+Shift+F9';
window.addEventListener('pywebviewready', () => { if (S.status?.platform === 'windows') $('#ovGlassBtn')?.classList.remove('hidden'); });
function ovGlassAsk() {
  openModal(`<h2>${t('ov_glass')}</h2><p>${t('ov_glass_d', { k: OV_KEY })}</p><p class="muted">${t('ov_glass_n')}</p><div class="wz-foot"><span class="spacer"></span><button class="btn primary" id="ovGo">${t('ov_glass_go')}</button></div>`);
  $('#ovGo').onclick = async () => { closeModal(); if (await window.pywebview?.api?.overlay_glass?.() == null) toast(t('ov_glass_no', { k: OV_KEY })); };
}
function ovGlass(on) { document.body.classList.toggle('glass', on); S.ui.ovSet = false; $('#ovSetBtn')?.classList.remove('on'); S.ovPause = 0; if (S.page === 'overlay' && S.map) pageOverlay($('#main')); }
function pageOverlay(main) {
  if (!S.mapMeta || !S.cat) { main.innerHTML = firstRun(); return; }
  if (!S.map || !$('#map')) {
    main.innerHTML = `<div class="ov"><div class="ov-map"><div id="map"></div>
        <div class="ov-tools"><button class="tool" id="ovZin" title="+"><b>+</b></button><button class="tool" id="ovZout" title="−"><b>−</b></button>
        <button class="tool ${S.ui.ovSet ? 'on' : ''}" id="ovSetBtn" title="${t('ov_show')}">${IC.layers}</button>
        <button class="tool ${smartOn() ? 'on' : ''}" id="ovSmartV" title="${t('smart_view')}. ${t('smart_view_d')}" aria-label="${t('smart_view')}">${IC.smart}</button>
        <button class="tool ${window.pywebview && S.status?.platform === 'windows' ? '' : 'hidden'}" id="ovGlassBtn" title="${t('ov_glass')}. ${t('ov_glass_d', { k: OV_KEY })}" aria-label="${t('ov_glass')}">${IC.glass}</button></div>
        <div class="ov-paused hidden" id="ovPaused"><button class="btn small primary" id="ovResume">${IC.target}${t('follow')}</button></div>
      </div><div class="ov-info" id="ovInfo"></div></div>`;
    const p = S.view?.player;
    S.map = makeMap($('#map'), { zoom: 4.75, cover: true, style: p && inAbyss([p.x, p.y, p.z]) ? 'abyss' : surfaceStyle() });
    loadRegionsOnce();
    S.mapLayer = new MarkerCanvas({ prefs: () => ({ names: true, regions: true }), selected: () => null }).addTo(S.map);
    S.map.on('dragstart', () => { S.ovPause = Date.now(); $('#ovPaused')?.classList.remove('hidden'); });
    S.map.on('layerchange', () => S.mapLayer.setItems(ovItems(ovCtx())));
    $('#ovResume').onclick = () => { S.ovPause = 0; $('#ovPaused').classList.add('hidden'); updatePlayer(S.map, true); };
    $('#ovZin').onclick = () => { smartHold(); S.map.zoomIn(0.5); };
    $('#ovZout').onclick = () => { smartHold(); S.map.zoomOut(0.5); };
    $('#map').addEventListener('wheel', smartHold, { passive: true });
    $('#ovSmartV').onclick = () => { const on = !smartOn(); setSmart(on); $('#ovSmartV').classList.toggle('on', on); if (on) $('#ovResume').onclick(); };
    $('#ovGlassBtn').onclick = ovGlassAsk;
    $('#ovSetBtn').onclick = () => { S.ui.ovSet = !S.ui.ovSet; $('#ovSetBtn').classList.toggle('on', S.ui.ovSet); renderOvInfo(); };
  }
  S.mapAll = mapItems();
  const ctx = ovCtx();
  S.mapLayer.setItems(ovItems(ctx));
  // follow the player; a drag pauses it for a while (or until "follow" is pressed)
  const paused = S.ovPause && Date.now() - S.ovPause < 15000;
  if (!paused) { S.ovPause = 0; $('#ovPaused')?.classList.add('hidden'); }
  updatePlayer(S.map, !paused);
  renderOvInfo(ctx);
}
/* The tracked quest, made the overlay's centre of attention: the quest and its progress, the
   step being done with its objectives, where to go, and what comes after. */
function ovTrackHTML(tq, tr, m, step) {
  const [qd, qt] = questProgress(tq);
  const ms = questMissions(tq).filter(x => !x.endless);
  const idx = m ? ms.findIndex(x => x.key === m.key || (x.steps || []).includes(m.key)) : -1;
  const top = idx >= 0 ? ms[idx] : m;
  const subs = (top?.steps || []).map(mission).filter(x => x && x.title);
  const curSub = step || subs.find(x => mState(x.key) !== DONE);
  let pos = tr?.pos || S.view?.missionPos?.[top?.key] || top?.pos;
  const wh = whereByTitle(missionTitle(curSub || top) || '') || (!pos && subs.map(x => whereByTitle(x.title)).find(Boolean));
  if (!pos && wh?.length) pos = wh[0].pos;
  const next = idx >= 0 ? ms.slice(idx + 1).filter(x => mState(x.key) !== DONE).slice(0, 2) : [];
  const desc = (curSub?.desc || top?.desc || '').split('\n')[0];
  return `<div class="ov-track big">
    <div class="ovt-head"><span class="eyebrow gold">${IC.target}${t('tracking')}</span><span class="spacer"></span><span class="cnt">${qd}/${qt}</span></div>
    <b class="ovt-quest">${esc(tq.title)}</b>${bar(qd, qt, 'accent')}
    ${top ? `<div class="ovt-step"><div class="ovt-label">${t('ov_now')}</div><div class="ovt-title">${esc(missionTitle(top))}</div>
      ${desc ? `<p class="ovt-desc">${esc(desc)}</p>` : ''}
      ${subs.length ? `<ol class="ovt-subs">${subs.map(x => { const d = mState(x.key) === DONE, c = curSub && x.key === curSub.key; return `<li class="${d ? 'done' : ''} ${c ? 'cur' : ''}">${d ? IC.check : c ? IC.target : '<i></i>'}<span>${esc(x.title)}</span></li>`; }).join('')}</ol>` : curSub?.title ? `<div class="tc-sub">${IC.chev}${esc(curSub.title)}</div>` : ''}
      ${pos || wh?.length ? `<div class="ovt-where" ${pos ? `data-goto="${pos.join(',')}"` : ''}>${IC.pin}<span>${wh?.length ? esc(wh.map(n => n.title).join(' · ')) : esc(regionAt(pos[0], pos[2])?.title || t('ov_marked'))}</span><span class="spacer"></span>${pos ? `${arrowHTML(pos)}<b class="dist">${distLabel(distTo(pos))}</b>` : ''}</div>` : `<div class="ovt-where faint">${t('ov_no_pos')}</div>`}
    </div>` : ''}
    ${next.length ? `<div class="ovt-next"><span>${t('ov_then')}</span>${next.map(x => `<div>${IC.chev}${esc(missionTitle(x))}</div>`).join('')}</div>` : ''}
  </div>`;
}
function renderOvInfo(ctx = ovCtx()) {
  const el = $('#ovInfo'); if (!el) return;
  const pr = ovPrefs(), tq = trackedQuest(), tr = S.view?.tracked;
  const ov = el.closest('.ov'); ov.style.setProperty('--ovz', pr.text / 100); ov.classList.toggle('setting', !!S.ui.ovSet);
  const m = tr && mission(tr.mission), step = tr?.step && mission(tr.step);
  const row = ([it, d]) => `<div class="row click" data-goto="${it.pos.join(',')}">${badgeHTML(it.cat, 24)}<div class="grow"><div class="t">${esc(rowText(it)[0])}</div><div class="d">${esc(rowText(it)[1])}</div></div>${arrowHTML(it.pos)}<span class="dist">${distLabel(d)}</span></div>`;
  let body = '';
  if (S.ui.ovSet) {
    const cats = MAPCATS.filter(c => !['active', 'quests', 'tracked'].includes(c.id) && (S.mapAll || []).some(i => i.cat === c.id));
    body = `<div class="ov-set"><label class="ov-sw"><input type="checkbox" class="switch" id="ovSmart" ${pr.smart ? 'checked' : ''}><span><b>${t('ov_smart')}</b><small>${t('ov_smart_d')}</small></span></label>
      <label class="ov-sw"><input type="checkbox" class="switch" id="ovList" ${pr.list ? 'checked' : ''}><span><b>${t('ov_list')}</b></span></label>
      <label class="ov-size"><b>${t('ov_opacity')}</b><input type="range" class="grow" id="ovOpac" min="30" max="100" step="5" value="${Math.round((S.status?.settings?.overlayOpacity ?? .92) * 100)}"></label>
      <div class="ov-size"><b>${t('ov_text')}</b><span class="spacer"></span><button class="btn small" data-ovt="-1" aria-label="${t('ov_text')} −" ${pr.text === OV_TEXT[0] ? 'disabled' : ''}>−</button><span class="cnt">${pr.text}%</span><button class="btn small" data-ovt="1" aria-label="${t('ov_text')} +" ${pr.text === OV_TEXT.at(-1) ? 'disabled' : ''}>+</button></div>
      <div class="eyebrow">${t('ov_show')}</div>
      <div class="ov-chips">${cats.map(c => `<button class="ov-chip ${ovCatOn(c.id) ? 'on' : ''}" data-ovc="${c.id}">${badgeHTML(c.id, 18)}<span>${esc(catLabel(c))}</span></button>`).join('')}</div>
      <button class="btn small primary ov-done" id="ovSetDone">${IC.check}${t('ov_done')}</button></div>`;
  } else {
    const cn = ctx ? nearestOf(ctx.cats, 4) : [];
    const p = S.view?.player, ab = p && inAbyss([p.x, p.y, p.z]);
    const want = new Set(ctx?.cats || []);
    const near = !pr.list || !p ? [] : (S.mapAll || []).filter(it => !it.done && !['tracked', 'active', 'quests'].includes(it.cat) && !want.has(it.cat) && ovCatOn(it.cat) && CATBY[it.cat].group !== 'places' && inAbyss(it.pos) === ab)
      .map(it => [it, distTo(it.pos)]).filter(x => x[1] != null && x[1] < (S.status?.settings?.nearbyRadius || 1500) * 2).sort((a, b) => a[1] - b[1]).slice(0, 8);
    // useful places around (shops, stables, inns, waypoints): significant even when not for the quest
    const places = !pr.list || !p ? [] : (S.mapAll || []).filter(it => CATBY[it.cat]?.group === 'places' && ovCatOn(it.cat) && inAbyss(it.pos) === ab)
      .map(it => [it, distTo(it.pos)]).filter(x => x[1] != null && x[1] < 900).sort((a, b) => a[1] - b[1]).slice(0, 4);
    body = `${tq ? ovTrackHTML(tq, tr, m, step) : ''}
      ${cn.length ? `<div class="ov-ctx"><div class="eyebrow gold">${t('for_mission')} · ${esc(ctx.cats.map(c => catLabel(c)).join(', '))}</div><div class="list">${cn.map(row).join('')}</div></div>` : ''}
      ${near.length ? `<div class="eyebrow ov-near">${t('nearby')}</div><div class="list">${near.map(row).join('')}</div>` : ''}
      ${places.length ? `<div class="eyebrow ov-near">${t('ov_places')}</div><div class="list compact">${places.map(row).join('')}</div>` : ''}
      ${!tq && !cn.length && !near.length ? `<p class="faint small">${S.view?.player ? t('none_near') : t(isManual() ? 'mm_no_near' : 'no_save')}</p>` : ''}`;
  }
  el.innerHTML = `<div class="ov-head">${logoSVG('logo sm')}<b>${esc(whereText())}</b>${S.map?._style === 'abyss' ? `<span class="badge abyss">${t('style_abyss')}</span>` : ''}<span class="spacer"></span><span class="badge">${Math.floor(overallPercent())}%</span></div>${body}`;
  $$('[data-ovc]', el).forEach(b => b.onclick = () => { const cats = { ...ovPrefs().cats, [b.dataset.ovc]: !ovCatOn(b.dataset.ovc) }; ovSave({ cats }); b.classList.toggle('on'); S.mapLayer?.setItems(ovItems(ovCtx())); });
  $$('[data-ovt]', el).forEach(b => b.onclick = () => { const p = ovPrefs(); ovSave({ text: OV_TEXT[OV_TEXT.indexOf(p.text) + +b.dataset.ovt] ?? p.text }); renderOvInfo(); });
  const sm = $('#ovSmart'); if (sm) sm.onchange = e => { ovSave({ smart: e.target.checked }); S.mapLayer?.setItems(ovItems(e.target.checked ? questContext() : null)); };
  const op = $('#ovOpac'); if (op) op.onchange = e => setSetting('overlayOpacity', +e.target.value / 100);
  const li = $('#ovList'); if (li) li.onchange = e => ovSave({ list: e.target.checked });
  const dn = $('#ovSetDone'); if (dn) dn.onclick = () => { S.ui.ovSet = false; $('#ovSetBtn')?.classList.remove('on'); renderOvInfo(); };
  $$('[data-goto]', el).forEach(r => r.onclick = () => { const pos = r.dataset.goto.split(',').map(Number); S.ovPause = Date.now(); $('#ovPaused')?.classList.remove('hidden'); S.map.setView([pos[2], pos[0]], Math.max(S.map.getZoom(), 5)); });
}

/* ================= phone (QR) ================= */
function qrSVG(text) {
  const q = qrcode(0, 'M'); q.addData(text); q.make();
  return q.createSvgTag({ cellSize: 6, margin: 2, scalable: true });
}
/* the address carries the key only while other devices may control this PC */
const lanKey = () => S.status?.settings?.lanControl && S.status.settings.lanKey ? '?key=' + S.status.settings.lanKey : '';
function openPhone() {
  const urls = S.status?.lan || [];
  const on = !!S.status?.settings?.lan;
  openModal(`<div class="phone"><h2>${t('phone_title')}</h2>
    ${on && urls.length ? `<div class="qr">${qrSVG(urls[0] + lanKey() + '#/overview')}</div><p class="muted">${t('phone_scan')}</p>
      <div class="urls">${urls.map(u => `<code>${esc(u)}</code>`).join('')}</div><p class="faint small">${t('phone_note')}</p>
      <button class="btn small ghost" id="lanOff">${t('phone_off')}</button>`
    : `<p class="muted">${t('phone_text')}</p><button class="btn primary" id="lanOn">${IC.phone}${t('phone_on')}</button><p class="faint small">${t('phone_fw')}</p>`}
    <div class="phone-web"><b>${t('site_title')}</b><p class="faint small">${t('phone_web')}</p><code>${WEB_URL}</code><button class="btn small ghost" id="webOpen">${IC.linkOut}${t('phone_web_open')}</button><button class="btn small" id="webSend">${IC.download}${t('web_send')}</button></div></div>`, 'small');
  $('#webSend').onclick = openToWeb;
  $('#webOpen').onclick = () => openExternal(WEB_URL);
  const b = $('#lanOn'); if (b) b.onclick = async () => { await setSetting('lan', true); S.status = await api('/api/status'); openPhone(); };
  const o = $('#lanOff'); if (o) o.onclick = async () => { await setSetting('lan', false); S.status = await api('/api/status'); openPhone(); };
}

/* the save's progress, taken to the web version: opened there by a link, or as a file */
function openToWeb() {
  const urls = S.status?.lan || [], on = !REMOTE && !!S.status?.settings?.lan && urls.length;
  openModal(`<div class="phone"><h2>${t('web_send')}</h2><p class="muted">${t('web_send_d')}</p>
    <div class="row-btns web-btns"><button class="btn primary" id="twOpen">${IC.linkOut}${t('web_open')}</button><button class="btn" id="twFile">${IC.download}${t('web_file')}</button></div>
    ${on ? `<div class="qr">${qrSVG(urls[0] + '?toweb=1')}</div><p class="muted">${t('web_scan')}</p>` : REMOTE ? '' : `<p class="faint small">${t('web_scan_off')}</p><button class="btn small ghost" id="twLan">${IC.phone}${t('phone_on')}</button>`}
    <div class="phone-web"><b>PlayStation · Xbox</b><p class="faint small">${t('web_console')}</p></div></div>`, 'small');
  // through this app's own address: a link this long does not survive being handed to Windows
  $('#twOpen').onclick = () => openExternal(location.origin + '/?toweb=1');
  $('#twFile').onclick = progressFile;
  const l = $('#twLan'); if (l) l.onclick = async () => { await setSetting('lan', true); S.status = await api('/api/status'); openToWeb(); };
}

/* the web version cannot read a save, from a PC or a console: it says the app can and sends the progress here */
const CS_HIDE = 'pywel.site.consoleNote';
function consoleNote() {
  try { if (localStorage.getItem(CS_HIDE)) return ''; } catch { /* no storage: shown */ }
  return `<div class="cs-note"><span>${t('cs_title')}</span><button class="link-btn" data-cs="save">${t('sv_title')}</button><button class="link-btn" data-cs="how">${t('cs_how')}</button>
    <button class="icon-btn" data-cs="hide" aria-label="${t('cs_hide')}" title="${t('cs_hide')}">${IC.close}</button></div>`;
}
/* everything about the PC app in one window: both downloads, and how a save gets from it to this page */
function openAppWindow() {
  const os = downloadTarget().os, names = { a: t('ng_btn'), s: t('settings'), p: t('ps_title'), x: t('xb_title') };
  const NAME = { win: 'Windows', linux: 'Linux', mac: 'Mac (Apple Silicon)', macIntel: 'Mac (Intel)' };
  const get = (id, href) => `<a class="btn big ${os === id || (id === 'win' && os !== 'linux' && os !== 'mac') ? 'primary' : ''}" href="${href}" rel="noopener" aria-label="${id.startsWith('mac') ? `${t('dl_mac')} (${NAME[id]})` : t('dl_' + id)}">${IC.download}${NAME[id]}</a>`;
  openModal(`<div class="xb cs"><h2>${t('dl_app')}</h2><p class="muted">${t('dl_note')}</p>
    <div class="cs-get">${get('win', DL.win)}${get('mac', DL.mac)}${get('macIntel', DL.macIntel)}${get('linux', DL.linux)}</div>
    ${os === 'mac' ? `<p class="faint small">${t('mac_open')}</p>` : ''}
    <section class="sv-offer"><h3>${t('sv_title')}</h3><p class="muted">${t('sv_d')}</p><button class="btn" id="csSave">${IC.save}${t('sv_title')}</button></section>
    ${os === 'win' || os === 'linux' || os === 'mac' ? '' : `<code dir="ltr">${DL.page.replace('https://', '')}</code>`}
    <section><h3>${t('cs_title')}</h3>
      <ol><li>${t('cs_1')}</li><li>${t('cs_2', names)}</li><li>${t('cs_3', { w: t('web_send') })}</li></ol>
      <p class="muted">${t('cs_mac')}</p><p class="muted">${t('cs_ps5')}</p></section></div>`, 'small');
  $('#csSave').onclick = openSaveFile;
}
document.addEventListener('click', e => {
  const b = e.target.closest?.('[data-cs]'); if (!b) return;
  if (b.dataset.cs === 'how') return openAppWindow();
  if (b.dataset.cs === 'save') return openSaveFile();
  try { localStorage.setItem(CS_HIDE, '1'); } catch { /* until the page is opened again */ }
  b.closest('.cs-note').remove();
});

/* a save file brought by hand (GeForce NOW, a Mac…): downloaded from Steam's own site */
const STEAM_CLOUD = 'https://store.steampowered.com/account/remotestorageapp/?appid=3321460';
let SV_TIMER = null;
function openSaveFile() {
  clearTimeout(SV_TIMER);
  openModal(`<div class="xb sv"><h2>${t('sv_title')}</h2><p class="muted">${t('sv_d')}</p>
    <ol><li><p>${t('sv_1')}</p><button class="btn" id="svOpen">${IC.linkOut}${t('sv_open')}</button></li><li><p>${t('sv_2')}</p></li>
      <li><p>${t('sv_3')}</p><button class="btn primary" id="svPick">${IC.save}${t('sv_pick')}</button></li></ol>
    <div id="svMsg" role="status"></div>
    ${SITE_MODE || REMOTE ? '' : `<p class="faint small">${t('sv_wait')}</p>`}<p class="faint small">${SITE_MODE ? t('sv_priv') + ' ' : ''}${t('sv_epic', { x: t('xb_title') })}</p></div>`, 'small');
  const box = $('.sv'), since = Date.now() / 1000;
  const done = async st => {
    clearTimeout(SV_TIMER); if (st) S.status = st;
    $('#svMsg').innerHTML = `<div class="note ok"><b>${t('sv_done')}</b></div>`;
    if (!SITE_MODE) { await loadView(); setTimeout(() => { if (box.isConnected) closeModal(); render(); }, 900); }
  };
  const fail = code => { $('#svMsg').innerHTML = `<div class="note warn" role="alert">${t(code === 'lobby' ? 'sv_lobby' : 'sv_bad')}</div>`; };
  const take = async f => {
    if (!f) return;
    $('#svMsg').innerHTML = '<span class="spinner"></span>';
    if (f.size > 64e6) return fail('bad');
    try {
      if (SITE_MODE) { await siteSave(new Uint8Array(await f.arrayBuffer())); return; }
      const r = await fetch('/api/savefile/upload', { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: f }), j = await r.json();
      if (j.ok) await done(j.status); else fail(j.error);
    } catch (e) { if (!e.code) console.error(e); fail(e.code); }
  };
  $('#svOpen').onclick = () => openExternal(STEAM_CLOUD);
  $('#svPick').onclick = () => { const i = document.createElement('input'); i.type = 'file'; i.onchange = () => take(i.files[0]); i.click(); };
  box.closest('.modal').ondragover = e => { if ($('.sv')) e.preventDefault(); };
  box.closest('.modal').ondrop = e => { if ($('.sv')) { e.preventDefault(); take(e.dataTransfer.files[0]); } };
  if (!SITE_MODE && !REMOTE) SV_TIMER = setTimeout(async function look() {
    if (!box.isConnected || $('#modal').classList.contains('hidden')) return;
    try { const r = await api('/api/savefile', { since }); if (r.ok) { await done(r.status); return; } } catch { /* tried again */ }
    SV_TIMER = setTimeout(look, 2000);
  }, 2000);
}

/* the player's save, from the Xbox cloud: sign in on Microsoft's site with a code, then it is downloaded */
let XB_TIMER = null;
async function openXbox() { renderXbox(await api('/api/xbox', {})); }
function renderXbox(x) {
  clearTimeout(XB_TIMER);
  const busy = ['wait', 'code', 'read'].includes(x.step), err = x.step === 'error';
  const act = a => async () => renderXbox(await api('/api/xbox', { action: a }));
  const wait = txt => `<p class="xb-wait" role="status"><span class="spinner"></span>${txt}</p>`;
  const start = `<button class="btn ${x.signed ? 'ghost' : 'primary'}" id="xbStart">${t('xb_start')}</button>`;
  let body;
  if (x.step === 'code') body = `<p>${t('xb_type')}</p><div class="xb-code" dir="ltr">${esc(x.code)}</div>
      <button class="btn primary" id="xbOpen">${IC.linkOut}${t('xb_open')}</button><code dir="ltr">${esc(x.url)}</code>${wait(t('xb_wait'))}`;
  else if (busy) body = wait(t('xb_read') + (x.of ? ` <span class="num">${x.n}/${x.of}</span>` : ''));
  else body = `${x.step === 'done' ? `<div class="note ok"><b>${t('xb_done', { n: x.slots.length })}</b></div>` : ''}
      ${err ? `<div class="note warn" role="alert">${t('xb_e_' + x.error)}${x.detail ? `<code dir="ltr">${esc(x.detail)}</code>` : ''}</div>` : ''}
      ${x.signed ? '' : `<p>${t('xb_how')}</p><p>${t('xb_priv')}</p><p class="muted">${t('xb_name')}</p>`}
      <div class="row-btns">${x.signed ? `<button class="btn primary" id="xbSync">${IC.refresh}${t('xb_sync')}</button>` : start}
        ${x.step === 'done' ? `<button class="btn" id="xbWeb">${IC.phone}${t('web_send')}</button>` : ''}
        ${x.signed ? `<button class="btn ghost" id="xbOut">${t('xb_out')}</button>` : ''}</div>
      ${x.signed && S.status?.platform === 'windows' ? `<p class="faint small">${t('xb_out_d')}</p>` : ''}`;
  openModal(`<div class="xb"><h2>${t('xb_title')} <span class="badge">${t('xb_test')}</span></h2><p class="muted">${t('xb_d')}</p>${body}</div>`, 'small');
  const on = (id, f) => { const b = $(id); if (b) b.onclick = f; };
  on('#xbStart', act('start')); on('#xbSync', act('sync')); on('#xbOut', act('forget'));
  on('#xbOpen', () => openExternal(x.url)); on('#xbWeb', openToWeb);
  if (busy) XB_TIMER = setTimeout(async function again() {
    if ($('#modal').classList.contains('hidden') || !$('.xb')) return;  // closed: it goes on by itself
    let y; try { y = await api('/api/xbox', {}); } catch { XB_TIMER = setTimeout(again, 3000); return; }
    if ($('#modal').classList.contains('hidden') || !$('.xb')) return;
    if (JSON.stringify(y) !== JSON.stringify(x)) { if (y.step === 'done') S.status = await api('/api/status'); renderXbox(y); } else XB_TIMER = setTimeout(again, 1500);
  }, 1200);
}

/* the player's save, from their PS5: over the home network, opened by GarlicSaves */
let PS_TIMER = null;
async function openPs5() { renderPs5(await api('/api/ps5', {})); }
function renderPs5(x) {
  clearTimeout(PS_TIMER);
  const busy = !['idle', 'done', 'error'].includes(x.step), wait = txt => `<p class="xb-wait" role="status"><span class="spinner"></span>${txt}</p>`;
  const num = (a, b, u = '') => b ? ` <span class="num" dir="ltr">${a}/${b}${u}</span>` : '';
  const act = (action, more) => async () => renderPs5(await api('/api/ps5', { action, ...more }));
  const pick = (title, rows) => `<p><b>${title}</b></p><div class="xb-pick">${rows.map(([v, n]) => `<button class="btn" data-pick="${esc(v)}">${esc(n)}</button>`).join('')}</div>`;
  let body;
  if (!x.supported) body = `<div class="note">${t('ps_win')}</div>`;
  else if (x.step === 'code') body = `<p>${t('ps_type')}</p><div class="xb-code" dir="ltr">${esc(x.code)}</div>
      <button class="btn primary" id="psOpen">${IC.linkOut}${t('xb_open')}</button>${wait(t('xb_wait'))}`;
  else if (x.step === 'pair') body = `${x.again ? `<div class="note warn" role="alert">${t('ps_again')}</div>` : ''}<p><b>${t('ps_pair')}</b></p><p>${t('ps_pair_d')}</p>${wait(t('ps_pair_w'))}`;
  else if (x.step === 'power') body = `<div class="note warn" role="alert"><b>${t('ps_power')}</b></div>${wait(t('ps_wait'))}`;
  else if (x.step === 'consoles') body = pick(t('ps_which'), x.consoles.map(c => [c.host, `${c.name} · ${c.host}`]));
  else if (x.step === 'pick') body = pick(t('ps_who'), x.users.map(u => [u.id, u.name]));
  else if (x.step === 'read') body = wait(t('ps_read') + num(x.n, x.of, ' MB'));
  else if (x.step === 'decrypt') body = wait(t('ps_dec') + num(x.n, x.of)) + (x.pos ? `<p class="faint small">${t('ps_queue', { n: x.pos })}</p>` : '');
  else if (busy) body = wait(t(x.step === 'find' ? 'ps_find' : 'ps_wait'));
  else body = `${x.step === 'done' ? `<div class="note ok"><b>${t('xb_done', { n: x.slots.length })}</b>${x.missed ? ` ${t('ps_missed', { n: x.missed })}` : ''}</div>` : ''}
      ${x.step === 'error' ? `<div class="note warn" role="alert">${t((['net', 'expired', 'format'].includes(x.error) ? 'xb_e_' : 'ps_e_') + x.error)}${x.detail ? `<code dir="ltr">${esc(x.detail)}</code>` : ''}</div>` : ''}
      <p>${t('ps_how')}</p>${x.signed ? '' : `<p>${t('ps_priv')}</p><p class="muted">${t('ps_safe')}</p>`}
      <div class="row-btns"><button class="btn primary" id="psStart">${x.signed ? IC.refresh + t('xb_sync') : IC.search + t('ps_start')}</button>
        ${x.step === 'done' ? `<button class="btn" id="psWeb">${IC.phone}${t('web_send')}</button>` : ''}
        ${x.signed ? `<button class="btn ghost" id="psOut">${t('xb_out')}</button>` : ''}</div>
      ${x.signed ? `<p class="faint small">${t('ps_out_d')}</p>` : ''}`;
  if (busy && x.supported) body += `<button class="btn ghost small" id="psStop">${t('cancel')}</button>`;
  openModal(`<div class="xb ps"><h2>${t('ps_title')} <span class="badge">${t('xb_test')}</span></h2><p class="muted">${t('ps_d')}</p>${body}</div>`, 'small');
  const on = (id, f) => { const b = $(id); if (b) b.onclick = f; };
  on('#psStart', act('start')); on('#psOut', act('forget')); on('#psStop', act('cancel'));
  on('#psOpen', () => openExternal(x.url)); on('#psWeb', openToWeb);
  $$('.ps [data-pick]').forEach(b => b.onclick = x.step === 'pick' ? act('pick', { user: b.dataset.pick }) : act('start', { host: b.dataset.pick }));
  if (busy && x.supported) PS_TIMER = setTimeout(async function again() {
    const open = () => !$('#modal').classList.contains('hidden') && $('.ps');
    if (!open()) return;  // closed: it goes on by itself
    let y; try { y = await api('/api/ps5', {}); } catch { PS_TIMER = setTimeout(again, 3000); return; }
    if (!open()) return;
    if (JSON.stringify(y) !== JSON.stringify(x)) { if (y.step === 'done') S.status = await api('/api/status'); renderPs5(y); } else PS_TIMER = setTimeout(again, 1000);
  }, 700);
}

/* ================= settings ================= */
function pageSettings(main) {
  const st = S.status, s = st?.settings || {}, slots = st?.slots || [], u = st?.update || {};
  const mode = s.theme || 'dark', browse = id => window.pywebview?.api?.pick_folder ? `<button class="btn small" id="${id}">${t('browse')}</button>` : '';
  main.innerHTML = `<div class="page narrowish"><div class="page-head"><div><h1>${t('settings')}</h1><p class="muted">Pywel Codex ${esc(st?.version || '')}</p></div></div>
    <section class="set-card"><h3>${IC.palette}${t('appearance')}</h3><p class="muted">${t('appearance_d')}</p>
      <div class="pal-grid">${PALETTES.map(p => `<button class="pal ${s.palette === p.id || (!s.palette && p.id === 'stone') ? 'on' : ''}" data-pal="${p.id}">
        <span class="pal-prev" data-palette="${p.id}" data-mode="${themeMode()}"><i style="background:${p.sw[0]}"></i><i style="background:${p.sw[1]}"></i><i style="background:${p.sw[2]}"></i></span>
        <b>${t('pal_' + p.id)}</b><small>${t('pald_' + p.id)}</small></button>`).join('')}</div>
      <div class="form-row"><div class="lbl"><b>${t('mode')}</b><small>${t('mode_d')}</small></div><div class="seg" id="modeSeg">${['dark', 'light', 'system'].map(m => `<button data-m="${m}" class="${mode === m ? 'on' : ''}">${t('mode_' + m)}</button>`).join('')}</div></div>
    </section>
    <section class="set-card"><h3>${IC.settings}${t('general')}</h3>
      <div class="form-row"><div class="lbl"><b>${t('language')}</b><small>${t('language_d')}</small></div><select class="select" id="sLoc" aria-label="${t('language')}">${LOCALES.map(([k, n]) => `<option value="${k}" ${k === s.locale ? 'selected' : ''}>${n}</option>`).join('')}</select></div>
      ${SITE_MODE ? '' : `<div class="form-row"><div class="lbl"><b>${t('save_slot')}</b><small>${t('save_slot_d')}</small></div><select class="select" id="sSlot" aria-label="${t('save_slot')}"><option value="auto">${t('auto')}</option>${slots.map(x => `<option value="${esc(x.id)}" ${x.id === s.slot ? 'selected' : ''}>${t('slot')} ${esc(x.slot)} · ${dateTime(x.mtime)}</option>`).join('')}</select></div>`}
      ${S.status?.platform === 'windows' && !SITE_MODE ? `<div class="form-row"><div class="lbl"><b>${t('live_pos')}</b><small>${t('live_pos_d')} ${t('live_pos_n')}${S.status.live && S.status.live !== 'off' ? ` <span class="badge ${S.status.live === 'live' ? 'acc' : ''}">${t('live_st_' + S.status.live)}</span>` : ''}</small></div><input type="checkbox" class="switch" id="sLive" aria-label="${t('live_pos')}" ${s.livePosition ? 'checked' : ''}></div>` : ''}
      <div class="form-row"><div class="lbl"><b>${t('tracked_open')}</b><small>${t('tracked_open_d')}</small></div><input type="checkbox" class="switch" id="sTrk" aria-label="${t('tracked_open')}" ${s.trackedOpen !== false ? 'checked' : ''}></div>
      ${SITE_MODE ? '' : `<div class="form-row"><div class="lbl"><b>${t('radius')}</b><small>${t('radius_d')}</small></div><input class="select" id="sRad" aria-label="${esc(t('radius'))}" type="number" min="200" max="10000" step="100" value="${s.nearbyRadius}" style="width:110px"></div>`}
    </section>
    ${SITE_MODE ? `<section class="set-card"><h3>${IC.phone}${t('site_title')}</h3><p class="muted">${t('site_text')}</p>
      <div class="form-row"><div class="lbl"><b>${t('cs_title')}</b><small>${t('cs_d')}</small></div><button class="btn small" data-cs="how">${IC.download}${t('cs_how')}</button></div>
      <div class="form-row"><div class="lbl"><b>${t('sv_title')}</b><small>${t('sv_d')}</small></div><button class="btn small" id="sFile">${IC.save}${t('sv_pick')}</button></div>
      <div class="form-row"><div class="lbl"><b>${t('site_install')}</b><small>${t('site_install_d')}</small></div></div>
      <div class="form-row"><div class="lbl"><b>${t('site_backup')}</b><small>${t('site_backup_d')}</small></div><div class="row-btns"><button class="btn small" id="sExp">${IC.download}${t('site_export')}</button><button class="btn small ghost" id="sImp">${t('site_import')}</button></div></div>
      <div class="form-row"><div class="lbl"><b>${t('mm_quiz')}</b><small>${t('mm_quiz_d')}</small></div><button class="btn small" id="sWiz">${IC.refresh}${t('mm_quiz_btn')}</button></div>
    </section>` : `<section class="set-card"><h3>${IC.phone}${t('phone')}</h3>
      <div class="form-row"><div class="lbl"><b>${t('phone_on_lbl')}</b><small>${t('phone_text')}</small></div><input type="checkbox" class="switch" id="sLan" aria-label="${t('phone_on_lbl')}" ${s.lan ? 'checked' : ''}></div>
      ${s.lan && st.lan?.length ? `<div class="qr-row"><div class="qr small">${qrSVG(st.lan[0] + lanKey() + '#/overview')}</div><div>${st.lan.map(x => `<code>${esc(x)}</code>`).join('<br>')}<p class="faint small">${t('phone_note')}</p></div></div>` : ''}
      ${s.lan ? `<div class="form-row"><div class="lbl"><b>${t('rc_title')}</b><small>${t('rc_d')}</small></div><input type="checkbox" class="switch" id="sCtl" aria-label="${t('rc_title')}" ${s.lanControl ? 'checked' : ''}></div>` : ''}
      <div class="form-row"><div class="lbl"><b>${t('ts_title')}</b><small>${t('ts_d')}</small></div><button class="btn small" id="sTs">${IC.save}${t('ts_title')}</button></div>
      <div class="form-row"><div class="lbl"><b>${t('web_send')}</b><small>${t('web_send_d')}</small></div><button class="btn small" id="sWeb">${IC.linkOut}${t('web_send')}</button></div>
    </section>
    <section class="set-card"><h3>${IC.flag}${t('mm_title')}</h3><p class="muted">${t('mm_title_d')}</p>
      <div class="form-row"><div class="lbl"><b>${t('mm_enable')}</b><small>${t('mm_enable_d')}</small></div><input type="checkbox" class="switch" id="sMan" aria-label="${t('mm_enable')}" ${S.status?.manual?.enabled ? 'checked' : ''}></div>
      <div class="form-row"><div class="lbl"><b>${t('mm_quiz')}</b><small>${t('mm_quiz_d')}</small></div><button class="btn small" id="sWiz">${IC.refresh}${t('mm_quiz_btn')}</button></div>
    </section>
    <section class="set-card" data-net><h3>${IC.download}${t('updates')}</h3>
      <div class="form-row"><div class="lbl"><b>${t('version')} ${esc(st?.version || '')}${st?.portable ? ' · portable' : ''}</b><small>${u.checking ? t('upd_checking') : u.available ? t('upd_available', { v: esc(u.latest) }) : u.error === 'not-found' ? t('upd_private') : u.error ? t('upd_offline') : u.latest ? t('upd_latest') : '—'}</small></div>
        <button class="btn small" id="sUpd">${IC.refresh}${t('upd_check')}</button></div>
      <div class="form-row"><div class="lbl"><b>${t('upd_auto')}</b><small>${t('upd_auto_d')}</small></div><input type="checkbox" class="switch" id="sAuto" aria-label="${t('upd_auto')}" ${s.autoUpdate !== false ? 'checked' : ''}></div>
    </section>
    <section class="set-card"><h3>${IC.save}${t('game_data')}</h3>
      <div class="form-row"><div class="lbl"><b>${t('game_dir')}</b><small>${esc(st?.game?.dir || t(st?.platform === 'macos' ? 'no_game_mac' : 'no_game'))}${st?.game?.unread ? `<br>${t('gd_site')}` : ''}</small></div><input class="select wide" id="sGame" aria-label="${t('game_dir')}" placeholder="${st?.platform === 'macos' ? '~/Library/Application Support/Steam/steamapps/common/Crimson Desert' : st?.platform === 'linux' ? '~/.local/share/Steam/steamapps/common/Crimson Desert' : 'C:\\…\\steamapps\\common\\Crimson Desert'}" value="${esc(s.gameDir || '')}">${browse('sGameB')}</div>
      <div class="form-row"><div class="lbl"><b>${t('save_dir')}</b><small>${t('save_dir_d')}</small></div><input class="select wide" id="sSaves" aria-label="${t('save_dir')}" placeholder="${esc((slots[0]?.path || '').replace(/[\\/][^\\/]+[\\/][^\\/]+[\\/][^\\/]+$/, '') || t('auto'))}" value="${esc(s.saveDir || '')}">${browse('sSavesB')}</div>
      <div class="form-row"><div class="lbl"><b>${t('sv_title')}</b><small>${t('sv_d')}</small></div><button class="btn small" id="sFile">${IC.save}${t('sv_pick')}</button></div>
      <div class="form-row" data-net><div class="lbl"><b>${t('xb_title')} <span class="badge">${t('xb_test')}</span></b><small>${t('xb_d')}</small></div><button class="btn small" id="sXbox">${IC.download}${t('xb_title')}</button></div>
      <div class="form-row" data-net><div class="lbl"><b>${t('ps_title')} <span class="badge">${t('xb_test')}</span></b><small>${t('ps_d')}</small></div><button class="btn small" id="sPs5">${IC.download}${t('ps_title')}</button></div>
      ${st?.game?.found ? '' : `<div class="form-row" data-net><div class="lbl"><b>${t('ng_btn')}</b><small>${t('ng_d')}</small></div><input type="checkbox" class="switch" id="sSite" aria-label="${t('ng_btn')}" ${s.siteData ? 'checked' : ''}></div>`}
      ${st?.platform === 'macos' ? '' : `<div class="form-row"><div class="lbl"><b>${t('gw_title')}</b><small>${t('gw_d')}</small></div><button class="btn small" id="sRuns">${IC.flag}${t('gw_btn')}</button></div>`}
      <div class="form-row"><div class="lbl"><b>${t('rebuild')}</b><small>${t('rebuild_d')}</small></div><button class="btn small" id="sRebuild">${IC.refresh}${t('rebuild')}</button></div>
    </section>`}
    <section class="set-card about"><h3>${logoSVG('logo sm')}${t('about')}</h3><p>${t('about_text')}</p><p class="faint small">${t('readonly')}</p>
      <p class="faint small">${t('credits')}${SITE_MODE ? '' : ` ${t('ps_credit')} <span dir="ltr">GarlicTransfer (earthonion), GPL-3.0. Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)</span>`} <span dir="ltr">Honorary Greymanes: Greymane Atlas (greymane-atlas.netlify.app).</span></p><div class="row-btns"><button class="btn small" id="sStar">${IC.star}${t('nw_star')}</button><button class="btn small ghost" id="sGh">${IC.linkOut}GitHub</button>${!S.status?.windowed && !REMOTE ? `<button class="btn small ghost" id="sQuit">${IC.close}${t('quit_app')}</button>` : ''}</div></section>
  </div>`;
  const set = (k, v) => setSetting(k, v).then(() => { applyTheme(); render(); });
  $$('[data-pal]').forEach(b => b.onclick = () => set('palette', b.dataset.pal));
  $$('#modeSeg button').forEach(b => b.onclick = () => set('theme', b.dataset.m));
  $('#sLoc').onchange = e => { setSetting('locale', e.target.value).then(() => { S.cat = null; render(); }); };
  $('#sStar').onclick = () => openExternal(REPO_URL);
  $('#sGh').onclick = () => openExternal('https://github.com/Nicknrss/pywel-codex');
  if (SITE_MODE) {
    $('#sExp').onclick = siteExport; $('#sImp').onclick = siteImport; $('#sFile').onclick = openSaveFile; $('#sWiz').onclick = () => openWizard();
    return;
  }
  $('#sWeb').onclick = openToWeb;
  $('#sTs').onclick = openTransfer;
  if ($('#sRuns')) $('#sRuns').onclick = openGameRuns;
  const sc = $('#sCtl'); if (sc) sc.onchange = async e => { await setSetting('lanControl', e.target.checked); render(); };
  $('#sXbox').onclick = openXbox;
  $('#sPs5').onclick = openPs5;
  const si = $('#sSite'); if (si) si.onchange = e => useSite(e.target.checked);
  $('#sSlot').onchange = e => set('slot', e.target.value);
  $('#sTrk').onchange = e => set('trackedOpen', e.target.checked);
  const sl = $('#sLive'); if (sl) sl.onchange = e => set('livePosition', e.target.checked);
  $('#sRad').onchange = e => set('nearbyRadius', Math.max(200, +e.target.value || 1500));
  $('#sLan').onchange = async e => { await setSetting('lan', e.target.checked); S.status = await api('/api/status'); render(); };
  $('#sUpd').onclick = async () => { $('#sUpd').disabled = true; const r = await api('/api/update/check', {}); S.status.update = r; S.ui.updDismissed = false; render(); };
  $('#sAuto').onchange = e => set('autoUpdate', e.target.checked);
  $('#sMan').onchange = e => manualSave({ enabled: e.target.checked, asked: true });
  $('#sWiz').onclick = () => openWizard();
  if ($('#sSaves')) $('#sSaves').onchange = e => api('/api/settings', { saveDir: e.target.value.trim() || null }).then(x => { S.status = x; if (!x.slots.length) toast(t('no_save_dir')); render(); });
  $('#sGame').onchange = e => api('/api/settings', { gameDir: e.target.value.trim() || null }).then(() => api('/api/rebuild', {})).then(x => { S.status = x; render(); });
  $('#sFile').onclick = openSaveFile;
  const pickDir = (b, inp) => { if ($(b)) $(b).onclick = async () => { const d = await window.pywebview.api.pick_folder($(inp).value.trim()); if (d && $(inp)) { $(inp).value = d; $(inp).onchange({ target: $(inp) }); } }; };
  pickDir('#sGameB', '#sGame'); pickDir('#sSavesB', '#sSaves');
  $('#sRebuild').onclick = () => api('/api/rebuild', {}).then(x => { S.status = x; render(); });
  const q = $('#sQuit');
  if (q) q.onclick = async () => { await api('/api/quit', {}).catch(() => {}); document.body.innerHTML = `<div class="empty pad"><h2>${t('quit_done')}</h2></div>`; };
}

/* ================= where things are ================= */
let NODE_IDX = null;
function nodeBy(key) {
  if (!NODE_IDX || NODE_IDX.cat !== S.cat) { NODE_IDX = { cat: S.cat, m: new Map((S.cat.nodes || []).map(n => [n.key, n])) }; }
  return NODE_IDX.m.get(+key);
}
/* The quest a mission belongs to (steps climb to their mission first). */
function questOfMission(mk) { const top = topMission(mk) || mission(mk); return top ? quest(top.quest) : null; }
/* Places where a character/creature/place of that name lives (from its journal entry). */
let TITLE_IDX = null;
function whereByTitle(title) {
  if (!title) return null;
  if (!TITLE_IDX || TITLE_IDX.cat !== S.cat) {
    const m = new Map();
    for (const k of Object.values(S.cat.knowledge)) if (k.at?.length && k.title) { const n = normQ(k.title); if (!m.has(n)) m.set(n, k); }
    TITLE_IDX = { cat: S.cat, m };
  }
  const k = TITLE_IDX.m.get(normQ(title));
  if (k) return k.at.map(nodeBy).filter(n => n && n.pos).sort((a, b) => (distTo(a.pos) ?? 1e9) - (distTo(b.pos) ?? 1e9)).slice(0, 4);
  return placeInTitle(title);
}
/* A step like "Meet at the Vulpine Trading Post" names a place of the map: find the longest place name inside it. */
let PLACE_IDX = null;
function placeInTitle(title) {
  if (!PLACE_IDX || PLACE_IDX.cat !== S.cat) {
    const m = new Map();
    for (const n of S.cat.nodes || []) if (n.title && n.pos) { const w = normW(n.title).trim(); if (w.length >= 6 && !m.has(w)) m.set(w, n); }
    PLACE_IDX = { cat: S.cat, list: [...m.entries()].sort((a, b) => b[0].length - a[0].length) };
  }
  const tw = normW(title) + ' ';
  const hit = PLACE_IDX.list.find(([w]) => tw.includes(' ' + w + ' '));
  return hit ? [hit[1]] : null;
}
/* what a challenge part asks: its own sub-steps, minus the ones every part of the challenge shares
   ("Get the Sealed Abyss Artifact", "Use it"…) */
const GOAL = new Map();
function partGoal(m, q) {
  const subs = (m.steps || []).map(mission).filter(s => s && s.title && !placeholder(s.title));
  if (!subs.length) return '';
  let common = GOAL.get(q.key);
  if (!common || common.cat !== S.cat) {
    const cnt = new Map(), parts = questMissions(q);
    for (const p of parts) for (const t0 of new Set((p.steps || []).map(mission).filter(Boolean).map(s => s.title))) cnt.set(t0, (cnt.get(t0) || 0) + 1);
    common = { cat: S.cat, set: new Set([...cnt].filter(([, n]) => parts.length > 2 && n > parts.length / 2).map(([t0]) => t0)) };
    GOAL.set(q.key, common);
  }
  const clean = xs => xs.filter(s => s.title !== missionTitle(m)).map(s => s.title.replace(/\.$/, ''));
  const own = clean(subs.filter(s => !common.set.has(s.title)));
  // nothing of its own: the shared steps are the task (activate the nexus → restore → take the artifact)
  return own.length ? own.join(' · ') : clean(subs).join(' → ');
}
/* a quest's spot, or failing that the first of its steps that has one */
function questPosAny(q) { const p = questPos(q); if (p) return p; for (const m of questMissions(q)) { const x = stepPlace(m, q).pos; if (x) return x; } return null; }
let Q_TITLE = null;
function questByTitle(title) {
  if (!title) return null;
  if (!Q_TITLE || Q_TITLE.cat !== S.cat) { const m = new Map(); for (const q of Object.values(S.cat.quests || {})) if (q.title && !q.meta && !m.has(normU(q.title))) m.set(normU(q.title), q); Q_TITLE = { cat: S.cat, m }; }
  return Q_TITLE.m.get(normU(title)) || null;
}
let NODE_T = null;
function nodesNamed(title) {
  if (!NODE_T || NODE_T.cat !== S.cat) { const m = new Map(); for (const n of S.cat.nodes || []) if (n.title && n.pos) { const k = normU(n.title); if (!m.has(k)) m.set(k, []); m.get(k).push(n); } NODE_T = { cat: S.cat, m }; }
  return (NODE_T.m.get(normU(title)) || []).slice(0, 4);
}
/* the quest step a journal entry belongs to, by the game's internal names:
   Knowledge_SplitHorn_Boss_Bremer_CowHorn → Mission_SplitHorn_Boss_Bremer… */
let MS_NAME = null;
function missionsByStem(name) {
  const stem = (name || '').replace(/^Knowledge_(Quest_)?/, '');
  if (!stem || stem === name) return [];
  if (!MS_NAME || MS_NAME.cat !== S.cat) {
    const list = [];
    for (const m of Object.values(S.cat.missions || {})) { const q = quest(m.quest); if (!q || !q.title || q.meta) continue; let t = m; for (let i = 0; i < 4 && t && !t.title && t.parent; i++) t = mission(t.parent); if (t?.title) list.push([m.name.replace(/^(Mission|Quest)_/, '').toLowerCase(), t]); }
    for (const q of Object.values(S.cat.quests || {})) if (q.title && !q.meta) list.push([q.name.replace(/^Quest_/, '').toLowerCase(), { quest: q.key, key: null, q }]);
    MS_NAME = { cat: S.cat, list };
  }
  const parts = stem.toLowerCase().split('_').filter(Boolean);
  const uniq = hs => { const out = []; for (const [, m] of hs) if (!out.includes(m)) out.push(m); return out.slice(0, 3); };
  for (let n = parts.length; n >= 3; n--) {
    const p = parts.slice(0, n).join('_');
    const hits = MS_NAME.list.filter(([k]) => k === p || k.startsWith(p + '_'));
    if (hits.length) return uniq(hits);
  }
  // the same words in another order or with one more in between (SplitHorn_Bremer_LostCow ↔ SplitHorn_Boss_Bremer_FirstMeet)
  const need = parts.slice(0, -1).filter(w => w.length > 2);
  if (need.length >= 2) { const hits = MS_NAME.list.filter(([k]) => { const ks = k.split('_'); return need.every(w => ks.includes(w)); }); if (hits.length) return uniq(hits); }
  return [];
}
/* map places whose name holds the entry's ("Royal Trading Post" → "Demeniss Royal Trading Post"),
   kept to the region its journal group names when there is one */
function nodesContaining(x) {
  const n = normU(x.title); if (n.length < 6) return [];
  let hits = (S.cat.nodes || []).filter(m => m.pos && m.title && normU(m.title).includes(n));
  if (!hits.length) return [];
  const K = S.cat.knowledgeGroups || {};
  let reg = null;
  for (let g = K[x.group], i = 0; g && i < 6 && !reg; g = K[g.parent], i++) reg = Object.values(S.cat.regions || {}).find(r => r.title && r.level > 3 && normU(r.title) === normU(g.title))?.title || null;
  if (reg) { const inReg = hits.filter(m => (regionAt(m.pos[0], m.pos[2])?.chain || []).some(c => normU(c) === normU(reg))); if (inReg.length) hits = inReg; else if (hits.length > 2) return []; }
  return hits.length <= 6 ? hits.slice(0, 4) : [];
}
/* the place names the game paints on the map are named after their journal entry
   (Knowledge_The_Witchwoods_ui_map_texture_1_0): that is where the entry is */
let MAP_T = null;
function titleOfKnow(x) {
  const T = S.mapMeta?.titles; if (!T?.length || !x.name) return [];
  if (!MAP_T || MAP_T.t !== T) { const m = new Map(); for (const ti of T) { const mm = /(Knowledge_.+?)_ui_?map_?texture/i.exec(ti.name || ''); if (mm) m.set(mm[1].toLowerCase(), ti); } MAP_T = { t: T, m }; }
  const ti = MAP_T.m.get(x.name.toLowerCase());
  return ti ? [{ key: 'mt' + ti.i, title: x.title, pos: [ti.at[0], 0, ti.at[1]] }] : [];
}
let NODE_KN = null;
function nodesOfKnow(key) {
  if (!NODE_KN || NODE_KN.cat !== S.cat) { const m = new Map(); for (const n of S.cat.nodes || []) if (n.knowledge && n.pos) { if (!m.has(n.knowledge)) m.set(n.knowledge, []); m.get(n.knowledge).push(n); } NODE_KN = { cat: S.cat, m }; }
  return NODE_KN.m.get(+key) || [];
}
function knowWhere(x) {
  // where the game spawns it, the map places that are this entry (towns, landmarks), else a place its name holds
  let nodes = (x.at || []).map(nodeBy).filter(n => n && n.pos);
  if (!nodes.length) nodes = nodesOfKnow(x.key);
  if (!nodes.length) nodes = CM.places.filter(p => p.know === x.key && cmPos(p.pos)).map(p => ({ key: 'cm' + p.id, title: '', pos: p.pos }));  // found by a player
  if (!nodes.length) nodes = titleOfKnow(x);
  if (!nodes.length && x.title) nodes = nodesNamed(x.title);
  if (!nodes.length && x.title && !(x.src || []).length) nodes = placeInTitle(x.title) || [];
  if (!nodes.length && x.title) nodes = nodesContaining(x);
  nodes = nodes.slice().sort((a, b) => (distTo(a.pos) ?? 1e9) - (distTo(b.pos) ?? 1e9));
  const qs = [];
  for (const mk of x.src || []) { const q = questOfMission(mk); if (q && q.title && !qs.some(o => o.q.key === q.key)) qs.push({ q, m: mission(mk) }); }
  // nothing in the spawn or reward tables: the quests and steps that name it, with their place
  let seen = [];
  if (!nodes.length && !qs.length) {
    for (const m of missionsByStem(x.name)) { const q = m.q || quest(m.quest); if (q && !seen.some(o => o.q.key === q.key)) seen.push({ q, m: m.key ? m : null, pos: m.key ? stepPlace(m, q).pos : questPosAny(q) }); }
    if (!seen.length) seen = mentionsOf(x.title);
  }
  // still nothing: the journal's own grouping says which quest line or region it belongs to
  let area = null;
  if (!nodes.length && !qs.length && !seen.length) {
    const K = S.cat.knowledgeGroups || {};
    for (let g = K[x.group], n = 0; g && n < 6; g = K[g.parent], n++) {
      const r = Object.values(S.cat.regions || {}).find(r => r.title && normU(r.title) === normU(g.title));
      if (r && r.level > 3) { area = { title: r.title, node: nodesNamed(r.title)[0] || null }; break; }
      const q = questByTitle(g.title) || questByTitle(g.desc), qp = q && questPosAny(q);
      if (q && qp) { seen.push({ q, m: null, pos: qp }); break; }
    }
  }
  return { nodes, qs, seen, area };
}
/* quests and steps whose title or text names something (a person, a creature, a quest's journal entry) */
let MENTION = null;
function mentionsOf(title) {
  const n = normU(title);
  if (!n || n.length < 4) return [];
  if (!MENTION || MENTION.cat !== S.cat) {
    const rows = [];
    for (const q of Object.values(S.cat.quests || {})) {
      if (!q.title || q.meta) continue;
      rows.push({ q, m: null, title: ' ' + normU(q.title) + ' ', text: ' ' + normU(q.desc || '') + ' ' });
      for (const m of questMissions(q)) rows.push({ q, m, title: ' ' + normU(missionTitle(m)) + ' ', text: ' ' + normU(m.desc || '') + ' ' });
    }
    MENTION = { cat: S.cat, rows, cache: new Map() };
  }
  if (MENTION.cache.has(n)) return MENTION.cache.get(n);
  const w = ' ' + n + ' ', out = [], seenQ = new Set();
  // a title equal to the name first (the quest itself), then titles and texts that name it
  const hits = [...MENTION.rows.filter(r => r.title === w), ...MENTION.rows.filter(r => r.title !== w && r.title.includes(w)), ...MENTION.rows.filter(r => !r.title.includes(w) && r.text.includes(w))];
  for (const r of hits) {
    if (seenQ.has(r.q.key)) continue; seenQ.add(r.q.key);
    const pos = r.m ? stepPlace(r.m, r.q).pos : questPosAny(r.q);
    out.push({ q: r.q, m: r.m, pos });
    if (out.length >= 3) break;
  }
  MENTION.cache.set(n, out);
  return out;
}
let ITEM_BY_KNOW = null;
function itemOfKnow(k) {
  if (!ITEM_BY_KNOW || ITEM_BY_KNOW.cat !== S.cat) ITEM_BY_KNOW = { cat: S.cat, m: new Map((S.cat.items || []).filter(i => i.know).map(i => [i.know, i])) };
  return ITEM_BY_KNOW.m.get(+k);
}
/* a labyrinth or a ruin gets its journal entry when it is found, not when it is solved */
let KN_CH = null;
function knUndone(x) {
  if (!KN_CH || KN_CH.cat !== S.cat) KN_CH = { cat: S.cat, l: Object.values(S.cat.quests).filter(q => /^Challenge_(Maze|Standstone_Puzzle|ShadowTemple)$/.test(q.name)).flatMap(q => q.missions.map(mission)).filter(m => m?.title).map(m => [normU(m.title), m]) };
  const n = normU(x.title), m = n.length > 5 && KN_CH.l.find(([k]) => k.includes(n))?.[1];
  return m && !missionDone(m.key, qDone(m.quest)) ? `<div class="d wp-tip">${t('kn_undone')} <a href="#/quests/${m.quest}">${esc(missionTitle(m))}</a></div>` : '';
}
function knowRow(x, on, full = false) {
  const it = itemOfKnow(x.key);
  if (it) return gearKnowRow(x, it, on);
  const w = knowWhere(x), n0 = w.nodes[0];
  const where = w.nodes.length ? `<div class="d where">${IC.pin}<span>${t('found_at')}: ${w.nodes.slice(0, 5).map(n => `<a href="#" data-goto="${n.pos.join(',')}" data-label="${esc(x.title)}">${esc(n.title || regionAt(n.pos[0], n.pos[2])?.title || '—')}</a>`).join(' · ')}${w.nodes.length > 5 ? ` +${w.nodes.length - 5}` : ''}</span></div>` : '';
  const qlink = o => `<a href="#/quests/${o.q.key}">${esc(o.q.title)}</a>${o.m && missionTitle(o.m) && missionTitle(o.m) !== o.q.title ? ` <span class="faint">(${esc(missionTitle(o.m))})</span>` : ''} <span class="badge sm">${t('st_' + qStatus(o.q.key))}</span>`;
  const how = w.qs.length ? `<div class="d where">${IC.quests}<span>${t('reward_of')}: ${w.qs.slice(0, 3).map(qlink).join(' · ')}</span></div>` : '';
  const seen = w.seen.length ? `<div class="d where">${IC.quests}<span>${t('seen_in')}: ${w.seen.map(qlink).join(' · ')}</span></div>` : '';
  const ar = w.area ? `<div class="d where">${IC.pin}<span>${t('kn_region', { p: esc(w.area.title) })}</span></div>` : '';
  const p0 = n0?.pos || w.qs.map(o => o.m ? stepPlace(o.m, o.q).pos : questPos(o.q)).find(Boolean) || w.seen.map(o => o.pos).find(Boolean);
  return `<div class="row ${on ? 'done' : ''}">${knowCheck(x, on)}<div class="grow"><div class="t">${esc(x.title)}</div>${x.desc && !x.hush ? (full ? `<div class="d full">${nl(x.desc)}</div>` : `<div class="d">${esc(short(x.desc, 240))}</div>`) : ''}${where}${how}${seen}${ar}${on ? knUndone(x) : ''}${!where && !how && !seen && !ar ? `<div class="d faint">${t('where_unknown')}</div>` : ''}</div>
    ${p0 ? `<span class="dist">${distLabel(distTo(p0))}</span>${mapBtn(p0, x.title)}${pinBtn(p0, x.title)}` : ''}</div>`;
}

/* An equipment journal entry: the piece, how it is obtained (quest reward, found at, blueprint) and its map spot. */
function gearKnowRow(x, it, on) {
  const gp = gearPoints().find(g => g.item === it.key);
  const how = gp ? `<div class="d where">${IC.pin}<span>${esc(gp.sub)}${gp.quest ? ` · <a href="#/quests/${gp.quest}">${t('open_quest')}</a>` : ''}</span></div>` : `<div class="d faint">${t('it_where_none')}</div>`;
  return `<div class="row ${on ? 'done' : ''}">${knowCheck(x, on)}${typeof itemIcon === 'function' ? itemIcon(it) : ''}<div class="grow"><div class="t">${esc(x.title)}</div><div class="d">${esc(typeT(it))} · ${esc(gradeT(it.grade))}${heroChips(it) ? ' ' + heroChips(it) : ''}</div>${how}</div>
    <a class="btn small ghost" href="#/items/${it.key}">${t('it_details')}</a>${gp ? `<span class="dist">${distLabel(distTo(gp.pos))}</span>${mapBtn(gp.pos, x.title)}${pinBtn(gp.pos, x.title)}` : ''}</div>`;
}

/* ================= going back ================= */
/* Every page below a guide tab says where it is and goes back to where you were (scroll included). */
function backBar(trail) {
  const parent = trail.length > 1 ? trail[trail.length - 2][1] : '#/guide';
  return `<div class="backbar"><button class="btn small ghost back-btn" data-back="${parent}">${IC.back}<span>${t('back')}</span></button>
    <nav class="crumbs" aria-label="${t('breadcrumb')}">${trail.map(([l, h], i) => i < trail.length - 1 ? `<a href="${h}">${esc(l)}</a><span class="sep" aria-hidden="true">›</span>` : `<span aria-current="page">${esc(l)}</span>`).join('')}</nav></div>`;
}
function goBack(parent) { if ((S.hist?.length || 0) > 1) history.back(); else location.hash = parent || '#/guide'; }
document.addEventListener('click', e => { const b = e.target.closest('[data-back]'); if (!b) return; e.preventDefault(); goBack(b.dataset.back); });

/* ================= a glimpse on hover ================= */
/* Pointing at a card (or focusing it with the keyboard) shows what is inside: the factions of a
   kingdom, a faction's quests, the next parts of a challenge, the nearest places of a category. */
const PEEK = {
  cg: id => { const x = challengeGroups().find(g => g.id === id); if (!x) return null; const rows = x.cs.map(c => [c.title, `${c.done}/${c.total}`, c.total && c.done >= c.total, qStatus(c.key) === 'active']); return { title: t('chc_' + id), note: t('peek_left', { n: rows.filter(r => !r[2]).length, t: rows.length }), rows: [...rows.filter(r => !r[2]), ...rows.filter(r => r[2])] }; },
  kd: k => { const r = factionCards().find(x => x.k === k); if (!r) return null; const rows = r.cards.map(c => [c.title, `${c.d}/${c.t}`, c.t && c.d >= c.t, c.act > 0]); return { title: t('kd_' + k), note: t('peek_left', { n: rows.filter(x => !x[2]).length, t: rows.length }), rows: [...rows.filter(x => !x[2]), ...rows.filter(x => x[2])] }; },
  fc: id => { for (const r of factionCards()) { const c = r.cards.find(x => x.id === id); if (c) return { title: c.title, rows: c.quests.map(q => { const [a, b] = stepsOf(q); return [q.title, `${a}/${b}`, b && a >= b, qStatus(q.key) === 'active']; }) }; } return null; },
  ch: key => { const q = quest(+key); if (!q) return null; const qd = qDone(q.key); const ms = questMissions(q); const left = ms.filter(m => !missionDone(m.key, qd));
    const same = ms.length > 6 && ms.filter(m => missionTitle(m) === q.title).length > ms.length / 2;
    const near = left.map(m => ({ m, p: m.pos || S.view?.missionPos?.[m.key] })).sort((a, b) => (distTo(a.p) ?? 1e9) - (distTo(b.p) ?? 1e9));
    return { title: q.title, note: t('peek_left', { n: left.length, t: ms.length }), rows: near.map(({ m, p }) => [same && p ? placeName(p) : missionTitle(m), p ? distLabel(distTo(p)) : '', false]) }; },
  ex: id => { const c = CATBY[id]; if (!c) return null; const xs = exItems(id), tr = xs.some(i => i.trackable); const left = xs.filter(i => !tr || !i.done).sort((a, b) => (distTo(a.pos) ?? 1e9) - (distTo(b.pos) ?? 1e9));
    return { title: catLabel(c), note: tr ? t('peek_left', { n: left.length, t: xs.length }) : t('n_places', { n: xs.length }), rows: left.map(i => [exName(i, c), distLabel(distTo(i.pos)), false]) }; },
  kn: gk => { const K = S.cat.knowledgeGroups, KN = S.cat.knowledge, learned = new Set(S.view?.learned || []); const g = K[gk]; if (!g) return null;
    const all = []; const walk = (x, n = 0) => { if (!x || n > 6) return; (x.items || []).forEach(i => KN[i]?.title && all.push(KN[i])); (x.children || []).forEach(ch => walk(K[ch], n + 1)); }; walk(g);
    const left = all.filter(x => !learned.has(x.key)); return { title: g.title, note: t('peek_left', { n: left.length, t: all.length }), rows: left.map(x => [x.title, '', false]) }; },
};
let PEEK_T = null, PEEK_EL = null;
function peekHide() { clearTimeout(PEEK_T); $('#peek')?.remove(); if (PEEK_EL) PEEK_EL.removeAttribute('aria-describedby'); PEEK_EL = null; }
function peekShow(el) {
  const [kind, id] = el.dataset.peek.split(':');
  let d = null; try { d = PEEK[kind]?.(id); } catch (e) { console.error(e); }
  if (!d || !d.rows) return;
  peekHide(); PEEK_EL = el;
  const max = 8, rows = d.rows.slice(0, max);
  const box = document.createElement('div'); box.id = 'peek'; box.className = 'peek'; box.setAttribute('role', 'tooltip');
  box.innerHTML = `<b>${esc(d.title)}</b>${d.note ? `<small>${esc(d.note)}</small>` : ''}<ul>${rows.map(([a, b, ok, act]) => `<li class="${ok ? 'ok' : ''} ${act ? 'act' : ''}">${ok ? IC.check : act ? IC.play : '<i></i>'}<span>${esc(a || '—')}</span>${b ? `<em>${esc(b)}</em>` : ''}</li>`).join('') || `<li class="ok">${IC.check}<span>${t('all_done')}</span></li>`}</ul>${d.rows.length > max ? `<small>${t('peek_more', { n: d.rows.length - max })}</small>` : ''}`;
  document.body.appendChild(box);
  el.setAttribute('aria-describedby', 'peek');
  const r = el.getBoundingClientRect(), bw = box.offsetWidth, bh = box.offsetHeight;
  let x = r.right + 10, y = r.top;
  if (x + bw > innerWidth - 8) x = r.left - bw - 10;
  if (x < 8) { x = Math.min(Math.max(8, r.left), innerWidth - bw - 8); y = r.bottom + 8; }
  if (y + bh > innerHeight - 8) y = Math.max(8, innerHeight - bh - 8);
  box.style.left = x + 'px'; box.style.top = y + 'px';
}
const canHover = matchMedia('(hover: hover) and (pointer: fine)');
document.addEventListener('mouseover', e => {
  if (!canHover.matches) return;
  const el = e.target.closest?.('[data-peek]');
  if (el === PEEK_EL) return;
  if (!el) { if (PEEK_EL && !e.target.closest?.('#peek')) peekHide(); return; }
  clearTimeout(PEEK_T); PEEK_T = setTimeout(() => peekShow(el), 280);
});
document.addEventListener('focusin', e => { const el = e.target.closest?.('[data-peek]'); if (el && el.matches(':focus-visible')) peekShow(el); else if (PEEK_EL) peekHide(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') peekHide(); });
document.addEventListener('scroll', peekHide, true);
window.addEventListener('hashchange', peekHide);

/* ================= my destinations (pins on the Codex map) ================= */
function pins() { return S.status?.settings?.pins || []; }
function pinId(pos) { return pos.map(v => Math.round(v)).join(','); }
function hasPin(pos) { const id = pinId(pos); return pins().some(p => p.id === id); }
function pinBtn(pos, label = '', custom = false) {
  if (!pos) return '';
  const on = hasPin(pos);
  return `<button class="btn small ghost pin-btn ${on ? 'on' : ''}" data-pin="${pos.join(',')}" data-label="${esc(label)}" ${custom ? 'data-custom="1"' : ''} title="${t(on ? 'pin_remove' : 'pin_add')}">${IC.target}<span>${t(on ? 'pin_on' : 'pin_add')}</span></button>`;
}
/* the map point a destination was set on (a chest, a nexus, a quest step…), if it was set on one */
function pinSpot(p) {
  if (p.custom) return null;
  let best = null, bd = 12;
  for (const i of mapItems()) { if (i.pin || !i.pos) continue; const d = Math.hypot(i.pos[0] - p.pos[0], i.pos[2] - p.pos[2]); if (d < bd) { bd = d; best = i; } }
  return best;
}
function pinCard(p) {
  const spot = pinSpot(p), c = spot && CATBY[spot.cat];
  const custom = p.custom || (!spot && (!p.label || p.label === t('cat_map_pin')));
  // a point of the map is named as the map names it now (in the current language); your own pins keep your name
  const name = !custom && spot?.title ? spot.title : p.label && p.label !== t('cat_map_pin') ? p.label : spot ? spot.title : t('pin_custom');
  const where = placeName(p.pos) || regionAt(p.pos[0], p.pos[2])?.title || '';
  const kind = custom ? t('pin_custom') : c ? catLabel(c) : t('pin_marked');
  return `<div class="pin-card ${custom ? 'custom' : ''}">${custom || !c ? `<span class="pin-ic">${IC.target}</span>` : `<span class="pin-ic">${badgeHTML(c.id, 26)}</span>`}
    <div class="pin-text"><span class="pin-kind">${esc(kind)}</span><b>${esc(name)}</b><small>${esc([where !== name ? where : '', p.t ? t('pin_since', { d: relTime(p.t / 1000) }) : ''].filter(Boolean).join(' · '))}</small>
      ${spot?.sub && spot.sub !== name ? `<small class="faint">${esc(spot.sub)}</small>` : ''}</div>
    <div class="pin-acts"><span class="dist">${distLabel(distTo(p.pos))}</span>${mapBtn(p.pos, name)}${pinBtn(p.pos, p.label)}</div></div>`;
}
/* the step a destination was set on, so that it follows the guide: its name in another language, its place when corrected */
function pinStep(keys, label) {
  const ms = keys.map(mission).filter(m => m && missionTitle(m)), same = ms.filter(m => missionTitle(m) === label);
  const pick = same.length ? same : ms, ids = new Set(pick.map(m => m.key)), top = pick.filter(m => !ids.has(m.parent));  // a step and its own parts at one spot: the step
  return top.length === 1 ? top[0] : null;
}
function stepsAt(pos) { return Object.values(S.cat?.missions || {}).filter(m => m.pos && Math.abs(m.pos[0] - pos[0]) < 1.5 && Math.abs(m.pos[2] - pos[2]) < 1.5).map(m => m.key); }
/* is it the name of something, in the current language? */
function titledNow(label) {
  const c = S.cat, has = l => Object.values(l || {}).some(x => x.title === label);
  return has(c.quests) || has(c.items) || has(c.nodes) || has(c.knowledge) || Object.values(c.points || {}).some(has) || Object.values(c.missions).some(m => missionTitle(m) === label);
}
/* the same thing's name in the current language, from the game's names in every language */
function titleFrom(names, label) {
  const l = label.toLowerCase(), lists = { n: S.cat.nodes, q: S.cat.quests, i: S.cat.items, k: S.cat.knowledge };
  for (const [kind, list] of Object.entries(lists)) {
    const hit = Object.entries(names?.[kind] || {}).find(([, v]) => v.split('\u0001').includes(l));
    const x = hit && Object.values(list || {}).find(y => y.key === +hit[0]);
    if (x?.title) return x.title;
  }
  return null;
}
/* destinations saved before: named in the language of that day, and some at a place the guide had wrong until 3.0.4
   (moved.json: where the steps used to be). Only a step's own destination moves; an item's or a place's keeps its spot. */
async function fixPins() {
  if (!S.cat || (REMOTE && !SITE_MODE) || !pins().length) return;
  const get = async (box, f) => box.v === undefined ? (box.v = await f().catch(() => null)) : box.v;
  const names = {}, moved = {}, next = [];
  let changed = false;
  for (const p of pins()) {
    let q = p;
    if (!p.custom && p.label) {
      let m = p.m ? mission(p.m) : null, label = p.label;
      if (!m) {
        let known = titledNow(label);
        if (!known) { const x = titleFrom(await get(names, () => api('/api/names')), label); if (x) { label = x; known = true; } }
        const here = stepsAt(p.pos), named = keys => keys.map(mission).filter(x => x && missionTitle(x) === label).map(x => x.key);
        m = pinStep(known ? named(here) : here, label);
        if (!m && !(known && here.length)) {
          const old = (await get(moved, async () => (await fetch('moved.json')).json()))?.[Math.round(p.pos[0]) + ',' + Math.round(p.pos[2])] || [];
          m = pinStep(known ? named(old) : old, label);
        }
      }
      if (m?.pos && missionTitle(m)) q = { ...p, m: m.key, pos: m.pos, id: pinId(m.pos), label: missionTitle(m) };
      else if (label !== p.label) q = { ...p, label };
    }
    if (JSON.stringify(q) !== JSON.stringify(p)) changed = true;
    if (!next.some(x => x.id === q.id)) next.push(q);
  }
  if (changed) await setSetting('pins', next);
}
function togglePin(pos, label, custom) {
  const id = pinId(pos), cur = pins();
  const step = custom ? null : stepsAt(pos).map(mission).find(m => missionTitle(m) === label);
  const next = cur.some(p => p.id === id) ? cur.filter(p => p.id !== id) : cur.concat([{ id, pos, label: label || '', t: Date.now(), ...(step ? { m: step.key } : {}), ...(custom ? { custom: true } : {}) }]).slice(-50);
  setSetting('pins', next);
  if (S.map) refreshMap();
}
document.addEventListener('click', e => {
  const b = e.target.closest('[data-pin]'); if (!b) return;
  e.preventDefault(); e.stopPropagation();
  togglePin(b.dataset.pin.split(',').map(Number), b.dataset.label, !!b.dataset.custom);
  S.keepScroll = true; if (S.page === 'map') renderCard(); else render();
}, true);

/* ================= search ================= */
function normQ(s) { return (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ''); }
/* Words without accents; runs of single letters join up, so "A.T.A.G." reads as "atag". */
function normW(s) {
  const w = (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().split(/[^a-z0-9]+/).filter(Boolean), out = [];
  for (const x of w) { if (x.length === 1 && out.length && /^[a-z]$/.test(out[out.length - 1].slice(-1)) && out[out.length - 1].length < 8 && out._run) out[out.length - 1] += x; else { out.push(x); out._run = x.length === 1; } if (x.length > 1) out._run = false; }
  return ' ' + out.join(' ');
}
/* Search in any script: accents off, letters and digits of every language kept (Japanese, Russian…). */
function normU(s) { return (s || '').normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim(); }
/* Every language's names (built from the game's text tables): a name typed in English, Japanese…
   finds the thing, shown in the app's language. Loaded once, the first time it's needed. */
let NAMES = null, NAMES_AT = 0;
function loadNames() {
  if (NAMES || Date.now() - NAMES_AT < 15000) return;
  NAMES_AT = Date.now();
  api('/api/names').then(d => {
    if (!d || d.error) return;
    const out = {};
    for (const kind of ['q', 'k', 'n', 'i']) { const m = new Map(); for (const [k, v] of Object.entries(d[kind] || {})) m.set(+k, v.split('\u0001').map(normU).join(' | ')); out[kind] = m; }
    NAMES = out; if (/^#\/(search|items)/.test(location.hash)) { S.keepScroll = true; render(); }
  }).catch(() => {});
}
/* does a thing match the query, in its own name or any language's name of it? */
function nameHit(kind, key, title, qu) { return !qu || normU(title).includes(qu) || !!NAMES?.[kind]?.get(+key)?.includes(qu); }
function shopLabel(type) { return t('shop_' + type); }
function shopsByType() {
  const by = {};
  for (const s of S.cat.shops || []) { const n = nodeBy(s.node); if (!n) continue; (by[s.type] = by[s.type] || []).push(n); }
  return by;
}
function shopBlock(type, nodes) {
  const ns = nodes.slice().sort((a, b) => (distTo(a.pos) ?? 1e9) - (distTo(b.pos) ?? 1e9));
  return `<div class="ex-card"><div class="rc-top"><span class="metric-ic">${IC.pin}</span><b>${esc(shopLabel(type))}</b><span class="spacer"></span><span class="cnt">${ns.length}</span></div>
    <div class="ex-list">${ns.map(n => `<button class="ex-row" data-goto="${n.pos.join(',')}" data-label="${esc(shopLabel(type) + ' · ' + n.title)}"><span class="grow">${esc(n.title || '—')}</span><span class="dist">${distLabel(distTo(n.pos))}</span></button>`).join('')}</div></div>`;
}
function pageSearch(main) {
  if (S.arg?.[0] && S.ui.sqArg !== S.arg[0]) { S.ui.sq = S.ui.sqArg = S.arg[0]; }
  const raw = S.ui.sq || '', qw = normW(raw), qu = normU(raw), q = qu;
  loadNames();
  const by = shopsByType();
  let body = '';
  if (q.length < 2) {
    const ps = pins();
    body = `${ps.length ? `<div class="section-title"><div><h3>${t('my_pins')}</h3><p>${t('my_pins_text')}</p></div></div>
      <div class="pin-grid">${ps.slice().sort((a, b) => (distTo(a.pos) ?? 1e9) - (distTo(b.pos) ?? 1e9)).map(pinCard).join('')}</div>` : ''}
      <div class="section-title"><div><h3>${t('shops_title')}</h3><p>${t('shops_text')}</p></div></div>
      <div class="ex-grid">${Object.entries(by).map(([ty, ns]) => shopBlock(ty, ns)).join('')}</div>`;
  } else {
    const KN = Object.values(S.cat.knowledge), K = S.cat.knowledgeGroups;
    const path = gk => { const out = []; let g = K[gk]; while (g && out.length < 4) { if (g.title) out.unshift(g.title); g = K[g.parent]; } return out.join(' › '); };
    const hit = s => (qw.trim() && normW(s).includes(qw)) || normU(s).includes(qu);
    const shopHits = Object.entries(by).filter(([ty, ns]) => hit(shopLabel(ty)) || hit(ty) || ns.some(n => hit(n.title)));
    const iname = k => (k.name || '').replace(/^Knowledge_/, '').replace(/([a-z])([A-Z])/g, '$1 $2').replace(/_/g, ' ');
    const kh = k => nameHit('k', k.key, k.title, qu);
    const know = KN.filter(k => k.title && (kh(k) || hit(iname(k)) || (q.length > 3 && normU(k.desc).includes(qu)))).sort((a, b) => (kh(b) - kh(a)) || (!!b.src - !!a.src) || a.title.length - b.title.length).slice(0, 80);
    const qs = Object.values(S.cat.quests).filter(x => followable(x) && nameHit('q', x.key, x.title, qu)).slice(0, 30);
    const places = (S.cat.nodes || []).filter(n => n.title && nameHit('n', n.key, n.title, qu)).slice(0, 30);
    const facs = (S.view?.factions || []).filter(f => nameHit('q', f.key, f.title, qu)).slice(0, 10);
    const its = (S.cat.items || []).filter(i => nameHit('i', i.key, i.title, qu)).sort((a, b) => b.grade - a.grade).slice(0, 40);
    const learned = new Set(S.view?.learned || []);
    const sec = (title, n, html) => n ? `<div class="section-title"><div><h3>${title}</h3><p>${t('n_results', { n })}</p></div></div>${html}` : '';
    body = sec(t('shops_title'), shopHits.length, `<div class="ex-grid">${shopHits.map(([ty, ns]) => shopBlock(ty, hit(shopLabel(ty)) || hit(ty) ? ns : ns.filter(n => hit(n.title)))).join('')}</div>`)
      + sec(t('nav_items'), its.length, `<div class="list">${its.map(i => `<a class="row" href="#/items/${i.key}">${itemIcon(i)}<div class="grow"><div class="t">${esc(i.title)}</div><div class="d">${esc(typeT(i))} · ${esc(gradeT(i.grade))}${i.recipe ? ' · ' + t('it_craftable') : ''}${i.src?.length ? ' · ' + t('it_from_quest') : ''}</div></div>${i.lv?.length ? `<span class="it-main">${fmtNum(primary(i, 10))}<small>+${maxLv(i)}</small></span>` : ''}</a>`).join('')}</div>`)
      + sec(t('knowledge'), know.length, `<div class="list">${know.map(k => knowRow(k, learned.has(k.key), true).replace('<div class="t">', `<div class="eyebrow">${esc(path(k.group))}</div><div class="t">`)).join('')}</div>`)
      + sec(t('nav_quests'), qs.length, `<div class="list">${qs.map(x => `<a class="row" href="#/quests/${x.key}"><span class="check ${qDone(x.key) ? 'on' : ''}"></span><div class="grow"><div class="t">${esc(x.title)}</div><div class="d">${t('cat_' + questCategory(x))} · ${t('st_' + qStatus(x.key))}</div></div>${x.pos ? `<span class="dist">${distLabel(distTo(x.pos))}</span>` : ''}</a>`).join('')}</div>`)
      + sec(t('places'), places.length, `<div class="list">${places.map(n => `<div class="row">${badgeHTML(CATBY[n.kind] ? n.kind : 'place', 24)}<div class="grow"><div class="t">${esc(n.title)}</div><div class="d">${esc(regionAt(n.pos[0], n.pos[2])?.title || '')}</div></div><span class="dist">${distLabel(distTo(n.pos))}</span>${mapBtn(n.pos, n.title)}${pinBtn(n.pos, n.title)}</div>`).join('')}</div>`)
      + sec(t('factions'), facs.length, `<div class="list">${facs.map(f => `<a class="row" href="#/guide/factions/${f.key}">${IC.flag}<div class="grow"><div class="t">${esc(f.title)}</div><div class="d">${t('kd_' + (f.kingdom || 'other'))}</div></div><span class="cnt">${f.done}/${f.total}</span></a>`).join('')}</div>`)
      || `<div class="empty">${t('no_results')}</div>`;
  }
  main.innerHTML = `<div class="page"><div class="page-head"><div><h1>${t('search_title')}</h1><p class="muted">${t('search_text')}</p></div></div>
    <div class="searchbox big">${IC.search}<input id="sq" placeholder="${t('search_ph')}" value="${esc(raw)}" autofocus></div>${body}</div>`;
  const inp = $('#sq');
  inp.oninput = e => { S.ui.sq = e.target.value; const p = e.target.selectionStart; clearTimeout(S.sqT); S.sqT = setTimeout(() => { render(); const n = $('#sq'); n.focus(); n.setSelectionRange(p, p); }, 160); };
  if (document.activeElement !== inp) { inp.focus(); inp.setSelectionRange(raw.length, raw.length); }
  bindRows(main);
}
