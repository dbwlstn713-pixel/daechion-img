"""피드백 HTML 페이지를 저장소 gh-pages 브랜치(GitHub Pages)에 올리고 주소를 JSON 으로 출력한다(2026-12-07).

올리기: python publish_page.py a.html [b.html ...]
  → gh-pages 브랜치의 f/<무작위16자>.html 로 복사 → commit → push origin HEAD:gh-pages(한 번에 한 커밋)
  → https://<OWNER>.github.io/<REPO>/f/<이름>.html 이 열리는지 확인(최대 240초)
  → {"ok": true, "urls": [...], "pushed": true, "verified": true|false}
정리: python publish_page.py --cleanup [일수=90]  → 올린 지 그 일수가 지난 f/*.html 삭제(선생님 지시 90일 보관)
main 브랜치·img/·tools/ 는 건드리지 않는다. force push 하지 않는다.
환경변수 PAGES_OWNER·PAGES_REPO(기본 dbwlstn713-pixel / daechion-img), PAGES_WORK(기본 /tmp/pages-work).
"""
import json
import os
import secrets
import shutil
import string
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

OWNER = os.environ.get('PAGES_OWNER', 'dbwlstn713-pixel')
REPO = os.environ.get('PAGES_REPO', 'daechion-img')
BRANCH = 'gh-pages'
ROOT = Path(__file__).resolve().parent.parent
WORK = Path(os.environ.get('PAGES_WORK', '/tmp/pages-work'))


def git(args, cwd, check=True):
    r = subprocess.run(['git'] + args, cwd=str(cwd), capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f'git {" ".join(args)} 실패: {r.stderr.strip()[:300]}')
    return r


def cfg(key, default):
    v = git(['config', key], ROOT, check=False).stdout.strip()
    return v or default


def prepare():
    url = git(['remote', 'get-url', 'origin'], ROOT).stdout.strip()
    if (WORK / '.git').exists():
        git(['pull', '--ff-only', 'origin', BRANCH], WORK, check=False)
        return
    if WORK.exists():
        shutil.rmtree(WORK)
    r = subprocess.run(['git', 'clone', '--depth', '1', '--branch', BRANCH, url, str(WORK)], capture_output=True, text=True)
    if r.returncode == 0:
        return
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    git(['init', '-q'], WORK)
    git(['checkout', '-q', '--orphan', BRANCH], WORK)
    git(['remote', 'add', 'origin', url], WORK)
    (WORK / '.nojekyll').write_text('', encoding='utf-8')
    (WORK / 'index.html').write_text('<!doctype html><meta charset="utf-8"><meta name="robots" content="noindex">', encoding='utf-8')


def name():
    abc = string.ascii_lowercase + string.digits
    return ''.join(secrets.choice(abc) for _ in range(16))


def opened(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'page-check'}), timeout=15) as r:
            return r.status == 200
    except Exception:
        return False


def main(files):
    files = [Path(f) for f in files]
    for f in files:
        if not f.is_file() or f.suffix != '.html':
            raise SystemExit(f'html 파일 아님: {f}')
    prepare()
    (WORK / 'f').mkdir(exist_ok=True)
    urls = []
    for f in files:
        n = name() + '.html'
        shutil.copyfile(f, WORK / 'f' / n)
        urls.append(f'https://{OWNER}.github.io/{REPO}/f/{n}')
    git(['add', '-A'], WORK)
    ident = ['-c', f'user.name={cfg("user.name", "daechion-img")}', '-c', f'user.email={cfg("user.email", "daechion-img@users.noreply.github.com")}']
    git(ident + ['commit', '-q', '-m', f'page: add {len(files)}'], WORK)
    r = git(['push', 'origin', f'HEAD:{BRANCH}'], WORK, check=False)
    if r.returncode:
        git(ident + ['pull', '--rebase', 'origin', BRANCH], WORK, check=False)
        r = git(['push', 'origin', f'HEAD:{BRANCH}'], WORK, check=False)
    pushed = r.returncode == 0
    verified = False
    if pushed:
        end = time.time() + int(os.environ.get('PAGES_VERIFY_SECONDS', '240'))  # 클라우드는 github.io 접속이 막혀 있어 0 으로 준다
        while time.time() < end:
            if all(opened(u) for u in urls):
                verified = True
                break
            time.sleep(10)
    print(json.dumps({'ok': pushed, 'urls': urls, 'pushed': pushed, 'verified': verified,
                      'error': '' if pushed else r.stderr.strip()[:300]}, ensure_ascii=False, indent=1))


def cleanup(days):
    """올린 지 days 일이 지난 f/*.html 을 지운다(2026-12-07 선생님 지시: 90일 보관). 처음 올린 커밋 날짜 기준."""
    prepare()
    git(['fetch', '--unshallow', 'origin', BRANCH], WORK, check=False)
    now, removed = time.time(), []
    for f in sorted((WORK / 'f').glob('*.html')):
        t = git(['log', '--diff-filter=A', '--format=%ct', '--', f'f/{f.name}'], WORK, check=False).stdout.split()
        if t and now - int(t[-1]) > days * 86400:
            f.unlink()
            removed.append(f.name)
    pushed = True
    if removed:
        git(['add', '-A'], WORK)
        ident = ['-c', f'user.name={cfg("user.name", "daechion-img")}', '-c', f'user.email={cfg("user.email", "daechion-img@users.noreply.github.com")}']
        git(ident + ['commit', '-q', '-m', f'page: remove {len(removed)} older than {days}d'], WORK)
        pushed = git(['push', 'origin', f'HEAD:{BRANCH}'], WORK, check=False).returncode == 0
    print(json.dumps({'ok': pushed, 'removed': removed, 'count': len(removed), 'days': days}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    if sys.argv[1] == '--cleanup':
        cleanup(int(sys.argv[2]) if len(sys.argv) > 2 else 90)
    else:
        main(sys.argv[1:])
