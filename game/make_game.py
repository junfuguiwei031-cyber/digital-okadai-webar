"""index.html から、ゲーム（名前の入力 → 魔法の練習 → ボス戦と結果）だけを切り取って game/index.html を作る。

使い方：python game/make_game.py
本体のゲームの部分を直したら、これをもう一度動かす。game/index.html は手で直さない（作り直すと消える）。

しくみ：①ゲームに合わせて書きかえる関数を差し替える ②どこからも使われなくなった関数・設定・画面の部品を取り除く。
本体が変わって目印が見つからないときは、間違ったものを作らずに止まる。
"""
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
SRC, OUT = HERE.parent / 'index.html', HERE / 'index.html'


def split_top(js):
    """いちばん外側の文ごとに分ける。字下げのない行を、文の始まりとみなす（すぐ上のコメントは、その文に付ける）"""
    out, cur, note, tick = [], [], [], False
    for line in js.split('\n'):
        starts = not tick and re.match(r"[A-Za-z_$\[(/{]", line)
        if starts:
            if cur:
                out.append(('\n'.join(note), '\n'.join(cur)))
                cur, note = [], []
            if line.startswith('//'):
                note.append(line)
                continue
            cur = [line]
        elif cur:
            cur.append(line)
        else:
            note.append(line)
        if re.sub(r'\\.', '', line).count('`') % 2 and not line.lstrip().startswith('//'):
            tick = not tick
    if cur or note:
        out.append(('\n'.join(note), '\n'.join(cur)))
    return out


def names_of(code):
    m = re.match(r'(?:async )?function\*? +(\w+)|class +(\w+)', code)
    if m:
        return [m.group(1) or m.group(2)]
    if re.match(r'(const|let) ', code):
        # 1行目の先頭にある名前（const a = 1, b = 2 の b も、2つ目以降として拾う）
        m = re.match(r'(?:const|let) +\{([^}]*)\}', code)
        if m:
            return [x.split(':')[-1].strip() for x in m.group(1).split(',')]
        got, depth, i, want = [], 0, code.index(' '), True
        while i < len(code):
            c = code[i]
            if want and re.match(r'[A-Za-z_$]', c):
                w = re.match(r'[\w$]+', code[i:]).group(0)
                got.append(w)
                i += len(w)
                want = False
                continue
            if c in '\'"`':
                j = i + 1
                while j < len(code) and code[j] != c:
                    j += 2 if code[j] == '\\' else 1
                i = j + 1
                continue
            if code.startswith('//', i):
                i = code.find('\n', i)
                if i < 0:
                    break
                continue
            depth += (c in '([{') - (c in ')]}')
            if c == ';' and depth == 0:
                break
            if c == ',' and depth == 0:
                want = True
            i += 1
        return got
    return []


def plain(code):
    """コメントを除く（コメントに名前が出てくるだけの部分を残さないため）"""
    return re.sub(r'(^|\s)//.*', '', code)


class Page:
    def __init__(self, text):
        a = text.index('<script type="module">\n') + len('<script type="module">\n')
        b = text.rindex('</script>')
        self.head, self.js, self.tail = text[:a], split_top(text[a:b]), text[b:]

    def find(self, name):
        hit = [i for i, (_, c) in enumerate(self.js) if name in names_of(c)]
        if len(hit) != 1:
            sys.exit(f'本体に {name} が見つかりません（{len(hit)}個）。make_game.py を直してください')
        return hit[0]

    def replace(self, name, code):
        i = self.find(name)
        self.js[i] = (self.js[i][0], code.strip('\n'))

    def edit(self, name, *pairs):
        i = self.find(name)
        note, code = self.js[i]
        for old, new in pairs:
            if code.count(old) != 1:
                sys.exit(f'{name} の中に目印が{code.count(old)}個あります：{old[:70]}')
            code = code.replace(old, new)
        self.js[i] = (note, code)

    def drop(self, start):
        """名前のない文（ボタンの動きなど）を、書き出しで選んで取り除く"""
        hit = [i for i, (_, c) in enumerate(self.js) if c.startswith(start)]
        if len(hit) != 1:
            sys.exit(f'取り除く文が{len(hit)}個あります：{start}')
        self.js[hit[0]] = (self.js[hit[0]][0], '')

    def drop_with(self, start, word):
        hit = [i for i, (_, c) in enumerate(self.js) if c.startswith(start) and word in c]
        if len(hit) != 1:
            sys.exit(f'取り除く文が{len(hit)}個あります：{start} … {word}')
        self.js[hit[0]] = (self.js[hit[0]][0], '')

    def forget(self, name):
        i = self.find(name)
        self.js[i] = (self.js[i][0], '')

    def html(self, old, new, count=1):
        if self.head.count(old) != count:
            sys.exit(f'画面の部品の目印が{self.head.count(old)}個あります：{old[:70]}')
        self.head = self.head.replace(old, new)

    def cut_html(self, a, b):
        i = self.head.index(a)
        j = self.head.index(b, i) + len(b)
        self.head = self.head[:i] + self.head[j:]

    def shake(self):
        """使われていない宣言を取り除く"""
        owner = {n: i for i, (_, c) in enumerate(self.js) for n in names_of(c)}
        words = [set(re.findall(r'(?<![\w$])(?<!(?<!\.)\.)[A-Za-z_$][\w$]*', plain(c))) for _, c in self.js]
        todo = [i for i, (_, c) in enumerate(self.js) if c and not names_of(c)]
        keep, self.why = set(todo), {}
        while todo:
            i = todo.pop()
            for w in words[i]:
                j = owner.get(w)
                if j is not None and j not in keep:
                    keep.add(j)
                    self.why[j] = (w, i)
                    todo.append(j)
        gone = len(self.js) - len(keep)
        out = []
        for i, (note, code) in enumerate(self.js):
            if i in keep:
                out.append((note, code))
            else:   # 見出しだけは残し、中身が何もない見出しはあとで消す
                out.append(('\n'.join(l for l in note.split('\n') if l.startswith('// =====')), ''))
        self.js = out
        return gone

    def text(self):
        js = '\n'.join(x for note, code in self.js for x in (note, code) if x.strip())
        while True:   # 中身のない見出しを消す
            new = re.sub(r'(?m)^// ={5}.*\n(?=(?:\s*\n)*(?:// ={5}|\Z))', '', js)
            if new == js:
                break
            js = new
        js = re.sub(r'\n{3,}', '\n\n', js)
        js = re.sub(r'\n+(// =====)', r'\n\n\1', js)
        for old, new in (('// ===== 人物モード（MediaPipe：人の検出・ジェスチャー・人の切り抜き）', '// ===== 手と人の認識（MediaPipe）'), ('// ===== シーン1「タイトル」の演出（正面の点から宇宙が広がって全体を包み、文字が奥から足元を通って後ろへ流れる）', '// ===== 小さな計算の道具'),
                         ('フィナーレに進むと、', '「おしまい」に進むと、')):
            js = js.replace(old, new)
        # 使わなくなった部品の見た目を消す
        ids = set(re.findall(r'id="(\w+)"', self.head))
        css = []
        skip = False
        for line in self.head.split('\n'):
            m = re.match(r'  #(\w+)', line)
            if m and m.group(1) not in ids:
                skip = line.count('{') > line.count('}')
                continue
            if skip:
                skip = '}' not in line
                continue
            css.append(line)
        return '\n'.join(css) + js.strip('\n') + '\n' + self.tail


