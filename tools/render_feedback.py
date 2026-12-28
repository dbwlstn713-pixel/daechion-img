"""과제·테스트 피드백 글 → 대치온 피드백 칸용 그림 (클라우드용).

2026-12-10 v3 흑백 디자인(선생님 확정 "이 시안으로 테스트 피드백, 과제 피드백 프로그램을 전부 바꾸고, 앞으로 보는 테스트 및 과제 피드백에만 양식을 적용"):
  - 유진수학 마크(tools/logo.png), 흑백 카드, 섹션마다 다른 배경.
  - 글 속 $...$ 는 KaTeX 수식 폰트로 그린다(본문과 같은 em → 수식 숫자 높이가 한글의 약 90%).
  - 테스트 문항 문단의 '[문제] …' 줄은 문제 상자, 바로 뒤의 '(가) …'·'ㄱ. …'·'① …' 줄은 조건 상자, '[문제그림] <주소>' 는 그림.
  - 테스트 요약(only=summary)에 rec["exam"] 이 있으면 2장 고정(각 900x1600): 1장 총평(기본 통계·난이도별 맞은 문항·총평 글),
    2장 문항별 결과(번호·유형·난이도 1~5단계·결과). 응시 5명 미만이면 평균·최고 점수만, 5명 이상이면 상위 10% 평균·표준편차까지.
    rec["exam"] 이 없으면 예전처럼 요약 1장(점수·맞힌 문항·틀린 문항 번호).
  - 과제 요약(only=summary)은 1장(잘한 문제·점검 필요·틀린 문제 수와 번호).
이전 판(v2 보라색)은 저장소 기록에 남아 있다. 이미 저장된 피드백은 다시 만들지 않는다.

입력: [{"id": "scoreId", "student": "이름(선택)", "title": "과제명", "sub": "강의 · 차시 · 제출 시각", "feedback": "피드백 글 원문",
        "only": "summary"|"wrong"(선택), "exam": {테스트 구조(선택)}}]
  exam = {"label": "대진여고 5회차 · 공통수학2",
          "questions": [{"no": 1, "type": "유형(짧게)", "level": 1~5(선택), "ok": true|false}],
          "stats": {"score": 48.6, "full": 100, "rank": 5, "n": 32, "avg": 38.8, "top10": 69.5, "sd": 17.8, "max": 73.9}}
  stats 계산법: 같은 날·같은 시험을 본 모든 반 점수(0점 포함), 상위 10% = 상위 ceil(n×0.1)명 평균, 표준편차 = 모표준편차.
출력(표준출력): {"scoreId": ["<출력폴더>/scoreId_01.webp", ...]} JSON  (파일 이름에 학생 이름 없음)
사용: python render_feedback.py <입력.json> <출력폴더> [--format webp|png] [--scale 2] [--show-name] [--katex DIR]
"""
import argparse
import base64
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import FONT_FAMILY, WAIT_FONTS, add_common_args, katex_dir, launch, save_image  # noqa: E402
from figures import CSS as FIG_CSS, FIG, figure_html  # noqa: E402

E = html.escape
NUM = re.compile(r'(\d+)번')
W, H = 450, 800  # 2배 = 900x1600 (대치온 저장 한도 긴 쪽 1600px)
HERE = Path(__file__).resolve().parent
FONT_LINK = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
             '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
             '<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@300;400;500;700;900&display=block" rel="stylesheet">')
BRAND = '유진수학'


def logo_uri():
    f = HERE / 'logo.png'
    return 'data:image/png;base64,' + base64.b64encode(f.read_bytes()).decode() if f.exists() else ''


def tx(s):
    """글 → HTML. $...$ 는 KaTeX 자리(.m), 나머지는 이스케이프. 줄바꿈은 <br>."""
    out = []
    for i, part in enumerate(re.split(r'(\$[^$\n]+\$)', str(s))):
        if i % 2:
            out.append(f'<span class="m" data-t="{E(part[1:-1], quote=True)}"></span>')
        else:
            out.append(E(part).replace('\n', '<br>'))
    return ''.join(out)


