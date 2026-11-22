/* 내 혜택 알리미 — 화면과 서비스워커가 같이 쓰는 로직 */
(function (G) {
  const DB = 'hyetaek', ST = 'kv';
  let dbp = null;
  function idb() {
    if (dbp) return dbp;
    dbp = new Promise((res, rej) => {
      try {
        const r = indexedDB.open(DB, 1);
        r.onupgradeneeded = () => r.result.createObjectStore(ST);
        r.onsuccess = () => res(r.result);
        r.onerror = () => rej(r.error);
      } catch (e) { rej(e); }
    });
    return dbp;
  }
  const kv = {
    async get(k, f) {
      try {
        const db = await idb();
        const v = await new Promise((res, rej) => { const q = db.transaction(ST).objectStore(ST).get(k); q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error); });
        if (v !== undefined) return v;
      } catch (e) {
        try { const s = G.localStorage && G.localStorage.getItem('hy_' + k); if (s) return JSON.parse(s); } catch (e2) {}
      }
      return f;
    },
    async set(k, v) {
      try { G.localStorage && G.localStorage.setItem('hy_' + k, JSON.stringify(v)); } catch (e) {}
      try {
        const db = await idb();
        await new Promise((res, rej) => { const t = db.transaction(ST, 'readwrite'); t.objectStore(ST).put(v, k); t.oncomplete = res; t.onerror = () => rej(t.error); });
      } catch (e) {}
    }
  };

  const pad = n => String(n).padStart(2, '0');
  const dkey = d => d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate());
  const pd = s => s ? new Date(s + 'T00:00:00') : null;
  const today0 = now => { const d = new Date(now); d.setHours(0, 0, 0, 0); return d; };
  const dleft = (s, now) => s ? Math.round((pd(s) - today0(now)) / 864e5) : null;

  function ageOn(birth, d) {
    const b = pd(birth); if (!b || isNaN(b)) return null;
    let a = d.getFullYear() - b.getFullYear();
    if (d.getMonth() < b.getMonth() || (d.getMonth() === b.getMonth() && d.getDate() < b.getDate())) a--;
    return a;
  }
  const INC = { basic: 0, '1-8': 8, '9': 9, '10': 10 };
  const RANK = { ok: 0, check: 1, soon: 2, no: 3 };

  /* 조건 판정: 상태 + 이유 목록 */
  function judge(it, p, now) {
    now = now || new Date();
    const c = it.cond || {}, rs = [];
    let st = 'ok';
    const worse = s => { if (RANK[s] > RANK[st]) st = s; };
    if (c.ageMin != null || c.ageMax != null) {
      const a = ageOn(p.birth, now);
      if (a == null) { worse('check'); rs.push([null, '생년월일을 입력하면 나이 조건을 확인해요']); }
      else if (c.ageMin != null && a < c.ageMin) {
        const until = it.end ? pd(it.end) : new Date(now.getFullYear() + 1, now.getMonth(), now.getDate());
        const later = ageOn(p.birth, until);
        if (later >= c.ageMin) { worse('soon'); rs.push([null, `만 ${c.ageMin}세부터 · 생일이 지나면 가능해요`]); }
        else { worse('no'); rs.push([false, `만 ${c.ageMin}세부터 받을 수 있어요 (지금 만 ${a}세)`]); }
      } else if (c.ageMax != null && a > c.ageMax) { worse('no'); rs.push([false, `만 ${c.ageMax}세까지만 대상이에요`]); }
      else rs.push([true, `나이 조건 맞음 (만 ${a}세)`]);
    }
    if (c.reg) {
      if (p.reg === c.reg) rs.push([true, `${c.reg} 주민등록`]);
      else { worse('no'); rs.push([false, `주민등록 주소가 ${c.reg}여야 해요`]); }
    }
    if (c.live) {
      if (p.live === c.live) rs.push([true, `${c.live}에서 생활`]);
      else { worse('check'); rs.push([null, `${c.live} 지역 활동이에요`]); }
    }
    if (c.incomeMax != null) {
      const inc = INC[p.income];
      if (inc == null) { worse('check'); rs.push([null, '학자금 지원구간을 알면 정확히 판단해요']); }
      else if (inc <= c.incomeMax) rs.push([true, '소득(지원구간) 조건 맞음']);
      else { worse('no'); rs.push([false, c.incomeMax === 0 ? '기초생활수급자·차상위계층만 대상이에요' : `${c.incomeMax}구간 이하만 대상이에요`]); }
    }
    if (c.univ === 'local-national') {
      if (p.univType === 'local-national') rs.push([true, `지방 국립대(${p.school}) ${p.year}학번`]);
      else { worse('no'); rs.push([false, '지방 국립대 학생만 대상이에요']); }
    }
    if (c.school) {
      if (p.school === c.school) rs.push([true, `${c.school} 학생 대상`]);
      else { worse('no'); rs.push([false, `${c.school} 학생만 참여해요`]); }
    }
    if (c.note) { worse('check'); rs.push([null, c.note]); }
    if (it.end && dleft(it.end, now) < 0) { worse('no'); rs.push([false, '신청 기간이 지났어요']); }
    return { st, rs };
  }

  const kwHit = (it, p) => (p.kws || []).filter(k => k && (it.title.includes(k) || (it.tags || []).includes(k) || it.cat.includes(k)));

  /* 알림 계산: 하루 최대 5개, 밤 11시~아침 7시 조용히 */
  function alerts(state, data, now) {
    now = now || new Date();
    const p = state.prof, al = (p && p.al) || {}, out = [];
    if (!p || !p.onboarded) return { list: [], log: state.log, seen: state.seen };
    const h = now.getHours(), td = dkey(now);
    const log = state.log && state.log.day === td ? state.log : { day: td, count: 0, sent: (state.log && state.log.sent) || {} };
    if (h >= 23 || h < 7) return { list: [], log, seen: state.seen };
    const items = data.items || [];
    const byId = Object.fromEntries(items.map(i => [i.id, i]));
    const bms = state.bms || [];
    const add = (key, title, body, id) => { if (!log.sent[key]) out.push({ key, title, body, id }); };
    if (al.dl !== 0) {
      for (const id of bms) {
        const it = byId[id]; if (!it) continue;
        if (it.start && dleft(it.start, now) === 0) add('open:' + id, '오늘 신청 시작', it.title, id);
        const d = dleft(it.end, now);
        if (d === 3 || d === 1 || d === 0) add(`dl:${id}:${d}`, d === 0 ? '오늘 마감이에요' : `마감 ${d}일 전`, it.title, id);
        for (const x of it.extra || []) { const e = dleft(x.date, now); if (e === 3 || e === 1 || e === 0) add(`dlx:${id}:${x.date}:${e}`, e === 0 ? '오늘 마감이에요' : `마감 ${e}일 전`, x.title, id); }
      }
    }
    if (al.morning !== 0) {
      const evs = (state.evs || []).filter(e => e.date === td).sort((a, b) => (a.time || '').localeCompare(b.time || ''));
      if (evs.length) add('am:' + td, `오늘 일정 ${evs.length}개`, evs.slice(0, 3).map(e => (e.time ? e.time + ' ' : '') + e.title).join(' · '), null);
    }
    const seen = new Set(state.seen || []);
    if (al.kw !== 0) {
      for (const it of items) {
        if (seen.has(it.id)) continue;
        const j = judge(it, p, now);
        if (j.st === 'no') continue;
        const hit = kwHit(it, p);
        if (hit.length || it.k === 'sch') add('new:' + it.id, hit.length ? `키워드 "${hit[0]}" 새 소식` : '새 장학금', it.title, it.id);
      }
    }
    items.forEach(i => seen.add(i.id));
    const room = Math.max(0, 5 - log.count);
    let list = out;
    if (out.length > room) {
      list = out.slice(0, Math.max(0, room - 1));
      const rest = out.slice(list.length);
      if (room > 0) list.push({ key: 'bundle:' + td + ':' + log.count, title: `새 알림 ${rest.length}개`, body: rest.map(r => r.body).slice(0, 3).join(' · '), id: null, keys: rest.map(r => r.key) });
    }
    for (const a of list) { log.sent[a.key] = td; (a.keys || []).forEach(k => log.sent[k] = td); }
    log.count += list.length;
    return { list, log, seen: [...seen] };
  }

  /* 공유받은 문장에서 날짜·시간·장소 찾기 */
  function parseMsg(t, now) {
    now = today0(now || new Date());
    let d = null, time = '', place = '', m;
    const D = n => { const x = new Date(now); x.setDate(x.getDate() + n); return x; };
    if (/모레/.test(t)) d = D(2); else if (/내일/.test(t)) d = D(1); else if (/오늘/.test(t)) d = D(0);
    if ((m = t.match(/(\d{1,2})\s*월\s*(\d{1,2})\s*일/)) || (m = t.match(/(\d{1,2})\s*\/\s*(\d{1,2})/))) { d = new Date(now.getFullYear(), +m[1] - 1, +m[2]); if (d < now) d.setFullYear(d.getFullYear() + 1); }
    else if ((m = t.match(/(다음\s*주\s*)?([일월화수목금토])요일/))) { const w = '일월화수목금토'.indexOf(m[2]); let n = (w - now.getDay() + 7) % 7; if (n === 0) n = 7; if (m[1]) n += 7; d = D(n); }
    if ((m = t.match(/(오전|오후|저녁|아침|밤|낮)?\s*(\d{1,2})\s*시\s*(반|(\d{1,2})\s*분)?/))) { let h = +m[2]; const mi = m[3] === '반' ? 30 : m[4] ? +m[4] : 0; if (/오후|저녁|밤|낮/.test(m[1] || '') && h < 12) h += 12; if (!m[1] && h < 8) h += 12; time = pad(h) + ':' + pad(mi); }
    else if ((m = t.match(/(\d{1,2}):(\d{2})/))) time = pad(+m[1]) + ':' + m[2];
    if ((m = t.match(/([가-힣A-Za-z0-9]+(?:역|카페|도서관|관|호|센터|공원|식당|학교|터미널))/))) place = m[1];
    else if ((m = t.match(/([가-힣A-Za-z0-9]{2,})에서/))) place = m[1];
    return { d, time, place };
  }

  async function loadState() {
    return { prof: await kv.get('prof', null), bms: await kv.get('bms', []), evs: await kv.get('evs', []), log: await kv.get('log', null), seen: await kv.get('seen', []) };
  }

  G.HY = { kv, dkey, pd, dleft, ageOn, judge, alerts, parseMsg, kwHit, loadState };
})(typeof self !== 'undefined' ? self : this);
