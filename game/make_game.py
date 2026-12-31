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
    <p style="font-size:12px">曲：Geminiで生成</p>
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
  { name: 'ボス戦（桃Shadow → ロード・ビレッジ-オリジン）' },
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

    # ---------- 進み方 ----------
    P.edit('renderStandby', (" && DEBUG_TITLE == null", ''),
           ("['title', 'momo', 'sontyou']", "['momo', 'sontyou']"), ("['タイトル', '桃Shadow', 'ロード・ビレッジ-オリジン']", "['桃Shadow', 'ロード・ビレッジ-オリジン']"))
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


def main():
    text = SRC.read_text(encoding='utf-8')
    P = build(text)
    gone = P.shake()
    out = P.text()
    OUT.write_text(out, encoding='utf-8', newline='\n')
    print(f'game/index.html を作りました：{len(out.splitlines())}行（本体 {len(text.splitlines())}行。使わない{gone}個を取り除いた）')
    if '--list' in sys.argv:
        for i, (_, c) in enumerate(P.js):
            n = names_of(c)
            if n and i in P.why:
                print(len(c), ','.join(n)[:60], '<-', P.why[i][0], ',', (names_of(P.js[P.why[i][1]][1]) or [P.js[P.why[i][1]][1][:40]])[0])


if __name__ == '__main__':
    main()
