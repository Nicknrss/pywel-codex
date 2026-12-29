/* Pywel Codex on the web: reads a Crimson Desert save.save in the browser (GeForce NOW, a Mac, a phone…).
   The file never leaves the device. Ported from save/reader.py, save/progress.py and compute.py: a change
   there belongs here too (tests/test_savefile.py compares both). */
'use strict';

const SaveFile = (() => {
  const DONE = 5;
  const err = (code, msg) => Object.assign(new Error(msg || code), { code });
  const hex = s => Uint8Array.from(s.match(/../g), x => parseInt(x, 16));
  const BASE = hex('C41B8E730DF259A637CC04E9B12F9668DA107A853E61F9224DB80AD75C13EF90').subarray(0, 31);
  const PREFIX = { 1: '^Qgbrm/.#@`zsr]\\@rvfal#"', 2: '^Pearl--#Abyss__@!!' };
  function keyOf(version) {
    const m = new TextEncoder().encode(PREFIX[version] + 'PRIVATE_HMAC_SECRET_CHECK'), k = new Uint8Array(32);
    for (let i = 0; i < 31; i++) k[i] = BASE[i] ^ m[i];
    return k;
  }
  /* counter (4 bytes) || nonce (12 bytes), as the save stores them */
  function chacha20(key, nonce16, data) {
    const kv = new DataView(key.buffer, key.byteOffset, 32), nv = new DataView(nonce16.buffer, nonce16.byteOffset, 16);
    const s = new Uint32Array(16), x = new Uint32Array(16), out = new Uint8Array(data.length);
    s.set([0x61707865, 0x3320646e, 0x79622d32, 0x6b206574]);
    for (let i = 0; i < 8; i++) s[4 + i] = kv.getUint32(i * 4, true);
    for (let i = 0; i < 4; i++) s[12 + i] = nv.getUint32(i * 4, true);
    const q = (a, b, c, d) => {
      x[a] += x[b]; let t = x[d] ^ x[a]; x[d] = t << 16 | t >>> 16;
      x[c] += x[d]; t = x[b] ^ x[c]; x[b] = t << 12 | t >>> 20;
      x[a] += x[b]; t = x[d] ^ x[a]; x[d] = t << 8 | t >>> 24;
      x[c] += x[d]; t = x[b] ^ x[c]; x[b] = t << 7 | t >>> 25;
    };
    for (let o = 0; o < data.length; o += 64) {
      x.set(s);
      for (let r = 0; r < 10; r++) {
        q(0, 4, 8, 12); q(1, 5, 9, 13); q(2, 6, 10, 14); q(3, 7, 11, 15);
        q(0, 5, 10, 15); q(1, 6, 11, 12); q(2, 7, 8, 13); q(3, 4, 9, 14);
      }
      for (let i = 0; i < 16; i++) x[i] += s[i];
      for (let i = 0, n = Math.min(64, data.length - o); i < n; i++) out[o + i] = data[o + i] ^ (x[i >> 2] >>> ((i & 3) * 8));
      if (++s[12] === 0) s[13]++;
    }
    return out;
  }
  function lz4(src, size) {
    const out = new Uint8Array(size); let i = 0, o = 0;
    /* no inner function here may change `i`: Chrome's Maglev compiler then got the first read of a page wrong */
    while (i < src.length) {
      const token = src[i++]; let lit = token >> 4, n = (token & 15) + 4, b = 255;
      if (lit === 15) while (b === 255) { if (i >= src.length) throw err('bad'); b = src[i++]; lit += b; }
      if (i + lit > src.length || o + lit > size) throw err('bad');
      out.set(src.subarray(i, i + lit), o); i += lit; o += lit;
      if (i >= src.length) break;
      const off = src[i] | src[i + 1] << 8; i += 2;
      if (n === 19) for (b = 255; b === 255;) { if (i >= src.length) throw err('bad'); b = src[i++]; n += b; }
      if (!off || off > o || o + n > size) throw err('bad');
      /* a copy may overlap itself: done in pieces that double */
      const from = o - off, end = o + n;
      while (o < end) { const c = Math.min(o - from, end - o); out.copyWithin(o, from, from + c); o += c; }
    }
    if (o !== size) throw err('bad');
    return out;
  }
  async function decrypt(raw) {
    if (raw.length < 0x90 || String.fromCharCode(...raw.subarray(0, 4)) !== 'SAVE') throw err('bad', 'not a Crimson Desert save');
    const v = new DataView(raw.buffer, raw.byteOffset, raw.byteLength), version = v.getUint16(4, true);
    if (!PREFIX[version]) throw err('bad', 'unsupported save version ' + version);
    const usize = v.getUint32(0x12, true), psize = v.getUint32(0x16, true);
    if (0x80 + psize > raw.length || usize > 2 ** 28) throw err('bad', 'truncated save');
    const key = keyOf(version), comp = chacha20(key, raw.slice(0x1A, 0x2A), raw.subarray(0x80, 0x80 + psize));
    if (globalThis.crypto?.subtle) {  // only there on https and localhost; the format checks itself anyway
      const k = await crypto.subtle.importKey('raw', key, { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
      const mac = new Uint8Array(await crypto.subtle.sign('HMAC', k, comp));
      if (mac.some((b, i) => b !== raw[0x2A + i])) throw err('bad', 'incomplete or modified save');
    }
    /* the save has no checksum of the unpacked data: unpack until two results in a row agree */
    let a = lz4(comp, usize);
    for (let i = 0; i < 4; i++) { const b = lz4(comp, usize); if (same(a, b)) return b; a = b; }
    throw err('bad');
  }
  function same(a, b) {
    const n = a.length >> 2, x = new Uint32Array(a.buffer, 0, n), y = new Uint32Array(b.buffer, 0, n);
    for (let i = 0; i < n; i++) if (x[i] !== y[i]) return false;
    for (let i = n * 4; i < a.length; i++) if (a[i] !== b[i]) return false;
    return true;
  }

  /* ---- the body: types, table of contents, objects ---- */
  /* something this reader does not know; `out`: what was read up to there (save/reader.py) */
  class Fail extends Error {}
  const soft = e => e instanceof Fail || e instanceof RangeError;
  class Body {
    constructor(b) {
      if (b[0] !== 0xff || b[1] !== 0xff || b[2] !== 4 || b[3] !== 0) throw err('bad', 'unexpected body');
      this.b = b; this.v = new DataView(b.buffer, b.byteOffset, b.byteLength); this.types = []; this.toc = [];
      this.partial = new Set(); this.schema(); this.cache = {};
    }
    schema() {
      const v = this.v, at = { p: 0x0E };
      const u16 = () => { const p = at.p; at.p = p + 2; return v.getUint16(p, true); }, u32 = () => { const p = at.p; at.p = p + 4; return v.getUint32(p, true); };
      const str = () => { const n = u32(), p = at.p; let s = ''; for (let i = 0; i < n; i++) s += String.fromCharCode(this.b[p + i]); at.p = p + n; return s; };
      u16(); u16();
      const count = u16(); let name = str();
      for (let t = 0; t < count; t++) {
        const fc = u16(), fields = [];
        for (let i = 0; i < fc; i++) { const f = { name: str(), type: str().toLowerCase(), kind: u16(), size: u16() }; u32(); fields.push(f); }
        this.types.push({ name, fields });
        if (t < count - 1) name = str();
      }
      u32(); const n = u32(); u32(); let p = at.p;
      for (let i = 0; i < n; i++) { this.toc.push([v.getUint32(p, true), v.getUint32(p + 12, true), v.getUint32(p + 16, true)]); p += 20; }
    }
    scalar(o, f) {
      const n = f.size, t = f.type, v = this.v;
      if (t === 'bool' && n === 1) return this.b[o] !== 0;
      if ((t.includes('float') || t === 'quaternion' || t === 'transform') && n % 4 === 0) {
        if (n === 4) return v.getFloat32(o, true);
        if (n === 8 && t.includes('float')) return v.getFloat64(o, true);
        return Array.from({ length: n / 4 }, (_, i) => v.getFloat32(o + i * 4, true));
      }
      const s = t.startsWith('int');
      if (n === 1) return s ? v.getInt8(o) : v.getUint8(o);
      if (n === 2) return s ? v.getInt16(o, true) : v.getUint16(o, true);
      if (n === 4) return s ? v.getInt32(o, true) : v.getUint32(o, true);
      if (n === 8) return v.getUint32(o, true) + (s ? v.getInt32(o + 4, true) : v.getUint32(o + 4, true)) * 2 ** 32;
      return null;  // ids no page needs
    }
    /* every block of this name; one that can't be read is left out, without calling the save incomplete */
    every(name) {
      const out = [];
      for (const [cls, off, size] of this.toc) {
        const td = this.types[cls]; if (!td || td.name !== name) continue;
        try { let n = this.v.getUint16(off, true); if (n < 1 || n > 16) n = Math.max(1, Math.ceil(td.fields.length / 8)); out.push(this.walk(td, off + 2, n, off + 2 + n + 4, off + size)[0]); } catch (e) { if (!soft(e)) throw e; if (e.out) out.push(e.out); }
        this.skipped = false;
      }
      return out;
    }
    first(name) {
      if (name in this.cache) return this.cache[name];
      let out = null;
      for (const [cls, off, size] of this.toc) {
        const td = this.types[cls];
        if (!td || td.name !== name) continue;
        try {
          let n = this.v.getUint16(off, true); if (n < 1 || n > 16) n = Math.max(1, Math.ceil(td.fields.length / 8));
          out = this.walk(td, off + 2, n, off + 2 + n + 4, off + size)[0];
        } catch (e) { if (!soft(e)) throw e; out = e.out || null; this.skipped = true; }
        if (this.skipped) this.partial.add(name);
        this.skipped = false;
        break;
      }
      return this.cache[name] = out;
    }
    walk(td, mask, mlen, cur, limit) {
      const out = {};
      try { return [out, this.fields(out, td, mask, mlen, cur, limit)]; }
      catch (e) { if (!soft(e)) throw e; const f = new Fail(); f.out = out; throw f; }  // what came before is good
    }
    /* every element closes with its own length: its end is found without understanding it */
    resync(payload, limit, same) {
      const v = this.v, end = Math.min(limit - 3, payload + (1 << 20));
      for (let c = payload + 4; c < end; c++) if (v.getUint32(c, true) === c - payload && (same == null || this.classAt(c + 4, limit) === same)) return c + 4;
      return null;
    }
    /* the next whole element of a list after a broken one: same class, and its length adds up */
    next(cur, limit, same) {
      if (same == null) return null;
      this.strict = true;
      try {
        for (let p = cur + 1, end = Math.min(limit - 18, cur + (1 << 20)); p < end; p++) {
          if (this.b[p + 1] || this.classAt(p, limit) !== same) continue;
          try { this.locator(p, limit, 4); return p; } catch (e) { if (!soft(e)) throw e; }
        }
      } finally { this.strict = false; }
      return null;
    }
    classAt(p, limit) {
      if (p + 18 > limit) return null;
      const n = this.v.getUint16(p, true); return n >= 1 && n <= 16 ? this.v.getUint16(p + 2 + n, true) : null;
    }
    fields(out, td, mask, mlen, cur, limit) {
      const b = this.b, v = this.v;
      for (let i = 0; i < td.fields.length; i++) {
        const f = td.fields[i], k = f.kind, on = (i >> 3) < mlen && b[mask + (i >> 3)] >> (i & 7) & 1;
        if (!on) { if (k === 3 || k === 6 || k === 7) { if (cur >= limit || b[cur] !== 1) throw new Fail(); cur++; } continue; }
        if (k === 0 || k === 2) { if (!f.size || cur + f.size > limit) throw new Fail(); out[f.name] = this.scalar(cur, f); cur += f.size; }
        else if (k === 1) { const e = cur + 4 + v.getUint32(cur, true) * f.size; if (e > limit) throw new Fail(); cur = e; }  // texts
        else if (k === 3) {
          if (cur + 5 > limit || b[cur] !== 0) throw new Fail();
          const n = v.getUint32(cur + 1, true), ds = cur + 5, de = ds + n * f.size; if (n >= 0x10000 || de > limit) throw new Fail();
          const a = out[f.name] = []; for (let j = ds; j < de; j += f.size) a.push(this.scalar(j, f));
          cur = de;
        } else if (k === 4 || k === 5) { try { [out[f.name], cur] = this.locator(cur, limit, k); } catch (e) { if (e.out) out[f.name] = e.out; throw e; } }
        else if (k === 6 || k === 7) {
          if (cur + 18 > limit || b[cur] !== 0) throw new Fail();
          const n = b[cur + 1] | b[cur + 2] << 8 | b[cur + 3] << 16 || v.getUint32(cur + 4, true); cur += 18;
          const a = out[f.name] = []; let same = this.classAt(cur, limit), lost = false;
          for (let j = 0; j < n; j++) {
            const at = this.classAt(cur, limit); let r;
            if (lost && at !== same) break;  // more than one was skipped: this is what follows the list
            try { r = this.locator(cur, limit, 4, j < n - 1); same = at; } catch (e) {
              if (!soft(e)) throw e;
              if (e.out) a.push(e.out);
              const after = this.strict ? null : this.next(cur, limit, same);
              if (after == null) throw e;
              cur = after; lost = this.skipped = true; continue;
            }
            a.push(r[0]); cur = r[1];
          }
        } else throw new Fail();
      }
      return cur;
    }
    locator(cur, limit, kind, more) {
      const v = this.v; let p = cur;
      if (kind === 5) { let d = 0; for (; d < 9; d++) { const n = cur + d + 2 <= limit ? v.getUint16(cur + d, true) : 0; if (n >= 1 && n <= 16) break; } if (d === 9) throw new Fail(); p = cur + d; }
      if (p + 18 > limit) throw new Fail();
      const n = v.getUint16(p, true); if (n < 1 || n > 16) throw new Fail();
      const cls = v.getUint16(p + 2 + n, true), td = this.types[cls], payload = p + 2 + n + 2 + 1 + 12;
      if (!td || payload + 8 > limit) throw new Fail();
      let obj, c, fail = null;
      try { [obj, c] = this.walk(td, p + 2, n, payload + 4, limit); } catch (e) { if (!soft(e)) throw e; fail = e; obj = e.out; }
      if (!fail && c + 4 <= limit && v.getUint32(c, true) === c - payload) return [obj, c + 4];
      const end = this.strict ? null : this.resync(payload, limit, more ? cls : null);
      if (end == null) { fail = fail || new Fail(); fail.out = obj; throw fail; }
      this.skipped = true;
      return [obj, end];
    }
  }

  /* the map fog, at 20 world units a cell: lengths of the runs not walked / walked, as text small enough to keep */
  const FOG_N = 1744;
  function fogOf(f) {
    const c = f?._codeList, l = f?._lengthList; if (!c?.length || c.length !== l?.length) return null;
    const row = FOG_N / 4, by = new Uint8Array(row * FOG_N * 2); let o = 0;
    for (let i = 0; i < c.length && o < by.length; i++) { by.fill(c[i], o, o + l[i]); o += l[i]; }
    if (o < by.length) return null;
    const out = []; let on = 0, n = 0;
    const put = v => { while (v > 127) { out.push(v & 127 | 128); v >>>= 7; } out.push(v); };
    for (let y = 0; y < FOG_N; y++) for (let x = 0; x < FOG_N; x++) {
      const at = 2 * y * row + (x >> 2), w = (by[at] | by[at + row]) >> 2 * (x & 3) & 3 ? 1 : 0;
      if (w !== on) { put(n); n = 0; on = w; } n++;
    }
    put(n);
    let s = ''; for (const b of out) s += String.fromCharCode(b);
    return btoa(s);
  }
  function fogCells(text) {
    const b = Uint8Array.from(atob(text), x => x.charCodeAt(0)), cells = new Uint8Array(FOG_N * FOG_N); let o = 0, on = 0;
    for (let i = 0; i < b.length;) { let v = 0, k = 0, x; do { x = b[i++]; v |= (x & 127) << k; k += 7; } while (x & 128); if (on) cells.fill(1, o, o + v); o += v; on ^= 1; }
    return cells;
  }
  function heroesOf(body, clan) {
    const tr = body.first('TransformSaveData'), fs = tr?._fieldSaveDataList || [], cur = fs.find(f => f?._fieldInfoKey === tr._lastfieldInfoKey) || fs[0], out = [];
    if (cur?._position) {
      const [x, y, z] = cur._position, r = cur._rotation, yaw = r?.length === 4 ? Math.atan2(2 * (r[3] * r[1] + r[0] * r[2]), 1 - 2 * (r[1] * r[1] + r[2] * r[2])) * 180 / Math.PI : 0;
      out.push({ x, y, z, yaw, id: 'kliff' });
    }
    for (const m of clan?._mercenaryDataList || []) {
      const id = { 4: 'damian', 6: 'oongka' }[m?._characterKey], p = m?._spawnPosition;
      if (id && p?.length === 3 && p.some(Boolean)) out.push({ x: p[0], y: p[1], z: p[2], yaw: (m._spawnYaw || 0) * 180 / Math.PI, id });
    }
    return out;
  }

  /* ---- what the pages use: save/progress.py extract() ---- */
  function extract(body) {
    const q = body.first('QuestSaveData'), list = (o, k) => (o && o[k]) || [];
    if (!q) throw err(body.types.some(t => t.name === 'LobbySaveData') && !body.first('QuestSaveData') && body.first('LobbySaveData') ? 'lobby' : 'bad');
    const quests = {}, missions = {}, items = new Set(), held = new Set();
    for (const x of list(q, '_questStateList')) if ('_questKey' in x) quests[x._questKey] = x._state || 0;
    for (const x of list(q, '_missionStateList')) if ('_key' in x) missions[x._key] = x._state || 0;
    if (!Object.keys(quests).length && !Object.keys(missions).length) throw err('bad', 'no quests were found in it');  // never a silent 0%
    const inv = body.first('InventorySaveData'), eq = body.first('EquipmentSaveData'), merc = body.first('MercenaryClanSaveData');
    for (const bag of list(inv, '_inventorylist')) for (const it of list(bag, '_itemList')) if (it?._itemKey) items.add(it._itemKey);
    for (const e of list(eq, '_list')) if (e?._item?._itemKey) items.add(e._item._itemKey);
    const walk = o => {
      if (Array.isArray(o)) { for (const x of o) if (x && typeof x === 'object') walk(x); return; }
      if (o._itemKey && ('_itemNo' in o || '_currentEndurance' in o)) held.add(o._itemKey);
      for (const k in o) if (o[k] && typeof o[k] === 'object') walk(o[k]);
    };
    for (const o of [inv, eq, merc]) if (o) walk(o);
    const objs = body.every('FieldSaveData').flatMap(o => list(o, '_fieldGimmickSaveDataList')).filter(x => x?._originSpawnTransform?.length === 10);
    const where = (what, state) => objs.filter(x => x._gimmickInfoKey === what && x._initStateNameHash === state).map(x => [x._originSpawnTransform[7], x._originSpawnTransform[9]]);
    const res = {
      quests, missions, know: list(body.first('KnowledgeSaveData'), '_list').filter(x => '_key' in x).map(x => x._key),
      discovered: list(body.first('DiscoveredLevelGimmickSceneObjectSaveData'), '_discoveredLevelGimmickSceneObjectSaveDataList')
        .map(x => ({ type: x._levelGimmickSceneObjectInfoKey, pos: x._fogPivotPosition, done: !!x._isCompleted })),
      lit: where(1003226, 353047760), taken: where(1004255, 2255254665),  // Abyss nexuses in their lit state, sealed artifacts taken
      items, held: new Set([...held, ...items]), mercs: new Set(list(merc, '_mercenaryDataList').map(m => m?._characterKey)),
    };
    res.fog = fogOf(body.first('FogSaveData')?._fogRLESaveData); res.heroes = heroesOf(body, merc);
    res.partial = [...body.partial];
    return res;
  }

  /* ---- compute.py: normalize, points_done, owned; then the shape of progressOut() ---- */
  function normalize(p, cat) {
    const endless = m => cat.missions[m]?.endless;
    for (const q of Object.values(cat.quests)) {
      if (p.quests[q.key] === DONE || !q.missions.some(endless)) continue;
      const need = q.missions.filter(m => !endless(m) && cat.missions[m].title && !cat.missions[m].name.endsWith('_Start'));
      if (need.every(m => p.missions[m] === DONE)) p.quests[q.key] = DONE;
    }
    // a lit nexus counts, also when the save has no entry for its part of the challenge (#25)
    for (const pt of cat.points?.abyss_ruins || []) if (pt.mission && p.missions[pt.mission] !== DONE && p.lit.some(([x, z]) => Math.abs(x - pt.pos[0]) < 25 && Math.abs(z - pt.pos[2]) < 25)) p.missions[pt.mission] = DONE;
    const know = new Set(p.know);
    for (const i of cat.items || []) if (i.know && i.cat !== 'home' && i.cat !== 'steed' && p.items.has(i.key)) know.add(i.know);
    p.know = [...know];
    return p;
  }
  function pointsDone(p, cat) {
    const out = {}, types = cat.pointTypes || {}, info = Object.entries(cat.gimmickTypes || {});
    for (const [cid, pts] of Object.entries(cat.points || {})) {
      if (cid === 'sealed_artifact') {  // the object left in the world, or a finished step at that very spot
        const spots = p.taken.concat(Object.values(cat.missions).filter(m => m.pos && p.missions[m.key] === DONE && m.name.startsWith('Challenge_SealedArtifact_')).map(m => [m.pos[0], m.pos[2]]));
        const got = pts.flatMap((pt, i) => spots.some(([x, z]) => Math.abs(x - pt.pos[0]) < 3 && Math.abs(z - pt.pos[2]) < 3) ? [i] : []);
        if (got.length) out[cid] = got;
        continue;
      }
      const want = new Set(types[cid] || []), keys = new Set(info.filter(([, v]) => want.has(v)).map(([k]) => +k));
      const cand = p.discovered.filter(d => d.pos && (!keys.size || keys.has(d.type))), done = [];
      pts.forEach((pt, i) => {
        if (pt.mission) { if (p.missions[pt.mission] === DONE || p.quests[pt.quest] === DONE) done.push(i); return; }
        const d = cand.find(c => Math.abs(c.pos[0] - pt.pos[0]) < 40 && Math.abs(c.pos[2] - pt.pos[2]) < 40);
        if (d && (d.done || !want.size)) done.push(i);
      });
      if (done.length) out[cid] = done;
    }
    return out;
  }
  function owned(p, cat) {
    const out = (cat.items || []).filter(i => i.chars?.length ? i.chars.some(c => p.mercs.has(c)) : p.held.has(i.key)).map(i => i.key);
    return out.concat((cat.honorary?.people || []).filter(x => p.mercs.has(x.char)).map(x => x.key));
  }
  function marks(p, cat, model) {
    normalize(p, cat);
    const ones = a => Object.fromEntries(a.map(k => [k, 1])), nums = o => Object.keys(o).map(Number);
    const quests = nums(p.quests).filter(k => p.quests[k] === DONE && cat.quests[k]), all = new Set(quests);
    const missions = nums(p.missions).filter(k => { const m = p.missions[k] === DONE && cat.missions[k]; return m && !all.has(m.quest) && !(m.parent && p.missions[m.parent] === DONE); });
    const [d, tt] = model ? model.chapters(p).reduce((s, c) => [s[0] + c.done, s[1] + c.total], [0, 0]) : [0, 0];
    return { chapter: tt && d >= tt ? 'done' : null, quests: ones(quests), missions: ones(missions), points: pointsDone(p, cat),
      know: p.know.filter(k => cat.knowledge[k]?.title), own: ones(owned(p, cat)), fog: p.fog, heroes: p.heroes };
  }
  return { decrypt, read: async bytes => extract(new Body(await decrypt(bytes))), marks, fogCells, FOG_N };
})();
if (typeof module !== 'undefined') module.exports = SaveFile;
