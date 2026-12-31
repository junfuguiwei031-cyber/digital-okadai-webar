// ===== 画面の見た目（game/ui/）=====
// 動かす。「動きを減らす」設定の人には、その場でふわっと出すだけにする
function uiMove(el, frames, opt) { if (!el || !el.animate) return null; return calmMotion ? (opt.show ? el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 200 }) : null) : el.animate(frames, { easing: 'ease-out', ...opt, show: undefined }); }
const UI = { spells: null, hp: -1, hpMax: 0, gaugeId: '', gaugeK: -1, banner: null, omen: '', whisper: '', board: '', tab: 'boom', on: false, stage: -1, lite: false, hands: {}, wide: {}, key: '' };
const uiFont = (px) => `800 ${px}px "Hiragino Mincho ProN", "Yu Mincho", YuMincho, "BIZ UDPMincho", "Noto Serif CJK JP", serif`;
const uiFontBody = (px) => `700 ${px}px "Hiragino Sans", "BIZ UDPGothic", "Noto Sans JP", "Noto Sans CJK JP", sans-serif`;
// 手の形の絵。1つの手は、重なる順の組（[線の道, 太さ] の集まり）でできている。太い墨の線の上に、少し細い肌の線を重ねて描く
const HAND_ART = {
  open: [[['M51 84V99', 24], ['M38 56L65 56L63 80L41 80Z', 14], ['M37 54L31 23', 10], ['M47 51L46 15', 10.5], ['M57 51L61 18', 10], ['M66 56L75 30', 9], ['M40 76L25 65L17 51', 11]]],
  thumb: [[['M42 74L22 92', 24], ['M40 52L62 52L60 78L42 78Z', 14]], [['M43 54L40 34L42 17', 13]], [['M46 50H70', 11]], [['M46 61H73', 11]], [['M46 72H71', 11]], [['M47 82H66', 10]]],
  fist: [[['M51 84V99', 25], ['M36 56L66 56L63 80L41 80Z', 16]], [['M32 45V60', 13]], [['M45 40V60', 13]], [['M58 41V60', 13]], [['M71 47V60', 12]], [['M31 72L42 75L59 69', 13]]],
  two: [[['M51 84V99', 24], ['M38 58L66 58L63 80L41 80Z', 15], ['M43 54L42 15', 11], ['M54 54L55 14', 11]], [['M66 52V62', 11]], [['M76 57V65', 10]], [['M34 70L45 74L64 68', 12]]],
  pinch: [[['M51 84V99', 24], ['M38 58L66 58L63 80L41 80Z', 15], ['M60 54L64 16', 10.5], ['M69 57L80 28', 9.5]], [['M36 47L37 60', 12]], [['M48 45L48 60', 12]], [['M29 80L25 66L41 62', 12]]],
};
const HAND_STEP = { thumb: ['thumb'], fist: ['fist'], enemy: ['open', 'ray'], self: ['open', 'back'], up: ['two'], down: ['two', 'flip'], pinch: ['pinch'] };
const HAND_MARK = { ray: ['M8 26L16 32M22 6L27 14M46 0V4M71 5L68 11M90 20L83 26', '#8a321c'], palm: ['M40 72Q44 61 57 60', '#a67f4a'], back: ['M31 22L30 18M46 14V10M61 17L62 13M75 29L77 25M38 57H40M48 55H50M58 56H60', '#1c1613'] };
function handSvg(step) {
  const [k, m] = HAND_STEP[step], mark = m === 'ray' ? ['ray', 'palm'] : m === 'back' ? ['back'] : [];
  const g = HAND_ART[k].map(q => q.map(([d, w]) => `<path d="${d}" stroke="#1c1613" stroke-width="${w + 6}"/>`).join('') + q.map(([d, w]) => `<path d="${d}" stroke="#f2c58f" stroke-width="${w}"${d.endsWith('Z') ? ' style="fill:#f2c58f"' : ''}/>`).join('')).join('');
  return `<svg viewBox="-2 -4 104 104" fill="none" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><g${m === 'flip' ? ' transform="rotate(180 50 50)"' : ''}>${g}${mark.map(n => `<path d="${HAND_MARK[n][0]}" stroke="${HAND_MARK[n][1]}" stroke-width="4"/>`).join('')}</g></svg>`;
}
// 同じ絵を、手のそばの案内（canvas）にも使う。1回だけ絵にして取っておく
function handImage(step) {
  if (UI.hands[step]) return UI.hands[step];
  const im = new Image(); im.src = 'data:image/svg+xml,' + encodeURIComponent(handSvg(step).replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160" ')); return UI.hands[step] = im;
}
function drawHandHint(ctx, step, x, y, size) {   // y：絵の下のはし
  const im = handImage(step); if (!im.complete || !im.naturalWidth) return;
  const px = Math.max(size / 2 + 8, Math.min(fx.width - size / 2 - 8, x)); ctx.fillStyle = '#f6e7c4'; ctx.strokeStyle = '#1c1613'; ctx.lineWidth = 3; ctx.beginPath(); ctx.rect(px - size / 2, y - size, size, size); ctx.fill(); ctx.stroke(); ctx.drawImage(im, px - size * 0.46, y - size * 0.96, size * 0.92, size * 0.92);
}
// 魔法の道具：火打石の炎・風鈴の短冊・つぼの水。待ち時間がたまるほど、炎がのび、短冊がおり、水が上がる
const SPELL_ART = {
  boom: ['爆発', `<g class="obj"><path d="M10 60l5-13 12-4 9 6 2 11z" fill="#9a8f80" stroke="#1c1613" stroke-width="2"/><path d="M36 60l3-12 12-3 6 15z" fill="#786d60" stroke="#1c1613" stroke-width="2"/><g class="lv"><path d="M32 4c2 13 17 17 16 32-1 10-8 15-16 15s-15-5-16-14c-1-9 6-12 8-20 4 3 5 6 5 9 4-6 5-13 3-22z" fill="#ff7a24"/><path d="M33 25c1 7 8 9 7 16-1 6-4 8-8 8s-8-3-8-8c0-6 6-8 9-16z" fill="#ffe08a"/></g></g>`],
  wind: ['風', `<g class="obj"><g class="sw"><path d="M32 2v12M32 32v8" stroke="#f6e7c4" stroke-width="2"/><path d="M13 32c0-13 8-20 19-20s19 7 19 20l-4 4H17z" fill="#bdf0df" stroke="#1c1613" stroke-width="2"/><path d="M16 27c8 4 24 4 32 0" fill="none" stroke="#2f6f60" stroke-width="4"/><circle cx="32" cy="37" r="3" fill="#e9b13c"/><g class="lv"><path d="M25 41h14v21H25z" fill="#5cf2b4"/><path d="M29 47h6M29 52h6M29 57h4" stroke="#173f38" stroke-width="2"/></g></g></g>`],
  water: ['水', `<g class="obj"><defs><clipPath id="potIn"><path d="M25 24h14c15 6 14 26 2 33H23C11 50 10 30 25 24z"/></clipPath></defs><path d="M23 12h18v8c18 6 19 33 2 41H21C4 53 5 26 23 20z" fill="#b9683d"/><path d="M17 7h30v7H17z" fill="#d98a58"/><path d="M25 24h14c15 6 14 26 2 33H23C11 50 10 30 25 24z" fill="#2c211c"/><g clip-path="url(#potIn)"><g class="lv"><path d="M4 31q7-4 14 0t14 0 14 0 14 0v40H4z" fill="#4db8f0"/><path d="M4 31q7-4 14 0t14 0 14 0 14 0" fill="none" stroke="#dff6ff" stroke-width="3"/></g></g></g>`],
};
const HEART_ART = '<path d="M16 28C5 20 2 15 2 10c0-8 10-10 14-3 4-7 14-5 14 3 0 5-3 10-14 18z" fill="none" stroke="#7d6f63" stroke-width="2"/><path class="h l" d="M16 28C5 20 2 15 2 10c0-8 10-10 14-3l-3 6 5 4-4 5z" fill="#ff5a3c"/><path class="h r" d="M16 28l-2-6 4-5-5-4 3-6c4-7 14-5 14 3 0 5-3 10-14 18z" fill="#ff5a3c"/><path class="all" d="M16 28C5 20 2 15 2 10c0-8 10-10 14-3 4-7 14-5 14 3 0 5-3 10-14 18z" fill="#ff5a3c"/><path class="all" d="M7 11q0-4 4-4" stroke="#ffd0b8" stroke-width="2.500" fill="none" stroke-linecap="round"/>';
// ボスの体力：桃Shadowは焼けた刀（減るほど冷える）、雷帝ロードビレッジは金の入った石板（減るほどひび割れる）。a・b：絵の中で体力0と満タンの場所
const GAUGE_ART = {
  momo: { a: 59, b: 297, back: '<path d="M3 8h50v11H3z" fill="#8a321c" stroke="#1c1613" stroke-width="3"/><path d="M8 8l8 11M16 8L8 19M22 8l8 11M30 8l-8 11M36 8l8 11M44 8l-8 11" stroke="#f6e7c4" stroke-width="1.6"/><path d="M53 3h6v21h-6z" fill="#e9b13c" stroke="#1c1613" stroke-width="2.4"/><path d="M60 7Q180 2 282 7 293 9 298 18 180 13 60 20z" fill="#4a423c" stroke="#1c1613" stroke-width="3" stroke-linejoin="round"/>',
    lit: '<path d="M60 7Q180 2 282 7 293 9 298 18 180 13 60 20z" fill="#ff5a2e"/><path d="M60 8.600Q180 3.600 282 8.600L290 11Q180 6.500 60 11.600z" fill="#ffd9a0"/>', ghost: '<path d="M60 7Q180 2 282 7 293 9 298 18 180 13 60 20z" fill="#fff"/>' },
  sontyou: { a: 4, b: 296, back: '<path d="M4 5l60-2 90 2 84-2 58 3v14l-70 3-92-2-80 3-50-3z" fill="#6f6a61" stroke="#1c1613" stroke-width="3" stroke-linejoin="round"/><path d="M34 4l6 8-5 11M92 4l-7 9 9 10M150 5l5 7-9 10M204 4l-6 9 8 9M258 4l5 9-6 9M40 12l20 3M198 13l-18 2" fill="none" stroke="#1c1613" stroke-width="2"/>',
    lit: '<path d="M4 5l60-2 90 2 84-2 58 3v14l-70 3-92-2-80 3-50-3z" fill="#e9b13c"/><path d="M14 9h272M14 17h272" stroke="#8a5a10" stroke-width="1.600"/><path d="M50 13h.1M100 13h.1M150 13h.1M200 13h.1M250 13h.1" stroke="#8a5a10" stroke-width="5" stroke-linecap="round"/>', ghost: '<path d="M4 5l60-2 90 2 84-2 58 3v14l-70 3-92-2-80 3-50-3z" fill="#fff"/>' },
};
const BAR_SVG = (x, cls) => `<svg viewBox="0 0 300 26" class="${cls}" aria-hidden="true">${x}</svg>`;

// ----- 最初の画面・許可の画面 -----
function leaveStart() {   // 撞木が大鐘を打って、最初の画面が上へ抜ける
  const s = ui.start; if (calmMotion) { s.style.display = 'none'; return; }
  s.classList.add('go'); setTimeout(() => { s.classList.remove('go'); if ($('perm').style.display !== 'none' || state.mode) s.style.display = 'none'; }, 780);
}
function renderPerm() {
  const mark = { granted: '<path d="M8 18l7 7 12-15"/>', denied: '<path d="M10 10l14 14M24 10L10 24"/>', error: '<path d="M17 8v11M17 25v.1"/>', asking: '<path d="M17 9v8l5 4"/>' };
  $('permRows').innerHTML = PERM_ITEMS.map(item => {
    const p = perm[item.key], bad = p.status === 'denied' || p.status === 'error';
    if (p.status === 'notneeded' && item.key === 'motion') return '';
    const label = { granted: '許可済み', denied: '拒否されています', error: '使えません', asking: '確認中…' }[p.status] || '';
    return `<div class="prow"><svg viewBox="0 0 34 34" fill="none" stroke="#1c1613" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="17" cy="17" r="15" stroke-width="3" fill="${p.status === 'granted' ? '#7fbf9f' : bad ? '#f0967a' : '#fffaf0'}"/>${mark[p.status] || ''}</svg>
      <div class="txt">${item.name}<small>${label ? `<b>${label}</b>` : ''}${item.why}</small></div>
      ${p.status === 'unknown' || p.status === 'error' ? `<button class="btn sub small" data-perm="${item.key}">${p.status === 'error' ? 'もう一度' : '許可する'}</button>` : ''}</div>${bad ? `<div class="help">${HELP[item.key][p.status]}${p.note ? '<br>（' + p.note.replace(/[&<>]/g, '') + '）' : ''}</div>` : ''}`;
  }).join('');
  $('permRows').querySelectorAll('button[data-perm]').forEach(b => b.addEventListener('click', () => askPerm(b.dataset.perm)));
  const ok = (k) => perm[k].status === 'granted' || perm[k].status === 'notneeded', keys = ['cam', 'motion'], allOk = keys.every(ok);
  // カメラなどの準備中に始めると、あとから映像が届いても使えない。終わるまで待つ（20秒たっても終わらなければ、そのまま始められるようにする）
  if (!keys.some(k => perm[k].status === 'asking')) permAskAt = 0;
  else if (!permAskAt) { permAskAt = performance.now(); setTimeout(renderPerm, 20100); }
  const waiting = permAskAt > 0 && performance.now() - permAskAt < 20000, go = $('btnPermGo');
  go.disabled = waiting; go.textContent = waiting ? '準備しています…' : allOk ? 'ゲームを始める' : 'このまま始める（一部の機能が使えません）';
  go.className = allOk || waiting ? 'btn' : 'btn sub';   // まだ許可していない間は「まとめて許可する」を主役にする
  $('btnPermAll').style.display = allOk ? 'none' : 'block';
  $('btnPermReload').style.display = keys.some(k => perm[k].status === 'denied') ? 'block' : 'none';
}

// ----- 上の案内。遊ぶ人に要ることだけを出し、確認用の情報はメニューの「くわしい情報」へ -----
function updateHud() {
  if (state.mode !== 'present') return;
  const lost = PARAM_AUDIENCE && !sync.connected ? (!PARAM_ROOM ? 'このQRには部屋の番号がないため、参加できません。発表者のQRをもう一度読み取ってください' : sync.why || '発表者を探しています…') : '';
  const wait = magicStep(pres.step) && state.stream ? (vis.status === 'loading' ? '手の認識を準備中…' : vis.status === 'error' ? '手の認識を使えません' : '') : '';
  const tell = lost || wait || (pres.step === ST.MAGIC ? '魔法の練習' : '');
  if (ui.nearest.textContent !== tell) { ui.nearest.textContent = tell; document.body.classList.toggle('tell', !!tell); }
  if (!$('menu').classList.contains('open')) return;
  ui.status.textContent = [PRES_STEPS[pres.step].name,
    PARAM_AUDIENCE ? (sync.connected ? `発表者と同期中（${sync.via || '接続'}）` : '発表者を探しています') + `　部屋 ${PARAM_ROOM || 'なし'}` : sync.status,
    boss.on ? `参加 ${Object.keys(boss.players).length}人　攻撃の中継：${boss.relayHits ? 'OK' : boss.relayHits === false ? '未設定' : '待機'}` : '',
    vis.status === 'loading' ? '手の認識を準備中…' : vis.status === 'error' ? '手の認識を使えません' : vis.enabled ? `人物 ${vis.persons.length}人` : '手の認識 待機中'].filter(Boolean).join('\n');
  ui.status2.textContent = (pres.dragLook ? '向きセンサーなし：ドラッグで見回せます' : `向き：${state.orient.source}`) + `${clock.off == null ? '' : `\n時計の補正 ${(clock.off / 1000).toFixed(2)}秒`}\n${APP_VERSION}`;
}
function setMenu(open) { $('menu').classList.toggle('open', open); $('btnMenu').setAttribute('aria-expanded', open); if (open) updateHud(); }
function renderSound() {
  const b = $('btnSound'), t = bgm.on ? '音を止める' : '音を出す'; b.setAttribute('aria-label', t);
  b.innerHTML = `<svg viewBox="0 0 24 24"><path d="M4 9h4l5-4v14l-5-4H4z"/>${bgm.on ? '<path d="M16 9q2 3 0 6M19 6q4 6 0 12"/>' : '<path d="M17 9l5 6M22 9l-5 6"/>'}</svg>${t}`;
}
function renderStandby() {
  const flat = state.mode === 'present' && !renderer.xr.isPresenting, show = flat && pres.step === ST.STANDBY, end = flat && pres.step === ST.FINALE;
  document.body.classList.toggle('play', flat); document.body.classList.toggle('aud', PARAM_AUDIENCE);
  if (UI.stage !== pres.step) {
    UI.stage = pres.step; document.body.dataset.stage = pres.step; setMenu(false);
    const go = ['魔法の練習へ', 'ボス戦へ', 'おしまいへ', 'はじめにもどる'][pres.step]; $('btnNext').textContent = go; $('btnNextM').lastElementChild.textContent = go; $('btnPrev').disabled = pres.step === ST.STANDBY; $('btnPrev').style.opacity = pres.step === ST.STANDBY ? 0.45 : '';
  }
  $('btnAlign').style.display = PARAM_AUDIENCE && flat && pres.step !== ST.STANDBY ? 'block' : 'none';
  for (const [id, on] of [['standby', show], ['end', end]]) {   // のれんのように、上から下りてくる
    const e = $(id), was = e.style.display === 'block'; e.style.display = on ? 'block' : 'none';
    if (on && !was) uiMove(e, [{ translate: '0 -40px', opacity: 0 }, { translate: '0 5px', opacity: 1, offset: 0.7 }, { translate: '0 0' }], { duration: 320, show: true });
  }
  $('faceText').textContent = pres.faceBtn ? '正面に合わせました。このままお待ちください' : PARAM_AUDIENCE ? 'スマホを前のモニターに向けて、「正面に合わせる」を押してください' : 'ボスを出したい方へ画面を向けて、「正面に合わせる」を押してください';
  $('btnFace').textContent = pres.faceBtn ? 'もう一度合わせる' : '正面に合わせる';
  $('bgmRow').style.display = PARAM_AUDIENCE ? 'none' : 'block';
  $('bgmName').textContent = ['momo', 'sontyou'].map((k, i) => `${['桃Shadow', '雷帝ロードビレッジ'][i]}の曲：${bgm.songs[k] && bgm.songs[k].buf ? bgm.songs[k].name : 'なし（音なしで進みます）'}`).join('\n') + `\n曲のタイミング：${audioTrim.sec > 0 ? '+' : ''}${audioTrim.sec.toFixed(2)}秒`;
  $('endNote').textContent = PARAM_AUDIENCE ? '遊んでくれてありがとう！' : '入れてもらった名前は、ここで消します。もう一度遊ぶときは、はじめの画面にもどってください';
}

// ----- 戦いの間の、下の道具 -----
function buildBattleUi() {
  const names = Object.keys(BATTLE.spells), box = $('spells');
  box.innerHTML = names.map(k => `<button type="button" class="spell ${k}" data-k="${k}"><svg viewBox="0 0 64 64" aria-hidden="true">${SPELL_ART[k][1]}</svg><span class="cnt"></span><small>${SPELL_ART[k][0]}${BATTLE.spells[k].heal ? '<i></i>' : ''}</small></button>`).join('');
  UI.spells = names.map(k => { const b = box.querySelector(`[data-k=${k}]`); b.setAttribute('aria-label', `${BATTLE.spells[k].name}の出し方を見る`); b.addEventListener('click', () => { battle.guideOpen = !(battle.guideOpen && UI.tab === k); renderGuide(k); }); return { k, b, lv: b.querySelector('.lv'), cnt: b.querySelector('.cnt'), heal: b.querySelector('i'), was: 0, key: '' }; });
  const tacks = Array.from({ length: 20 }, (_, i) => `<circle cx="${(50 + 43 * Math.cos(i * Math.PI / 10)).toFixed(1)}" cy="${(50 + 43 * Math.sin(i * Math.PI / 10)).toFixed(1)}" r="2.500"/>`).join('');
  $('btnBarrier').querySelector('.skin').innerHTML = `<circle cx="50" cy="50" r="49" fill="#1c1613"/><circle cx="50" cy="50" r="46" fill="#8a321c"/><circle class="face" cx="50" cy="50" r="39" fill="#f6e7c4" stroke="#1c1613" stroke-width="2"/><g fill="#e9b13c">${tacks}</g>
    <g class="palm" transform="translate(31 12) scale(.38)">${handSvg('enemy').replace(/^<svg[^>]*>|<\/svg>$/g, '').replace('<g>', '<g fill="none" stroke-linecap="round" stroke-linejoin="round">')}</g>
    <path class="hex" d="M50 13l32 18.500v37L50 87 18 68.500v-37z" fill="none" stroke="#1590b0" stroke-width="4"/><path class="burn" d="M13 38l11 7-4 9M87 31l-10 8 5 9M36 14l6 9" fill="none" stroke="#8a321c" stroke-width="3.500"/><path class="rip" d="M48 12l-5 17 10 10-9 13 12 11-6 24M44 52l-19 5M53 39l22-9M56 63l17 9" fill="none" stroke="#1c1613" stroke-width="4" stroke-linejoin="round"/>`;
  $('spellGuide').firstElementChild.innerHTML = [...names.map(k => [k, SPELL_ART[k][0]]), ['barrier', 'バリア']].map(([k, t]) => `<button type="button" data-t="${k}">${t}</button>`).join('');
  $('spellGuide').firstElementChild.addEventListener('click', (e) => { if (e.target.dataset.t) renderGuide(e.target.dataset.t); });
  renderGuide(UI.tab);
}
function renderGuide(tab) {
  UI.tab = tab; const [tabs, box] = $('spellGuide').children, S = BATTLE.spells[tab];
  for (const b of tabs.children) b.setAttribute('aria-pressed', b.dataset.t === tab);
  box.className = S ? 'steps' : 'steps two';
  box.innerHTML = S ? S.steps.map((s, i) => `<div>${handSvg(s)}${i + 1}. ${S.hints[i].replace('！', '')}</div>`).join('') : `<div><svg viewBox="0 0 100 100" aria-hidden="true">${$('btnBarrier').querySelector('.skin').innerHTML}</svg>1. 左下の太鼓を押し続ける</div><div>${handSvg('enemy')}2. 手のひらを相手へ</div>`;
}
function setGauge(id, k, how = '') {   // how：draw＝登場で抜き放つ
  const g = $('gauge'), A = GAUGE_ART[id]; if (!A) { if (UI.gaugeId) { UI.gaugeId = ''; g.className = ''; } return; }
  if (UI.gaugeId !== id) {
    UI.gaugeId = id; UI.gaugeK = -1; const B = BOSS_SCENE.bosses[id]; g.className = 'on'; g.querySelector('b').textContent = B.name; g.querySelector('span').textContent = B.label;
    g.querySelector('.bar').innerHTML = BAR_SVG(A.back, '') + BAR_SVG(A.ghost, 'ghost') + BAR_SVG(A.lit, 'lit');
    for (const e of g.querySelectorAll('.ghost, .lit')) e.style.clipPath = `inset(0 ${100 - A.a / 3}% 0 0)`;
    g.getBoundingClientRect(); uiMove(g, [{ translate: '-24px 0', opacity: 0 }, { translate: '0 0', opacity: 1 }], { duration: 240, show: true });
  }
  if (Math.abs(k - UI.gaugeK) < 0.002) return;
  const hit = UI.gaugeK >= 0 && k < UI.gaugeK; UI.gaugeK = k; g.classList.toggle('draw', how === 'draw');
  const cut = `inset(0 ${(100 - (A.a + (A.b - A.a) * k) / 3).toFixed(2)}% 0 0)`; for (const e of g.querySelectorAll('.ghost, .lit')) e.style.clipPath = cut;
  if (hit && !UI.lite) uiMove(g.querySelector('.bar'), [{ transform: 'none' }, { transform: 'translate(5px, 2px) rotate(.5deg)' }, { transform: 'translate(-3px, -1px)' }, { transform: 'none' }], { duration: 200 });
}
// 画面の部品を、状態に合わせる（変わったときだけ書きかえる）
function updateBattleUi() {
  const now = performance.now(), flat = state.mode === 'present' && !renderer.xr.isPresenting, on = flat && magicStep(pres.step) && !!state.stream, me = battle.me, B = me.barrier, left = B.left(now), ph = boss.on ? bossPhase() : null;
  if (!UI.spells) buildBattleUi();
  if (!UI.lite && fireLow() && now - pres.startedAt * 1000 > 6000) { UI.lite = true; document.body.classList.add('lite'); }
  const reading = battle.guideOpen && !battle.hands.some(h => h.mine && now - h.lastSeen < 1500);   // 手を映している間は、説明をしまって手を見やすくする
  if (!on && battle.pressed) battle.pressed = false;
  const phase = ph ? ph.id : ''; if (document.body.dataset.phase !== phase) document.body.dataset.phase = phase;
  if (on !== UI.on) {
    UI.on = on; $('battle').style.display = on ? 'flex' : 'none'; $('btnCam').style.display = on && !PARAM_AUDIENCE ? 'block' : 'none';
    if (on) [$('btnBarrier'), $('tray')].forEach((e, i) => uiMove(e, [{ translate: '0 120%' }, { translate: '0 -6px', offset: 0.75 }, { translate: '0 0' }], { duration: 360, delay: i * 70, fill: 'backwards' }));
  }
  if (on) {
    const P = me.player, off = P.hp <= 0;
    for (const q of UI.spells) {
      const S = BATTLE.spells[q.k], l = me.book.left(q.k, now), hl = q.heal ? Math.ceil(me.book.healLeft(now)) : 0, key = `${Math.ceil(l * 4)}|${hl}`; if (key === q.key) continue; q.key = key;
      const p = 1 - l / S.coolSec; q.lv.style.transform = q.k === 'boom' ? `scale(${(0.12 + 0.88 * p).toFixed(3)})` : q.k === 'wind' ? `scaleY(${(0.05 + 0.95 * p).toFixed(3)})` : `translateY(${((1 - p) * 29).toFixed(1)}px)`;
      q.b.classList.toggle('cool', l > 0); q.cnt.textContent = l > 0 ? Math.ceil(l) : ''; if (q.heal) { q.heal.textContent = hl ? ` 回復${hl}` : ' 回復OK'; q.heal.className = hl ? 'w' : ''; }
      if (q.was > 0 && l <= 0) uiReady(q); q.was = l;
    }
    if (P.hp !== UI.hp || P.max !== UI.hpMax) {
      const h = $('hearts'), up = UI.hp >= 0 && P.hp > UI.hp; if (P.max !== UI.hpMax) h.innerHTML = Array.from({ length: P.max }, () => `<svg viewBox="0 0 32 30">${HEART_ART}</svg>`).join('');
      [...h.children].forEach((e, i) => { const lost = i >= P.hp; if (!lost && e.classList.contains('off')) uiMove(e, [{ transform: 'scale(.3)' }, { transform: 'scale(1.35)' }, { transform: 'scale(1)' }], { duration: 340, delay: i * 60 }); e.classList.toggle('off', lost); });
      if (!up && UI.hpMax === P.max) uiMove(h, [{ transform: 'none' }, { transform: 'translate(-6px, 2px)' }, { transform: 'translate(5px, -2px)' }, { transform: 'none' }], { duration: 240 });
      UI.hp = P.hp; UI.hpMax = P.max; h.setAttribute('aria-label', `体力 ${P.hp}/${P.max}`); $('tray').classList.toggle('down', off);
    }
    const look = left > 0 ? 'broken' : B.on ? (B.hits ? 'on red' : 'on') : B.hits ? 'red' : battle.pressed ? 'hold' : '', key = `${look}|${Math.ceil(left)}|${battle.pressed}`;
    if (key !== battle.ui) {
      const b = $('btnBarrier'), was = b.className; battle.ui = key; b.className = look + (battle.pressed && look === 'red' ? ' hold' : '');
      b.lastElementChild.innerHTML = left > 0 ? `<b>${Math.ceil(left)}</b>割れた` : B.on ? '防御中' : battle.pressed ? '手のひらを<br>相手へ' : '押して<br>バリア';
      if (look.startsWith('on') && !was.startsWith('on')) uiMove(b.firstElementChild, [{ transform: 'scale(.86)' }, { transform: 'scale(1.07)' }, { transform: 'scale(.93)' }], { duration: 260 });
      if (was === 'broken' && look !== 'broken') uiMove(b, [{ transform: 'scale(.9)' }, { transform: 'scale(1.1)' }, { transform: 'none' }], { duration: 300 });
      if (look === 'broken' && was !== 'broken') uiMove(b, [{ transform: 'none' }, { transform: 'translate(-7px, 4px) rotate(-4deg)' }, { transform: 'translate(6px, -2px) rotate(3deg)' }, { transform: 'none' }], { duration: 300 });
    }
  }
  const G = `${on && reading}|${battle.guideOpen}`; if (G !== UI.key) { UI.key = G; $('spellGuide').style.display = on && reading ? 'block' : 'none'; $('btnGuide').setAttribute('aria-expanded', !!battle.guideOpen); }
  updateBossUi(flat ? ph : null, now);
}
function uiReady(q) {   // 使えるようになった瞬間：炎がはね、風鈴がゆれ、水面がおどる
  if (UI.lite) return;
  if (q.k === 'wind') uiMove(q.b.querySelector('.sw'), [0, 16, -12, 7, -4, 0].map(a => ({ transform: `rotate(${a}deg)` })), { duration: 900 });
  else uiMove(q.b.querySelector('svg'), q.k === 'boom' ? [{ transform: 'none' }, { transform: 'translateY(-7px) scale(1.06, 1.18)' }, { transform: 'none' }] : [{ transform: 'none' }, { transform: 'scale(1.12, .9)' }, { transform: 'scale(.95, 1.08)' }, { transform: 'none' }], { duration: 380 });
}

// ----- ボスの体力・名前・見せ場 -----
function updateBossUi(ph, now) {
  const t = ph ? bossTime() : 0, id = ph && ph.boss, fight = ph && ph.id === 'fight';
  setGauge(fight || (ph && ph.id === 'in' && id === 'momo' && t > 3.8) ? id : '', fight ? clamp01(boss.hp) : 1, fight ? '' : 'draw');
  const say = ph && ph.id === 'in' ? (id === 'momo' ? (t > 0.5 && t < 2.6 ? 'ボスが来る……！' : '') : t > 1.2 && t < 5 ? '……まだ、終わっていない' : '') : '';
  if (say !== UI.whisper) {
    const w = $('whisper'); UI.whisper = say; if (say) { w.textContent = say; w.style.display = 'block'; w.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 500 }); }
    else if (w.style.display === 'block') { const a = w.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 300 }); a.onfinish = () => { if (!UI.whisper) w.style.display = 'none'; }; }
  }
  // 大鐘が下りてくる（光を集める間）→ 目覚めの瞬間に一打
  const omen = ph && id === 'sontyou' && ph.id === 'in' && t > 9.6 ? 'come' : fight && id === 'sontyou' && t < 2.2 && UI.omen !== 'done' ? 'hit' : fight && UI.omen === 'hit' ? 'done' : fight ? UI.omen : '';
  if (omen !== UI.omen) { UI.omen = omen; if (omen === 'come') omenCome(t); else if (omen === 'hit') omenHit(); else if (!omen) { document.body.classList.remove('naming'); $('omen').style.display = $('lordName').style.display = 'none'; } }
  const b = ph ? boss.banner : null, live = b && now - b.at < b.ms && !(ph.id === 'win' && game.result && t > 4) ? b : null;
  if (live !== UI.banner) { UI.banner = live; renderBanner(live, ph); }
  // 大鐘と名前が出ている間は、知らせを待たせる（消さずに、あとで出す）。横向きのスマホでは、ほかの大きな文字の間も待たせる
  const busy = omen === 'come' || omen === 'hit' || document.body.classList.contains('naming') || (innerHeight <= 480 && (say || live));
  if (innerHeight <= 480 && ph && ph.id === 'win') $('news').style.display = 'none';   // 助けた人数は結果の表に出る
  if (busy && $('news').style.display === 'block') { $('news').style.visibility = 'hidden'; game.newsAt = now; } else if ($('news').style.visibility) $('news').style.visibility = '';
}
function renderBanner(b, ph) {
  const e = $('banner'), lord = b && ph.id === 'fight' && ph.boss === 'sontyou';   // 村長の名前は、大鐘の見せ場で出す
  if (!b || lord) { if (e.style.display === 'block') { const a = e.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 160 }); a.onfinish = () => { if (!UI.banner || lord) e.style.display = 'none'; }; } return; }
  e.className = (ph.id === 'win' ? 'win gold' : ph.boss === 'sontyou' ? 'gold' : '') + (b.text.length > 8 ? ' long' : ''); e.firstElementChild.textContent = b.text; e.lastElementChild.textContent = b.sub || ''; e.style.display = 'block'; e.getAnimations().forEach(a => a.cancel());
  uiMove(e, [{ transform: 'scale(1.5)', opacity: 0 }, { transform: 'scale(.97)', opacity: 1, offset: 0.6 }, { transform: 'none' }], { duration: 240, easing: 'cubic-bezier(.5, 0, .8, .5)', show: true });
}
function omenCome(t) {
  const o = $('omen'), [, bell, log] = o.children, ms = Math.max(200, (bossIntroSec('sontyou') - t) * 1000); o.style.display = 'block'; for (const e of [o, bell, log]) e.getAnimations().forEach(a => a.cancel());
  if (calmMotion) { log.style.visibility = 'hidden'; uiMove(o, null, { show: true }); return; }
  log.style.visibility = 'visible';
  bell.animate([{ transform: 'translateY(-60%)' }, { transform: 'none' }], { duration: ms * 0.75, easing: 'cubic-bezier(.2, .6, .3, 1)', fill: 'backwards' });
  log.animate([{ transform: 'translateX(130%)' }, { transform: 'translateX(130%)', offset: 0.45 }, { transform: 'translateX(48%)', offset: 0.72 }, { transform: 'translateX(66%)', offset: 0.93, easing: 'cubic-bezier(.6, 0, 1, .6)' }, { transform: 'none' }], { duration: ms, fill: 'both' });
}
function omenHit() {
  const o = $('omen'), [rings, bell, log] = o.children, n = $('lordName'), name = BOSS_SCENE.bosses.sontyou.name, cut = name.indexOf('-') + 1 || name.length, parts = [name.slice(0, cut), name.slice(cut)].filter(Boolean), em = (s) => [...s].reduce((a, c) => a + (c < '\u0100' ? 0.62 : 1), 0);   // 「-」があれば、たて書きではそこで行を分ける
  o.style.display = 'block'; n.style.display = 'block'; for (const e of [o, bell, log, n]) e.getAnimations().forEach(a => a.cancel());
  n.style.setProperty('--len', Math.max(4, em(name)) + 0.2); n.style.setProperty('--col', Math.max(4, em(parts[0]), parts[1] ? em(parts[1]) + 1.4 : 0) + 0.68); n.innerHTML = parts.map(s => `<div>${[...s].map(c => `<i>${c}</i>`).join('')}</div>`).join('');
  const end = n.animate([{ opacity: 1 }, { opacity: 1, offset: 0.9 }, { opacity: 0 }], { duration: 2600, fill: 'forwards' }); document.body.classList.add('naming'); end.onfinish = () => { n.style.display = 'none'; document.body.classList.remove('naming'); };
  const gone = () => { o.style.display = 'none'; };
  if (calmMotion) { o.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 900, fill: 'forwards' }).onfinish = gone; return; }
  log.style.visibility = 'visible'; log.animate([{ transform: 'none' }, { transform: 'translateX(130%)' }], { duration: 620, easing: 'ease-out', fill: 'forwards' });
  bell.animate([0, 7, -5.5, 4, -3, 0].map(a => ({ transform: `rotate(${a}deg)` })), { duration: 1500, easing: 'ease-in-out' });
  bell.animate([{ translate: '0 0' }, { translate: '0 -60%' }], { duration: 480, delay: 1450, easing: 'ease-in', fill: 'forwards' }).onfinish = gone;
  [...rings.children].forEach((r, i) => { if (UI.lite && i) return; r.animate([{ transform: 'scale(.12)', opacity: 0.95 }, { transform: 'scale(1.9)', opacity: 0 }], { duration: 1300, delay: i * 210, easing: 'cubic-bezier(.1, .6, .4, 1)' }); });
  [...n.querySelectorAll('i')].forEach((c, i) => c.animate([{ transform: 'scale(2.1)', opacity: 0 }, { transform: 'scale(.94)', opacity: 1, offset: 0.7 }, { transform: 'none' }], { duration: 230, delay: 90 + i * 34, easing: 'cubic-bezier(.5, 0, .8, .5)', fill: 'backwards' }));
  // 鐘のふるえが、近い部品から順に伝わる
  for (const e of [$('gauge'), $('btnMenu'), $('tray'), $('btnBarrier')]) { const r = e.getBoundingClientRect(), d = Math.hypot(r.x + r.width / 2 - innerWidth / 2, r.y) / 1.5; e.animate([0, 6, -5, 4, -3, 2, -1, 0].map((v, i) => ({ translate: `${v}px ${i % 2 ? v / 2 : 0}px` })), { duration: 760, delay: d }); }
}

