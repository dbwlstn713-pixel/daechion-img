"""풀이 그림 속 그래프·벤다이어그램(2026-12-05 선생님 지시: 그래프·벤다이어그램 문제는 그림으로 첨삭).

초안에서 한 줄로 쓴다(JSON). 그 줄이 그 자리에 그림으로 들어간다.
  [그래프] {"x":[-4,6],"y":[-5,6],
            "f":[{"expr":"2/x-2","label":"y=f(x)"},{"expr":"-2/(x-2)+2","label":"y=g(x)"}],
            "asym":{"x":[0,2],"y":[-2,2]}, "intersect":true, "points":[[1,2,"P"]], "caption":"k=-2일 때"}
     - expr: x 의 식(파이썬 문법, ^ 는 거듭제곱으로 바꿈). sqrt·abs·log·exp·sin·cos·tan·pi·e 사용 가능.
       "domain":[a,b] 로 그리는 범위 제한(무리함수 등).
     - asym: 점근선(점선). intersect: 처음 두 곡선의 교점을 계산해 점과 x좌표로 표시.
     - points: [x, y, 이름] 직접 표시할 점. vlines/hlines: 그 밖의 세로·가로 점선 [값,...].
     - shade: {"between":[0,1],"from":a,"to":b} 두 곡선 사이 색칠(넓이 문제).
  [벤다이어그램] {"sets":["A","B"], "counts":{"A":"13","AB":"7","B":"8","U":"12"}, "shade":["AB"], "caption":"…"}
     - 집합 2개(A·B) 또는 3개(A·B·C). 영역 이름: A, B, C(그 집합에만), AB, AC, BC(두 집합에만), ABC, U(어디에도 없음).
     - counts: 영역에 쓸 글(원소 개수·미지수 식·원소). numbered: true 면 칸 번호를 많이 겹치는 칸부터 ①…(세 집합 ABC=①, AB②, AC③, BC④, A⑤, B⑥, C⑦, U⑧ / 두 집합 AB①, A②, B③, U④).
       shade: 색칠할 영역(선생님은 연산 문제에 색칠하지 않고 번호로 판단 — 기본은 쓰지 않음). 전체집합 이름은 "universe"(기본 U).
글자는 SVG 글자(KaTeX 아님) — 라벨은 짧게(y=f(x), P, 2 같은 것).
"""
import json
import math
import re
from html import escape as E

_UID = 0
COLORS = ['#5b3a9e', '#e0533d', '#1f8a4c', '#2f6fd6']
FW, FH = 352, 216          # 그림 크기(px) — 카드 폭 400 안에 맞춤
PAD_L, PAD_R, PAD_T, PAD_B = 8, 8, 8, 8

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


def _ticks(lo, hi):
    span = hi - lo
    step = 1
    for s in (1, 2, 5, 10, 20, 50, 100):
        if span / s <= 12:
            step = s
            break
    t = math.ceil(lo / step) * step
    out = []
    while t <= hi + 1e-9:
        out.append(t)
        t += step
    return out


def _num(v):
    v = round(v, 2)
    return str(int(v)) if v == int(v) else f'{v:g}'


