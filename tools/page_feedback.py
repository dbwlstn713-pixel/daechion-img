"""과제 피드백 글(● 섹션 / ▷ 항목) → 한 페이지 HTML (전체 피드백 링크용, 2026-12-07 선생님 지시).

대치온은 피드백 그림을 한 응시 10장·긴 쪽 1600px 로 제한하므로, 문항이 많은 과제는 전체 피드백을
웹 페이지 하나로 올리고 대치온 피드백 글에 주소를 넣는다. 글자라서 확대해도 선명하다.
디자인·분류는 render_feedback.py 와 같다(parse·blocks·CSS 를 그대로 씀). 학생 이름은 넣지 않는다.
사용: python page_feedback.py <입력.json> <출력폴더>
입력: render_feedback.py 와 같은 JSON(only 는 무시 — 항상 전체).
출력(표준출력): {"scoreId": "<출력폴더>/scoreId.html"} JSON
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_feedback import CSS, E, blocks, is_test, safe  # noqa: E402
# 2026-12-08: 테스트 피드백(실전TEST·동형)도 같은 방식(render_feedback.is_test 로 판별, 총평·틀린·맞은 문항 섹션).

PAGE_CSS = """
body{background:#e9e6f2;-webkit-text-size-adjust:100%;font-family:'Noto Sans KR','Apple SD Gothic Neo','Malgun Gothic',system-ui,sans-serif}
.wrap{max-width:480px;margin:0 auto;background:#fff;padding:20px 18px 28px;min-height:100vh}
.nav{display:flex;gap:8px;position:sticky;top:0;background:#fff;padding:8px 0;z-index:2}
.nav a{flex:1;text-align:center;text-decoration:none;font-weight:700;font-size:14px;border-radius:9px;padding:8px 0;
border:1px solid #cbb9ea;color:#5b3a9e;background:#f8f5fd}
.nav a.w{border-color:#f4c7cf;color:#d9485f;background:#fff4f5}
h3{scroll-margin-top:56px}
.foot{margin-top:18px;padding-top:8px;border-top:1px solid #eee;font-size:11.5px;color:#9a97a8}
"""


def page(rec):
    rec = {k: v for k, v in rec.items() if k != 'only'}
    bl = blocks(rec)
    body = ''.join(bl[1:])
    has_r, has_w = '<h3 class="right">' in body, '<h3 class="wrong">' in body
    body = body.replace('<h3 class="right">', '<h3 id="right" class="right">', 1)
    body = body.replace('<h3 class="wrong">', '<h3 id="wrong" class="wrong">', 1)
    nav = ''
    if has_r and has_w:
        nav = '<div class="nav"><a href="#right">맞은 문제</a><a class="w" href="#wrong">틀린 문제</a></div>'
    return ('<!doctype html><html lang="ko"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="robots" content="noindex,nofollow">'
            f'<title>{"시험 피드백" if is_test(rec["feedback"]) else "과제 풀이 피드백"} · {E(rec["title"])}</title><style>{CSS}{PAGE_CSS}</style></head><body>'
            f'<div class="wrap">{bl[0]}{nav}{body}<div class="foot">유진수T · 매시브</div></div></body></html>')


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