def parse(text):
    """과제 글 → [(섹션제목, [항목...])], 항목 = dict(kind, nums, a, b, text, figs)"""
    sections, cur = [], None
    for para in re.split(r'\n\s*\n', text.replace('\r', '').strip()):
        p = para.strip()
        if not p:
            continue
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


TEST_HEAD = re.compile(r'^(\d+)번\s*([^\n]*?)(?:\s*:\s+|\n)(.+)$', re.S)
COND = re.compile(r'^\s*(\((?:가|나|다|라|마)\)|[ㄱㄴㄷㄹㅁ]\.|[①②③④⑤])\s*(.*)$')
PROB = re.compile(r'^\s*\[문제\]\s*(.*)$')
PIMG = re.compile(r'^\s*\[문제그림\]\s*(\S+)\s*$')


def is_test(text):
    t = text.replace('\r', '')
    return bool(re.search(r'^\[[^\]\n]*총평\]', t, re.M) or re.search(r'^■', t, re.M))


def parse_test(text):
    """테스트 글 → [(섹션제목, 종류 sum|wrong|right, [항목...])], 항목 = dict(no, head, text, figs) 또는 dict(text, figs)."""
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


def split_problem(text):
    """문항 본문 → (문제 HTML, 설명 글). '[문제]' 줄이 없으면 문제 HTML 은 빈 글."""
    lines = text.split('\n')
    prob, conds, imgs, rest, state = [], [], [], [], 'none'
    for ln in lines:
        mp, mc, mi = PROB.match(ln), COND.match(ln), PIMG.match(ln)
        if mp:
            prob.append(mp.group(1))
            state = 'prob'
        elif mi and state in ('prob', 'cond'):
            imgs.append(mi.group(1))
        elif mc and state in ('prob', 'cond'):
            conds.append((mc.group(1), mc.group(2)))
            state = 'cond'
        elif state == 'cond' and not rest and ln.strip().startswith('[문제끝]'):
            state = 'done'
        elif state == 'prob' and ln.strip() and not rest and ln.startswith(' '):
            prob.append(ln.strip())
        else:
            if ln.strip():
                rest.append(ln)
            if state in ('prob', 'cond'):
                state = 'done'
    if not prob:
        return '', text
    h = f'<div class="prob"><span class="plab">문제</span>{tx(" ".join(prob))}'
    if imgs:
        h += ''.join(f'<div class="pfig"><img src="{E(u, quote=True)}" alt=""></div>' for u in imgs)
    if conds:
        h += '<div class="cond">' + ''.join(f'<div class="r"><span class="k">{E(k)}</span><span>{tx(v)}</span></div>' for k, v in conds) + '</div>'
    return h + '</div>', '\n'.join(rest)


def lvbox(level):
    if not level:
        return ''
    level = int(level)
    return (f'<span class="lv">{"<i class=f></i>" * level}{"<i></i>" * (5 - level)}</span> {level}단계')


