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
출력(표준출력): {"ok": true, "added": [번호...], "wrongMissing": [사진이 없는 틀린 문제 번호...], "skipped": [...]} JSON (--dry 도 같음)
2026-12-24: 틀린 문제의 사진은 처음부터 펼쳐 두고(점검 필요·맞은 문제는 접어 둠), 사진이 없는 틀린 문제에는
'사진에서 이 문제를 찾지 못했습니다.' 한 줄을 넣는다. 사진 자리는 크기를 미리 잡고, 못 불러오면 몇 번 다시 불러 본다.
사진은 페이지 옆 <페이지이름>.sol/<번호>.webp 로 저장한다(2026-12-23: 페이지 안에 넣으면 용량이 1/3 늘어남).
publish_page.py 가 페이지와 함께 올리고, 90일 정리 때 함께 지운다.
"""
import io
import json
import re
import sys
import time
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageStat

W = 1568
QUALITY = 45
NONE = '사진에서 이 문제를 찾지 못했습니다.'
# 사진을 못 불러오면 3·10·30초 뒤 다시 부른다(막 올린 직후·통신 끊김). 그래도 안 되면 실제로 없고(404) 만든 지 2일이 지났을 때만 '보관 기간이 지났습니다'.
ERR_JS = """<script>const MADE=%d;function msErr(i){const u=i.dataset.u||(i.dataset.u=i.getAttribute('src')),n=+(i.dataset.t||0),w=[3,10,30];
if(n<w.length){i.dataset.t=n+1;setTimeout(()=>{if(i.dataset.u===u)i.src=u+'?r='+Date.now()},w[n]*1000);return}
fetch(u+'?r='+Date.now(),{method:'HEAD'}).then(r=>r.status===404&&Date.now()/1000-MADE>172800).catch(()=>false).then(g=>{if(i.dataset.u!==u)return;
i.hidden=true;let p=i.nextElementSibling;if(!p||p.className!=='mse'){p=document.createElement('p');p.className='mse';i.after(p)}
p.hidden=false;p.textContent=g?'사진 보관 기간이 지났습니다.':'사진을 불러오지 못했습니다. 잠시 뒤 새로고침해 주세요.'})}
function msSet(i,u){delete i.dataset.t;i.dataset.u=u;i.hidden=false;const p=i.nextElementSibling;if(p&&p.className==='mse')p.hidden=true;i.src=u}</script>"""
WRONG = re.compile(r'<section class="sec s-wrong".*?</section>', re.S)
NO = r'<span class="no">(\d+)번</span>'
CHIP = r'<span class="chip">(\d+)번</span>'


def wrong_numbers(h):
    """틀린 문제 칸에 나오는 문항 번호(상자 하나짜리와 번호를 모아 쓴 줄 모두)."""
    return sorted({int(n) for sec in WRONG.findall(h) for n in re.findall(NO, sec) + re.findall(CHIP, sec)})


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
    D, RAW, SIZE, skipped, thumbs = {}, {}, {}, [], []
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
            RAW[n] = b.getvalue(); D[str(int(k))] = f'{folder.name}/{n}'; SIZE[str(int(k))] = cr.size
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
    h = open(page, encoding='utf-8').read()
    missing = [str(n) for n in wrong_numbers(h) if str(n) not in D]
    if dry:
        print(json.dumps({'ok': True, 'dry': True, 'added': sorted(D, key=int), 'wrongMissing': missing, 'skipped': skipped}, ensure_ascii=False)); return
    if 'details class="ms"' in h or 'class="nop"' in h:
        print(json.dumps({'ok': False, 'error': '이미 사진이 들어간 페이지'}, ensure_ascii=False)); return
    css = ('<style>details.ms{margin:8px 0 4px}details.ms summary{cursor:pointer;display:inline-block;font-weight:700;font-size:13px;'
           'padding:5px 10px;border:1.3px solid #111;background:#fff;border-radius:4px;list-style:none}'
           'details.ms summary::-webkit-details-marker{display:none}details.ms[open] summary{background:#111;color:#fff}'
           'details.ms img,.mv img{display:block;width:100%;height:auto;margin-top:8px;border:1px solid #999;border-radius:4px}'
           'button.chip{font:inherit;cursor:pointer;border:1.3px solid #111;background:#fff}button.chip.on{background:#111;color:#fff}'
           '.mv{margin-top:10px;background:#fff;padding:8px;border:1.3px solid #111;border-radius:4px}'
           '.mvh{display:flex;justify-content:space-between;align-items:center;font-size:14px}'
           '.mvh button{font:inherit;font-size:12px;border:1px solid #111;background:#fff;padding:3px 8px;cursor:pointer}'
           '.nop,.mse{font-size:13px;color:#555;margin:8px 0 4px}details.ms img[hidden],.mv img[hidden],.mse[hidden]{display:none}'
           '.tip{font-size:12px;color:#444;margin:6px 0 2px}</style>')
    h = h.replace('</head>', css + ERR_JS % int(time.time()) + '</head>', 1)

    def shot(n, opened, label='📷 문제와 내 풀이 보기'):
        w, ht = SIZE[n]
        return (f'<details class="ms"{" open" if opened else ""}><summary>{label}</summary><img loading="lazy" width="{w}" height="{ht}" '
                f'src="{D[n]}" alt="{n}번 문제와 내 풀이" onerror="msErr(this)"></details>')

    def wrong(sec):  # 틀린 문제: 펼친 사진, 없으면 안내 한 줄
        t = re.sub(NO, lambda m: m.group(0) + (shot(m.group(1), True) if m.group(1) in D else f'<div class="nop">{NONE}</div>'), sec.group(0))
        return re.sub(r'<div class="chips">.*?</div>', lambda c: c.group(0) + ''.join(
            shot(n, True, f'📷 {n}번 문제와 내 풀이 보기') if n in D else f'<div class="nop">{n}번: {NONE}</div>'
            for n in re.findall(CHIP, c.group(0))), t, flags=re.S)
    parts, at = [], 0
    for sec in WRONG.finditer(h):
        parts += [(h[at:sec.start()], False), (wrong(sec), True)]
        at = sec.end()
    parts.append((h[at:], False))

    def chips(m):
        inner = re.sub(r'<span class="chip">(\d+)번</span>', lambda c: (
            f'<button type="button" class="chip ck" data-n="{c.group(1)}">{c.group(1)}번</button>' if c.group(1) in D else c.group(0)), m.group(0))
        if inner == m.group(0):
            return inner
        return ('<div class="tip">번호를 누르면 그 문제와 내 풀이 사진이 나옵니다.</div>' + inner +
                '<div class="mv" hidden><div class="mvh"><b></b><button type="button" class="mvx">닫기</button></div><img alt="" onerror="msErr(this)"></div>')

    def right(t):  # 점검 필요·맞은 문제: 접어 둔다
        t = re.sub(NO, lambda m: m.group(0) + (shot(m.group(1), False) if m.group(1) in D else ''), t)
        return re.sub(r'<div class="chips">.*?</div>', chips, t, flags=re.S)
    h = ''.join(t if done else right(t) for t, done in parts)
    used = sorted(set(re.findall(r'data-n="(\d+)"', h)), key=int)
    js = ('<script>const SOL={' + ','.join(f'{n}:["{D[n]}",{SIZE[n][0]},{SIZE[n][1]}]' for n in used) + '};'
          "document.querySelectorAll('button.ck').forEach(b=>b.addEventListener('click',()=>{const box=b.closest('.box'),"
          "v=box.querySelector('.mv'),n=b.dataset.n,on=b.classList.contains('on');box.querySelectorAll('button.ck').forEach(x=>x.classList.remove('on'));"
          "if(on){v.hidden=true;return}b.classList.add('on');v.querySelector('b').textContent=n+'번 문제와 내 풀이';const i=v.querySelector('img');"
          "i.width=SOL[n][1];i.height=SOL[n][2];msSet(i,SOL[n][0]);i.alt=n+'번 문제와 내 풀이';v.hidden=false;v.scrollIntoView({behavior:'smooth',block:'nearest'})}));"
          "document.querySelectorAll('.mvx').forEach(x=>x.addEventListener('click',()=>{const v=x.closest('.mv');v.hidden=true;"
          "v.closest('.box').querySelectorAll('button.ck').forEach(b=>b.classList.remove('on'))}));</script>")
    h = h.replace('</body>', js + '</body>', 1)
    if RAW:
        folder.mkdir(exist_ok=True)
        for n, raw in RAW.items():
            (folder / n).write_bytes(raw)
    open(page, 'w', encoding='utf-8', newline='\n').write(h)
    added = sorted(set(used) | set(re.findall(r'alt="(\d+)번 문제와 내 풀이" onerror', h)), key=int)
    print(json.dumps({'ok': True, 'added': added, 'wrongMissing': missing, 'skipped': skipped}, ensure_ascii=False))


if __name__ == '__main__':
    main()
