"""전체 피드백 페이지에 '번호를 누르면 그 문제와 내 풀이 사진' 을 넣는다(2026-12-20 선생님 지시, 장지후 시범 뒤 자동 루틴에 적용).

사용: python tools/add_solutions.py <페이지.html> <영역.json> [--sheet <확인용.jpg>] [--dry]
영역.json:
  {"photos": [["<사진1 띠1 경로>", "<띠2>", ...], ["<사진2 띠1>", ...], ...],
   "crops": {"5": [사진번호, 시작띠, 시작y, 끝띠, 끝y, 왼쪽x, 오른쪽x], ...}}
  - 사진번호·띠 번호는 1부터. get_submission 이 imageOffset 마다 위→아래 띠로 주는 이미지 파일 경로를 그 순서대로 적는다.
  - y 는 그 띠 높이에 대한 비율(0~1), x 는 폭에 대한 비율(0~1). 영역 = 인쇄된 문제 번호 줄부터 그 문제 손풀이 끝까지.
  - 영역을 정하지 못한 문항은 적지 않는다(그 문항은 단추가 생기지 않음).
--sheet: 잘라낸 영역을 번호와 함께 한 장에 모은 확인용 그림(루틴이 Read 로 보고 잘림·섞임을 확인).
--dry: 페이지는 바꾸지 않고 확인용 그림만 만든다.
출력(표준출력): {"ok": true, "added": [번호...], "skipped": [...]} JSON
사진은 페이지 옆 <페이지이름>.sol/<번호>.webp 로 저장한다(2026-12-23: 페이지 안에 넣으면 용량이 1/3 늘어남).
publish_page.py 가 페이지와 함께 올리고, 90일 정리 때 함께 지운다.
"""
import io
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageStat

W = 1568
QUALITY = 45
GONE = "this.outerHTML='<p>사진 보관 기간이 지났습니다.</p>'"