def stat_card(exam, nq_total=None):
    st = exam.get('stats') or {}
    qs = exam.get('questions') or []
    if not st and not qs:
        return ''
    out = ''
    if st:
        n = st.get('n')
        rank = f"{st['rank']}등" if st.get('rank') else '<span class="na">—</span>'
        okc = sum(1 for q in qs if q.get('ok'))
        left = [f'<div class="st"><span>내 점수</span><b>{st.get("score", "-"):g}점<small> / {st.get("full", 100):g}점</small></b></div>'
                if isinstance(st.get('score'), (int, float)) else '',
                f'<div class="st"><span>내 등수</span><b>{rank}<small> / {n}명</small></b></div>' if n else '',
                f'<div class="st"><span>맞힌 문항</span><b>{okc}<small> / {len(qs)}</small></b></div>' if qs else '']
        right = []
        if isinstance(st.get('avg'), (int, float)):
            right.append(f'<div class="st"><span>평균</span><b>{st["avg"]:g}점</b></div>')
        # 2026-12-10 선생님: 응시 5명 미만이면 평균·최고 점수만, 5명 이상이면 상위 10% 평균·표준편차도
        if n and n >= 5:
            if isinstance(st.get('top10'), (int, float)):
                right.append(f'<div class="st"><span>상위 10% 평균</span><b>{st["top10"]:g}점</b></div>')
            if isinstance(st.get('sd'), (int, float)):
                right.append(f'<div class="st"><span>표준편차</span><b>{st["sd"]:g}점</b></div>')
        if isinstance(st.get('max'), (int, float)):
            right.append(f'<div class="st"><span>최고 점수</span><b>{st["max"]:g}점</b></div>')
        out += f'<div class="sc"><div class="scl">{"".join(left)}</div>' + (f'<div class="scr">{"".join(right)}</div>' if right else '') + '</div>'
    if qs and any(q.get('level') for q in qs):
        bars = ''
        for lv in range(1, 6):
            t = [q for q in qs if int(q.get('level') or 0) == lv]
            c = sum(1 for q in t if q.get('ok'))
            w = round(100 * c / len(t)) if t else 0
            bars += (f'<div class="lvrow"><span class="lvn">{lv}단계</span><span class="bar"><i style="width:{w}%"></i></span>'
                     f'<span class="lvc">{c if t else "-"}<small>/{len(t)}</small></span></div>')
        out += f'<div class="lvcard"><div class="lvt">난이도별 맞은 문항</div>{bars}</div>'
    return out


def result_table(exam):
    qs = exam.get('questions') or []
    if not qs:
        return ''
    has_lv = any(q.get('level') for q in qs)
    rows = ''.join(
        f'<tr class="{"" if q.get("ok") else "x"}"><td class="n">{E(str(q["no"]))}</td><td class="t">{E(q.get("type", ""))}</td>'
        + (f'<td class="d">{lvbox(q.get("level"))}</td>' if has_lv else '')
        + f'<td class="r">{"○" if q.get("ok") else "×"}</td></tr>' for q in qs)
    head = '<tr><th>번호</th><th>유형</th>' + ('<th>난이도</th>' if has_lv else '') + '<th>결과</th></tr>'
    leg = ('칸 수 = 난이도 1~5단계 · ' if has_lv else '') + '회색 줄은 틀린 문항'
    return f'<table class="res">{head}{rows}</table><div class="leg">{leg}</div>'


