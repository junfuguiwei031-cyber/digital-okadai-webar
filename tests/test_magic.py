"""魔法・バリア・ボスの攻撃の決まりを試す。index.html から「判定」の範囲と BOSS_SCENE だけを取り出し、Chromium の中で動かす（カメラもネットも使わない）。
使い方: python tests/test_magic.py
"""
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent

JS = r"""
() => {
  const results = [], ok = (name, cond, info = '') => results.push([name, !!cond, String(info)]);
  // ----- 手の模型：右手を、甲をカメラに向けて指を上にした形で作り、曲げて・回して21個の点にする -----
  let seed = 7; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647 - 0.5;
  function hand(shape, { palm = false, turn = 0, tilt = 0, left = false, noise = 0, pitch = 0, slack = 0, persp = 0, w = 720, h = 1280, scale = 260 } = {}) {
    const bend = { open: [0, 0, 0, 0], fist: [1, 1, 1, 1], thumb: [1, 1, 1, 1], two: [0, 0, 1, 1], victory: [0, 0, 1, 1], point: [0, 1, 1, 1], pinch: [.62, .62, 0, 0], horns: [0, 1, 1, 0], three: [0, 0, 0, 1] }[shape];
    const base = [[-.28, -.95], [-.05, -1], [.17, -.93], [.36, -.8]], spread = shape === 'victory' ? [-.3, .3, 0, 0] : shape === 'two' ? [.03, -.03, 0, 0] : [-.16, -.03, .1, .24], len = [[.42, .26, .22], [.47, .3, .23], [.43, .28, .22], [.33, .2, .19]];
    const p = [[0, 0, 0]];
    const th = { open: [[-.25, -.15, .03], [-.48, -.38, .06], [-.66, -.58, .08], [-.8, -.76, .08]], thumb: null }[shape] || [[-.22, -.18, .1], [-.34, -.45, .25], [-.2, -.66, .42], [-.02, -.72, .5]];
    for (const t of th) p.push(t);
    base.forEach(([x, y], f) => {
      let a = 0; const q = [x, y, 0]; p.push([...q]);
      const steps = bend[f] === 1 && slack ? [1.45 - slack * .6, 1.75 - slack * .9, 1.1 - slack * .5] : bend[f] === 1 ? [1.45, 1.75, 1.1] : bend[f] ? [.9, .9, .5] : [.05, .06, .05];
      steps.forEach((s, i) => { a += s; q[0] += Math.sin(spread[f]) * len[f][i] * Math.cos(a); q[1] -= Math.cos(spread[f]) * len[f][i] * Math.cos(a); q[2] += len[f][i] * Math.sin(a); p.push([...q]); });
    });
    if (shape === 'pinch') { const t = [(p[8][0] + p[12][0]) / 2, (p[8][1] + p[12][1]) / 2, (p[8][2] + p[12][2]) / 2 - .05]; p[4] = t; p[3] = [t[0] - .12, t[1] + .2, t[2] * .8]; }
    if (shape === 'thumb') {   // 親指を立てる：手を横に倒し、親指だけを上へ
      p[1] = [-.25, -.2, .05]; p[2] = [-.45, -.42, .06]; p[3] = [-.72, -.48, .05]; p[4] = [-.98, -.5, .04]; turn += (left !== palm ? -1 : 1) * Math.PI / 2;
    }
    return p.map(([x, y, z]) => {
      if (left) x = -x;
      if (palm) { x = -x; z = -z; }
      { const c = Math.cos(tilt), s = Math.sin(tilt); [x, z] = [x * c - z * s, x * s + z * c]; }
      { const c = Math.cos(pitch), s = Math.sin(pitch); [y, z] = [y * c - z * s, y * s + z * c]; }   // 指先を奥・手前へ倒す
      { const c = Math.cos(turn), s = Math.sin(turn); [x, y] = [x * c - y * s, x * s + y * c]; }
      if (persp) { const k = 1 / (1 + z * persp); x *= k; y *= k; }   // 近い所ほど大きく映る
      return { x: (w * .5 + x * scale) / w + rnd() * noise, y: (h * .55 + y * scale) / h + rnd() * noise, z: z * scale / w + rnd() * noise };
    });
  }
  const V = { w: 720, h: 1280 }, read = (s, o = {}, r = {}) => readHand(hand(s, o), { ...V, side: o.left ? -1 : 1, ...r }).pose;

  // ----- 1. 手の形 -----
  for (const left of [false, true]) {
    const n = left ? '左手' : '右手';
    ok(`${n}：甲が見える開いた手＝相手へ`, read('open', { left }) === 'enemy', read('open', { left }));
    ok(`${n}：手のひらが見える＝自分へ`, read('open', { left, palm: true }) === 'self', read('open', { left, palm: true }));
    ok(`${n}：代表者（カメラに手のひら）＝相手へ`, read('open', { left, palm: true }, { palmIsEnemy: true }) === 'enemy');
    ok(`${n}：真横を向いた手は、どちらでもない`, read('open', { left, tilt: Math.PI / 2 }) === 'open', read('open', { left, tilt: Math.PI / 2 }));
    ok(`${n}：指を下に向けた開いた手でも、向きは同じ`, read('open', { left, turn: Math.PI }) === 'enemy');
    ok(`${n}：グー`, read('fist', { left }) === 'fist' && read('fist', { left, palm: true }) === 'fist', read('fist', { left }));
    ok(`${n}：2本そろえて上・下`, read('two', { left }) === 'up' && read('two', { left, turn: Math.PI }) === 'down', read('two', { left }));
    ok(`${n}：薬指と小指だけ開く`, read('pinch', { left }) === 'pinch' && read('pinch', { left, palm: true }) === 'pinch', read('pinch', { left }));
  }
  ok('右手：グッド', read('thumb') === 'thumb', read('thumb'));
  ok('左手：グッド', (() => { const lm = hand('thumb').map(p => ({ ...p, x: 1 - p.x })); return readHand(lm, { ...V, side: -1 }).pose; })() === 'thumb');
  ok('鏡に映った代表者の手のひら＝相手へ', readHand(hand('open', { palm: true }).map(p => ({ ...p, x: 1 - p.x })), { ...V, side: 1, mirror: true, palmIsEnemy: true }).pose === 'enemy');
  ok('左右が分からない手は「相手へ」にしない', read('open', {}, { side: 0 }) === 'open');
  // 取り違え
  ok('チョキは、そろえた2本指にしない', read('victory') === 'none', read('victory'));
  ok('人差し指だけでは何も始まらない', read('point') === 'none', read('point'));
  ok('人差し指と小指（きつね・角）は水魔法にしない', read('horns') === 'none');
  ok('3本指が開いていれば、開いた手とみなす', readHand(hand('three'), { ...V, side: 1 }).open);
  ok('横向きの2本指は上でも下でもない', read('two', { turn: Math.PI / 2 }) === 'none');
  ok('グッドを下に向けたら（親指が下）グッドではない', read('thumb', { turn: Math.PI }) !== 'thumb', read('thumb', { turn: Math.PI }));
  // 点がゆれても読める割合
  for (const [s, o, want] of [['open', {}, 'enemy'], ['open', { palm: true }, 'self'], ['fist', {}, 'fist'], ['thumb', {}, 'thumb'], ['two', {}, 'up'], ['two', { turn: Math.PI }, 'down'], ['pinch', {}, 'pinch']]) {
    let hit = 0; for (let i = 0; i < 300; i++) if (read(s, { ...o, noise: .012, turn: (o.turn || 0) + rnd() * .5, tilt: rnd() * .6, scale: 160 + (rnd() + .5) * 160 }) === want) hit++;
    ok(`ゆれ・傾きがあっても読める：${want}`, hit >= 270, `${hit}/300`);
  }

  // ----- 2. 順番（形を100ミリ秒ごとに入れる）-----
  const play = (list, c = makeCaster(), t0 = 1000) => { let t = t0; const ev = []; for (const [pose, sec] of list) for (let i = 0; i < Math.round(sec * 10); i++) { t += 100; if (pose !== null) ev.push(...c.feed(pose, t).map(e => ({ ...e, t }))); } return { ev, c, t, cast: ev.filter(e => e.type === 'cast').map(e => e.spell).join() }; };
  const BOOM = [['thumb', 1.3], ['none', .2], ['fist', .4], ['none', .2], ['enemy', .4]], WIND = [['up', .4], ['none', .3], ['down', .4], ['none', .2], ['enemy', .4]], WATER = [['self', .5], ['none', .2], ['pinch', .4], ['none', .2], ['enemy', .4]];
  ok('爆発：グッド1秒→グー→手のひら', play(BOOM).cast === 'boom');
  ok('風：上→下→手のひら', play(WIND).cast === 'wind');
  ok('水：自分へ→つまむ→手のひら', play(WATER).cast === 'water');
  ok('グッドが0.6秒では出ない', play([['thumb', .6], ['fist', .4], ['enemy', .5]]).cast === '');
  ok('グッドの途中で一瞬乱れても出る', play([['thumb', .5], ['none', .2], ['thumb', .7], ['fist', .4], ['enemy', .4]]).cast === 'boom');
  ok('グーを飛ばすと出ない', play([['thumb', 1.3], ['enemy', 1]]).cast === '' );
  ok('下を飛ばすと出ない', play([['up', .5], ['enemy', 1]]).cast === '');
  ok('下→上の逆順では出ない', play([['down', .5], ['up', .5], ['enemy', .5]]).cast === '');
  ok('つまむ形を飛ばすと出ない', play([['self', .5], ['enemy', 1]]).cast === '');
  ok('自分側から手を返しても、爆発は出る', play([['thumb', 1.3], ['fist', .4], ['self', .5], ['open', .2], ['enemy', .4]]).cast === 'boom');
  ok('手のひらだけでは何も出ない', play([['enemy', 3]]).cast === '');
  ok('途中で5秒より長く止まるとやり直し', (() => { const r = play([...BOOM.slice(0, 3), ['none', 5.4], ['enemy', .5]]); return r.cast === '' && r.ev.some(e => e.type === 'cancel'); })());
  ok('手が2秒消えるとやり直し', play([['up', .5], ['down', .5], [null, 2], ['enemy', .5]]).cast === '');
  ok('手が1.2秒消えただけなら続く', play([['up', .5], ['down', .5], [null, 1.2], ['enemy', .5]]).cast === 'wind');
  ok('途中で別の魔法に変えたら、変えた方だけ出る', play([['thumb', 1.3], ...WIND]).cast === 'wind');
  ok('手を開いたままでも、1回しか出ない', play([...WIND, ['enemy', 3]]).cast === 'wind');
  ok('続けて3つ出せる', play([...BOOM, ...WIND, ['none', 1], ...WATER]).cast === 'boom,wind,water');
  ok('1回だけの見まちがいでは進まない', play([['up', .1], ['none', .2], ['down', .1], ['enemy', .5]]).cast === '');
  // 点の並びから、形の読み取りと順番を通しで
  const full = (list, o = {}) => play(list.map(([s, sec, q]) => [s === null ? null : readHand(hand(s, { noise: .006, ...q }), { ...V, side: 1, ...o }).can, sec])).cast;
  ok('通し：爆発', full([['thumb', 1.3], ['fist', .4], ['open', .4]]) === 'boom');
  ok('通し：風', full([['two', .4], ['two', .2, { turn: Math.PI / 2 }], ['two', .4, { turn: Math.PI }], ['open', .4]]) === 'wind');
  ok('通し：水', full([['open', .5, { palm: true }], ['pinch', .4], ['open', .4]]) === 'water');
  ok('通し：チョキでは風が出ない', full([['victory', .4], ['victory', .4, { turn: Math.PI }], ['open', .4]]) === '');

  // カメラの向き・左右の取り違えがあっても出る（12/23に、Surfaceの後ろカメラで手のひらが逆に読まれた不具合）
  const SP = { boom: [['thumb', 1.2], ['fist', .4], ['open', .4]], wind: [['two', .5], ['two', .4, { turn: Math.PI }], ['open', .4]], water: [['open', .6, { palm: true }], ['pinch', .4], ['open', .4]] };
  for (const [k, seq] of Object.entries(SP)) for (const [n, o] of [['後ろのカメラを内側とまちがえた', { mirror: true, palmIsEnemy: true }], ['左右を逆に読んだ', { side: -1 }], ['左右が分からない', { side: 0 }]]) ok(`${n}ときも出る：${k}`, full(seq, o) === k, full(seq, o));
  // くずれた形・傾いた手・粗い認識でも出る割合。slack：指の曲げが甘い、pitch：指先が奥や手前を向く、persp：近いほど大きく映る
  const messy = (k, o = {}, drop = .2) => {
    let good = 0, wrong = 0;
    for (let i = 0; i < 100; i++) {
      const c = makeCaster(), got = [], base = { tilt: rnd() * .9, slack: (rnd() + .5) * .5, persp: .15, left: rnd() > 0, noise: .008, ...o }; let t = 1000;
      for (const [s, sec, q = {}] of [...SP[k], ['open', .5]]) for (let j = 0; j < sec * 8; j++) {
        t += 125; if (rnd() + .5 < drop) continue;
        const w = { ...base, palm: q.palm, turn: rnd() * .5 + (q.turn || 0), pitch: rnd() * .7 + (q.turn ? o.down || 0 : 0) };
        got.push(...c.feed(readHand(hand(s, w), { ...V, side: 1 }).can, t).filter(e => e.type === 'cast').map(e => e.spell));
      }
      if (got[0] === k) good++; else if (got.length) wrong++;
    }
    return [good, wrong];
  };
  for (const k in SP) { const [n, w] = messy(k); ok(`くずれた手・2割見失っても出る：${k}`, n >= 90 && w <= 5, `出た ${n}/100 別の魔法 ${w}/100`); }
  for (const a of [.6, -.6, 1, -1]) { const [n, w] = messy('wind', { down: a }); ok(`下向きの指が前後へ${Math.round(a * 57)}度倒れていても風が出る`, n >= 85, `出た ${n}/100 別の魔法 ${w}/100`); }
  // ふつうの動きでは出ない
  { const v = full([['open', 1], ['fist', 1], ['open', 1], ['fist', 1], ['open', 1]]); ok('手を開いたり握ったりしただけでは出ない', v === '', v); }
  ok('手を開いたままでは出ない', full([['open', 6]]) === '');
  ok('カメラの判定：答えがあればそれに従う', isFrontCamera('user', 'environment', '') === false && isFrontCamera('environment', 'user', '') === true);
  ok('カメラの判定：答えがなければ名前で決める', isFrontCamera('user', '', 'Surface Camera Rear') === false && isFrontCamera('user', '', 'Surface Camera Front') === true && isFrontCamera('user', '', 'USB Camera') === true);

  // ----- 3. 待ち時間と回復 -----
  { const b = makeSpellBook(), r1 = b.tryCast('boom', 1000), r2 = b.tryCast('boom', 5900), r3 = b.tryCast('boom', 6000);
    ok('爆発は2ダメージ・待ち時間5秒', r1.ok && r1.damage === 2 && !r2.ok && Math.abs(r2.left - .1) < .01 && r3.ok);
    ok('待ち時間は魔法ごとに別', b.tryCast('wind', 6000).ok && b.tryCast('wind', 6000).ok === false && BATTLE.spells.wind.damage === 1); }
  { const b = makeSpellBook(), a = b.tryCast('water', 0, true), c = b.tryCast('water', 5000, true), d = b.tryCast('water', 29000, true), e = b.tryCast('water', 34000, true);
    ok('水：1ダメージ＋1回復', a.damage === 1 && a.heal === 1);
    ok('回復の待ち時間中は、ダメージだけ', c.ok && c.damage === 1 && c.heal === 0 && d.ok && d.heal === 0);
    ok('30秒たつと、また回復する', e.heal === 1); }
  { const b = makeSpellBook(); b.tryCast('water', 0, false); ok('体力が満タンなら、回復の待ち時間を使わない', b.tryCast('water', 5000, true).heal === 1); }

  // ----- 4. バリアとパリィ -----
  const up = (t = 10000) => { const b = makeBarrier(); b.update(true, true, t); return b; };
  { const b = makeBarrier(); b.update(false, true, 0); const x = b.on; b.update(true, false, 1); const y = b.on; b.update(true, true, 2); ok('ボタンと手のひらの両方がそろったときだけ出る', !x && !y && b.on); b.update(true, true, 600000); ok('出し続けても、時間では消えない', b.on); b.update(false, true, 600001); ok('ボタンを離すと消える', !b.on); }
  { const b = up(), r1 = b.strike(12000), h = b.hits, r2 = b.strike(17000);
    ok('1回目は赤くなり、2回目で壊れる', r1 === 'block' && h === 1 && r2 === 'break' && !b.on, [r1, h, r2]);
    b.update(true, true, 21900); const early = b.on; b.update(true, true, 22000); ok('壊れたら5秒は出せない', !early && b.on); }
  { const b = up(); b.strike(12000); b.update(true, true, 22100); const h = b.hits; ok('10秒受けなければ元に戻り、次は壊れない', h === 0 && b.strike(22200) === 'block' && b.on); }
  { const b = up(); b.strike(12000); b.update(false, true, 13000); b.update(true, true, 14000); ok('しまって出し直しても、赤い状態は残る', b.hits === 1); }
  { const b = up(); ok('0.5秒以内ならパリィ', b.strike(10500) === 'parry'); }
  { const b = up(); ok('0.5秒を過ぎたらふつうの防御', b.strike(10501) === 'block'); }
  { const b = up(); b.strike(12000); b.update(false, true, 14000); b.update(true, true, 16700); const r = b.strike(17000), h = b.hits, r2 = b.strike(22000); ok('パリィで蓄積が戻り、次の1回では壊れない', r === 'parry' && h === 0 && r2 === 'block' && b.on, [r, h, r2]); }
  { const b = up(); b.update(false, true, 12000); b.update(true, true, 12200); ok('連打で出し直しても、パリィにはならない', b.strike(12300) === 'block'); }
  { const b = makeBarrier(); ok('出していなければ防げない', b.strike(1) === 'none'); }

  // ----- 5. 体力 -----
  { const p = makePlayer(); let r; for (let i = 0; i < 3; i++) r = p.hurt(1000); ok('体力3。0になると5秒休み', p.max === 3 && r === 'down' && p.isDown(5900) && !p.isDown(6000)); ok('休んだあと全回復', !p.update(5900) && p.update(6000) && p.hp === 3); p.hurt(7000); ok('回復は上限まで', p.heal(1) === 1 && p.heal(1) === 0); }
  { const p = makePlayer(), r = p.hurt(0, 2), h = p.hp; ok('2ダメージで2減り、次の2ダメージで0（マイナスにはならない）', r === 'hurt' && h === 1 && p.hurt(1, 2) === 'down' && p.hp === 0); }

  // ----- 5b. ゴーグルの人が助ける：待つ・自動復活・鼓動・魂の割り当て -----
  { const p = makePlayer(); p.hurt(0, 3); ok('ゴーグルの人がいる間は、自動では復活しない', !p.update(6000, true) && !p.update(60000, true) && p.hp === 0);
    ok('ゴーグルの人がいなくなったら、そこから5秒で自動復活', !p.update(60100, false) && !p.update(65000, false) && p.update(65100, false) && p.hp === 3); }
  { const p = makePlayer(); ok('元気な人は助けの対象にならない', !p.revive()); p.hurt(0, 3); p.update(10, true); ok('助けられたら、すぐ全回復', p.revive() && p.hp === 3 && !p.update(20)); }
  { const h = makeHeartbeat(1000), C = BATTLE.rescue, T = C.periodSec * 1000, f = h.at(0); ok('包んだ直後の握りは数えない', h.squeeze(1050) === '' && h.count === 0);
    const a = h.squeeze(f + 100), b = h.squeeze(f + 400), c = h.squeeze(f + T / 2 + 60), d = h.squeeze(f + T - 200), e = h.done(), g = h.squeeze(f + 2 * T), i = h.done();
    ok('鼓動に合えば数え、同じ鼓動では1回だけ', a === 'ok' && b === '' && c === 'early' && d === 'ok' && !e && g === 'ok' && i, [a, b, c, d, e, g, i]); ok('遅すぎる握りは数えない', makeHeartbeat(0).squeeze(C.leadSec * 1000 + 400) === 'late'); }
  { const q = [], n = BATTLE.rescue.slots; for (let i = 0; i < 50; i++) joinSoul(q, 'id' + i, n); ok('50人倒れても、魂は3つにまとまる', q.length === n && q.reduce((a, x) => a + x.ids.length, 0) === 50 && Math.max(...q.map(x => x.ids.length)) === 17);
    q.forEach(x => { x.locked = true; }); ok('つかまれている魂には、あとから人を足さない', joinSoul(q, 'new', n) === null && joinSoul(q, 'id3', n).ids.includes('id3')); }
  ok('魂の番号は1〜99で、同じ端末なら同じ', ['abc123', 'zzzzzz', '000000'].every(i => { const a = soulTag(i), b = soulTag(i); return a.num >= 1 && a.num <= 99 && a.num === b.num && a.color === b.color; }));

  // ----- 5c. 倒れるたびに増える回数・練習・魂の場所・名前・知らせ・結果 -----
  ok('倒れるたびに、握る回数が1回ずつ増える', [1, 2, 3, 7].map(d => beatsFor(d)).join() === '3,4,5,9');
  { const h = makeHeartbeat(0, BATTLE, 5); for (let k = 0; k < 4; k++) h.squeeze(h.at(k)); const a = h.done(); h.squeeze(h.at(4)); ok('5回必要なら、4回では助からない', !a && h.done()); }
  { const p = makePlayer(); p.floor = 1; const r = [p.hurt(0, 2), p.hurt(1, 2), p.hurt(2, 2)]; ok('練習では、何度受けても倒れない', r.every(x => x === 'hurt') && p.hp === 1); }
  { const S = BATTLE.rescue.spot, D = Math.PI / 180, all = []; let near = 0;
    for (let i = 0; i < 400; i++) { const a = pickSoulSpot([]), b = pickSoulSpot([a]), c = pickSoulSpot([a, b]); all.push(a, b, c); if (Math.min(Math.abs(a.az - b.az), Math.abs(a.az - c.az), Math.abs(b.az - c.az)) < 25 * D) near++; }
    ok('魂の場所は決めた範囲の中', all.every(q => Math.abs(q.az) <= S.az[1] * D && q.dist >= S.dist[0] && q.dist <= S.dist[1] && q.y >= S.y[0] && q.y <= S.y[1]));
    ok('魂は右にも左にも出て、ほとんど重ならない', all.filter(q => q.az > 40 * D).length > 200 && all.filter(q => q.az < -40 * D).length > 200 && near < 12, near); }
  { const N = ['たろう', 'さくらんぼ太郎君だ', 'A', '😀😀😀😀', 'あ|い~う>え', '  ', '日本語'], back = N.map(t => { const c = cleanName(t), rev = Math.floor((Date.UTC(2028, 0, 1) - Date.UTC(2026, 0, 1)) / 60000), db = packName('abc123', c, rev); return [c, unpackName(db, 'abc123'), Object.keys(db).every(k => k.length === 10) && Object.values(db).every(d => Number.isSafeInteger(d.b) && d.n >= 0 && d.n <= 9999)]; });
    ok('名前を数字に直して、元に戻せる', back.every(([a, b, c]) => a === b && c), JSON.stringify(back)); ok('名前は8文字まで。区切りの記号は除く', back[1][0] === 'さくらんぼ太郎君' && back[4][0] === 'あいうえ' && back[5][0] === '');
    const db = { ...packName('abc123', 'さくらんぼ', 5), nam1abc123: { b: 4 * 2 ** 32, n: 5 } }; ok('書きかえの途中の名前は使わない', unpackName(db, 'abc123') === ''); }
  { const L = ['あいうえおかきく', 'さくらんぼ太郎君', 'たろう', 'じろう'], c = newsCode(37, 'ゴーグルの人だよ', L, 26), t = newsText(c); ok('助けた知らせは、欄の長さに収まる', c.length <= 26 && t.seq === '1' && t.text === 'ゴーグルの人だよが、あいうえおかきくほか3人を助けました！', c + t.text);
    ok('助けた知らせの文', newsText(newsCode(1, 'さくら', ['たろう'], 45)).text === 'さくらが、たろうを助けました！' && newsText(newsCode(1, 'さくら', ['たろう', 'じろう'], 45)).text === 'さくらが、たろうとじろうを助けました！'); }
  { const db = { aaaa000001: { b: 100, n: 5 }, aaaa000002: { b: 100, n: 9 }, aaaa000003: { b: 50, n: 99 }, soul000001: { b: 1000, n: 5 }, soul000002: { b: 10, n: 7 }, heal000001: { b: 1000, n: 2 }, heal000002: { b: 10, n: 4 }, clk0000001: { b: 100, n: 0 }, ...packName('000002', 'たろう', 3), ...packName('quest0', 'さくら', 3) }, R = buildResult(db, 100, 900);
    ok('結果：この回の人だけを、ダメージの多い順に並べる', R.rows.map(q => q.id).join() === '000002,000001' && R.rows[0].name === 'たろう' && R.total === 14, JSON.stringify(R)); ok('結果：前の回の、倒れた回数・助けた数は混ざらない', R.rows[0].downs === 0 && R.rows[1].downs === 2 && R.saved === 2 && R.healer === 'さくら'); }

  // ----- 6. ボス：体力・攻撃のダメージ・順番・間隔 -----
  const S = BOSS_SCENE, K = S.attacks, n = 300;
  ok('ボスの体力は人数×20', bossMaxHp(S, 1) === 20 && bossMaxHp(S, 7) === 140 && bossMaxHp(S, 30) === 600 && bossMaxHp(S, 0) === 20);
  ok('攻撃のダメージ', [K.slashH, K.slashV, K.thunder, K.beam, K.orb].map(a => a.damage).join() === '1,2,1,2,2');
  for (const id of ['momo', 'sontyou']) {
    const B = S.bosses[id], P = makeAttackPlan('1700000000000:1', B, K), Q = makeAttackPlan('1700000000000:1', B, K), seq = Array.from({ length: n }, (_, k) => P.at(k)), kinds = seq.map(a => a.type), gaps = seq.slice(1).map((a, i) => a.t - seq[i].t), mean = gaps.reduce((a, b) => a + b) / gaps.length;
    Q.find(200);   // 途中から参加した端末
    ok(`${id}：どの端末でも同じ順番と時刻`, seq.every((a, k) => a.type === Q.at(k).type && a.t === Q.at(k).t));
    ok(`${id}：ボス戦ごとに順番が変わる`, new Set(Array.from({ length: 20 }, (_, i) => { const R = makeAttackPlan(`${1700000000000 + i * 977}:1`, B, K); return Array.from({ length: 10 }, (_, k) => R.at(k).type).join(); })).size >= 15);
    ok(`${id}：全部の攻撃がかたよらずに出る`, B.attacks.every(a => kinds.filter(k => k === a).length > n / B.attacks.length * .7), B.attacks.map(a => kinds.filter(k => k === a).length));
    ok(`${id}：同じ攻撃は3回続かない`, !kinds.some((k, i) => i > 1 && k === kinds[i - 1] && k === kinds[i - 2]));
    ok(`${id}：前の攻撃が終わってから次が来る`, gaps.every((g, i) => g >= attackLen(K[kinds[i]]) + B.gap[0] - 1e-9 && g <= attackLen(K[kinds[i]]) + B.gap[1] + 1e-9));
    ok(`${id}：平均の間隔が前（5秒・6.2秒）より短い`, mean < 4, `平均 ${mean.toFixed(2)}秒 / 最短 ${Math.min(...gaps).toFixed(2)}秒`);
    ok(`${id}：時刻から今の攻撃が分かる`, P.find(B.first - .01) === -1 && P.find(B.first) === 0 && seq.slice(0, 50).every((a, k) => P.find(a.t + .01) === k));
  }
  return results;
}
"""


def run():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    m = re.search(r"// ▼▼▼ .*?\n(.*?)// ▲▲▲ 判定ここまで", html, re.S)
    boss = re.search(r"^const BOSS_SCENE = \{.*?^\};", html, re.S | re.M)
    assert m and boss, "index.html に「判定」の範囲か BOSS_SCENE がありません"
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.add_script_tag(content=m.group(1) + boss.group(0))
        res = page.evaluate(JS)
        b.close()
    return res


def test_magic():
    bad = [r for r in run() if not r[1]]
    assert not bad, bad


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    res = run()
    for name, good, info in res:
        print(("OK  " if good else "NG  ") + name + (f"  [{info}]" if info and not good or "/" in info else ""))
    ng = sum(not r[1] for r in res)
    print(f"\n{len(res) - ng}/{len(res)} 件 合格")
    sys.exit(1 if ng else 0)
