"""질의응답 답변 초안 → 휴대폰 화면용 풀이 이미지 (클라우드용; 원본 data/qna-image/render_answer.py 와 디자인·나누기 같음).

초안 형식: [핵심] / [학생 풀이] / [풀이] 1) 2) … / [정답] / [한마디]  (단순 문의는 [안내])
수식 $...$ 는 로컬 KaTeX(KATEX_DIR, 기본 /tmp/katex/package/dist)로 그린다. 한글 글꼴은 Google Fonts Noto Sans KR.
폭 400px, 내용 높이대로 한 장(711px 넘으면 여러 장), 2배율 WebP(quality 85, --format png 가능).
사용: python render_answer.py <입력.json> <출력폴더> [--katex DIR] [--format webp|png] [--scale 2]
입력: [{"id": "질문ID", "title": "질문 제목", "lecture": "강의 이름", "draft": "초안 전문"}]
출력(표준출력): {"질문ID": ["<출력폴더>/질문ID_01.webp", ...]} JSON
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import FONT_FAMILY, FONT_LINK, WAIT_FONTS, add_common_args, katex_dir, launch, save_image  # noqa: E402
from figures import CSS as FIG_CSS, figure_html  # noqa: E402

E = html.escape
W, H = 400, 711
TAGS = ['핵심', '학생 풀이', '풀이', '정답', '한마디', '안내']

CSS = f"""
*{{box-sizing:border-box}}
body{{margin:0;background:#e9e6f2;font-family:{FONT_FAMILY};color:#1f1d2b;word-break:keep-all}}
.page{{width:{W}px;min-height:200px;max-height:{H}px;background:#fff;padding:18px 18px 12px;margin:0 0 12px;overflow:hidden;display:flex;flex-direction:column}}
.body{{flex:1;min-height:0;overflow:hidden}}
.pfoot{{display:flex;justify-content:space-between;font-size:11.5px;color:#9a97a8;padding-top:6px;border-top:1px solid #eee;margin-top:8px}}
.tag{{display:inline-block;background:#5b3a9e;color:#fff;font-weight:700;border-radius:7px;padding:3px 10px;font-size:13px}}
.ttl{{font-size:19px;font-weight:800;margin:8px 0 10px;line-height:1.35}}
.mini{{font-size:12.5px;color:#7a7690;margin:0 0 8px}}
.sec{{border-radius:10px;padding:10px 13px;font-size:15.5px;line-height:1.7;margin:0 0 9px}}
.lab{{font-weight:800;font-size:14px;margin-bottom:4px}}
.core{{background:#f8f5fd;border:1px solid #e1d6f3}}.core .lab{{color:#5b3a9e}}
.stu{{background:#fff9ec;border:1px solid #f1d9a6}}.stu .lab{{color:#c27a00}}
.sol{{background:#fff;border:1px solid #e3e3e8}}.sol .lab{{color:#333}}
.step{{display:flex;gap:7px;margin:5px 0}}.step .n{{flex:none;width:21px;height:21px;border-radius:50%;background:#5b3a9e;color:#fff;font-size:12px;font-weight:700;display:flex;align-items:center;justify-content:center;margin-top:4px}}
.ans{{background:#eef8f1;border:1px solid #bfe3cb}}.ans .lab{{color:#1f8a4c}}.ans .v{{font-size:18px;font-weight:800}}
.tip{{background:#f6f6f8;border:1px solid #e3e3e8;color:#444}}.tip .lab{{color:#666}}
.info{{background:#f8f5fd;border:1px solid #e1d6f3}}
.katex{{font-size:1.05em}}
""" + FIG_CSS

JS = WAIT_FONTS + """
(async()=>{
 document.querySelectorAll('.m').forEach(e=>{try{katex.render(e.dataset.tex,e,{throwOnError:false,displayMode:e.classList.contains('d')})}catch(x){e.textContent=e.dataset.tex}});
 await __waitFonts();
 const src=[...document.querySelectorAll('#src > *')];const out=document.getElementById('out');src.forEach(e=>e.remove());
 const meta=document.getElementById('meta').dataset;let pages=[];
 function newPage(first){const p=document.createElement('div');p.className='page';p.style.height='%Hpx';
  p.innerHTML=(first?'':`<div class="mini">${meta.title} (이어서)</div>`)+'<div class="body"></div><div class="pfoot"><span>유진수T · 매시브</span><span class="pn"></span></div>';
  out.appendChild(p);pages.push(p);return p.querySelector('.body');}
 const fits=b=>b.scrollHeight<=b.clientHeight+1;
 let body=newPage(true);
 function place(el){body.appendChild(el);if(fits(body))return;
  const steps=[...el.querySelectorAll('.step')];
  if(steps.length>1){const rest=el.cloneNode(false);const lab=el.querySelector('.lab');if(lab){const l=lab.cloneNode(true);if(!l.textContent.endsWith('(이어서)'))l.textContent+=' (이어서)';rest.appendChild(l);}
   while(!fits(body)&&el.querySelectorAll('.step').length>1){const s=[...el.querySelectorAll('.step')].pop();rest.insertBefore(s,rest.children[1]||null);}
   if(fits(body)){body=newPage(false);place(rest);return;}
   [...rest.querySelectorAll('.step')].forEach(s=>el.appendChild(s));}
  el.remove();body=newPage(false);body.appendChild(el);}
 src.forEach(place);
 // 마지막 장은 내용 높이에 맞춰 줄인다
 /* 2026-12-05: 모든 장을 같은 크기로(마지막 장도 400x711) */
 pages.forEach((p,i)=>{p.querySelector('.pn').textContent=pages.length>1?`${i+1} / ${pages.length}`:'';});
 document.body.dataset.pages=pages.length;
})();
""".replace('%H', str(H))


def inline(text):
    """$...$ 는 KaTeX 자리, 나머지는 이스케이프."""
    out = []
    for part in re.split(r'(\$[^$]+\$)', text):
        if part.startswith('$') and part.endswith('$') and len(part) > 2:
            out.append(f'<span class="m" data-tex="{E(part[1:-1], quote=True)}"></span>')
        else:
            out.append(E(part).replace('\n', '<br>'))
    return ''.join(out)


def parse(draft):
    secs, cur = [], None
    for line in draft.replace('\r', '').split('\n'):
        m = re.match(r'\s*\[(' + '|'.join(TAGS) + r')\]\s*(.*)$', line)
        if m:
            cur = [m.group(1), []]
            secs.append(cur)
            if m.group(2).strip():
                cur[1].append(m.group(2).strip())
        elif line.strip():
            if cur is None:
                cur = ['안내', []]
                secs.append(cur)
            cur[1].append(line.strip())
    return secs


def lines_html(lines, sep):
    """글 줄은 sep 으로 잇고, '[그래프] {…}'·'[벤다이어그램] {…}' 줄은 그 자리에 그림(2026-12-05)."""
    out, buf = [], []
    for ln in lines:
        fig = figure_html(ln)
        if fig is None:
            buf.append(ln)
            continue
        if buf:
            out.append(f'<div>{inline(sep.join(buf))}</div>' if sep == ' ' else '<br>'.join(inline(x) for x in buf))
            buf = []
        out.append(fig)
    if buf:
        out.append(f'<div>{inline(sep.join(buf))}</div>' if sep == ' ' else '<br>'.join(inline(x) for x in buf))
    return ''.join(out)


def blocks(rec):
    out = [f'<div><span class="tag">{E(rec.get("lecture") or "질의응답")}</span><div class="ttl">{E(rec["title"])}</div></div>']
    for tag, lines in parse(rec['draft']):
        if tag == '풀이':
            steps, buf = [], []
            for ln in lines:
                m = re.match(r'(\d+)[).]\s*(.*)$', ln)
                if m:
                    steps.append([m.group(1), [m.group(2)]])
                elif steps:
                    steps[-1][1].append(ln)
                else:
                    buf.append(ln)
            h = lines_html(buf, '\n')
            h += ''.join(f'<div class="step"><span class="n">{n}</span><div style="flex:1;min-width:0">{lines_html(t, " ")}</div></div>' for n, t in steps)
            out.append(f'<div class="sec sol"><div class="lab">풀이</div>{h}</div>')
        else:
            cls = {'핵심': 'core', '학생 풀이': 'stu', '정답': 'ans', '한마디': 'tip', '안내': 'info'}[tag]
            body = lines_html(lines, '\n')
            if tag == '정답':
                body = f'<div class="v">{body}</div>'
            lab = '' if tag == '안내' else f'<div class="lab">{tag}</div>'
            out.append(f'<div class="sec {cls}">{lab}{body}</div>')
    return out


def safe(s):
    return re.sub(r'[^0-9A-Za-z_-]+', '', str(s)) or 'q'


def render(records, folder, katex=None, fmt='webp', quality=85, scale=2, channel=None, webfont=True):
    from playwright.sync_api import sync_playwright
    kd = katex_dir(katex)
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    css = (kd / 'katex.min.css').read_text(encoding='utf-8').replace('url(fonts/', 'url(' + (kd / 'fonts').as_uri() + '/')
    js = (kd / 'katex.min.js').read_text(encoding='utf-8')
    result = {}
    with sync_playwright() as p:
        br = launch(p, channel)
        pg = br.new_page(viewport={'width': W + 40, 'height': H + 40}, device_scale_factor=scale)
        for rec in records:
            rid = safe(rec['id'])
            page = (f'<!doctype html><html lang="ko"><head><meta charset="utf-8">{FONT_LINK if webfont else ""}'
                    f'<style>{css}{CSS}</style><script>{js}</script></head><body>'
                    f'<div id="meta" data-title="{E(rec["title"], quote=True)}"></div>'
                    f'<div id="src">{"".join(blocks(rec))}</div><div id="out"></div><script>{JS}</script></body></html>')
            tmp = folder / f'_{rid}.html'
            tmp.write_text(page, encoding='utf-8')
            pg.goto(tmp.as_uri())
            pg.wait_for_function('document.body.dataset.pages', timeout=30000)
            pg.wait_for_timeout(300)
            n = int(pg.evaluate('document.body.dataset.pages'))
            files = []
            for i in range(n):
                png = pg.locator('.page').nth(i).screenshot()
                files.append(str(save_image(png, folder / f'{rid}_{i + 1:02d}', fmt, quality)))
            tmp.unlink()
            result[str(rec['id'])] = files
        br.close()
    return result


if __name__ == '__main__':
    ap = add_common_args(argparse.ArgumentParser(description='질의응답 초안 → 풀이 이미지'))
    ap.add_argument('--katex', default=None, help='KaTeX dist 폴더(기본: 환경변수 KATEX_DIR 또는 /tmp/katex/package/dist)')
    a = ap.parse_args()
    recs = json.loads(Path(a.input).read_text(encoding='utf-8'))
    res = render(recs, a.outdir, a.katex, a.format, a.quality, a.scale, a.channel, not a.no_webfont)
    print(json.dumps(res, ensure_ascii=False, indent=1))