CSS = f"""
*{{box-sizing:border-box}}
body{{margin:0;background:#d9d9d9;font-family:{FONT_FAMILY};color:#111;word-break:keep-all}}
.katex{{font-size:1em;line-height:1}}
.page{{width:{W}px;height:{H}px;background:#fff;padding:16px 20px 12px;display:flex;flex-direction:column;margin:0 0 12px;overflow:hidden}}
.body{{flex:1;overflow:hidden}}
.ph{{display:flex;justify-content:space-between;align-items:center;border-bottom:1.5px solid #111;padding-bottom:7px;margin-bottom:10px}}
.ph img{{height:28px}}.ph .bt{{font-weight:900;font-size:15px}}.ph span.r{{font-size:10px;color:#666;text-align:right;max-width:60%}}
.pfoot{{display:flex;justify-content:space-between;font-size:10px;color:#999;padding-top:6px;border-top:1px solid #ddd}}
.ttl{{font-weight:300;font-size:24px;line-height:1.2;margin:4px 0 4px;letter-spacing:-1px}}.ttl b{{font-weight:900}}
.ttl small{{float:right;font-size:11px;font-weight:400;color:#777;margin-top:10px;letter-spacing:0}}
.sub{{font-size:11px;color:#555;margin:0 0 10px}}
.stats{{display:flex;gap:6px;margin:0 0 8px}}
.stat{{flex:1;border:1.5px solid #111;text-align:center;padding:6px 0;font-size:10.5px}}.stat b{{display:block;font-size:21px;font-weight:900}}
.stat.k{{background:#111;color:#fff}}
h3{{font-size:14px;font-weight:900;margin:10px 0 7px;display:flex;align-items:center;gap:7px}}
h3:before{{content:"";width:9px;height:9px;background:#111;display:inline-block}}
.box{{padding:9px 11px;font-size:13px;line-height:1.7;margin:0 0 7px;border-radius:5px}}
.sumbox{{background:#f2f2f2}}
.good{{background:#fff;border:1.3px dashed #111}}.good .lab{{font-weight:700;margin-bottom:6px}}
.chips{{display:flex;flex-wrap:wrap;gap:5px}}
.chip{{background:#fff;border:1.2px solid #111;padding:0 8px;font-size:12px;font-weight:700}}
.miss .chip{{background:#111;color:#fff}}
.no{{display:inline-block;background:#111;color:#fff;font-weight:700;font-size:12.5px;padding:1px 8px;margin:0 6px 6px 0}}
.miss{{background:#fff;border:1.5px solid #111}}
.check{{background:#f2f2f2;border:1px solid #cfcfcf}}.check .no{{background:#fff;color:#111;border:1.2px solid #111}}
.b{{margin-top:6px;padding-top:6px;border-top:1px dashed #999}}.b:before{{content:'점검 ▸ ';font-weight:700}}
.note,.none{{background:#f2f2f2;color:#333}}.note .chips{{margin-bottom:6px}}
.slab{{font-weight:700;font-size:12.5px;margin-bottom:6px}}
.hd{{font-size:10.5px;color:#666;margin:0 0 5px}}
.prob{{background:#f2f2f2;padding:8px 10px;margin:0 0 7px;font-size:12.5px;line-height:1.7;overflow:hidden}}
.plab{{display:inline-block;font-size:10px;font-weight:700;border:1px solid #111;padding:0 5px;margin-right:6px;background:#fff}}
.cond{{border:1.3px solid #111;background:#fff;padding:6px 10px;margin:6px 0 2px}}
.cond .r{{display:flex;gap:6px;line-height:1.8}}.cond .k{{flex:none;min-width:20px}}
.pfig{{text-align:center;margin:5px 0}}.pfig img{{max-width:60%;max-height:170px}}
.ex{{border-left:3px solid #111;padding-left:9px}}
.sc{{display:flex;gap:7px;margin:0 0 8px}}.scl,.scr{{flex:1;background:#fff;padding:5px 10px;display:flex;flex-direction:column;justify-content:center}}
.st{{display:flex;justify-content:space-between;align-items:baseline;padding:5px 0;border-bottom:1px solid #ddd;font-size:11px;color:#444}}.st:last-child{{border-bottom:0}}
.st b{{font-size:14.5px;color:#111}}.st small{{font-size:10.5px;font-weight:400;color:#555}}.na{{color:#999}}
.lvcard{{border:1.5px solid #111;background:#fff;padding:7px 11px 5px;margin-bottom:6px}}.lvt{{font-size:11.5px;font-weight:700;margin-bottom:4px}}
.lvrow{{display:flex;align-items:center;gap:9px;padding:2px 0;font-size:11.5px}}.lvn{{width:36px}}
.bar{{flex:1;height:8px;background:#e4e4e4;position:relative}}.bar i{{position:absolute;left:0;top:0;bottom:0;background:#111}}
.lvc{{width:38px;text-align:right;font-weight:700}}.lvc small{{font-weight:400;color:#666}}
.card{{border-radius:6px;padding:2px 12px 10px;margin-bottom:9px}}.c1{{background:#f2f2f2;border-top:4px solid #111}}
.c1 .p{{font-size:12px;line-height:1.7;margin:7px 0 0}}.c3{{background:#fff;border:1.3px solid #111}}
table.res{{width:100%;border-collapse:collapse;font-size:10.5px}}.res th{{background:#111;color:#fff;font-weight:500;padding:4px 3px}}
.res td{{border-bottom:1px solid #ccc;padding:3.4px 3px;text-align:center}}.res td.t{{text-align:left}}.res td.r{{font-weight:900}}
.res tr.x td{{background:#ececec}}.res td.d{{white-space:nowrap;text-align:left;font-size:10px}}
.lv{{display:inline-flex;gap:2px}}.lv i{{display:inline-block;width:7px;height:7px;border:1.1px solid #111}}.lv i.f{{background:#111}}
.leg{{font-size:9.5px;color:#666;text-align:right;margin-top:4px}}
.link{{border:1.5px solid #111;padding:6px 10px;font-size:11.5px;line-height:1.5;display:flex;gap:9px;align-items:center;margin-top:auto}}
.link b{{background:#111;color:#fff;padding:2px 7px;font-size:10.5px;white-space:nowrap}}
.fixed .body{{display:flex;flex-direction:column}}.fixed .inner{{display:flex;flex-direction:column;flex:1}}
""" + FIG_CSS

