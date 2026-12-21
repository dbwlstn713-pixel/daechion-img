"""질의응답 답변 초안 → 대치온 답변용 풀이 그림 (클라우드용).

2026-12-21 선생님 지시: "질의응답 게시판에 올리는 사진 디자인 양식을 과제 피드백 디자인 양식과 똑같이" —
디자인(흑백 v3: 유진수학 마크, 검은 네모 섹션 제목, 회색·흰색 카드, 글꼴, 900x1600, 쪽 나누기, 꼬리말)을
render_feedback.py 에서 그대로 가져다 쓴다. 디자인을 고칠 때는 render_feedback.py 만 고치면 둘 다 바뀐다.
이전 판(보라색, 800x1422)은 저장소 기록에 남아 있다. 이미 게시된 답변은 다시 만들지 않는다.

초안 형식: [핵심] / [학생 풀이] / [풀이] 1) 2) … / [정답] / [한마디]  (단순 문의는 [안내])
글 속 $...$ 는 KaTeX, '[그래프] {…}'·'[벤다이어그램] {…}' 줄은 그 자리에 그림.
사용: python render_answer.py <입력.json> <출력폴더> [--katex DIR] [--format webp|png] [--scale 2]
입력: [{"id": "질문ID", "title": "질문 제목", "lecture": "강의 이름", "draft": "초안 전문"}]
출력(표준출력): {"질문ID": ["<출력폴더>/질문ID_01.webp", ...]} JSON
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import add_common_args, katex_dir, launch, save_image  # noqa: E402
from figures import figure_html  # noqa: E402
from render_feedback import CSS as FEEDBACK_CSS, DEFAULT_SCALE, E, FONT_LINK, H, JS, W, katex_assets, logo_uri, tx  # noqa: E402

TAGS = ['핵심', '학생 풀이', '풀이', '정답', '한마디', '안내']
# 과제 피드백 카드에 없는 것은 정답 줄뿐이다(과제 피드백 요약의 검은 칸과 같은 모양).
CSS = FEEDBACK_CSS + """
.answer{background:#111;color:#fff;font-size:16px;font-weight:700;line-height:1.7}
.box .fg{margin:4px 0}
"""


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


def lines_html(lines, sep='<br>'):
    """글 줄은 sep 으로 잇고, 그림 줄은 그 자리에 그림."""
    out, buf = [], []
    for ln in lines + [None]:
        fig = figure_html(ln) if ln is not None else ''
        if ln is not None and fig is None:
            buf.append(tx(ln))
            continue
        if buf:
            out.append(f'<div>{sep.join(buf)}</div>')
            buf = []
        out.append(fig)
    return ''.join(out)


def blocks(rec):
    lecture = rec.get('lecture') or ''
    out = [f'<div><div class="ttl">질의응답 <b>풀이</b></div><div class="sub">{tx(rec["title"])}' + (f' · {tx(lecture)}' if lecture else '') + '</div></div>']
    box = {'핵심': 'sumbox', '학생 풀이': 'check', '정답': 'answer', '한마디': 'good', '안내': 'sumbox'}
    for tag, lines in parse(rec['draft']):
        if tag != '안내':
            out.append(f'<h3>{tag}</h3>')
        if tag != '풀이':
            out.append(f'<div class="box {box[tag]}">{lines_html(lines)}</div>')
            continue
        steps, lead = [], []
        for ln in lines:
            m = re.match(r'(\d+)[).]\s*(.*)$', ln)
            if m:
                steps.append((m.group(1), [m.group(2)]))
            elif steps:
                steps[-1][1].append(ln)
            else:
                lead.append(ln)
        if lead:
            out.append(f'<div class="box none">{lines_html(lead)}</div>')
        # 과제 피드백의 문항 카드와 같은 모양: 검은 번호 + 글
        out += [f'<div class="box miss"><span class="no">{n}</span>{lines_html(t, " ")}</div>' for n, t in steps]
    return out


def safe(s):
    return re.sub(r'[^0-9A-Za-z_-]+', '', str(s)) or 'q'


def render(records, folder, katex=None, fmt='webp', quality=95, scale=DEFAULT_SCALE, channel=None, webfont=True):
    from playwright.sync_api import sync_playwright
    katex_dir(katex)      # 풀이 그림은 수식이 꼭 필요하므로 KaTeX 가 없으면 멈춘다
    kcss, kjs = katex_assets(katex)
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    logo = logo_uri()
    result = {}
    with sync_playwright() as p:
        br = launch(p, channel)
        pg = br.new_page(viewport={'width': W + 40, 'height': H + 40}, device_scale_factor=scale)
        for rec in records:
            rid = safe(rec['id'])
            page = (f'<!doctype html><html lang="ko"><head><meta charset="utf-8">{FONT_LINK if webfont else ""}'
                    f'<style>{kcss}{CSS}</style><script>{kjs}</script></head><body>'
                    f'<div id="meta" data-logo="{logo}" data-label="{E(rec.get("lecture") or rec["title"], quote=True)}"'
                    f' data-kind="질의응답" data-summary=""></div>'
                    f'<div id="src">{"".join(blocks(rec))}</div><div id="out"></div><script>{JS}</script></body></html>')
            tmp = folder / f'_{rid}.html'
            tmp.write_text(page, encoding='utf-8')
            pg.goto(tmp.as_uri(), wait_until='load', timeout=60000)
            pg.wait_for_function('document.body.dataset.pages', timeout=60000)
            pg.wait_for_timeout(300)
            # 한 단계가 한 장보다 길면 아래가 잘린다 → 조용히 잘리지 않게 알린다(초안의 그 단계를 나눠 다시 만든다).
            cut = pg.evaluate("[...document.querySelectorAll('.body')].map((b,i)=>b.scrollHeight>b.clientHeight+1?i+1:0).filter(Boolean)")
            if cut:
                print(f'주의: {rid} {cut}장의 내용이 한 장보다 길어 잘렸습니다. 그 단계를 둘로 나눠 다시 만드세요.', file=sys.stderr)
            n = int(pg.evaluate('document.body.dataset.pages'))
            files = [str(save_image(pg.locator('.page').nth(i).screenshot(), folder / f'{rid}_{i + 1:02d}', fmt, quality)) for i in range(n)]
            tmp.unlink()
            result[str(rec['id'])] = files
        br.close()
    return result


if __name__ == '__main__':
    ap = add_common_args(argparse.ArgumentParser(description='질의응답 초안 → 풀이 그림'))
    ap.add_argument('--katex', default=None, help='KaTeX dist 폴더(기본: 환경변수 KATEX_DIR 또는 /tmp/katex/package/dist)')
    ap.set_defaults(quality=95, scale=DEFAULT_SCALE)
    a = ap.parse_args()
    recs = json.loads(Path(a.input).read_text(encoding='utf-8'))
    res = render(recs, a.outdir, a.katex, a.format, a.quality, a.scale, a.channel, not a.no_webfont)
    print(json.dumps(res, ensure_ascii=False, indent=1))
