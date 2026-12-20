#!/usr/bin/env python3
"""피드백 페이지가 실제 주소로 열릴 때까지 기다린다(2026-12-20: 올린 지 1분 안에 학생이 눌러 404 가 난 일).

사용: python tools/wait_pages.py <페이지 주소 또는 f/이름.html> [최대 초=300]
 - 클라우드는 github.io 접속이 막혀 있어 직접 열어 볼 수 없다 → GitHub 의 Pages 반영 기록(공개 API)을 본다:
   그 페이지를 올린 커밋 시각보다 뒤에 만들어진 github-pages 반영이 success 면 끝.
 - API 를 못 쓰면(막힘·횟수 제한) 올린 뒤 180초가 지날 때까지 그냥 기다린다.
 - 언제나 종료 코드 0, 마지막 줄 JSON {"ok": true, "how": "deployed"|"waited", "seconds": n} — 피드백 저장을 막지 않는다.
"""
import json, os, re, sys, time, urllib.request

OWNER = os.environ.get('GH_OWNER', 'dbwlstn713-pixel'); REPO = os.environ.get('GH_REPO', 'daechion-img')
API = f'https://api.github.com/repos/{OWNER}/{REPO}'
FALLBACK = 180


def get(url):
    h = {'User-Agent': 'page-wait', 'Accept': 'application/vnd.github+json'}
    tok = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    if tok:
        h['Authorization'] = 'Bearer ' + tok
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=15) as r:
        return json.loads(r.read().decode('utf-8'))


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 0
    m = re.search(r'(f/[A-Za-z0-9_-]+\.html)', argv[1])
    path = m.group(1) if m else argv[1]
    limit = int(argv[2]) if len(argv) > 2 else 300
    start = time.time(); pushed = None; api = True
    try:
        c = get(f'{API}/commits?sha=gh-pages&path={path}&per_page=1')
        pushed = c[0]['commit']['committer']['date'] if c else None
    except Exception:
        api = False
    while api and pushed and time.time() - start < limit:
        try:
            for d in get(f'{API}/deployments?environment=github-pages&per_page=5'):
                if d['created_at'] >= pushed:
                    if any(s['state'] == 'success' for s in get(d['statuses_url'] + '?per_page=10')):
                        time.sleep(5)
                        print(json.dumps({'ok': True, 'how': 'deployed', 'seconds': round(time.time() - start)})); return 0
        except Exception:
            api = False; break
        time.sleep(20)
    # API 를 못 썼거나 시간 안에 반영 기록을 못 봄: 올린 뒤 FALLBACK 초가 지날 때까지 기다림
    left = FALLBACK - (time.time() - start)
    if left > 0:
        time.sleep(left)
    print(json.dumps({'ok': True, 'how': 'waited', 'seconds': round(time.time() - start)})); return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