# 페이지 나누기·고정 장 맞춤은 브라우저에서 실제 높이로 한다(글꼴·수식을 다 그린 뒤).
JS = WAIT_FONTS + """
(async()=>{
 try{document.querySelectorAll('.m').forEach(e=>{try{katex.render(e.dataset.t,e,{throwOnError:false})}catch(x){e.textContent=e.dataset.t}})}catch(x){document.querySelectorAll('.m').forEach(e=>e.textContent=e.dataset.t)}
 await __waitFonts();
 const out=document.getElementById('out');const head=document.getElementById('meta').dataset;let pages=[];
 const ph=`<div class="ph">${head.logo?`<img src="${head.logo}" alt="">`:'<span class="bt">유진수학</span>'}<span class="r">${head.label}</span></div>`;
 function newPage(fixed){const p=document.createElement('div');p.className='page'+(fixed?' fixed':'');
  p.innerHTML=ph+'<div class="body"></div><div class="pfoot"><span>유진수학 · '+head.kind+'</span><span class="pn"></span></div>';
  out.appendChild(p);pages.push(p);return p.querySelector('.body');}
 const fixedSrc=[...document.querySelectorAll('#src > .fixedpage')];
 if(fixedSrc.length){ // 요약 고정 장: 장마다 내용이 넘치면 글자를 조금씩 줄여 맞춘다
  for(const fp of fixedSrc){const b=newPage(true);const inner=document.createElement('div');inner.className='inner';b.appendChild(inner);
   while(fp.firstChild)inner.appendChild(fp.firstChild);
   let fs=1;while(b.scrollHeight>b.clientHeight+1&&fs>0.62){fs-=0.03;inner.style.zoom=fs;}}
 } else {
 const src=[...document.querySelectorAll('#src > *')];src.forEach(e=>e.remove());
 const fits=b=>head.summary==='1'||b.scrollHeight<=b.clientHeight+1;
 let body=newPage(false);let sec=null;
 function place(el){
  body.appendChild(el);if(fits(body))return;
  const chips=el.querySelector('.chips');
  if(chips&&chips.children.length>1){const rest=el.cloneNode(true);const rc=rest.querySelector('.chips');rc.innerHTML='';
   const lab=rest.querySelector('.lab,.slab');if(lab)lab.textContent+=' (이어서)';
   while(!fits(body)&&chips.children.length>1){rc.prepend(chips.lastElementChild);}
   if(!fits(body)){el.remove();}else{body=newPage(false);if(sec)body.appendChild(sec.cloneNode(true));place(rest);return;}
  } else el.remove();
  const last=body.lastElementChild;if(last&&last.classList.contains('sec'))last.remove();
  body=newPage(false);if(sec&&!el.matches('h3'))body.appendChild(sec.cloneNode(true));body.appendChild(el);
 }
 for(const el of src){if(el.matches('h3')){sec=el.cloneNode(true);const h=el.cloneNode(true);h.classList.add('sec');place(h);continue;}place(el);}
 }
 pages.forEach((p,i)=>{p.querySelector('.pn').textContent=`${i+1} / ${pages.length}`;});
 document.body.dataset.pages=pages.length;
})();
"""