def build(text):
    P = Page(text)
    ver = re.search(r"APP_VERSION = '([^']+)'", text).group(1)

    # ---------- 画面の部品 ----------
    P.html('<title>デジタル岡大 ARデモ（実験版）</title>', '<title>デジタル岡大 魔法バトル</title>\n<base href="../">\n<!-- このファイルは game/make_game.py が本体の index.html から作ったもの。手で直さない -->')
    i = P.head.index('<div id="start">')
    j = P.head.index('<div id="perm">')
    P.head = P.head[:i] + '''<div id="start">
  <div class="card panel">
    <h1>デジタル岡大 魔法バトル</h1>
    <p>手の形で魔法を出して、みんなでボスを倒すゲームです。カメラに手を映して遊びます。</p>
    <div id="lineBanner">LINEアプリの中のブラウザで開いています。カメラが使えないことがあるので、<a id="lineOpen" href="#">Safari／Chromeで開き直す</a>か、右上のメニューから「ブラウザで開く」を選んでください。</div>
    <p id="secureWarn" class="warn" style="display:none">このページは https で開かれていないため、カメラが使えません。スマホで試すときは https のURLで開いてください。</p>
    <button class="btn" id="btnPresent" style="background:#9333ea">ゲームを始める</button>
    <p style="font-size:12px">始める前に、カメラなどの使用許可をお願いする画面が出ます。カメラの映像はこの端末の中だけで使われ、どこにも送信・保存されません。</p>
    <p style="font-size:12px">曲・効果音の一部：Geminiで生成</p>
  </div>
</div>

''' + P.head[j:]
    P.html('ARを使うための許可', 'ゲームを始めるための許可')
    P.html('disabled>ARを始める<', 'disabled>ゲームを始める<')
    P.html('位置情報とカメラの映像は', 'カメラの映像は')
    P.cut_html('<div id="credit">', '</div>\n')
    P.cut_html('<video id="movieFlat"', '</video>\n')
    P.cut_html('<div id="movieNote"', '</div>\n')
    P.cut_html('<div id="list"', '</div>\n')
    P.cut_html('<div id="presStep"', '</div>\n')
    P.cut_html('<div id="info"', '</div></div>\n')
    P.cut_html('<div id="controls"', '</div>\n')
    P.cut_html('<button class="btn small sub" id="btnBgmPick">', '</button>')
    P.cut_html('<button class="btn small sub" id="btnBgmTest">', '</button>')
    P.html('<button class="btn sub" id="btnSound">', '<div id="end" class="panel">🎉 おしまい<br><small id="endNote"></small></div>\n<button class="btn sub" id="btnSound">')
    P.html('  #faceText {', '  #end { position: fixed; left: 50%; top: 45%; transform: translate(-50%, -50%); z-index: 6; display: none; width: min(88vw, 460px); text-align: center; padding: 24px; font-size: 28px; font-weight: 700; line-height: 1.7; }\n  #end small { font-size: 16px; font-weight: 400; }\n  #faceText {')

    # ---------- 設定・段階 ----------
    P.edit('APP_VERSION', (ver, ver + '-game'))
    P.edit('PUBLIC_URL', ("digital-okadai-webar/'", "digital-okadai-webar/game/'"))
    P.replace('PRES_STEPS', """
const PRES_STEPS = [
  { name: 'スタンバイ（名前を入れる）' },
  { name: '魔法の練習（3つの魔法・バリア・パリィ）' },
  { name: 'ボス戦（桃Shadow → 雷帝ロードビレッジ）' },
  { name: 'おしまい' }
];""")
    P.replace('ST', 'const ST = { STANDBY: 0, MAGIC: 1, BOSS: 2, FINALE: 3 };')
    P.replace('state', """
const state = {
  mode: null,          // 'present'＝ゲーム中
  stream: null,        // カメラの映像
  orient: { alpha: null, beta: null, gamma: null, source: '-' }
};""")
    P.edit('presenterRoomId', ("getItem('dokadai-room')", "getItem('dokadai-game-room')"), ("setItem('dokadai-room', id)", "setItem('dokadai-game-room', id)"))   # 本体の部屋と混ざらないように、別の番号にする
    P.replace('ui', """
const ui = {
  start: $('start'), hud: $('hud'), nearest: $('nearest'), status: $('status'), status2: $('status2'), msg: $('msg'), cam: $('cam'), canvas: $('view')
};""")
    P.replace('updateHud', """
function updateHud() {
  if (state.mode !== 'present') return;
  ui.nearest.textContent = PARAM_AUDIENCE
    ? (sync.connected ? `発表者と同期中（${sync.via || '接続'}）：${PRES_STEPS[pres.step].name}`
      : !PARAM_ROOM ? 'このQRには部屋の番号がないため、参加できません。発表者のQRをもう一度読み取ってください'
      : `${sync.why || '発表者を探しています…'}（部屋 ${PARAM_ROOM}）`)
    : `${PRES_STEPS[pres.step].name}　${sync.status}${boss.on ? `　参加 ${Object.keys(boss.players).length}人　攻撃の中継：${boss.relayHits ? 'OK' : boss.relayHits === false ? '未設定' : '待機'}` : ''}`;
  ui.status.textContent = vis.status === 'loading' ? '手の認識を準備中…' : vis.status === 'error' ? '手の認識を使えません' : vis.enabled ? `人物 ${vis.persons.length}人` : '手の認識 待機中';
  ui.status2.textContent = (pres.dragLook ? '向きセンサーなし：ドラッグで見回せます' : `向き：${state.orient.source}`) + `${clock.off == null ? '' : `　時計の補正 ${(clock.off / 1000).toFixed(2)}秒`}　${APP_VERSION}`;
}""")

    # ---------- 手と人の認識 ----------
    P.edit('loadVision',
           ("vis.enabled = state.mode === 'present' ? !!(peopleStep(pres.step) || palmModeFor(pres.step) || pres.step === ST.CAMPUS) : enableAfter;", 'vis.enabled = magicStep(pres.step);'),
           ("updatePersonButtons(); updateHud();\n  if (enableAfter)", "updateHud();\n  if (enableAfter)"),
           ("  updatePersonButtons(); updateHud();\n}", "  updateHud();\n}"))
    i = P.find('loadVision')
    code = P.js[i][1]
    code, n = re.subn(r"\n    if \(enableAfter && vis\.enabled && !vis\.palmMode.*", '', code)
    if n != 1:
        sys.exit('loadVision の案内文が見つかりません')
    P.js[i] = (P.js[i][0], code.replace('人物モード', '手の認識'))
    P.replace('VISION_WAIT', "const VISION_WAIT = '手の認識を準備中です（初回は数秒〜数十秒かかります）';")
    P.edit('runPose', ("  // 人が新しく映ったら、地点がジャンプして反応する\n  if (vis.persons.length > vis.prevPersonCount) bounceAll();\n  vis.prevPersonCount = vis.persons.length;\n", ''))
    P.replace('runGesture', """
function runGesture(ts) {
  const r = vis.gesture.recognizeForVideo(ui.cam, ts);
  const hands = (r.landmarks || []).map(flipX);
  if (hands.length) vis.lastHandsAt = performance.now();
  if (!magicStep(pres.step)) return;
  magicHands(hands, hands.map((_, i) => { const hd = (r.handednesses || r.handedness || [])[i], h = hd && hd[0]; return !h ? 0 : h.categoryName === 'Right' ? 1 : -1; }),
    hands.map((_, i) => { const g = r.gestures && r.gestures[i] && r.gestures[i][0]; return g && g.score > 0.45 ? g.categoryName : ''; }));
}""")
    if not re.search(r'handsSwapped: false', text):
        sys.exit('本体で左右の手の設定が変わっています。runGesture を直してください')
    P.edit('detectPeople', ("if (vis.palmMode || (state.mode === 'present' && pres.step === ST.CAMPUS)) seq = ['g'];   // 手のひらにAR・VRを出す段階は、手だけを認識する\n    else if (handsActive)", 'if (handsActive)'))
    i = P.find('drawPeopleFx')
    code = P.js[i][1]
    k = code.index('  // 人の部分だけカメラ映像を上に描き直す')
    P.js[i] = (P.js[i][0], code[:k].rstrip() + '\n}')
    P.edit('renderOver', ('  renderPalms();\n', ''))
    P.edit('changeMagicStage', ('clearPalms(); ', ''))
    P.edit('cameraFor', ("magicStep(s) || (s === ST.CAMPUS && SHOW_SCENE.presenterMirror) ? 'user'", "magicStep(s) ? 'user'"))
    P.drop("$('btnPerson')")
    P.drop("$('btnOcc')")
    P.drop("$('infoClose')")

    # ---------- 許可の画面 ----------
    P.edit('perm', ("  geo: { status: 'unknown', note: '' },\n", ''))
    i = P.find('HELP')
    code = P.js[i][1]
    a, b = code.index('  geo: {'), code.index('  cam: {')
    P.js[i] = (P.js[i][0], code[:a] + code[b:])
    P.edit('PERM_ITEMS', ("  { key: 'geo', name: '位置情報', why: '自分のいる場所と、地点までの距離を調べるため' },\n", ''),
           ('カメラの映像に目印を重ねるため（映像は保存しません）', '手の形を読み取って、魔法を出すため（映像は保存しません）'))
    P.edit('renderPerm', ("    if (item.key === 'geo' && state.pendingMode === 'present') return '';\n", ''),
           ("escapeHtml(p.note)", "p.note.replace(/[&<>]/g, '')"),
           ("state.pendingMode === 'present' ? ['cam', 'motion'] : ['geo', 'cam', 'motion']", "['cam', 'motion']"),
           ("waiting || (state.pendingMode === 'present' ? false : !(ok('geo') || ok('cam')))", 'waiting'),
           ("state.pendingMode === 'present' ? 'プレゼンモードを始める' : 'ARを始める'", "'ゲームを始める'"))
    P.edit('askPerm', ("  if (key === 'geo') return askGeo();\n", ''))
    P.edit('askAll', ("  if (state.pendingMode !== 'present' && (perm.geo.status === 'unknown' || perm.geo.status === 'error')) await askGeo();\n", ''))
    P.edit('precheckPerm', ("[['geo', 'geolocation'], ['cam', 'camera']]", "[['cam', 'camera']]"))
    P.edit('openPerm', ('openPerm(mode)', 'openPerm()'), ("  state.pendingMode = mode === 'present' ? 'present' : 'ar';\n", ''))
    P.drop("$('btnPermGo')")
    P.drop("$('btnAR')")
    P.drop("$('btnPresent')")
    for b in ('btnPC', 'btnRotL', 'btnRotR', 'btnList', 'btnTest'):
        P.drop(f"$('{b}')")
    P.drop('if (PARAM_PRESENT)')
    P.drop('if (DEBUG_TITLE')

    # ---------- 向き ----------
    P.replace('onOrientation', """
function onOrientation(e) {
  if (e.alpha == null) return;
  const o = state.orient; o.alpha = e.alpha; o.beta = e.beta; o.gamma = e.gamma;
  o.source = e.type === 'deviceorientationabsolute' ? '方位センサー（ジャイロなし）' : 'ジャイロ（コンパス不使用）';
}""")
    P.edit('updateCameraOrientation', (", gyro = state.mode === 'present'", ''),
           ("  // 北を基準にした alpha（反時計回り）。iPhone はコンパス値から求める\n  const alphaWorld = (!gyro && o.compass != null ? 360 - o.compass : (o.alpha || 0)) + state.headingOffset;\n  euler.set(o.beta * DEG, alphaWorld * DEG,", "  euler.set(o.beta * DEG, (o.alpha || 0) * DEG,"),
           ('(gyro ? 28 : 17)', '28'),
           ("  const fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);\n  state.headingDeg = (Math.atan2(fwd.x, -fwd.z) / DEG + 360) % 360;\n", ''))

    # ---------- 曲（ボスの2曲だけ） ----------
    P.edit('loadBgm', ("    await loadSong('title', TITLE_SCENE.bgm.file);\n", ''))
    i = P.find('loadBgm')
    P.js[i] = (P.js[i][0], re.sub(r"\n    if \(bgm\.songs\.title\.buf.*", '', P.js[i][1]))
    P.edit('trimAudio', ("if (bgm.song === 'title') { if (ts.active) playBgm(titleTime()); } else resumeBossSong();", 'resumeBossSong();'))
    P.drop("$('btnBgmTest')")
    P.drop("[['btnBgmPick'")
    P.drop("$('btnSound')")
    i = next(i for i, (_, c) in enumerate(P.js) if c.startswith("$('bgmFile')"))
    P.js[i] = (P.js[i][0], P.js[i][1].replace("bgm.pick || 'title'", "bgm.pick || 'momo'"))

    # ゲームに最初から入れておく2曲（Gemini で作ったもの。game/songs/）
    # skip：曲の頭の無音を飛ばす秒数、loop・end：end まで来たら loop へ戻る。どれも曲の小節の頭に合わせてある。loopPicked：自分で選んだ曲のときに戻る秒数
    P.edit('BOSS_SCENE',
           ("momo: { file: 'BGM 効果音/openmindaudio-japanese-gaming-boss-battle-music-624650.mp3', volume: 0.6, loop: 11 }", "momo: { file: 'game/songs/momo.mp3', volume: 0.6, skip: 0.1, loop: 6.1, end: 114.1, loopPicked: 11 }"),
           ("sontyou: { file: 'BGM 効果音/johnnybacon156-the-final-hour-467327.mp3', volume: 0.8, loop: 12.88 }", "sontyou: { file: 'game/songs/sontyou.mp3', volume: 0.8, loop: 38.47, end: 166.47, loopPicked: 12.88 }"))
    P.js.append(('// 用意した曲の継ぎ目をなめらかにする（終わりの0.03秒を、戻る場所の直前の音へ少しずつ変える）', r'''function joinLoop(buf, B) {
  if (!B.end || B.end > buf.duration) return null;
  const n = Math.round(0.03 * buf.sampleRate), a = Math.round(B.loop * buf.sampleRate) - n, b = Math.round(B.end * buf.sampleRate) - n;
  for (let c = 0; c < buf.numberOfChannels; c++) { const x = buf.getChannelData(c); for (let i = 0; i < n; i++) { const g = (i + 1) / n; x[b + i] = x[b + i] * (1 - g) + x[a + i] * g; } }
  return { skip: B.skip || 0, end: B.end };
}'''))
    P.edit('loadSong',
           ("let data = null, name = '';", "let data = null, name = '', own = false;"),
           ('s.get(key)', "s.get('game-' + key)"),   # 前に選んだ曲（本体と共通の場所）より、用意した曲を先に使う
           ("name = file.split('/').pop();", "name = 'ゲームの曲（Geminiで生成）'; own = true;"),
           ('S.buf = await bgm.ctx.decodeAudioData(data); S.name = name;', 'const buf = await bgm.ctx.decodeAudioData(data); if (S.buf) return; S.loop = own ? joinLoop(buf, BOSS_SCENE.bgm[key]) : null; S.buf = buf; S.name = name;'))
    P.edit('playSong', ('D = S.buf.duration,', 'D = S.loop ? S.loop.end : S.buf.duration, L = S.loop ? B.loop : B.loopPicked,'), ('src.loopStart = B.loop;', 'src.loopStart = L;'), ('B.loop + (t - D) % (D - B.loop)', 'L + (t - D) % (D - L)'), ('t += audioLead();', 't += audioLead() + (S.loop ? S.loop.skip : 0);'))
    P.js[i] = (P.js[i][0], P.js[i][1].replace('data: f }, key)', "data: f }, 'game-' + key)"))

    # ---------- 効果音（game/sfx/sfx.aac に1本にまとめたもの。読めないときは、本体と同じ計算の音で鳴る） ----------
    P.js.append(('// 効果音のファイル。at：名前 → [始まりの秒, 長さ]（_b は、同じ場面でときどき入れかわる別の音）、vary：鳴らすたびに変える高さの幅、old：ファイルがないときに代わりに鳴らす今までの音', """const sfxBank = { file: 'game/sfx/sfx.aac', level: 0.55, buf: null, lead: 0, out: null, loading: null, live: {},
  at: { step1boom: [0.07, 0.55], step2boom: [0.665, 0.8], step1wind: [1.51, 0.9], step2wind: [2.455, 1.1], step1water: [3.6, 0.9], step2water: [4.5449, 1.1], cast: [5.6899, 1.7], wind: [7.4349, 1.6], water: [9.0799, 2.7], heal: [11.8249, 1.9], blast: [13.7699, 2.2], cut: [16.0149, 0.7], splash: [16.7598, 1.1], hit: [17.9048, 0.65], hit_b: [18.5998, 0.65], hitStone: [19.2948, 1.0], hitStone_b: [20.3398, 1.0], wait: [21.3848, 0.4], shield: [21.8298, 1.0], ready: [22.8748, 1.6], block: [24.5198, 0.95], block_b: [25.5147, 0.95], clang: [26.5097, 1.6], parry: [28.1547, 2.4], crack: [30.5997, 1.7], hurt: [32.3447, 0.95], slashH: [33.3397, 1.35], slashV: [34.7347, 1.5], land: [36.2797, 2.4], roar: [38.7246, 2.2], pop: [40.9696, 1.0], explode: [42.0146, 3.8], dark: [45.8596, 3.9], far: [49.8046, 3.1], gather: [52.9496, 3.28], burst: [56.2746, 5.6], charge: [61.9195, 1.5], beam: [63.4645, 2.0], spark: [65.5095, 1.35], thunder: [66.9045, 3.4], orb: [70.3495, 3.6], down: [73.9945, 4.8], ascend: [78.8395, 6.7], win: [85.5845, 6.0], heart: [91.6295, 0.5] },
  vary: { cast: 0.05, wind: 0.05, blast: 0.06, cut: 0.08, splash: 0.08, hit: 0.1, hitStone: 0.1, block: 0.08, clang: 0.06, crack: 0.05, hurt: 0.06, slashH: 0.06, pop: 0.14, roar: 0.05, far: 0.12, wait: 0.05, step1boom: 0.1, step2boom: 0.08 },
  old: { step1boom: 'step1', step1wind: 'step1', step1water: 'step1', step2boom: 'step2', step2wind: 'step2', step2water: 'step2', cut: 'hit', splash: 'hit', hitStone: 'hit', pop: 'hit', down: 'hit', clang: 'block' } };"""))
    P.js.append(('', """function loadSfx() {   // 1回だけ読み込む
  return sfxBank.loading = sfxBank.loading || (async () => {
    const r = await fetch(sfxBank.file); if (!r.ok) throw 0;
    const buf = await bgm.ctx.decodeAudioData(await r.arrayBuffer()), d = buf.getChannelData(0); let i = 0;
    while (i < buf.sampleRate && Math.abs(d[i]) < 0.35) i++;   // 頭に入れた目印の音を探す（圧縮で生まれるずれは、ブラウザごとにちがうため）
    if (i >= buf.sampleRate) throw 0;   // 目印がなければ、今までの音で鳴らす
    sfxBank.lead = i / buf.sampleRate; sfxBank.buf = buf;
    // いくつも重なっても音が割れないようにおさえてから、全体の大きさ（level）をかける。作った直後の0.1秒は音がしぼられるので、鳴らす前に作っておく
    const c = bgm.ctx, L = c.createDynamicsCompressor(), g = c.createGain(); L.threshold.value = -5; L.knee.value = 3; L.ratio.value = 20; L.attack.value = 0.002; L.release.value = 0.12;
    g.gain.value = sfxBank.level; L.connect(g); g.connect(c.destination); sfxBank.out = L;
  })().catch(() => { /* 読めなければ、計算の音で鳴らす */ });
}"""))
    P.js.append(('', """function sfxPlay(name) {
  const c = bgm.ctx, K = sfxBank, q = K.at[Math.random() < 0.5 && K.at[name + '_b'] ? name + '_b' : name]; if (!K.out || !q) return false;
  const s = c.createBufferSource(), g = c.createGain(), v = K.vary[name] || 0, busy = K.live[name] && c.currentTime - K.live[name].at < 0.45;
  s.buffer = K.buf; s.playbackRate.value = 1 + (Math.random() - 0.5) * v; g.gain.value = (v ? 0.88 + Math.random() * 0.12 : 1) * (busy ? 0.6 : 1);   // 続けて鳴るときは小さくする
  s.connect(g); g.connect(K.out); s.start(0, K.lead + q[0], q[1]); K.live[name] = { s, g, at: c.currentTime }; return true;
}"""))
    P.js.append(('', """function sfxStop(name, fade = 0.25) {
  const q = sfxBank.live[name]; if (!q) return; delete sfxBank.live[name]; const n = bgm.ctx.currentTime;
  q.g.gain.setValueAtTime(q.g.gain.value, n); q.g.gain.linearRampToValueAtTime(0, n + fade); try { q.s.stop(n + fade + 0.02); } catch (e) { /* もう終わっている */ }
}"""))
    P.edit('unlockBgm', ("bgm.ctx.resume().catch(() => {});", "bgm.ctx.resume().catch(() => {});\n    loadSfx();"))
    P.edit('sfx', ("  const c = bgm.ctx, now = performance.now();\n", "  const c = bgm.ctx, now = performance.now(); if (!sfxBank.out) name = sfxBank.old[name] || name;\n"),
           ("  sfxBus.last[name] = now;\n", "  sfxBus.last[name] = now; if (sfxPlay(name)) return;\n"))
    P.edit('sfxHeart', ("return; sfxTone(", "return; if (sfxPlay('heart')) return; sfxTone("))
    P.edit('feedHand', ("sfx('step' + e.stage)", "sfx('step' + e.stage + e.spell)"))   # 火・風・水で、手の形が決まった音を変える
    P.edit('spellHit', ("sfx(kind === 'boom' ? 'blast' : 'hit');", "sfx({ boom: 'blast', wind: 'cut', water: 'splash' }[kind]);"))
    P.edit('bossHitFx', ("sfx('hit');", "sfx(m.id === 'sontyou' ? 'hitStone' : 'hit');"))
    P.edit('windDeflect', ("sfx('block');", "sfx('clang');"))
    P.edit('updateBoss', ("bossMark('down', 0.05, () => { sfx('hit');", "bossMark('down', 0.05, () => { sfx('down');"), ("bossMark('pop' + i, p.at, () => sfx('hit'));", "bossMark('pop' + i, p.at, () => sfx('pop'));"))
    P.edit('clearBossAttack', ("if (!A) return;", "if (!A) return; if (A.type === 'orb') sfxStop('orb');"))   # 球が消えたら、うなりも消す

    # ---------- 進み方 ----------
    P.edit('renderStandby', (" && DEBUG_TITLE == null", ''),
           ("['title', 'momo', 'sontyou']", "['momo', 'sontyou']"), ("['タイトル', '桃Shadow', '雷帝ロードビレッジ']", "['桃Shadow', '雷帝ロードビレッジ']"))
    i = P.find('renderStandby')
    code, n = re.subn(r"\n  \$\('btnBgmTest'\).*", '', P.js[i][1])
    P.js[i] = (P.js[i][0], code[:-2] + """
  $('end').style.display = state.mode === 'present' && pres.step === ST.FINALE && !renderer.xr.isPresenting ? 'block' : 'none';
  $('endNote').textContent = PARAM_AUDIENCE ? '遊んでくれてありがとう！' : '中継に置いた名前を消します。「次へ」で、はじめ（名前の入力）に戻ります';
}""")
    P.replace('buildPresentation', 'function buildPresentation() { scene.add(pres.root); buildFx(); }')
    P.replace('goStep', """
function goStep(i, elapsed = 0) {
  const prev = pres.step, s = pres.step = Math.max(0, Math.min(PRES_STEPS.length - 1, i));
  if (s !== prev) clearFx();
  if (s !== prev || !pres.stepAt) pres.stepAt = Date.now() - elapsed * 1000;
  if (prev === ST.STANDBY && s !== prev && !pres.faced && !renderer.xr.isPresenting) faceFront();   // 「正面に合わせる」を押さなかった人は、今向いている方向を正面にする
  if (s !== ST.BOSS || prev !== ST.BOSS) ui.cam.style.opacity = 1;
  renderStandby();
  if (s === ST.MAGIC && prev !== ST.MAGIC && !renderer.xr.isPresenting) showMsg('魔法の練習：手の形で、正面の的へ魔法を出そう', 4000);
  if (s !== prev) changeGameStage(s);
  if (s !== prev && (magicStep(s) || magicStep(prev))) changeMagicStage(s, prev);
  if (prev === ST.BOSS && s !== ST.BOSS) stopBoss();
  preloadBosses();   // ボスを裏で読み込んでおく
  if (s === ST.BOSS && prev !== ST.BOSS) { boss.synced = false; startBoss(); }
  $('btnBossSkip').style.display = s === ST.BOSS && !PARAM_AUDIENCE ? 'block' : 'none';
  if (PARAM_AUDIENCE) $('btnSound').style.display = magicStep(s) ? 'block' : 'none';
  if (magicStep(s)) {   // 参加者のスマホでも手の認識を動かす
    if (!vis.pose && vis.status !== 'loading') { if (state.stream) loadVision(true); }   // カメラがない端末では読み込まない
    else if (vis.pose) vis.enabled = true;
  } else if (vis.enabled) { vis.enabled = false; vis.persons = []; vis.hasMask = false; clearTracks(); }
  if (!PARAM_AUDIENCE) syncBroadcast();   // 参加者のスマホにも同じ段階を伝える
  updateHud();
}
// 発表者のボタン・キー。「おしまい」の次は、はじめに戻って次の回を始められる
function nextStep() { goStep(pres.step === ST.FINALE ? ST.STANDBY : pres.step + 1); }""")
    i = P.find('updatePresentation')
    code = P.js[i][1]
    a = code.index('  // タイトル\n')
    P.js[i] = (P.js[i][0], code[:a] + '  updateRescue(dt); updateGame(now);\n  updateFx(dt);\n}')
    P.edit('realign', ("  if (L.step === ST.TITLE) { const e = elapsedOf(L, true); if (ts.active && Math.abs(titleTime() - e) > 0.12) { startTitleScene(e); if (bgm.src) playBgm(e); } }\n  else if (L.step === ST.BOSS)", '  if (L.step === ST.BOSS)'),
           ("\n  else if (L.step === ST.FINALE || L.step === ST.MOVIE) pres.stepAt = Date.now() - elapsedOf(L, true) * 1000;", ''))
    i = P.find('applySyncMessage')
    code = P.js[i][1]
    a = code.index('  else {\n    // つなぎ直したときなど')
    b = code.index('  if (isBoss && !again)')
    P.js[i] = (P.js[i][0], code[:a] + '  else updateHud();\n' + code[b:])

    # ---------- ゴーグル ----------
    P.edit('drawXRPanel', ("magicStep(pres.step) ? rescueStateText() : pres.step === ST.ARVR && nHands ? '右手で握るとVR・別の景色、左手で握るとARに戻る' : `${movieStateText() || syncText}", "magicStep(pres.step) ? rescueStateText() : `${syncText}"))
    P.edit('updateXR', ("  P.mesh.visible = !movieShown();   // 映像の間は、じゃまにならないように隠す\n", '  P.mesh.visible = true;\n'))
    P.edit('xr', ("hands: []", "hands: []"))
    i = next(i for i, (_, c) in enumerate(P.js) if c.startswith("ui.canvas.addEventListener('pointerdown'") and 'drag.on = true' in c)
    P.js[i] = (P.js[i][0], P.js[i][1].replace(' && !turn.drag', ''))
    P.replace('startPresent', """
async function startPresent() {
  state.mode = 'present';
  listenPresentOrientation();
  pres.startedAt = performance.now() / 1000;
  buildPresentation();
  ui.start.style.display = 'none';
  ui.hud.style.display = 'block';
  $('presBar').style.display = PARAM_AUDIENCE ? 'none' : 'flex';
  if (state.stream) {
    ui.cam.srcObject = state.stream; ui.cam.style.display = 'block';
    await ui.cam.play().catch(() => {});
    loadVision(false);   // 手の認識は裏で先に準備しておく
  } else scene.background = new THREE.Color(0x1e293b);
  goStep(ST.STANDBY);
  if (!PARAM_AUDIENCE) loadBgm();
  checkXR();   // ゴーグル（Questなど）で開いたときだけ「ゴーグルで見る」ボタンを出す
  if (!PARAM_AUDIENCE) {
    syncHost();
    setTimeout(measureClock, 1500);   // 部屋ができてから測る
  } else if (PARAM_ROOM) { measureClock(); syncJoin(PARAM_ROOM); }   // つながるまではスタンバイで待つ
}""")
    P.drop("$('btnNext')")
    i = next(i for i, (_, c) in enumerate(P.js) if c.startswith("window.addEventListener('keydown'"))
    code = P.js[i][1]
    for old, new in (("goStep(pres.step + 1); }\n", "nextStep(); }\n"), ("  else if (e.key === 'v' || e.key === 'V') toggleFlat();\n", '')):
        if code.count(old) != 1:
            sys.exit('キー操作の目印が見つかりません')
        code = code.replace(old, new)
    P.js[i] = (P.js[i][0], code)

    # ---------- 残りの、ほかの段階の部品 ----------
    P.drop('raycaster.camera')
    P.drop('scene.add(spotRoot)')
    P.drop_with("ui.canvas.addEventListener('pointerdown'", 'pointerDown.x')
    P.drop_with("ui.canvas.addEventListener('pointerup'", 'raycaster')
    P.drop_with("ui.canvas.addEventListener('pointerdown'", 'turn.drag')
    P.drop_with("window.addEventListener('pointermove'", 'turn.drag')
    P.drop_with("for (const n of ['pointerup'", 'turn.drag')
    P.edit('drawPeopleFx', ("  if (state.mode !== 'ar' && state.mode !== 'present') return;\n", "  if (state.mode !== 'present') return;\n"))
    P.edit('DEBUG_TITLE', ("params.has('debugTitleTime') ? Math.max(0, Number(params.get('debugTitleTime')) || 0) : null", 'null'))
    P.js[P.find('DEBUG_TITLE')] = ('// 本体の、タイトルで時間を止める確認用の設定。ゲームでは使わない', P.js[P.find('DEBUG_TITLE')][1])
    # 同じ名前の「その場だけの変数」と見分けがつかず残る、本体だけの設定
    for name in ('ts', 'palms', 'vr', 'turn'):
        P.forget(name)

    # ---------- 描画ループ ----------
    P.drop('renderer.setAnimationLoop')
    P.js.append(('', """renderer.setAnimationLoop(() => {
  try {
    const inXR = renderer.xr.isPresenting;   // ゴーグルの表示中は、頭の動きが自動でカメラに反映される
    if (state.mode === 'present') {
      if (!inXR) { if (!pres.dragLook) updateCameraOrientation(); camera.position.set(0, 0, 0); }
      updatePresentation();
      if (inXR) updateXR();
      else { detectPeople(); drawPeopleFx(); renderOver(); if (frameCount % 15 === 0) updateHud(); }
    }
    renderer.render(scene, camera);
    frameCount++;
  } catch (e) { reportError('描画', e); }
});"""))
    P.js.insert(P.find('frameCount'), ('// ===== ボタン =====', """$('btnPresent').textContent = PARAM_AUDIENCE ? 'ゲームに参加する' : 'ゲームを始める';
$('btnPresent').addEventListener('click', () => { if (!PARAM_AUDIENCE) unlockBgm(); openPerm(); });   // 音の準備は、ボタンを押した直後にしておく
$('btnPermGo').addEventListener('click', () => { if (!PARAM_AUDIENCE) unlockBgm(); $('perm').style.display = 'none'; startPresent(); });
$('btnNext').addEventListener('click', nextStep);
[['btnBgmMomo', 'momo'], ['btnBgmSontyou', 'sontyou']].forEach(([b, key]) => $(b).addEventListener('click', () => { bgm.pick = key; $('bgmFile').click(); }));
// 参加者用：音を出す・止める
$('btnSound').addEventListener('click', async () => {
  unlockBgm(); bgm.on = !bgm.on;
  $('btnSound').textContent = bgm.on ? '🔊 音を止める' : '🔇 音を出す';
  if (!bgm.on) { stopBgm(); return; }
  if (!bgm.loading) loadBgm(); else resumeBossSong();
});"""))
    return P