// ----- canvas に描くもの：手や攻撃の場所に合わせて動く文字だけ -----
function drawGuardCue(ctx, left, label) {
  if (left > 1.5 || left < -0.25 || renderer.xr.isPresenting) return;
  const W = fx.width, H = fx.height, p = aimPoint(null), R = Math.min(W, H) * 0.16, soon = left < BATTLE.barrier.parrySec && !myGuard(), a = Math.min(1, (1.5 - left) * 4), fs = Math.max(17, Math.min(28, W * 0.034)) * (soon ? 1.35 : 1.05), k = 1 + clamp01(left / 1.5) * 1.6;
  ctx.save(); ctx.globalAlpha = a; const ring = (r, w) => { ctx.lineWidth = w; ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, 7); ctx.stroke(); };
  ctx.strokeStyle = '#1c1613'; ring(R, soon ? 13 : 9); ring(R * k, soon ? 13 : 9); ctx.strokeStyle = soon ? '#ffd24a' : '#ff7a55'; ring(R, soon ? 8 : 4.5); ring(R * k, soon ? 8 : 4.5);
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round'; ctx.font = uiFont(fs); ctx.lineWidth = fs * 0.28; ctx.strokeStyle = '#1c1613'; ctx.fillStyle = soon ? '#ffd24a' : '#f6e7c4';
  const s = soon ? '今バリアでパリィ！' : label, w = (UI.wide[s] = UI.wide[s] || ctx.measureText(s).width / fs) * fs / 2 + 10, x = Math.max(w, Math.min(W - w, p.x)), y = Math.max(104, p.y - R * 1.35); ctx.strokeText(s, x, y); ctx.fillText(s, x, y); ctx.restore();
}
function drawBossHud(ctx) { const A = boss.atk; if (A && !A.state && bossPhase().id === 'fight') drawGuardCue(ctx, A.S.release + A.S.fly - A.a, `${A.S.name}が来る！`); }
function drawBattleHud(ctx) {
  const now = performance.now(), P = battle.me.player; if (P.hp > 0) return;
  if (waitsForRescue(now)) { drawSoulWait(ctx, now); return; }
  if (fx.height < 480 && fire.texts.some(t => t.color === '#ffd0c0')) return;   // 横向きは場所がせまいので、「力を使いはたした」が消えてから出す
  const s = `休んで回復中… あと${Math.max(1, Math.ceil((P.downUntil - now) / 1000))}秒`, fs = Math.max(20, Math.min(32, fx.width * 0.05)); ctx.save(); ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round'; ctx.font = uiFont(fs); ctx.lineWidth = fs * 0.28; ctx.strokeStyle = '#1c1613'; ctx.fillStyle = '#f6e7c4'; ctx.strokeText(s, fx.width / 2, fx.height * (fx.height < 480 ? 0.44 : 0.58)); ctx.fillText(s, fx.width / 2, fx.height * (fx.height < 480 ? 0.44 : 0.58)); ctx.restore();
}
function drawTexts(ctx) {   // 「くらった！」「防いだ！」など：判子のように、大きい所から押しこまれて出る
  const now = performance.now();
  fire.texts = fire.texts.filter(t => now - t.at < 1300);
  ctx.save(); ctx.textAlign = 'center'; ctx.lineJoin = 'round'; ctx.strokeStyle = '#1c1613';
  const hurt = fire.texts.filter(t => t.color === '#ffd0c0').pop();   // 自分がくらった文字は、重ならないよう新しい1つだけ
  for (const t of fire.texts) {
    if (t.color === '#ffd0c0' && t !== hurt) continue;
    const k = (now - t.at) / 1300, q = Math.min(1, k * 9), fs = Math.max(24, Math.min(50, fx.width * 0.054)) * t.big * (calmMotion ? 1 : 1 + 0.55 * (1 - q) * (1 - q));
    ctx.globalAlpha = Math.min(1, q * 1.5, (1 - k) * 2.5); if (!t.wide) { ctx.font = uiFont(50); t.wide = ctx.measureText(t.text).width / 50; } ctx.font = uiFont(fs); const w = t.wide * fs / 2 + 12, x = Math.max(w, Math.min(fx.width - w, t.x)), y = Math.max(118, t.y - (calmMotion ? 0 : k * 26));
    ctx.lineWidth = fs * 0.26; ctx.fillStyle = t.color; ctx.strokeText(t.text, x, y); ctx.fillText(t.text, x, y);
  }
  ctx.restore();
}