def item_html(it, kind, figs=True):
    fig = ''.join(figure_html(f) for f in it.get('figs') or []) if figs else ''
    prob, rest = split_problem(it['text'])
    k = 'miss' if kind == 'wrong' else 'check'
    head = f'<div class="hd">{tx(it["head"])}</div>' if it.get('head') else ''
    return f'<div class="box {k}"><span class="no">{it["no"]}번</span>{head}{prob}<div class="ex">{tx(rest)}</div>{fig}</div>'


def test_summary_pages(rec, secs):
    """2026-12-10 선생님: 실전 테스트 결과 요약 = 총평 1장 + 문항별 결과 1장, 2장 고정."""
    exam = rec['exam']
    sums = [it['text'] for t, k, its in secs if k == 'sum' for it in its]
    link = '<div class="link"><b>전체 피드백</b><span>문항별 문제·풀이 방향은 아래 링크에서 확인합시다.</span></div>'
    p1 = (f'<div class="fixedpage"><div class="ttl">{tx(rec["title"])} <b>피드백 요약</b></div>'
          f'<div class="card c1"><h3>총평</h3>{stat_card(exam)}' + ''.join(f'<div class="p">{tx(s)}</div>' for s in sums) + f'</div>{link}</div>')
    p2 = (f'<div class="fixedpage"><div class="ttl">{tx(rec["title"])} <b>피드백 요약</b></div>'
          f'<div class="card c3"><h3>문항별 결과</h3>{result_table(exam)}</div>{link}</div>')
    return [p1, p2]


def test_blocks(rec):
    secs = parse_test(rec['feedback'])
    summary = rec.get('only') == 'summary'
    if summary and rec.get('exam'):
        return test_summary_pages(rec, secs)
    full = rec['feedback']
    score = re.search(r'점수는\s*([\d.]+)\s*점', full)
    cnt = re.search(r'전체\s*(\d+)\s*문항\s*중\s*(\d+)\s*문항', full)
    wrong_nos = [it['no'] for _, k, its in secs if k == 'wrong' for it in its if it.get('no')]
    stats = ''
    if score:
        stats += f'<div class="stat k">점수<b>{E(score.group(1))}</b></div>'
    if cnt:
        stats += f'<div class="stat">맞힌 문항<b>{E(cnt.group(2))}/{E(cnt.group(1))}</b></div>'
    stats += f'<div class="stat">틀린 문항<b>{len(wrong_nos)}</b></div>'
    out = [f'<div><div class="ttl">{tx(rec["title"])} <b>피드백</b></div><div class="sub">{tx(rec.get("sub", ""))}</div>' + ('' if rec.get('exam') else f'<div class="stats">{stats}</div>') + '</div>']
    for title, kind, items in secs:
        if summary and kind != 'sum':
            continue
        out.append(f'<h3 class="{kind}">{E(title)}</h3>')
        if kind == 'sum' and rec.get('exam'):
            out.append(f'<div>{stat_card(rec["exam"])}</div>')
        for it in items:
            if it.get('no'):
                out.append(item_html(it, kind, not summary))
            else:
                fig = '' if summary else ''.join(figure_html(f) for f in it.get('figs') or [])
                cls = 'good' if kind == 'right' else 'none' if kind == 'wrong' else 'sumbox'
                out.append(f'<div class="box {cls}">{tx(it["text"])}{fig}</div>')
    if summary:
        if wrong_nos:
            out.append('<div class="box miss"><div class="slab">틀린 문항</div><div class="chips">'
                       + ''.join(f'<span class="chip">{n}번</span>' for n in wrong_nos) + '</div></div>')
        out.append('<div class="box none">문항별 피드백은 위의 「전체 피드백 한 번에 보기」 링크에서 확인해 주세요.</div>')
    return out


# 2026-12-28 선생님 지시: 맞음으로 채점됐지만 답이 틀린 문항은 틀린 문제로 넣고 요약에 반드시 적는다.
MISMARK = re.compile(r'채점(?:은|이)?\s*맞음으로')


def mismarked(secs):
    """틀린 문제 섹션에서 '채점은 맞음으로 되어 있지만 …' 문단의 문항 번호"""
    return [n for t, its in secs if '틀린' in t for i in its if i['kind'] != 'none' and MISMARK.search(i['text']) for n in i['nums']]


