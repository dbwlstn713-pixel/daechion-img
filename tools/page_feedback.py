"""과제·테스트 피드백 글 → 전체 피드백 웹 페이지 한 장(링크용).

2026-12-10 v2 흑백 디자인(선생님 확정): 유진수학 마크, 섹션마다 배경이 다른 카드, 바로가기 단추,
$...$ 수식은 KaTeX 수식 폰트(본문과 같은 em), 테스트 문항의 '[문제]'·조건 줄은 문제·조건 상자(render_feedback 과 같은 규칙).
테스트에 rec["exam"] 이 있으면 총평 카드(기본 통계·난이도별 맞은 문항)와 문항별 결과 표(틀린 번호를 누르면 그 문항으로)를 넣는다.
학생 이름은 넣지 않는다. 이전 판(v1 보라색)은 저장소 기록에 남아 있다.
사용: python page_feedback.py <입력.json> <출력폴더>
입력: render_feedback.py 와 같은 JSON(only 는 무시 — 항상 전체).
출력(표준출력): {"scoreId": "<출력폴더>/scoreId.html"} JSON
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_feedback import CSS, E, FONT_LINK, blocks, is_test, logo_uri, result_table, safe  # noqa: E402

KCDN = 'https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/'
PAGE_CSS = """
body{background:#cfcfcf;-webkit-text-size-adjust:100%}
.wrap{max-width:520px;margin:0 auto;background:#e6e6e6;min-height:100vh;padding:0 12px 24px}
.top{display:flex;justify-content:space-between;align-items:center;background:#fff;margin:0 -12px;padding:12px 18px 10px;border-bottom:1.5px solid #111}
.top img{height:32px}.top .bt{font-weight:900;font-size:17px}.top span.r{font-size:11px;color:#666;text-align:right;max-width:60%}
.nav{display:flex;gap:6px;position:sticky;top:0;background:#e6e6e6;padding:9px 0;z-index:3;margin-bottom:4px}
.nav a{flex:1;text-align:center;text-decoration:none;font-weight:700;font-size:13px;padding:7px 0;border:1.3px solid #111;color:#111;background:#fff}
.nav a.w{background:#111;color:#fff}
.sec{border-radius:6px;padding:2px 14px 12px;margin:0 0 12px;scroll-margin-top:56px}
.s-head{background:#fff;padding-top:10px}
.s-sum{background:#fff;border-top:5px solid #111}.s-sum .scl,.s-sum .scr{background:#f2f2f2}
.s-tbl{background:#f7f7f7;border:1.3px solid #111}
.s-wrong{background:#2a2a2a}.s-wrong>h3{color:#fff}.s-wrong>h3:before{background:#fff}
.s-wrong .box{border:0}
.s-right{background:#fff;border:1.3px dashed #111}
.s-right .good{border:1.2px solid #111}
.ttl{font-size:30px}.sub{font-size:12.5px}
h3{font-size:17px;margin:14px 0 9px}
.box{font-size:15px;line-height:1.8;padding:11px 13px}
.prob{font-size:14.5px}.pfig img{max-width:70%;max-height:none}
.c-res td,.res td{font-size:12.5px;padding:6px 4px}.res th{font-size:12px;padding:6px 3px}.res td.d{font-size:11.5px}
.res td a{color:inherit}
.st{font-size:12px}.st b{font-size:16px}.lvrow{font-size:12.5px}
.foot{margin:14px 4px 0;font-size:11.5px;color:#888;display:flex;justify-content:space-between}
"""


def sections(html_blocks):
    """blocks 결과(맨 앞은 머리 카드)를 h3 마다 섹션 카드로 묶는다."""
    out, cur = [], ['<section class="sec s-head">']
    for b in html_blocks:
        m = re.match(r'<h3 class="(\w+)">(.*?)</h3>', b)
        if m:
            cur.append('</section>')
            out.append(''.join(cur))
            kind = m.group(1)
            sid = {'sum': 'sum', 'wrong': 'wrong', 'right': 'right'}.get(kind, 'x')
            cur = [f'<section class="sec s-{sid}" id="{sid}">', b]
        else:
            cur.append(b)
    cur.append('</section>')
    out.append(''.join(cur))
    # '맞은 …' 섹션이 여러 개면 첫 섹션만 id 를 가진다
    seen, res = set(), []
    for s in out:
        m = re.search(r'id="(\w+)"', s[:80])
        if m and m.group(1) in seen:
            s = s.replace(f' id="{m.group(1)}"', '', 1)
        elif m:
            seen.add(m.group(1))
        res.append(s)
    return res


def page(rec):
    rec = {k: v for k, v in rec.items() if k != 'only'}
    test = is_test(rec['feedback'])
    secs = sections(blocks(rec))
    exam = rec.get('exam') or {}
    if test and exam.get('questions'):
        tbl = result_table(exam)
        wrong = [str(q['no']) for q in exam['questions'] if not q.get('ok')]
        for n in wrong:  # 틀린 번호를 누르면 그 문항 카드로
            tbl = tbl.replace(f'<td class="n">{n}</td>', f'<td class="n"><a href="#q{n}">{n}</a></td>', 1)
        pos = next((i for i, s in enumerate(secs) if 'id="sum"' in s[:80]), 0) + 1
        secs.insert(pos, f'<section class="sec s-tbl" id="tbl"><h3 class="tbl">문항별 결과</h3>{tbl}</section>')
    body = ''.join(secs)
    body = re.sub(r'<div class="box (miss|check)"><span class="no">(\d+)번</span>',
                  lambda m: f'<div class="box {m.group(1)}" id="q{m.group(2)}"><span class="no">{m.group(2)}번</span>', body)
    links = [('sum', '총평'), ('tbl', '결과표'), ('wrong', '틀린 문항' if test else '틀린 문제'), ('right', '맞은 문항' if test else '맞은 문제')]
    nav = ''.join(f'<a{" class=w" if k == "wrong" else ""} href="#{k}">{t}</a>' for k, t in links if f'id="{k}"' in body)
    nav = f'<div class="nav">{nav}</div>' if nav.count('<a') >= 2 else ''
    head_end = body.index('</section>') + len('</section>')
    logo = logo_uri()
    label = exam.get('label') or rec.get('title', '')
    top = (f'<div class="top">{f"<img src={chr(34)}{logo}{chr(34)} alt={chr(34)}유진수학{chr(34)}>" if logo else "<span class=bt>유진수학</span>"}'
           f'<span class="r">{E(label)}</span></div>')
    kind = '시험 피드백' if test else '과제 풀이 피드백'
    return ('<!doctype html><html lang="ko"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="robots" content="noindex,nofollow">'
            f'<title>{kind} · {E(rec["title"])}</title>{FONT_LINK}'
            f'<link rel="stylesheet" href="{KCDN}katex.min.css"><script defer src="{KCDN}katex.min.js"></script>'
            f'<style>{CSS}{PAGE_CSS}</style></head><body>'
            f'<div class="wrap">{top}{body[:head_end]}{nav}{body[head_end:]}'
            f'<div class="foot"><span>유진수학 · {kind}</span><span>유진수T</span></div></div>'
            "<script>addEventListener('DOMContentLoaded',()=>document.querySelectorAll('.m').forEach(e=>{"
            "try{katex.render(e.dataset.t,e,{throwOnError:false})}catch(x){e.textContent=e.dataset.t}}))</script></body></html>")


def main(inp, outdir):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    res = {}
    for rec in json.loads(Path(inp).read_text(encoding='utf-8')):
        f = out / f'{safe(rec["id"])}.html'
        f.write_text(page(rec), encoding='utf-8', newline='\n')
        res[str(rec['id'])] = str(f)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