def graph(spec):
    x0, x1 = spec.get('x', [-5, 5])
    y0, y1 = spec.get('y', [-5, 5])
    W = FW - PAD_L - PAD_R
    H = FH - PAD_T - PAD_B
    sx = lambda x: PAD_L + (x - x0) / (x1 - x0) * W
    sy = lambda y: PAD_T + (y1 - y) / (y1 - y0) * H
    parts = [f'<defs><clipPath id="clip"><rect x="{PAD_L}" y="{PAD_T}" width="{W}" height="{H}"/></clipPath></defs>']
    # 눈금 격자·축
    for t in _ticks(x0, x1):
        parts.append(f'<line x1="{sx(t):.1f}" y1="{PAD_T}" x2="{sx(t):.1f}" y2="{PAD_T + H}" stroke="#f0eef5"/>')
    for t in _ticks(y0, y1):
        parts.append(f'<line x1="{PAD_L}" y1="{sy(t):.1f}" x2="{PAD_L + W}" y2="{sy(t):.1f}" stroke="#f0eef5"/>')
    if y0 <= 0 <= y1:
        parts.append(f'<line x1="{PAD_L}" y1="{sy(0):.1f}" x2="{PAD_L + W}" y2="{sy(0):.1f}" stroke="#555" stroke-width="1.2" marker-end="url(#ar)"/>')
        parts.append(f'<text x="{PAD_L + W - 4}" y="{sy(0) - 5:.1f}" font-size="12" text-anchor="end" fill="#555" font-style="italic">x</text>')
    if x0 <= 0 <= x1:
        parts.append(f'<line x1="{sx(0):.1f}" y1="{PAD_T + H}" x2="{sx(0):.1f}" y2="{PAD_T}" stroke="#555" stroke-width="1.2"/>')
        parts.append(f'<text x="{sx(0) + 5:.1f}" y="{PAD_T + 11}" font-size="12" fill="#555" font-style="italic">y</text>')
        if y0 <= 0 <= y1:
            parts.append(f'<text x="{sx(0) - 4:.1f}" y="{sy(0) + 13:.1f}" font-size="11" text-anchor="end" fill="#777">O</text>')
    # 점근선·보조선
    asym = spec.get('asym') or {}
    dash = 'stroke="#8a86a0" stroke-width="1.1" stroke-dasharray="5 4"'
    labels = []
    for v in list(asym.get('x', [])) + list(spec.get('vlines', [])):
        if x0 < v < x1:
            parts.append(f'<line x1="{sx(v):.1f}" y1="{PAD_T}" x2="{sx(v):.1f}" y2="{PAD_T + H}" {dash}/>')
            if v != 0:
                labels.append(f'<text x="{sx(v) + 3:.1f}" y="{sy(0) + 13 if y0 <= 0 <= y1 else PAD_T + H - 3:.1f}" font-size="11" fill="#6b6780">{_num(v)}</text>')
    for v in list(asym.get('y', [])) + list(spec.get('hlines', [])):
        if y0 < v < y1:
            parts.append(f'<line x1="{PAD_L}" y1="{sy(v):.1f}" x2="{PAD_L + W}" y2="{sy(v):.1f}" {dash}/>')
            if v != 0:
                labels.append(f'<text x="{PAD_L + 3:.1f}" y="{sy(v) - 4:.1f}" font-size="11" fill="#6b6780" stroke="#fff" stroke-width="3" paint-order="stroke">y={_num(v)}</text>')
    funcs = []
    for i, fs in enumerate(spec.get('f', [])):
        if isinstance(fs, str):
            fs = {'expr': fs}
        funcs.append((_compile(fs['expr']), fs, fs.get('color') or COLORS[i % len(COLORS)]))
    # 두 곡선 사이 색칠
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
            parts.append(f'<polygon points="{pts}" fill="#5b3a9e" fill-opacity=".15" clip-path="url(#clip)"/>')
    # 곡선(끊기는 곳은 나눠 그림)
    n = 900
    for f, fs, color in funcs:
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
            parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.2" stroke-linejoin="round" clip-path="url(#clip)"/>')
        lab = fs.get('label')
        if lab:
            at = fs.get('labelAt')
            if at is None:   # 곡선이 그림 안에 보이는 오른쪽 끝 근처
                cands = [(x, y) for seg in segs for x, y in seg if y0 + (y1 - y0) * .08 < y < y1 - (y1 - y0) * .08]
                at = cands[int(len(cands) * .93)] if cands else None
            else:
                at = (at, f(at))
            if at and at[1] is not None:
                right = sx(at[0]) > FW - 70
                labels.append(f'<text x="{sx(at[0]) + (-4 if right else 4):.1f}" y="{sy(at[1]) - 6:.1f}" text-anchor="{"end" if right else "start"}" font-size="12.5" font-weight="700" fill="{color}" stroke="#fff" stroke-width="3" paint-order="stroke">{E(lab)}</text>')
    # 교점(처음 두 곡선)
    pts = [tuple(p) for p in spec.get('points', [])]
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
                    pts.append((xr, yr, ''))
            prev = (x, v) if v is not None else None
    for p in pts:
        x, y = p[0], p[1]
        name = p[2] if len(p) > 2 else ''
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            continue
        parts.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="4" fill="#fff" stroke="#1f1d2b" stroke-width="1.8"/>')
        if name:
            labels.append(f'<text x="{sx(x) + 6:.1f}" y="{sy(y) + 14:.1f}" font-size="12" font-weight="700" fill="#1f1d2b" stroke="#fff" stroke-width="3" paint-order="stroke">{E(str(name))}</text>')
    return _wrap(parts + labels, spec.get('caption'))


def _wrap(parts, caption):
    global _UID
    _UID += 1
    u = f'f{_UID}-'
    parts = [s.replace('id="', f'id="{u}').replace('url(#', f'url(#{u}') for s in parts]
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{FW}" height="{FH}" viewBox="0 0 {FW} {FH}" '
           f'style="font-family:inherit;display:block;margin:0 auto">'
           f'<defs><marker id="{u}ar" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto"><path d="M0,0 L6,3 L0,6" fill="none" stroke="#555"/></marker></defs>'
           + ''.join(parts) + '</svg>')
    cap = f'<div class="cap">{E(caption)}</div>' if caption else ''
    return f'<div class="fig">{svg}{cap}</div>'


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
    parts = [f'<defs>{defs}</defs>', f'<rect x="6" y="6" width="{W - 12}" height="{H - 12}" rx="6" fill="{"#e6dcf6" if "U" in shade else "#fff"}" stroke="#555" stroke-width="1.4"/>']
    if 'U' in shade:   # 바깥 색칠: 원 안은 흰색으로 덮음
        parts += [circ(k, fill='#fff') for k in keys]
    fill = '#c9b4ec'
    def region(code):
        inside = list(code)
        outside = [k for k in keys if k not in inside]
        el = f'<rect width="{W}" height="{H}" fill="{fill}"/>'
        for k in outside:
            el = f'<g mask="url(#m{k})">{el}</g>'
        for k in inside:
            el = f'<g clip-path="url(#c{k})">{el}</g>'
        return el
    for code in shade:
        if code != 'U' and set(code) <= set(keys):
            parts.append(region(''.join(sorted(code))))
    parts += [circ(k, fill='none', stroke=COLORS[i], stroke_width='2.2') for i, k in enumerate(keys)]
    parts.append(f'<text x="16" y="24" font-size="14" font-weight="700" fill="#555">{E(uni)}</text>')
    for i, k in enumerate(keys):
        cx, cy = cs[name[k]]
        dx = {0: -1, 1: 1, 2: 0}[i] if len(keys) == 3 else (-1 if i == 0 else 1)
        dy = -1 if (len(keys) == 2 or i < 2) else 1
        tx, ty = cx + dx * r * .78, cy + dy * r * .95
        if len(keys) == 3 and i == 2:   # C 는 왼쪽 아래(테두리와 겹치지 않게)
            tx, ty = cx - r * 1.05, cy + r * .55
        parts.append(f'<text x="{tx:.1f}" y="{ty + (4 if dy > 0 else -2):.1f}" font-size="15" font-weight="800" text-anchor="middle" fill="{COLORS[i]}">{E(name[k])}</text>')
    # 영역 글자 위치
    if len(keys) == 2:
        (ax, ay), (bx, by) = cs[name['A']], cs[name['B']]
        pos = {'A': (ax - 30, ay), 'B': (bx + 30, by), 'AB': ((ax + bx) / 2, ay), 'U': (W - 34, H - 22)}
    else:
        (ax, ay), (bx, by), (cx, cy) = (cs[name[k]] for k in 'ABC')
        g = ((ax + bx + cx) / 3, (ay + by + cy) / 3)
        pos = {'A': (ax - 26, ay - 10), 'B': (bx + 26, by - 10), 'C': (cx, cy + 28), 'AB': ((ax + bx) / 2, ay - 22),
               'AC': ((ax + cx) / 2 - 16, (ay + cy) / 2 + 8), 'BC': ((bx + cx) / 2 + 16, (by + cy) / 2 + 8), 'ABC': (g[0], g[1] + 2), 'U': (W - 30, H - 20)}
    for code, text in counts.items():
        key = 'U' if code == 'U' else ''.join(sorted(code))
        if key in pos:
            x, y = pos[key]
            parts.append(f'<text x="{x:.1f}" y="{y + 5:.1f}" font-size="14" font-weight="700" text-anchor="middle" fill="#1f1d2b">{E(str(text))}</text>')
    return _wrap(parts, spec.get('caption'))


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


CSS = '.fig svg{width:100%;height:auto}.fig{margin:6px 0 4px;padding:4px 0 2px;background:#fff;border:1px solid #ece9f3;border-radius:8px}.fig .cap{text-align:center;font-size:12.5px;color:#6b6780;margin-top:2px}'