def overlap(a, b):
    """b 의 윗부분이 a 의 어느 높이에서 시작하는지(이웃 띠 겹침) 찾는다(PIL 만 사용)."""
    ga = a.convert('L').resize((W // 4, a.height // 4))
    gb = b.convert('L').resize((W // 4, b.height // 4))
    bw = ga.width - 50
    band = gb.crop((25, 2, 25 + bw, 32))
    best, by = None, ga.height
    for y in range(0, ga.height - 30):
        d = ImageStat.Stat(ImageChops.difference(ga.crop((25, y, 25 + bw, y + 30)), band)).mean[0]
        if best is None or d < best:
            best, by = d, y
    return (by - 2) * 4, best


def stitch(paths):
    S = [Image.open(p).convert('RGB') for p in paths]
    S = [s if s.width == W else s.resize((W, round(s.height * W / s.width)), Image.LANCZOS) for s in S]
    off = [0]
    for j in range(1, len(S)):
        y, d = overlap(S[j - 1], S[j])
        if d > 25:  # 겹침을 못 찾으면 그냥 이어 붙인다
            y = S[j - 1].height
        off.append(off[-1] + y)
    im = Image.new('RGB', (W, off[-1] + S[-1].height), 'white')
    for s, o in zip(S, off):
        im.paste(s, (0, o))
    return im, off, [s.height for s in S]


def main():
    a = sys.argv[1:]
    page, spec = a[0], a[1]
    sheet = a[a.index('--sheet') + 1] if '--sheet' in a else None
    dry = '--dry' in a
    J = json.load(open(spec, encoding='utf-8'))
    photos = [stitch(p) for p in J['photos']]
    D, RAW, skipped, thumbs = {}, {}, [], []
    folder = Path(page).with_suffix('.sol')
    for k, c in sorted(J['crops'].items(), key=lambda x: int(x[0])):
        try:
            p, s1, f1, s2, f2, x0, x1 = c
            im, off, hs = photos[p - 1]
            y0 = round(off[s1 - 1] + f1 * hs[s1 - 1]); y1 = round(off[s2 - 1] + f2 * hs[s2 - 1])
            box = (round(x0 * W), y0, round(x1 * W), y1)
            if box[2] - box[0] < 200 or box[3] - box[1] < 120:
                raise ValueError('영역이 너무 작음')
            cr = im.crop(box)
            cr = cr.resize((720, round(cr.height * 720 / cr.width)), Image.LANCZOS)
            b = io.BytesIO()
            try:
                cr.save(b, 'WEBP', quality=QUALITY, method=6); mt = 'webp'
            except Exception:
                b = io.BytesIO(); cr.save(b, 'JPEG', quality=60); mt = 'jpg'
            n = f'{int(k)}.{mt}'
            RAW[n] = b.getvalue(); D[str(int(k))] = f'{folder.name}/{n}'
            t = cr.resize((300, round(cr.height * 300 / cr.width))).crop((0, 0, 300, 560))
            ImageDraw.Draw(t).text((6, 4), str(int(k)), fill=(220, 0, 0))
            thumbs.append(t)
        except Exception as e:
            skipped.append([k, str(e)])
    if sheet and thumbs:
        cols = 7; rows = (len(thumbs) + cols - 1) // cols
        o = Image.new('RGB', (cols * 304, rows * 564), 'white')
        for i, t in enumerate(thumbs):
            o.paste(t, ((i % cols) * 304, (i // cols) * 564))
        o.save(sheet, quality=80)
    if dry:
        print(json.dumps({'ok': True, 'dry': True, 'added': sorted(D, key=int), 'skipped': skipped}, ensure_ascii=False)); return
    h = open(page, encoding='utf-8').read()
    if 'details class="ms"' in h:
        print(json.dumps({'ok': False, 'error': '이미 사진이 들어간 페이지'}, ensure_ascii=False)); return
    css = ('<style>details.ms{margin:8px 0 4px}details.ms summary{cursor:pointer;display:inline-block;font-weight:700;font-size:13px;'
           'padding:5px 10px;border:1.3px solid #111;background:#fff;border-radius:4px;list-style:none}'
           'details.ms summary::-webkit-details-marker{display:none}details.ms[open] summary{background:#111;color:#fff}'
           'details.ms img,.mv img{display:block;width:100%;margin-top:8px;border:1px solid #999;border-radius:4px}'
           'button.chip{font:inherit;cursor:pointer;border:1.3px solid #111;background:#fff}button.chip.on{background:#111;color:#fff}'
           '.mv{margin-top:10px;background:#fff;padding:8px;border:1.3px solid #111;border-radius:4px}'
           '.mvh{display:flex;justify-content:space-between;align-items:center;font-size:14px}'
           '.mvh button{font:inherit;font-size:12px;border:1px solid #111;background:#fff;padding:3px 8px;cursor:pointer}'
           '.tip{font-size:12px;color:#444;margin:6px 0 2px}</style>')
    h = h.replace('</head>', css + '</head>', 1)
    h = re.sub(r'<span class="no">(\d+)번</span>', lambda m: m.group(0) + (
        f'<details class="ms"><summary>📷 문제와 내 풀이 보기</summary><img loading="lazy" src="{D[m.group(1)]}" alt="{m.group(1)}번 문제와 내 풀이" onerror="{GONE}"></details>'
        if m.group(1) in D else ''), h)

    def chips(m):
        inner = re.sub(r'<span class="chip">(\d+)번</span>', lambda c: (
            f'<button type="button" class="chip ck" data-n="{c.group(1)}">{c.group(1)}번</button>' if c.group(1) in D else c.group(0)), m.group(0))
        if inner == m.group(0):
            return inner
        return ('<div class="tip">번호를 누르면 그 문제와 내 풀이 사진이 나옵니다.</div>' + inner +
                '<div class="mv" hidden><div class="mvh"><b></b><button type="button" class="mvx">닫기</button></div><img alt="" onerror="this.alt=\'사진 보관 기간이 지났습니다.\'"></div>')
    h = re.sub(r'<div class="chips">.*?</div>', chips, h, flags=re.S)
    used = sorted(set(re.findall(r'data-n="(\d+)"', h)), key=int)
    js = ('<script>const SOL={' + ','.join(f'{n}:"{D[n]}"' for n in used) + '};'
          "document.querySelectorAll('button.ck').forEach(b=>b.addEventListener('click',()=>{const box=b.closest('.box'),"
          "v=box.querySelector('.mv'),n=b.dataset.n,on=b.classList.contains('on');box.querySelectorAll('button.ck').forEach(x=>x.classList.remove('on'));"
          "if(on){v.hidden=true;return}b.classList.add('on');v.querySelector('b').textContent=n+'번 문제와 내 풀이';const i=v.querySelector('img');"
          "i.src=SOL[n];i.alt=n+'번 문제와 내 풀이';v.hidden=false;v.scrollIntoView({behavior:'smooth',block:'nearest'})}));"
          "document.querySelectorAll('.mvx').forEach(x=>x.addEventListener('click',()=>{const v=x.closest('.mv');v.hidden=true;"
          "v.closest('.box').querySelectorAll('button.ck').forEach(b=>b.classList.remove('on'))}));</script>")
    h = h.replace('</body>', js + '</body>', 1)
    if RAW:
        folder.mkdir(exist_ok=True)
        for n, raw in RAW.items():
            (folder / n).write_bytes(raw)
    open(page, 'w', encoding='utf-8', newline='\n').write(h)
    added = sorted(set(used) | set(re.findall(r'alt="(\d+)번 문제와 내 풀이" onerror', h)), key=int)
    print(json.dumps({'ok': True, 'added': added, 'skipped': skipped}, ensure_ascii=False))


if __name__ == '__main__':
    main()