LORD_NAME = '雷帝ロードビレッジ'   # 村長の名前。ゲームの画面に出る名前は、ここだけ変えれば全部変わる（「-」を入れると、スマホのたて書きでそこから2行になる）
LORD_EN = 'Thunder Emperor Lord Village'   # 英語の名前


def put_ui(P):
    """ゲームだけの画面（game/ui/）を組み込む。本体の画面は変えない"""
    read = lambda n: (HERE / 'ui' / n).read_text(encoding='utf-8').replace('\r\n', '\n').strip('\n')
    ids = lambda t: set(re.findall(r'id="(\w+)"', t))
    i, j = P.head.index('<style>\n') + 8, P.head.index('</style>')
    P.head = P.head[:i] + read('style.css') + '\n' + P.head[j:]
    i, j = P.head.index('<div id="start">'), P.head.index('<script type="module">')
    parts, old = read('parts.html'), ids(P.head[i:j])
    if old - ids(parts):   # 本体に部品が増えたら、気づけるように止まる
        sys.exit(f'game/ui/parts.html に足りない部品があります：{sorted(old - ids(parts))}')
    P.head = P.head[:i] + parts + '\n\n' + P.head[j:]
    P.html('<meta charset="utf-8">', '<meta charset="utf-8">\n<meta name="theme-color" content="#e9b13c">')
    P.drop_with('{', 'setPointerCapture')
    have = {n for _, c in P.js for n in names_of(c)}
    for note, code in split_top(read('ui.js')):   # 同じ名前の関数は差し替え、新しいものは足す
        n = names_of(code)
        if n and n[0] in have:
            P.replace(n[0], code)
        elif code.strip():
            P.js.append((note, code))
    P.edit('openPerm', ("ui.start.style.display = 'none';", 'leaveStart();'))
    P.edit('startPresent', ("ui.start.style.display = 'none';", "ui.start.classList.remove('go'); ui.start.style.display = 'none';"))
    i = next(i for i, (_, c) in enumerate(P.js) if "$('btnSound').textContent = bgm.on" in c)
    P.js[i] = (P.js[i][0], P.js[i][1].replace("$('btnSound').textContent = bgm.on ? '🔊 音を止める' : '🔇 音を出す';", 'renderSound();'))
    if 'renderSound' not in P.js[i][1]:
        sys.exit('音のボタンの目印が見つかりません')
    P.edit('updateResult', ("cv.style.display = show && !inXR ? 'block' : 'none';", 'showBoard(show && !inXR);'))
    P.edit('BATTLE', ("'👍 グッドのまま1秒', '✊ 親指を引っ込めてグー', '✋ 手のひらを相手へ！'", "'グッドのまま1秒', '親指を引っ込めてグー', '手のひらを相手へ！'"),
           ("'指先を下へ（手は画面の中で）', '✋ 手のひらを相手へ！'", "'指先を下へ（手は画面の中で）', '手のひらを相手へ！'"), ("'人差し指と中指を親指で押さえる', '✋ 手のひらを相手へ！'", "'人差し指と中指を親指で押さえる', '手のひらを相手へ！'"))
    # 手のそばの案内：次にする手の形を、絵でも見せる
    P.edit('drawChant', ("y = Math.max(150, h.y - R * 1.45)", "flat = fx.height < 480, pic = flat ? 50 : Math.max(66, fs * 3.6), y = Math.max((flat ? 70 : 112) + pic + fs * 2.3, h.y - R * 1.45)"), ("head = `${S.icon} ${S.name}$", "head = `${S.name}$"),
           ("ctx.strokeStyle = 'rgba(8,12,30,0.88)'; ctx.font = `bold ${fs}px sans-serif`; ctx.lineWidth = fs * 0.25;", "drawHandHint(ctx, S.steps[c.stage], h.x, y - fs * 2.3, pic); ctx.strokeStyle = '#1c1613'; ctx.font = uiFontBody(fs); ctx.lineWidth = fs * 0.3;"))
    P.edit('drawSoulWait', ('ctx.font = `bold ${fs * k}px sans-serif`; const', 'ctx.font = uiFontBody(fs * k); const'), ('ctx.font = `bold ${fs * k * q}px sans-serif`;', 'ctx.font = uiFontBody(fs * k * q);'), ('ctx.font = `bold ${fs * 1.25}px sans-serif`;', 'ctx.font = uiFont(fs * 1.25);'))
    P.edit('pickCast', ("castMsg('🥽 Questの映像が止", "castMsg('Questの映像が止"), ("castMsg('🥽 Questの映像を出", "castMsg('Questの映像を出"))
    # 結果の絵（ゴーグルの中で見るもの）も、同じ色にそろえる
    P.edit('drawResult', ("'rgba(12,16,38,0.93)'; c.strokeStyle = '#ffd75e';", "'#f6e7c4'; c.strokeStyle = '#1c1613';"), ("put('🏆 結果発表', W / 2, 56, 52, '#ffe27a', 'center')", "put('結果発表', W / 2, 56, 52, '#8a321c', 'center')"), ("114, 30, '#e2e8f0'", "114, 30, '#1c1613'"),
           ("600, y0, 24, '#94a3b8'", "600, y0, 24, '#5b4f44'"), ("822, y0, 24, '#94a3b8'", "822, y0, 24, '#5b4f44'"), ("me ? 'rgba(255,215,94,0.24)' : i % 2 ? 'rgba(255,255,255,0.03)' : 'rgba(255,255,255,0.08)'", "me ? '#e9b13c' : i % 2 ? '#f6e7c4' : '#ead6a8'"),
           ("['🥇', '🥈', '🥉'][q.rank - 1] || `${q.rank}位`", '`${q.rank}位`'), ("q.rank <= 3 ? 40 : 28, '#fff'", "q.rank <= 3 ? 36 : 28, '#1c1613'"), ("me ? '#ffe27a' : '#fff', 'left'", "'#1c1613', 'left'"), ("y, 36, '#ffb45e'", "y, 36, '#8a321c'"), ("y, 32, '#a5c8ff'", "y, 32, '#1c1613'"), ("30, '#cbd5e1'", "30, '#1c1613'"),
           ("? `🥽 ${R.healer", "? `${R.healer"), ("'🥽 助けられた人", "'助けられた人"), ("32, '#ffb3d1'", "32, '#2f6f60'"))


def main():
    text = SRC.read_text(encoding='utf-8')
    P = build(text)
    put_ui(P)
    gone = P.shake()
    if set(LORD_NAME + LORD_EN) & set('\'"`<>&$\\'):
        sys.exit('LORD_NAME か LORD_EN に使えない記号があります')
    out = P.text().replace('雷帝ロードビレッジ', LORD_NAME).replace('Thunder Emperor Lord Village', LORD_EN)
    OUT.write_text(out, encoding='utf-8', newline='\n')
    print(f'game/index.html を作りました：{len(out.splitlines())}行（本体 {len(text.splitlines())}行。使わない{gone}個を取り除いた）')
    if '--list' in sys.argv:
        for i, (_, c) in enumerate(P.js):
            n = names_of(c)
            if n and i in P.why:
                print(len(c), ','.join(n)[:60], '<-', P.why[i][0], ',', (names_of(P.js[P.why[i][1]][1]) or [P.js[P.why[i][1]][1][:40]])[0])


if __name__ == '__main__':
    main()
