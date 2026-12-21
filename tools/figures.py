"""풀이 그림 속 그래프·벤다이어그램(2026-12-05 선생님 지시: 그래프·벤다이어그램 문제는 그림으로 첨삭).
2026-12-08 v2: 그림 지침(data/figure-drawing-policy/drawing_rules.py, policies/figure-drawing.txt)에 맞춤 — 선생님 지시
"과제 및 테스트 피드백에 그림지침을 추가". 이전 판: figures.py.v1-2026-12-05.bak (sha256 297192400d0f60d1…).
  - 곡선은 검정(보조 그래프 role "sub" 회색, 답·조건 role "answer" 굵은 보라). 여러 색으로 구분하지 않고 식 라벨로 구분한다.
  - 식 라벨은 그 곡선 바로 옆(붙지 않게, 다른 선을 가리지 않는 자리). 길이 라벨은 선분 가운데.
  - 교점·점은 검정 채운 점, 열린 점(경계 미포함)은 흰 속 검정 테. 점근선·기준선은 검정 점선. 넓이 색칠은 연보라.
  - 숫자·문자는 수식 글꼴(KaTeX 글꼴: 문자 이탤릭, 숫자·기호 똑바로, 점 이름 똑바로), 그림 속 글자 크기 하나(13px).
    (교재 그림의 HYHWPEQ 는 유료 글꼴이라 공개 저장소에 올릴 수 없어 무료 KaTeX 글꼴로 대신 — 2026-12-08)
  - 벤다이어그램 칸 글자는 그 칸의 가운데(칸 안에서 경계와 가장 먼 자리), 집합 이름은 원 밖 경계 옆.
  - 격자 눈금은 그리지 않는다(지침: 없는 눈금을 덧붙이지 않음).

초안에서 한 줄로 쓴다(JSON). 그 줄이 그 자리에 그림으로 들어간다. (v1 의 키는 모두 그대로 쓸 수 있다)
  [그래프] {"x":[-4,6],"y":[-5,6],
            "f":[{"expr":"2/x-2","label":"y=f(x)"},{"expr":"-2/(x-2)+2","label":"y=g(x)"}],
            "asym":{"x":[0,2],"y":[-2,2]}, "intersect":true, "points":[[1,2,"P"]], "caption":"k=-2일 때"}
     - f: expr(x 의 식, 파이썬 문법, ^ 는 거듭제곱). sqrt·abs·log·exp·sin·cos·tan·pi·e 사용 가능.
          "domain":[a,b] 그리는 범위 제한, "role":"main"(기본, 검정)|"sub"(보조, 회색)|"answer"(답·조건, 굵은 보라),
          "label" 식 라벨, "labelAt": x 값(라벨을 붙일 곡선 위 자리를 직접 정할 때), "color": 원본 손풀이 색을 따를 때만.
     - asym: 점근선(검정 점선). vlines/hlines: 그 밖의 세로·가로 기준선 [값,...] — 값은 축 옆에 수식으로 적힘.
     - intersect: 처음 두 곡선의 교점을 계산해 검정 점으로. points: [x, y, 이름(선택), "open"(선택: 열린 점)].
     - segments: [[x1,y1,x2,y2,"라벨"], ...] 선분(검정)과 그 길이 라벨(선분 가운데, 선분에서 살짝 띄움).
     - shade: {"between":[0,1],"from":a,"to":b} 두 곡선 사이 연보라 색칠(넓이).
  [벤다이어그램] {"sets":["A","B"], "counts":{"A":"13","AB":"7","B":"8","U":"12"}, "shade":["AB"], "caption":"…"}
     - 집합 2개(A·B) 또는 3개(A·B·C). 영역 이름: A, B, C(그 집합에만), AB, AC, BC(두 집합에만), ABC, U(어디에도 없음).
     - counts: 영역에 쓸 글(원소 개수·미지수 식·원소). numbered: true 면 칸 번호를 많이 겹치는 칸부터 ①…(세 집합 ABC=①, AB②, AC③, BC④, A⑤, B⑥, C⑦, U⑧ / 두 집합 AB①, A②, B③, U④).
       shade: 연보라로 색칠할 영역(선생님은 연산 문제에 색칠하지 않고 번호로 판단 — 기본은 쓰지 않음). 전체집합 이름은 "universe"(기본 U).
글자는 SVG 글자 — 라벨은 짧게(y=f(x), P, 2 같은 것). 수식 꼴: x^2·x^{2}(위첨자), 2/x(빗금 분수), sqrt(x)→√x.
"""
import json
import math
import re
from html import escape as E

