"""과제 피드백 글(● 섹션 / ▷ 항목) → 휴대폰 화면용 이미지 여러 장 (클라우드용).

원본: data/homework-feedback-image/render_feedback.py 의 parse() + render_feedback_mobile.py 의 디자인·나누기(그대로).
AI 없이 글을 칸에 나눠 담는다(내용 추가·수정 없음). 폭 400px·높이 711px(9:16) 페이지, 2배율 WebP(quality 85).
학생 이름은 기본으로 넣지 않는다(--no-name 기본 켬; 공개 주소에 잠깐 올라가므로). 넣으려면 --show-name.
2026-12-07: 기본 900x1600(대치온 저장 한도 긴 쪽 1600px에 맞춤)·품질 95, 장을 묶지 않는다. 5장 넘으면 write_feedback 을 5장씩 여러 번(그림은 더해짐).
사용: python render_feedback.py <입력.json> <출력폴더> [--format webp|png] [--scale 2] [--show-name] [--max-images 5]
2026-12-08: 테스트 피드백(실전TEST '[총평]'·동형 '[동형모의고사 N회 총평]' + '■ 틀린/맞은 …' 섹션)도 같은 입력으로 받는다(is_test 자동 판별).
  요약(only=summary) = 점수·맞힌 문항·틀린 문항 수 + 총평 + 틀린 문항 번호 칩. 전체 페이지 = 총평 + 문항별 카드(그림 줄 포함).
입력: [{"id": "scoreId", "student": "이름(선택)", "title": "과제명", "sub": "강의 · 차시 · 제출 시각", "feedback": "피드백 글 원문", "only": "wrong"(선택)}]
  only="wrong": 요약 칸은 전체 글 기준, 그림에는 '틀린 문제' 섹션만(맞은 문제는 대치온 피드백 글 칸에 글로 — 2026-12-07).
출력(표준출력): {"scoreId": ["<출력폴더>/scoreId_01.webp", ...]} JSON  (파일 이름에도 학생 이름 없음)
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import FONT_FAMILY, FONT_LINK, WAIT_FONTS, add_common_args, launch, save_image  # noqa: E402
from figures import CSS as FIG_CSS, FIG, figure_html  # noqa: E402

E = html.escape
NUM = re.compile(r'(\d+)번')
W, H = 450, 800  # 2026-12-07: 400x711 → 450x800(한 장에 더 담음, 대치온 10장·1600px 한도), 2배 = 900x1600


def parse(text):
    """→ [(섹션제목, [항목...])], 항목 = dict(kind, nums, a, b, text)  (render_feedback.py 원본과 같음)"""
    sections, cur = [], None
    for para in re.split(r'\n\s*\n', text.replace('\r', '').strip()):
        p = para.strip()
        if not p:
            continue
        # 2026-12-06: 문단 안의 '[그래프] {…}'·'[벤다이어그램] {…}' 줄은 그 항목 상자 안 그림으로(그림 줄만 있는 문단은 앞 항목에 붙음)
        figs = [ln.strip() for ln in p.split('\n') if FIG.match(ln)]
        if figs:
            p = '\n'.join(ln for ln in p.split('\n') if not FIG.match(ln)).strip()
            if not p:
                if cur and cur[1]:
                    cur[1][-1].setdefault('figs', []).extend(figs)
                continue
        if p.startswith('●'):
            cur = (p.lstrip('● ').strip(), [])
            sections.append(cur)
            continue
        if cur is None:
            cur = ('', [])
            sections.append(cur)
        p = p.lstrip('▷ ').strip()
        m = re.match(r'^((?:\d+번\s*,?\s*)+)\s*:\s*(.*)$', p, re.S)
        if not m:
            cur[1].append({'kind': 'none', 'text': p, 'figs': figs})
            continue
        nums = NUM.findall(m.group(1))
        body = m.group(2).strip()
        if '잘했습니다' in body and len(body) < 40:
            kind = 'good'
        elif '피드백이 어렵습니다' in body or len(nums) > 1:
            kind = 'note'
        else:
            kind = 'item'
        a, _, b = body.partition('→')
        cur[1].append({'kind': kind, 'nums': nums, 'text': body, 'a': a.strip(), 'b': b.strip(), 'figs': figs})
    return sections


CSS = f"""
*{{box-sizing:border-box}}
body{{margin:0;background:#e9e6f2;font-family:{FONT_FAMILY};color:#1f1d2b;word-break:keep-all}}
.page{{width:{W}px;height:{H}px;background:#fff;padding:20px 18px 14px;display:flex;flex-direction:column;margin:0 0 12px;overflow:hidden}}
.body{{flex:1;overflow:hidden}}
.pfoot{{display:flex;justify-content:space-between;font-size:11.5px;color:#9a97a8;padding-top:6px;border-top:1px solid #eee}}
.mini{{display:flex;align-items:center;gap:6px;margin:0 0 10px;font-size:12.5px;color:#7a7690}}
.mini b{{color:#5b3a9e}}
.tag{{display:inline-block;background:#5b3a9e;color:#fff;font-weight:700;border-radius:7px;padding:4px 10px;font-size:14px}}
.ttl{{font-size:21px;font-weight:800;margin:10px 0 2px}}
.who{{font-size:15px;color:#555}}.who b{{color:#5b3a9e;font-size:17px}}
.sub{{font-size:12px;color:#8a879a;margin:4px 0 12px}}
.stats{{display:flex;gap:6px;margin:0 0 4px}}
.stat{{flex:1;border-radius:9px;padding:8px 9px;font-size:12px;color:#555;background:#f6f6f8;border:1px solid #e3e3e8;line-height:1.3}}
.stat b{{display:block;font-size:22px;color:#1f1d2b;margin-top:2px}}
.stat.g b{{color:#5b3a9e}}.stat.c b{{color:#c27a00}}.stat.r b{{color:#d9485f}}
h3{{font-size:17px;margin:14px 0 8px;display:flex;align-items:center;gap:7px}}
h3:before{{content:"";width:5px;height:18px;border-radius:3px;background:var(--c)}}
.right{{--c:#5b3a9e}}.wrong{{--c:#d9485f}}
.box{{border-radius:9px;padding:9px 12px;font-size:15px;line-height:1.55;margin:0 0 7px}}
.good{{background:#f8f5fd;border:1px solid #e1d6f3}}.good .lab{{font-weight:700;color:#5b3a9e;margin-bottom:7px;font-size:15px}}
.chips{{display:flex;flex-wrap:wrap;gap:5px}}
.chip{{background:#fff;border:1px solid #cbb9ea;color:#5b3a9e;border-radius:13px;padding:1px 9px;font-size:14px;font-weight:600}}
.no{{display:inline-block;border-radius:6px;color:#fff;font-weight:700;font-size:14px;padding:2px 9px;margin-bottom:6px}}
.check{{background:#fff9ec;border:1px solid #f1d9a6}}.check .no{{background:#c27a00}}
.miss{{background:#fff4f5;border:1px solid #f4c7cf}}.miss .no{{background:#d9485f}}
.b{{margin-top:7px;padding-top:7px;border-top:1px dashed var(--d)}}
.check{{--d:#e8c98a;--k:#c27a00}}.miss{{--d:#f0b3be;--k:#d9485f}}
.b:before{{content:'점검 ▸ ';font-weight:700;color:var(--k)}}
.note{{background:#f6f6f8;border:1px solid #e3e3e8;color:#444}}.note .chips{{margin-bottom:6px}}.note .chip{{border-color:#c9c9d2;color:#555}}
.none{{background:#f6f6f8;border:1px solid #e3e3e8;color:#666}}
.slab{{font-weight:700;font-size:14px;margin-bottom:6px;color:var(--k)}}
.check .chip{{border-color:#e8c98a;color:#9a6200}}.miss .chip{{border-color:#f0b3be;color:#c53a50}}
.sum{{--c:#1f1d2b}}.sumbox{{background:#f8f5fd;border:1px solid #e1d6f3;color:#2a2838}}
.hd{{font-weight:600;font-size:13px;color:#7a7690;margin:0 0 4px}}
""" + FIG_CSS

# 페이지 나누기는 브라우저에서 실제 높이로 한다(글꼴을 다 받은 뒤).
JS = WAIT_FONTS + """
(async()=>{
 await __waitFonts();
 const src=[...document.querySelectorAll('#src > *')];const out=document.getElementById('out');src.forEach(e=>e.remove());
 const head=document.getElementById('meta').dataset;let pages=[];
 const miniHtml=head.student?`<b>${head.student}</b> 학생 · ${head.title}`:`<b>과제 풀이 피드백</b> · ${head.title}`;
 function newPage(first){const p=document.createElement('div');p.className='page';
  p.innerHTML=(first?'':`<div class="mini">${miniHtml}</div>`)+'<div class="body"></div><div class="pfoot"><span>유진수T · 매시브</span><span class="pn"></span></div>';
  out.appendChild(p);pages.push(p);return p.querySelector('.body');}
 const fits=b=>head.summary==='1'||b.scrollHeight<=b.clientHeight+1; // 요약은 한 장(높이는 내용만큼)
 let body=newPage(true);let sec=null;
 function place(el){
  body.appendChild(el);if(fits(body))return;
  // 칩 상자는 칩을 나눠 다음 장으로
  const chips=el.querySelector('.chips');
  if(chips&&chips.children.length>1){const rest=el.cloneNode(true);const rc=rest.querySelector('.chips');rc.innerHTML='';
   const lab=rest.querySelector('.lab');if(lab)lab.textContent+=' (이어서)';
   while(!fits(body)&&chips.children.length>1){rc.prepend(chips.lastElementChild);}
   if(!fits(body)){el.remove();}else{body=newPage(false);if(sec)body.appendChild(sec.cloneNode(true));place(rest);return;}
  } else el.remove();
  const last=body.lastElementChild;if(last&&last.classList.contains('sec'))last.remove(); // 장 끝에 소제목만 남지 않게
  body=newPage(false);if(sec&&!el.matches('h3'))body.appendChild(sec.cloneNode(true));body.appendChild(el);
 }
 for(const el of src){if(el.matches('h3')){sec=el.cloneNode(true);const h=el.cloneNode(true);h.classList.add('sec');place(h);continue;}place(el);}
 pages.forEach((p,i)=>{p.querySelector('.pn').textContent=`${i+1} / ${pages.length}`;});
 document.body.dataset.pages=pages.length;
})();
"""


TEST_HEAD = re.compile(r'^(\d+)번\s*([^\n]*?)(?:\s*:\s+|\n)(.+)$', re.S)


def is_test(text):
    """테스트 피드백 글인가(2026-12-08: 실전TEST '[총평]'·동형 '[동형모의고사 N회 총평]', 섹션 '■ …')."""
    t = text.replace('\r', '')
    return bool(re.search(r'^\[[^\]\n]*총평\]', t, re.M) or re.search(r'^■', t, re.M))


def parse_test(text):
    """테스트 피드백 글 → [(섹션제목, 종류 sum|wrong|right, [항목...])], 항목 = dict(no, head, text, figs) 또는 dict(text, figs)."""
    secs, cur = [], None
    for para in re.split(r'\n\s*\n', text.replace('\r', '').strip()):
        p = para.strip()
        if not p:
            continue
        if p.startswith('[작업 메모'):
            break
        if p.startswith('[') and '초안' in p.split('\n')[0]:
            continue
        figs = [ln.strip() for ln in p.split('\n') if FIG.match(ln)]
        p = '\n'.join(ln for ln in p.split('\n') if not FIG.match(ln)).strip()
        if not p:
            if cur and cur[2]:
                cur[2][-1].setdefault('figs', []).extend(figs)
            continue
        if re.match(r'^\[[^\]\n]*총평\]$', p):
            cur = ('총평', 'sum', [])
            secs.append(cur)
            continue
        if p.startswith('■'):
            title = p.lstrip('■ ').strip()
            cur = (title, 'wrong' if '틀린' in title else 'right', [])
            secs.append(cur)
            continue
        if cur is None:
            cur = ('총평', 'sum', [])
            secs.append(cur)
        m = TEST_HEAD.match(p) if cur[1] != 'sum' else None
        if m:
            cur[2].append({'no': m.group(1), 'head': m.group(2).strip(), 'text': m.group(3).strip(), 'figs': figs})
        else:
            cur[2].append({'text': p, 'figs': figs})
    return secs


def test_blocks(rec):
    """테스트 피드백(2026-12-08 선생님 지시: 테스트도 상세 피드백은 링크 페이지, 대치온 칸에는 요약 그림만)."""
    secs = parse_test(rec['feedback'])
    full = rec['feedback']
    score = re.search(r'점수는\s*([\d.]+)\s*점', full)
    cnt = re.search(r'전체\s*(\d+)\s*문항\s*중\s*(\d+)\s*문항', full)
    wrong_nos = [it['no'] for _, k, its in secs if k == 'wrong' for it in its if it.get('no')]
    stats = ''
    if score:
        stats += f'<div class="stat g">점수<b>{E(score.group(1))}</b></div>'
    if cnt:
        stats += f'<div class="stat c">맞힌 문항<b>{E(cnt.group(2))}/{E(cnt.group(1))}</b></div>'
    stats += f'<div class="stat r">틀린 문항<b>{len(wrong_nos)}</b></div>'
    out = [f'<div><span class="tag">{E(rec["title"])}</span><div class="ttl">시험 피드백</div>'
           f'<div class="sub">{E(rec.get("sub", ""))}</div><div class="stats">{stats}</div></div>']
    summary = rec.get('only') == 'summary'
    for title, kind, items in secs:
        if summary and kind != 'sum':
            continue
        out.append(f'<h3 class="{kind}">{E(title)}</h3>')
        for it in items:
            fig = '' if summary else ''.join(figure_html(f) for f in it.get('figs') or [])
            if it.get('no'):
                k = 'miss' if kind == 'wrong' else 'check'
                head = f'<div class="hd">{E(it["head"])}</div>' if it['head'] else ''
                out.append(f'<div class="box {k}"><span class="no">{it["no"]}번</span>{head}<div>{E(it["text"])}</div>{fig}</div>')
            else:
                cls = 'good' if kind == 'right' else 'none' if kind == 'wrong' else 'sumbox'
                out.append(f'<div class="box {cls}">{E(it["text"])}{fig}</div>')
    if summary:
        if wrong_nos:
            out.append('<div class="box miss"><div class="slab">틀린 문항</div><div class="chips">'
                       + ''.join(f'<span class="chip">{n}번</span>' for n in wrong_nos) + '</div></div>')
        out.append('<div class="box none">문항별 피드백은 위의 「전체 피드백 한 번에 보기」 링크에서 확인해 주세요.</div>')
    return out


def blocks(rec, show_name=False):
    if is_test(rec['feedback']):
        return test_blocks(rec)
    secs = parse(rec['feedback'])
    good = sum(len(i['nums']) for _, its in secs for i in its if i['kind'] == 'good')
    right = [s for s in secs if '맞은' in s[0]]
    wrong_s = [s for s in secs if '틀린' in s[0]]
    check = sum(len(i['nums']) for _, its in right for i in its if i['kind'] in ('item', 'note'))
    wrong = sum(len(i.get('nums', [])) for _, its in wrong_s for i in its if i['kind'] != 'none')
    who = f'<div class="who"><b>{E(rec["student"])}</b> 학생</div>' if show_name and rec.get('student') else ''
    out = [f'<div><span class="tag">{E(rec["title"])}</span><div class="ttl">과제 풀이 피드백</div>'
           f'{who}<div class="sub">{E(rec.get("sub", ""))}</div>'
           f'<div class="stats"><div class="stat g">잘한 문제<b>{good}</b></div><div class="stat c">점검 필요<b>{check}</b></div>'
           f'<div class="stat r">틀린 문제<b>{wrong}</b></div></div></div>']
    if rec.get('only') == 'summary':
        # 2026-12-07 선생님 지시: 대치온 피드백 칸에는 요약 그림 한 장만(문항별 내용은 전체 피드백 페이지 링크에서)
        chk = [n for _, its in right for i in its if i['kind'] in ('item', 'note') for n in i['nums']]
        wr = [n for _, its in wrong_s for i in its if i['kind'] != 'none' for n in i.get('nums', [])]
        for k, lab, ns in (('check', '점검할 문항', chk), ('miss', '틀린 문항', wr)):
            if ns:
                out.append(f'<div class="box {k}"><div class="slab">{lab}</div><div class="chips">'
                           + ''.join(f'<span class="chip">{n}번</span>' for n in ns) + '</div></div>')
        out.append('<div class="box none">문항별 피드백은 위의 「전체 피드백 한 번에 보기」 링크에서 확인해 주세요.</div>')
        return out
    for title, items in secs:
        cls = 'wrong' if '틀린' in title else 'right'
        # 2026-12-07 선생님 지시: only="wrong" 이면 요약 칸(전체 기준) + 틀린 문제 섹션만 그림으로(맞은 문제는 피드백 글로)
        if rec.get('only') == 'wrong' and cls != 'wrong':
            continue
        out.append(f'<h3 class="{cls}">{E(title)}</h3>')
        for it in items:
            fig = ''.join(figure_html(f) for f in it.get('figs') or [])
            if it['kind'] == 'none':
                out.append(f'<div class="box none">{E(it["text"])}{fig}</div>')
            elif it['kind'] == 'good':
                out.append('<div class="box good"><div class="lab">풀이과정에 문제가 없습니다. 잘했습니다!</div><div class="chips">'
                           + ''.join(f'<span class="chip">{n}번</span>' for n in it['nums']) + '</div></div>')
            elif it['kind'] == 'note':
                out.append('<div class="box note"><div class="chips">' + ''.join(f'<span class="chip">{n}번</span>' for n in it['nums'])
                           + f'</div>{E(it["text"])}{fig}</div>')
            else:
                k = 'miss' if cls == 'wrong' else 'check'
                b = f'<div class="b">{E(it["b"])}</div>' if it['b'] else ''
                out.append(f'<div class="box {k}"><span class="no">{it["nums"][0]}번</span><div>{E(it["a"])}</div>{b}{fig}</div>')
    return out


def safe(s):
    return re.sub(r'[^0-9A-Za-z_-]+', '', str(s)) or 'f'


MAX_IMAGES = 0        # 2026-12-07 정정: 묶지 않음(기본). 대치온은 그림을 JPG 로 바꾸며 긴 쪽을 1600px 로 줄여서
#                       세로로 이어 붙인 그림(800x8652)이 148x1600 으로 뭉개졌다. 장마다 900x1600 으로 두고 5장씩 나눠 여러 번 write_feedback.
DAECHION_MAX = 1600   # 대치온 저장 그림 긴 쪽 한도(px)
DEFAULT_SCALE = DAECHION_MAX / H  # 800px 장 → 1600px (가로 900px)
DAECHION_MAX_IMAGES = 10  # 대치온 한 응시 피드백 그림 최대 10장(2026-12-07 확인) — 넘으면 글을 줄여 다시 만든다
WEBP_MAX = 16383      # WebP 한 변 최대 픽셀
GAP = 12              # 이어 붙일 때 장 사이 간격(CSS px, 배율 곱함)


def stack(pngs, scale=2):
    """휴대폰 장 여러 개(PNG 바이트)를 세로로 이어 붙인 PNG 바이트. WebP 한도를 넘으면 비율 유지로 줄인다."""
    import io
    from PIL import Image
    ims = [Image.open(io.BytesIO(b)).convert('RGB') for b in pngs]
    gap = int(GAP * scale)
    w = max(i.width for i in ims)
    h = sum(i.height for i in ims) + gap * (len(ims) - 1)
    out = Image.new('RGB', (w, h), (233, 230, 242))  # body 배경 #e9e6f2
    y = 0
    for im in ims:
        out.paste(im, (0, y))
        y += im.height + gap
    if h > WEBP_MAX:
        out = out.resize((max(1, w * WEBP_MAX // h), WEBP_MAX), Image.LANCZOS)
    buf = io.BytesIO()
    out.save(buf, 'PNG')
    return buf.getvalue()


def group(n, limit=MAX_IMAGES):
    """장 n개를 limit 개 이하 묶음으로 고르게 나눈 [(시작, 끝)] — 앞 묶음이 하나씩 더 많다."""
    k = min(n, limit) if limit else n
    base, extra = divmod(n, k) if k else (0, 0)
    out, s = [], 0
    for i in range(k):
        e = s + base + (1 if i < extra else 0)
        out.append((s, e))
        s = e
    return out


def render(records, folder, fmt='webp', quality=95, scale=DEFAULT_SCALE, channel=None, webfont=True, show_name=False,
           max_images=MAX_IMAGES):
    """max_images(기본 5): 휴대폰 장이 이보다 많으면 장 여러 개를 세로로 이어 붙여 그림 수를 max_images 이하로 맞춘다
    (2026-12-07 선생님 지시 — 84문항 과제가 19장이 되어 글로만 저장된 일 대책). 0 이면 묶지 않음."""
    from playwright.sync_api import sync_playwright
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    result = {}
    with sync_playwright() as p:
        br = launch(p, channel)
        pg = br.new_page(viewport={'width': W + 40, 'height': H + 40}, device_scale_factor=scale)
        for rec in records:
            student = rec.get('student', '') if show_name else ''
            page = (f'<!doctype html><html lang="ko"><head><meta charset="utf-8">{FONT_LINK if webfont else ""}'
                    f'<style>{CSS}</style></head><body>'
                    f'<div id="meta" data-student="{E(student, quote=True)}" data-title="{E(rec["title"], quote=True)}"'
                    f' data-summary="{"1" if rec.get("only") == "summary" else ""}"></div>'
                    f'<div id="src">{"".join(blocks(rec, show_name))}</div><div id="out"></div><script>{JS}</script></body></html>')
            pg.set_content(page, wait_until='load', timeout=30000)
            pg.wait_for_function('document.body.dataset.pages', timeout=30000)
            pg.wait_for_timeout(200)
            if rec.get('only') == 'summary':  # 요약 그림은 내용 높이만큼만(빈 공간 없이)
                pg.evaluate("document.querySelectorAll('.page').forEach(p=>{p.style.height='auto';p.querySelector('.body').style.overflow='visible'})")
            n = int(pg.evaluate('document.body.dataset.pages'))
            rid = safe(rec['id'])
            shots = [pg.locator('.page').nth(i).screenshot() for i in range(n)]
            files = []
            for j, (s, e) in enumerate(group(n, max_images) if max_images and n > max_images else [(i, i + 1) for i in range(n)]):
                png = shots[s] if e - s == 1 else stack(shots[s:e], scale)
                files.append(str(save_image(png, folder / f'{rid}_{j + 1:02d}', fmt, quality)))
            result[str(rec['id'])] = files
        br.close()
    return result


if __name__ == '__main__':
    ap = add_common_args(argparse.ArgumentParser(description='과제 피드백 글 → 휴대폰 이미지'))
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--no-name', dest='show_name', action='store_false', help='학생 이름을 넣지 않음(기본)')
    g.add_argument('--show-name', dest='show_name', action='store_true', help='학생 이름을 넣음(공개 주소에 올릴 때는 쓰지 말 것)')
    ap.set_defaults(show_name=False)
    ap.add_argument('--max-images', type=int, default=MAX_IMAGES,
                    help='그림 최대 장수(기본 0=묶지 않음; 주면 넘을 때 장을 세로로 이어 붙임 — 대치온에서는 흐려지므로 쓰지 말 것)')
    ap.set_defaults(scale=DEFAULT_SCALE, quality=95)
    a = ap.parse_args()
    recs = json.loads(Path(a.input).read_text(encoding='utf-8'))
    res = render(recs, a.outdir, a.format, a.quality, a.scale, a.channel, not a.no_webfont, a.show_name, a.max_images)
    print(json.dumps(res, ensure_ascii=False, indent=1))