def mismark_box(nums):
    if not nums:
        return ''
    return ('<div class="box miss"><div class="slab">맞음으로 채점되었지만 답이 틀린 문항</div><div class="chips">'
            + ''.join(f'<span class="chip">{n}번</span>' for n in nums)
            + '</div><div style="margin-top:6px">정답과 달라 틀린 문제로 처리했습니다. 채점을 다시 확인해 주세요.</div></div>')


def blocks(rec, show_name=False):
    if is_test(rec['feedback']):
        return test_blocks(rec)
    secs = parse(rec['feedback'])
    good = sum(len(i['nums']) for _, its in secs for i in its if i['kind'] == 'good')
    right = [s for s in secs if '맞은' in s[0]]
    wrong_s = [s for s in secs if '틀린' in s[0]]
    check = sum(len(i['nums']) for _, its in right for i in its if i['kind'] in ('item', 'note'))
    wrong = sum(len(i.get('nums', [])) for _, its in wrong_s for i in its if i['kind'] != 'none')
    who = f'<div class="sub"><b>{E(rec["student"])}</b> 학생</div>' if show_name and rec.get('student') else ''
    out = [f'<div><div class="ttl">과제 풀이 <b>피드백</b></div><div class="sub">{tx(rec["title"])} · {tx(rec.get("sub", ""))}</div>{who}'
           f'<div class="stats"><div class="stat k">잘한 문제<b>{good}</b></div><div class="stat">점검 필요<b>{check}</b></div>'
           f'<div class="stat">틀린 문제<b>{wrong}</b></div></div></div>']
    if mismarked(secs):  # 요약 그림과 전체 페이지 머리 카드 둘 다
        out.append(mismark_box(mismarked(secs)))
    if rec.get('only') == 'summary':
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
        if rec.get('only') == 'wrong' and cls != 'wrong':
            continue
        out.append(f'<h3 class="{cls}">{E(title)}</h3>')
        for it in items:
            fig = ''.join(figure_html(f) for f in it.get('figs') or [])
            if it['kind'] == 'none':
                out.append(f'<div class="box none">{tx(it["text"])}{fig}</div>')
            elif it['kind'] == 'good':
                out.append('<div class="box good"><div class="lab">풀이과정에 문제가 없습니다. 잘했습니다!</div><div class="chips">'
                           + ''.join(f'<span class="chip">{n}번</span>' for n in it['nums']) + '</div></div>')
            elif it['kind'] == 'note':
                out.append('<div class="box note"><div class="chips">' + ''.join(f'<span class="chip">{n}번</span>' for n in it['nums'])
                           + f'</div>{tx(it["text"])}{fig}</div>')
            else:
                k = 'miss' if cls == 'wrong' else 'check'
                b = f'<div class="b">{tx(it["b"])}</div>' if it['b'] else ''
                out.append(f'<div class="box {k}"><span class="no">{it["nums"][0]}번</span><div>{tx(it["a"])}</div>{b}{fig}</div>')
    return out


def safe(s):
    return re.sub(r'[^0-9A-Za-z_-]+', '', str(s)) or 'f'


MAX_IMAGES = 0
DAECHION_MAX = 1600
DEFAULT_SCALE = DAECHION_MAX / H
DAECHION_MAX_IMAGES = 10
WEBP_MAX = 16383
GAP = 12


def stack(pngs, scale=2):
    import io
    from PIL import Image
    ims = [Image.open(io.BytesIO(b)).convert('RGB') for b in pngs]
    gap = int(GAP * scale)
    w = max(i.width for i in ims)
    h = sum(i.height for i in ims) + gap * (len(ims) - 1)
    out = Image.new('RGB', (w, h), (217, 217, 217))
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
    k = min(n, limit) if limit else n
    base, extra = divmod(n, k) if k else (0, 0)
    out, s = [], 0
    for i in range(k):
        e = s + base + (1 if i < extra else 0)
        out.append((s, e))
        s = e
    return out