_UID = 0
FW, FH = 352, 216          # 그림 크기(px) — 카드 폭 400 안에 맞춤
PAD_L, PAD_R, PAD_T, PAD_B = 10, 10, 10, 10
INK = '#111111'            # 검정(주 곡선·축·점·라벨)
GRAY = '#808080'           # 보조 그래프
MAIN = '#7A7CC4'           # 답·조건(보라)
TINT = '#DEDEF0'           # 넓이·공통 범위 채움(연보라)
FS = 13                    # 그림 속 글자 크기(px) 하나로 통일
MATH = "KaTeX_Math,'Cambria Math','Times New Roman',serif"   # 문자(이탤릭)
ROMAN = "KaTeX_Main,'Cambria Math','Times New Roman',serif"  # 숫자·기호·점 이름(똑바로)
HALO = 'stroke="#fff" stroke-width="3.2" stroke-linejoin="round" paint-order="stroke"'

_SAFE = {k: getattr(math, k) for k in ('sqrt', 'log', 'log10', 'log2', 'exp', 'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'pi', 'e', 'floor', 'ceil')}
_SAFE['abs'] = abs
_SAFE['ln'] = math.log


def _compile(expr):
    s = str(expr).replace('^', '**').replace('×', '*').replace('−', '-')
    if re.search(r'[^0-9a-z_+\-*/(). ,]', s, re.I) or '__' in s:
        raise ValueError(f'식에 쓸 수 없는 글자: {expr}')
    code = compile(s, '<expr>', 'eval')
    for name in code.co_names:
        if name != 'x' and name not in _SAFE:
            raise ValueError(f'식에 쓸 수 없는 이름: {name}')
    def f(x):
        try:
            v = eval(code, {'__builtins__': {}}, {**_SAFE, 'x': x})
            return float(v) if isinstance(v, (int, float)) and math.isfinite(v) else None
        except (ZeroDivisionError, ValueError, OverflowError):
            return None
    return f


def _num(v):
    v = round(v, 2)
    return str(int(v)) if v == int(v) else f'{v:g}'


# ───────────── 수식 글자 조판(SVG tspan) ─────────────
_REL = set('=<>≤≥≠')
_BIN = set('+−±')
_GREEK = set('αβγδθλμπσφω')


def _tokens(s, upright=False):
    """라벨 문자열 → [(글자, 'it'|'rm'|'kr', 위첨자?)]"""
    s = str(s).replace('<=', '≤').replace('>=', '≥').replace('!=', '≠').replace('-', '−').replace('*', '·')
    s = re.sub(r'sqrt\(([^()]*)\)', lambda m: '√' + (m.group(1) if len(m.group(1)) == 1 else '(' + m.group(1) + ')'), s)
    out, i = [], 0
    while i < len(s):
        ch = s[i]
        if ch == '^':
            j = i + 1
            if j < len(s) and s[j] == '{':
                k = s.find('}', j)
                k = len(s) if k < 0 else k
                sup, i = s[j + 1:k], k + 1
            else:
                m = re.match(r'[0-9a-zA-Z]+|−?[0-9]+', s[j:])
                sup = m.group(0) if m else ''
                i = j + len(sup)
            out += [(c, _kind(c, upright), True) for c in sup]
            continue
        out.append((ch, _kind(ch, upright), False))
        i += 1
    return out


def _kind(c, upright):
    if '가' <= c <= '힣' or c in '①②③④⑤⑥⑦⑧':
        return 'kr'
    if (c.isascii() and c.isalpha() or c in _GREEK) and not upright:
        return 'it'
    return 'rm'


def _width(s, size=FS, upright=False):
    w = 0.0
    for c, k, sup in _tokens(s, upright):
        cw = (1.0 if k == 'kr' else 0.5 if k == 'it' else 0.55 if c.isdigit() else 0.78 if c in _REL | _BIN else 0.4 if c in '()[]|,.' else 0.6)
        w += cw * size * (0.7 if sup else 1) + (2 * size * 0.28 if c in _REL else 2 * size * 0.18 if c in _BIN else 0)
    return w * 1.2


def mtext(s, x, y, anchor='start', size=FS, color=INK, upright=False, halo=True):
    """수식 라벨 하나를 <text> 로. 문자는 이탤릭(KaTeX_Math), 숫자·기호는 똑바로(KaTeX_Main), upright=True 면 모두 똑바로(점 이름)."""
    parts, prev, cur_sup, pending = [], None, False, 0.0
    for c, k, sup in _tokens(s, upright):
        fam = {'it': MATH, 'rm': ROMAN, 'kr': 'inherit'}[k]
        st = ' font-style="italic"' if k == 'it' else ''
        gap = 0.0
        if c in _REL:
            gap = size * 0.28
        elif c in _BIN and prev not in (None, '(', ',', ' ', '[') and prev not in _REL:
            gap = size * 0.18
        dx = pending + gap          # 관계·이항 기호 앞뒤 간격(한글 수식 간격), 부호 −는 숫자에 붙임
        pending = gap
        dy = ''
        fz = size
        if sup and not cur_sup:
            dy = f' dy="{-size * 0.42:.1f}"'
        elif not sup and cur_sup:
            dy = f' dy="{size * 0.42:.1f}"'
        if sup:
            fz = round(size * 0.7, 1)
        cur_sup = sup
        dxa = f' dx="{dx:.1f}"' if dx else ''
        parts.append(f'<tspan font-family="{fam}"{st} font-size="{fz}"{dy}{dxa}>{E(c)}</tspan>')
        prev = c
    body = "".join(parts)
    text = f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" fill="{color}">{body}</text>'
    if not halo:
        return text
    # 2026-12-21: 흰 테두리를 글자와 한 번에 그리면 옆 글자의 테두리가 앞 글자를 지운다(P( 가 F( 로 보임) → 테두리만 먼저, 글자는 그 위에
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" fill="#fff" {HALO}>{body}</text>' + text


# ───────────── 그래프 ─────────────
def graph(spec):
    x0, x1 = spec.get('x', [-5, 5])
    y0, y1 = spec.get('y', [-5, 5])
    W = FW - PAD_L - PAD_R
    H = FH - PAD_T - PAD_B
    sx = lambda x: PAD_L + (x - x0) / (x1 - x0) * W
    sy = lambda y: PAD_T + (y1 - y) / (y1 - y0) * H
    parts = [f'<defs><clipPath id="clip"><rect x="{PAD_L}" y="{PAD_T}" width="{W}" height="{H}"/></clipPath></defs>']
    labels = []
    boxes = []        # 놓은 글자 상자(겹침 피하기)
    strokes = []      # 그린 선 위 점들(화면 좌표, 라벨이 가리지 않게)
    has_x = y0 <= 0 <= y1
    has_y = x0 <= 0 <= x1
    ox, oy = sx(0), sy(0)

    def put(s, x, y, anchor='middle', upright=False, color=INK):
        w = _width(s, FS, upright)
        bx = x - (w / 2 if anchor == 'middle' else w if anchor == 'end' else 0)
        boxes.append((bx, y - FS * 0.8, bx + w, y + FS * 0.25))
        labels.append(mtext(s, x, y, anchor, color=color, upright=upright))

    # 축(검정, 화살표)
    if has_x:
        parts.append(f'<line x1="{PAD_L}" y1="{oy:.1f}" x2="{PAD_L + W}" y2="{oy:.1f}" stroke="{INK}" stroke-width="1.1" marker-end="url(#ar)"/>')
        strokes.append([(PAD_L + W * k / 60, oy) for k in range(61)])
        put('x', PAD_L + W - 5, oy + FS + 2, 'middle')
    if has_y:
        parts.append(f'<line x1="{ox:.1f}" y1="{PAD_T + H}" x2="{ox:.1f}" y2="{PAD_T}" stroke="{INK}" stroke-width="1.1" marker-end="url(#ar)"/>')
        strokes.append([(ox, PAD_T + H * k / 60) for k in range(61)])
        put('y', ox - 6, PAD_T + FS, 'end')
    if has_x and has_y:
        put('O', ox - 4, oy + FS + 1, 'end', upright=True)
    # 점근선·기준선(검정 점선) + 값(수식)
    asym = spec.get('asym') or {}
    dash = f'stroke="{INK}" stroke-width="0.9" stroke-dasharray="4 3"'
    for v in list(asym.get('x', [])) + list(spec.get('vlines', [])):
        if x0 < v < x1:
            parts.append(f'<line x1="{sx(v):.1f}" y1="{PAD_T}" x2="{sx(v):.1f}" y2="{PAD_T + H}" {dash}/>')
            strokes.append([(sx(v), PAD_T + H * k / 60) for k in range(61)])
            if v != 0:
                yy = oy + FS + 2 if has_x else PAD_T + H - 2
                put(_num(v), sx(v) + (4 if not has_x else 0), yy, 'middle' if has_x else 'start')
    for v in list(asym.get('y', [])) + list(spec.get('hlines', [])):
        if y0 < v < y1:
            parts.append(f'<line x1="{PAD_L}" y1="{sy(v):.1f}" x2="{PAD_L + W}" y2="{sy(v):.1f}" {dash}/>')
            strokes.append([(PAD_L + W * k / 60, sy(v)) for k in range(61)])
            if v != 0:
                if has_y:
                    put(_num(v), ox - 5, sy(v) + FS * 0.35, 'end')
                else:
                    put(f'y={_num(v)}', PAD_L + 3, sy(v) - 4, 'start')
    funcs = []
    for i, fs in enumerate(spec.get('f', [])):
        if isinstance(fs, str):
            fs = {'expr': fs}
        role = fs.get('role', 'main')
        color = fs.get('color') or {'sub': GRAY, 'answer': MAIN}.get(role, INK)
        width = 2.6 if role == 'answer' else 1.4 if role == 'sub' else 1.8
        funcs.append((_compile(fs['expr']), fs, color, width))
    # 두 곡선 사이 색칠(연보라)
    sh = spec.get('shade')
    if sh and len(funcs) >= 2:
        a, b = sh.get('between', [0, 1])
        fa, fb = funcs[a][0], funcs[b][0]
        lo, hi = sh.get('from', x0), sh.get('to', x1)
        xs = [lo + (hi - lo) * k / 200 for k in range(201)]
        top = [(x, fa(x)) for x in xs]
        bot = [(x, fb(x)) for x in reversed(xs)]
        if all(v is not None for _, v in top + bot):
            pts = ' '.join(f'{sx(x):.1f},{sy(y):.1f}' for x, y in top + bot)
            parts.insert(1, f'<polygon points="{pts}" fill="{TINT}" clip-path="url(#clip)"/>')
    # 곡선(끊기는 곳은 나눠 그림)
    n = 900
    curves = []
    for f, fs, color, width in funcs:
        d0, d1 = fs.get('domain', [x0, x1])
        lo, hi = max(x0, d0), min(x1, d1)
        segs, cur, prev = [], [], None
        for k in range(n + 1):
            x = lo + (hi - lo) * k / n
            y = f(x)
            jump = prev is not None and y is not None and abs(y - prev) > (y1 - y0) * 1.5
            if y is None or jump or abs(y) > 1e6:
                if len(cur) > 1:
                    segs.append(cur)
                cur = [] if y is None or abs(y) > 1e6 else [(x, y)]
            else:
                cur.append((x, y))
            prev = y
        if len(cur) > 1:
            segs.append(cur)
        for seg in segs:
            pts = ' '.join(f'{sx(x):.1f},{sy(max(min(y, y1 + (y1 - y0)), y0 - (y1 - y0))):.1f}' for x, y in seg)
            parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" clip-path="url(#clip)"/>')
            strokes.append([(sx(x), sy(y)) for x, y in seg if y0 <= y <= y1])
        curves.append((f, fs, color, segs))
    # 선분 + 길이 라벨(선분 가운데, 수직으로 살짝 띄움)
    for sg in spec.get('segments', []):
        ax, ay, bx, by = sg[:4]
        X1, Y1, X2, Y2 = sx(ax), sy(ay), sx(bx), sy(by)
        parts.append(f'<line x1="{X1:.1f}" y1="{Y1:.1f}" x2="{X2:.1f}" y2="{Y2:.1f}" stroke="{INK}" stroke-width="1.4"/>')
        strokes.append([(X1 + (X2 - X1) * k / 40, Y1 + (Y2 - Y1) * k / 40) for k in range(41)])
        if len(sg) > 4 and sg[4]:
            L = math.hypot(X2 - X1, Y2 - Y1) or 1
            nx, ny = -(Y2 - Y1) / L, (X2 - X1) / L
            if ny > 0:          # 위쪽(화면 y 작은 쪽)으로 띄우는 것을 먼저
                nx, ny = -nx, -ny
            mx, my = (X1 + X2) / 2, (Y1 + Y2) / 2
            off = 4 + FS * 0.45
            put(str(sg[4]), mx + nx * off, my + ny * off + FS * 0.35, 'middle')
    # 점: 교점(처음 두 곡선) + 직접 준 점
    pts = [list(p) for p in spec.get('points', [])]
    if spec.get('intersect') and len(funcs) >= 2:
        f, g = funcs[0][0], funcs[1][0]
        d = lambda x: (f(x) - g(x)) if f(x) is not None and g(x) is not None else None
        m = 4000
        prev = None
        for k in range(m + 1):
            x = x0 + (x1 - x0) * k / m
            v = d(x)
            if prev is not None and v is not None and prev[1] * v <= 0 and abs(prev[1] - v) < (y1 - y0):
                a, b = prev[0], x
                for _ in range(60):
                    c = (a + b) / 2
                    dc = d(c)
                    if dc is None:
                        break
                    if d(a) * dc <= 0:
                        b = c
                    else:
                        a = c
                xr = (a + b) / 2
                yr = f(xr)
                if yr is not None and y0 <= yr <= y1 and not any(abs(xr - q[0]) < 1e-6 for q in pts):
                    pts.append([xr, yr, ''])
            prev = (x, v) if v is not None else None
    for p in pts:
        x, y = p[0], p[1]
        nm = p[2] if len(p) > 2 else ''
        opened = len(p) > 3 and p[3] == 'open'
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            continue
        parts.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="3" fill="{"#fff" if opened else INK}" stroke="{INK}" stroke-width="1.2"/>')
        boxes.append((sx(x) - 3, sy(y) - 3, sx(x) + 3, sy(y) + 3))
        if nm:
            _place(nm, sx(x), sy(y), boxes, strokes, labels, upright=True, dist=5)
    # 식 라벨: 그 곡선 바로 옆, 다른 선·글자를 가리지 않는 자리(오른쪽 끝 근처부터 찾는다)
    for f, fs, color, segs in curves:
        lab = fs.get('label')
        if not lab:
            continue
        vis = [(sx(x), sy(y)) for seg in segs for x, y in seg if y0 + (y1 - y0) * .06 < y < y1 - (y1 - y0) * .06]
        if fs.get('labelAt') is not None and f(fs['labelAt']) is not None:
            at = fs['labelAt']
            vis = [(sx(at), sy(f(at)))] + vis
        else:
            vis = vis[int(len(vis) * .93)::-1] + vis[int(len(vis) * .93) + 1:]
        _curve_label(lab, vis, boxes, strokes, labels, color if fs.get('color') else INK)
    return _wrap(parts + labels, spec.get('caption'))


def _free(b, boxes, strokes, pad=1.5):
    x0, y0, x1, y1 = b
    if x0 < 2 or y0 < 2 or x1 > FW - 2 or y1 > FH - 2:
        return False
    if any(x0 - pad < q[2] and q[0] < x1 + pad and y0 - pad < q[3] and q[1] < y1 + pad for q in boxes):
        return False
    return not any(x0 - pad < px < x1 + pad and y0 - pad < py < y1 + pad for st in strokes for px, py in st)


def _place(s, px, py, boxes, strokes, labels, upright=False, dist=5, color=INK):
    """점 (px,py) 둘레에서 비어 있는 첫 자리에 글자를 단다(오른쪽 아래 → 오른쪽 위 → 왼쪽 위 …)."""
    w, h = _width(s, FS, upright), FS * 1.05
    for d in (dist, dist * 1.6, dist * 2.4):
        for ax, ay in ((1, 1), (1, -1), (-1, -1), (-1, 1), (0, -1), (0, 1), (1, 0), (-1, 0)):
            bx = px + ax * d - (0 if ax > 0 else w if ax < 0 else w / 2)
            by = py + ay * d - (0 if ay > 0 else h if ay < 0 else h / 2)
            b = (bx, by, bx + w, by + h)
            if _free(b, boxes, strokes):
                boxes.append(b)
                labels.append(mtext(s, bx, by + h * 0.78, 'start', color=color, upright=upright))
                return
    bx, by = px + dist, py + dist
    boxes.append((bx, by, bx + w, by + h))
    labels.append(mtext(s, bx, by + h * 0.78, 'start', color=color, upright=upright))


def _curve_label(s, vis, boxes, strokes, labels, color):
    """곡선 위 자리 후보마다 법선 양쪽으로 3~8px 띄운 상자를 시험해, 선·글자와 겹치지 않는 가장 가까운 자리에 단다."""
    w, h = _width(s), FS * 1.05
    if len(vis) < 2:
        return
    def cands(gap):
        for i in range(0, len(vis), 6):
            px, py = vis[i]
            qx, qy = vis[min(i + 2, len(vis) - 1)]
            rx, ry = vis[max(i - 2, 0)]
            tx, ty = qx - rx, qy - ry
            L = math.hypot(tx, ty) or 1
            nx, ny = -ty / L, tx / L
            for sgn in (1, -1):
                ux, uy = nx * sgn, ny * sgn
                d = gap + w / 2 * abs(ux) + h / 2 * abs(uy) + 1   # 상자 가장자리가 곡선에서 gap 만큼 떨어지게
                cx, cy = px + ux * d, py + uy * d
                yield (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    for gap in (3, 5, 8, 12):
        for b in cands(gap):
            if _free(b, boxes, strokes, pad=1.0):
                boxes.append(b)
                labels.append(mtext(s, (b[0] + b[2]) / 2, b[1] + h * 0.78, 'middle', color=color))
                return
    # 빈 자리가 없으면: 그림 밖으로 나가지 않고 다른 글자와 겹치지 않는 가장 가까운 자리(선은 흰 테두리로 덮임)
    for gap in (3, 5, 8):
        for b in cands(gap):
            if _free(b, boxes, [], pad=1.0):
                boxes.append(b)
                labels.append(mtext(s, (b[0] + b[2]) / 2, b[1] + h * 0.78, 'middle', color=color))
                return


def _wrap(parts, caption):
    global _UID
    _UID += 1
    u = f'f{_UID}-'
    parts = [s.replace('id="', f'id="{u}').replace('url(#', f'url(#{u}') for s in parts]
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{FW}" height="{FH}" viewBox="0 0 {FW} {FH}" '
           f'style="font-family:inherit;display:block;margin:0 auto">'
           f'<defs><marker id="{u}ar" markerWidth="9" markerHeight="9" refX="7" refY="3.5" orient="auto" markerUnits="userSpaceOnUse">'
           f'<path d="M0,0 L7,3.5 L0,7 Z" fill="{INK}"/></marker></defs>'
           + ''.join(parts) + '</svg>')
    cap = f'<div class="cap">{E(caption)}</div>' if caption else ''
    return f'<div class="fig">{svg}{cap}</div>'


# ───────────── 벤다이어그램 ─────────────
def venn(spec):
    sets = list(spec.get('sets', ['A', 'B']))[:3]
    counts = spec.get('counts') or {}
    if spec.get('numbered'):   # 칸 번호 자동: 많이 겹칠수록 우선(2026-12-05 선생님 기준) — 적어 준 counts 가 있으면 그 칸은 그대로
        order = ['ABC', 'AB', 'AC', 'BC', 'A', 'B', 'C', 'U'] if len(sets) == 3 else ['AB', 'A', 'B', 'U']
        circled = '①②③④⑤⑥⑦⑧'
        counts = {**{k: circled[i] for i, k in enumerate(order)}, **counts}
    shade = set(spec.get('shade') or [])
    uni = spec.get('universe', 'U')
    W, H = FW, FH
    RX0, RY0, RX1, RY1 = 6, 6, W - 6, H - 6
    if len(sets) == 2:
        r = 62
        cs = {sets[0]: (W / 2 - 40, H / 2 + 4), sets[1]: (W / 2 + 40, H / 2 + 4)}
    else:
        r = 56
        cs = {sets[0]: (W / 2 - 36, H / 2 - 16), sets[1]: (W / 2 + 36, H / 2 - 16), sets[2]: (W / 2, H / 2 + 42)}
    keys = 'ABC'[:len(sets)]
    name = dict(zip(keys, sets))
    circ = lambda k, **a: f'<circle cx="{cs[name[k]][0]:.1f}" cy="{cs[name[k]][1]:.1f}" r="{r}" ' + ' '.join(f'{k2.replace("_", "-")}="{v}"' for k2, v in a.items()) + '/>'
    defs = ''.join(f'<clipPath id="c{k}">{circ(k)}</clipPath>' for k in keys)
    defs += ''.join(f'<mask id="m{k}"><rect width="{W}" height="{H}" fill="#fff"/>{circ(k, fill="#000")}</mask>' for k in keys)
    parts = [f'<defs>{defs}</defs>', f'<rect x="{RX0}" y="{RY0}" width="{RX1 - RX0}" height="{RY1 - RY0}" fill="{TINT if "U" in shade else "#fff"}" stroke="{INK}" stroke-width="1.2"/>']
    if 'U' in shade:   # 바깥 색칠: 원 안은 흰색으로 덮음
        parts += [circ(k, fill='#fff') for k in keys]
    def region(code):
        inside = list(code)
        outside = [k for k in keys if k not in inside]
        el = f'<rect width="{W}" height="{H}" fill="{TINT}"/>'
        for k in outside:
            el = f'<g mask="url(#m{k})">{el}</g>'
        for k in inside:
            el = f'<g clip-path="url(#c{k})">{el}</g>'
        return el
    for code in shade:
        if code != 'U' and set(code) <= set(keys):
            parts.append(region(''.join(sorted(code))))
    parts += [circ(k, fill='none', stroke=INK, stroke_width='1.4') for k in keys]
    labels = [mtext(uni, RX0 + 8, RY0 + FS + 4, 'start')]
    for i, k in enumerate(keys):   # 집합 이름: 원 밖, 경계 바로 옆
        cx, cy = cs[name[k]]
        ang = {0: (-0.72, -0.72), 1: (0.72, -0.72), 2: (-0.95, 0.42)}[i] if len(keys) == 3 else ((-0.72, -0.72) if i == 0 else (0.72, -0.72))
        tx, ty = cx + ang[0] * (r + 7), cy + ang[1] * (r + 7)
        labels.append(mtext(name[k], tx, ty + FS * 0.35, 'end' if ang[0] < 0 else 'start'))
    # 칸 글자: 그 칸 안에서 경계(원·사각형)와 가장 먼 자리 = 칸의 가운데
    def code_of(x, y):
        c = ''.join(k for k in keys if math.hypot(x - cs[name[k]][0], y - cs[name[k]][1]) < r)
        return c or 'U'
    def clearance(x, y):
        d = min(abs(math.hypot(x - cs[name[k]][0], y - cs[name[k]][1]) - r) for k in keys)
        return min(d, x - RX0, RX1 - x, y - RY0, RY1 - y)
    best = {}
    for gx in range(RX0 + 4, RX1 - 3, 3):
        for gy in range(RY0 + 4, RY1 - 3, 3):
            c = code_of(gx, gy)
            if c == 'U' and gx < RX0 + 30 and gy < RY0 + 28:   # 전체집합 이름 자리는 비움
                continue
            v = clearance(gx, gy)
            if v > best.get(c, (-1,))[0]:
                best[c] = (v, gx, gy)
    for code, text in counts.items():
        key = 'U' if code == 'U' else ''.join(sorted(code))
        if key in best:
            _, x, y = best[key]
            labels.append(mtext(str(text), x, y + FS * 0.35, 'middle'))
    return _wrap(parts + labels, spec.get('caption'))


FIG = re.compile(r'^\s*\[(그래프|벤다이어그램)\]\s*(\{.*\})\s*$')


def figure_html(line):
    """'[그래프] {...}' 줄이면 그림 HTML, 아니면 None. JSON·식 오류는 ValueError."""
    m = FIG.match(line)
    if not m:
        return None
    try:
        spec = json.loads(m.group(2))
    except json.JSONDecodeError as e:
        raise ValueError(f'[{m.group(1)}] JSON 오류: {e}')
    return graph(spec) if m.group(1) == '그래프' else venn(spec)


_KATEX = 'https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/fonts/'
CSS = ('@font-face{font-family:KaTeX_Math;font-style:italic;font-weight:400;font-display:block;'
       f'src:url({_KATEX}KaTeX_Math-Italic.woff2) format("woff2")}}'
       '@font-face{font-family:KaTeX_Main;font-style:normal;font-weight:400;font-display:block;'
       f'src:url({_KATEX}KaTeX_Main-Regular.woff2) format("woff2")}}'
       '.fig svg{width:100%;height:auto}.fig{margin:6px 0 4px;padding:4px 0 2px;background:#fff;border:1px solid #ece9f3;border-radius:8px}'
       '.fig .cap{text-align:center;font-size:12.5px;color:#6b6780;margin-top:2px}')