// ----- 知らせと結果 -----
function showNews(text) { const e = $('news'); e.textContent = text; e.style.display = 'block'; game.newsAt = performance.now(); uiMove(e, [{ translate: '0 -30px', opacity: 0 }, { translate: '0 0', opacity: 1 }], { duration: 220, show: true }); }
function nameNote() { $('nameNote').textContent = game.name ? `「${game.name}」で参加します` : '結果の発表で、みんなの画面に出ます。本名でなくてかまいません'; $('btnName').textContent = game.name ? '変える' : '決定'; }
function showMsg(text, ms = 3000) {
  const was = ui.msg.style.display === 'block'; ui.msg.textContent = text; ui.msg.style.display = 'block';
  if (!was) uiMove(ui.msg, [{ translate: '0 -24px', opacity: 0 }, { translate: '0 0', opacity: 1 }], { duration: 200, show: true });
  clearTimeout(showMsg._t); if (ms > 0) showMsg._t = setTimeout(() => ui.msg.style.display = 'none', ms);
}
function showBoard(show) {   // 結果：下の順位から1行ずつ打ち出し、1位で判を押す
  const e = $('board'), R = game.result, key = show ? `${boss.id}|${R.rows.length}` : ''; if (key === UI.board) return; UI.board = key; e.style.display = show ? 'block' : 'none'; if (!show) return;
  const esc = (s) => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]), top = R.rows.slice(0, 8), mine = R.rows.find(q => q.id === rescue.me); if (mine && !top.includes(mine)) top.push(mine);
  e.innerHTML = `<header><b>結果発表</b><span>参加 ${R.rows.length}人　みんなのダメージ ${R.total}</span></header>${top.length ? '<div class="hd"><span>順位</span><span></span><span class="r">ダメージ</span><span class="r">倒れた</span></div>' : ''}${top.map(q => `<div class="rw${q.id === rescue.me ? ' me' : ''}"><span class="rk${q.rank <= 3 ? ` top k${q.rank}` : ''}">${q.rank <= 3 ? q.rank : q.rank + '位'}</span><span class="nmx">${esc(q.name || nameOf(q.id))}${q.id === rescue.me ? '（あなた）' : ''}</span><span class="r d">${+q.damage}</span><span class="r">${+q.downs}回</span></div>`).join('') || '<div class="rw"><span></span><span>記録がありません</span></div>'}<footer><span>${R.saved ? `${esc(R.healer || 'ゴーグルの人')}が、のべ${+R.saved}人を助けました` : 'ゴーグルの人に助けられた人はいませんでした'}</span><button class="btn sub small" type="button">閉じる</button></footer>`;
  e.style.setProperty('--n', Math.max(1, top.length)); e.scrollTop = 0; uiMove(e, [{ translate: '0 -40px', opacity: 0 }, { translate: '0 0', opacity: 1 }], { duration: 260, show: true });
  const rows = [...e.querySelectorAll('.rw')], n = rows.length;
  rows.forEach((r, i) => { const at = 260 + (n - 1 - i) * 130 + (i ? 0 : 220); uiMove(r, [{ transform: 'translateX(-24px)', opacity: 0 }, { transform: 'none', opacity: 1 }], { duration: 190, delay: at, fill: 'backwards' }); if (!i) uiMove(r.querySelector('.top'), [{ transform: 'scale(3)', opacity: 0 }, { transform: 'scale(.9)', opacity: 1, offset: 0.7 }, { transform: 'none' }], { duration: 300, delay: at + 170, fill: 'backwards' }); });
}
{
  const b = $('btnBarrier'), press = (v) => { battle.pressed = v; };
  b.addEventListener('pointerdown', (e) => { e.preventDefault(); try { b.setPointerCapture(e.pointerId); } catch (x) { /* 無視 */ } press(true); });
  for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) b.addEventListener(n, () => press(false));
  b.addEventListener('contextmenu', (e) => e.preventDefault());   // 長押しのメニューを出さない
  b.addEventListener('keydown', (e) => { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); press(true); } }); b.addEventListener('keyup', () => press(false)); b.addEventListener('blur', () => press(false));
  window.addEventListener('blur', () => press(false));
  window.addEventListener('keydown', (e) => { if ((e.key === 'g' || e.key === 'G') && state.mode === 'present' && magicStep(pres.step)) press(true); });   // Surfaceで代表者が離れて立つとき、発表者が G キーを押し続ける
  window.addEventListener('keyup', (e) => { if (e.key === 'g' || e.key === 'G') press(false); });
  $('btnGuide').addEventListener('click', () => { battle.guideOpen = !battle.guideOpen; });
  $('btnMenu').addEventListener('click', () => setMenu(!$('menu').classList.contains('open'))); $('btnNextM').addEventListener('click', nextStep);
  $('menu').addEventListener('click', (e) => { if (e.target.closest('.mi')) setMenu(false); });   // 選んだら、しまう
  window.addEventListener('pointerdown', (e) => { if (!e.target.closest('#menu, #btnMenu')) setMenu(false); });
  $('board').addEventListener('click', () => { game.closed = true; });
  // Tabキーで選んだボタンは、EnterとSpaceで押せるようにする。マウスや指で押したあとは、今までどおり「次へ」のキーとして働く
  let tab = false; window.addEventListener('pointerdown', () => { tab = false; }, true);
  document.addEventListener('keydown', (e) => { if (e.key === 'Tab') tab = true; else if (e.key === 'Escape') { setMenu(false); $('qrBox').style.display = 'none'; } else if (tab && (e.key === 'Enter' || e.key === ' ') && e.target.closest('button, summary')) e.stopPropagation(); });
  renderSound();
}