def katex_assets(katex=None):
    try:
        kd = katex_dir(katex)
    except SystemExit:
        return '', ''  # KaTeX 가 없으면 수식은 글자 그대로(멈추지 않음)
    css = (kd / 'katex.min.css').read_text(encoding='utf-8').replace('url(fonts/', 'url(' + (kd / 'fonts').as_uri() + '/')
    return css, (kd / 'katex.min.js').read_text(encoding='utf-8')


def render(records, folder, fmt='webp', quality=95, scale=DEFAULT_SCALE, channel=None, webfont=True, show_name=False,
           max_images=MAX_IMAGES, katex=None):
    from playwright.sync_api import sync_playwright
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    kcss, kjs = katex_assets(katex)
    logo = logo_uri()
    result = {}
    with sync_playwright() as p:
        br = launch(p, channel)
        pg = br.new_page(viewport={'width': W + 40, 'height': H + 40}, device_scale_factor=scale)
        for rec in records:
            test = is_test(rec['feedback'])
            label = (rec.get('exam') or {}).get('label') or rec.get('title', '')
            kind = '시험 피드백' if test else '과제 피드백'
            page = (f'<!doctype html><html lang="ko"><head><meta charset="utf-8">{FONT_LINK if webfont else ""}'
                    f'<style>{kcss}{CSS}</style><script>{kjs}</script></head><body>'
                    f'<div id="meta" data-logo="{logo}" data-label="{E(label, quote=True)}" data-kind="{kind}"'
                    f' data-summary="{"1" if rec.get("only") == "summary" else ""}"></div>'
                    f'<div id="src">{"".join(blocks(rec, show_name))}</div><div id="out"></div><script>{JS}</script></body></html>')
            rid = safe(rec['id'])
            tmp = folder / f'_{rid}.html'
            tmp.write_text(page, encoding='utf-8')
            pg.goto(tmp.as_uri(), wait_until='load', timeout=60000)
            pg.wait_for_function('document.body.dataset.pages', timeout=60000)
            pg.wait_for_timeout(300)
            if rec.get('only') == 'summary' and not (test and rec.get('exam')):  # 요약 한 장은 내용 높이만큼
                pg.evaluate("document.querySelectorAll('.page').forEach(p=>{p.style.height='auto';p.querySelector('.body').style.overflow='visible'})")
            n = int(pg.evaluate('document.body.dataset.pages'))
            shots = [pg.locator('.page').nth(i).screenshot() for i in range(n)]
            tmp.unlink()
            files = []
            for j, (s, e) in enumerate(group(n, max_images) if max_images and n > max_images else [(i, i + 1) for i in range(n)]):
                png = shots[s] if e - s == 1 else stack(shots[s:e], scale)
                files.append(str(save_image(png, folder / f'{rid}_{j + 1:02d}', fmt, quality)))
            result[str(rec['id'])] = files
        br.close()
    return result


if __name__ == '__main__':
    ap = add_common_args(argparse.ArgumentParser(description='과제·테스트 피드백 글 → 대치온 그림'))
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--no-name', dest='show_name', action='store_false', help='학생 이름을 넣지 않음(기본)')
    g.add_argument('--show-name', dest='show_name', action='store_true', help='학생 이름을 넣음(공개 주소에 올릴 때는 쓰지 말 것)')
    ap.set_defaults(show_name=False)
    ap.add_argument('--max-images', type=int, default=MAX_IMAGES, help='그림 최대 장수(기본 0=묶지 않음)')
    ap.add_argument('--katex', default=None, help='KaTeX dist 폴더(기본: KATEX_DIR 또는 /tmp/katex/package/dist)')
    ap.set_defaults(scale=DEFAULT_SCALE, quality=95)
    a = ap.parse_args()
    recs = json.loads(Path(a.input).read_text(encoding='utf-8'))
    res = render(recs, a.outdir, a.format, a.quality, a.scale, a.channel, not a.no_webfont, a.show_name, a.max_images, a.katex)
    print(json.dumps(res, ensure_ascii=False, indent=1))
