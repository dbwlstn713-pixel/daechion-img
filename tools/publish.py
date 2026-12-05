"""이미지를 daechion-img 저장소에 올리고 raw 주소를 JSON 으로 출력한다(클라우드 루틴용).

올리기: python publish.py a_01.webp a_02.webp [--repo DIR] [--dry-run]
  → img/<YYYYMM>/<무작위16자>-<nn>.<확장자> 로 복사 → git add/commit → git push origin HEAD:main
    (push 실패 시 git pull --rebase origin main 후 1회 재시도) → raw 주소 확인(최대 60초) → JSON 출력
    {"ok": true, "urls": [...], "paths": [...], "pushed": true, "verified": true}
정리: python publish.py --cleanup [--days 2] [--repo DIR] [--dry-run]
  → img/ 아래 저장소에 들어온 지 2일 지난 파일을 git rm → 커밋 → push. (대치온이 이미 자기 저장소로 복사해 갔으므로)
  저장소 기록 정리(orphan 등)는 하지 않는다.
--dry-run: git 명령을 실행하지 않고(복사만 함) 실행할 명령과 주소를 보여 준다.
저장소 위치: --repo > 환경변수 DAECHION_IMG_REPO > 이 파일이 저장소 tools/ 안에 있으면 그 저장소 > /home/user/daechion-img
"""
import argparse
import json
import os
import secrets
import shutil
import string
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAW_BASE = os.environ.get('DAECHION_IMG_RAW', 'https://raw.githubusercontent.com/dbwlstn713-pixel/daechion-img/main')
ALLOWED = {'.webp', '.png', '.jpg', '.jpeg', '.gif'}
MAX_FILES = 5  # 대치온 images 한 번에 최대 5장
KST = timezone(timedelta(hours=9))


def default_repo():
    if os.environ.get('DAECHION_IMG_REPO'):
        return Path(os.environ['DAECHION_IMG_REPO'])
    here = Path(__file__).resolve().parent.parent
    if (here / '.git').exists():
        return here
    return Path('/home/user/daechion-img')


class Git:
    def __init__(self, repo, dry):
        self.repo, self.dry, self.log = repo, dry, []
        self.ident = []
        if not dry:
            name = self.run('config', 'user.email', check=False).stdout.strip()
            if not name:  # 클라우드에 git 사용자 설정이 없을 때만 일반 이름을 쓴다
                self.ident = ['-c', 'user.name=daechion-img bot', '-c', 'user.email=daechion-img-bot@users.noreply.github.com']

    def run(self, *args, check=True):
        cmd = ['git', *self.ident, *args]
        self.log.append(' '.join(args))
        if self.dry:
            return subprocess.CompletedProcess(cmd, 0, '', '')
        r = subprocess.run(cmd, cwd=self.repo, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if check and r.returncode:
            raise RuntimeError(f'git {" ".join(args)} 실패: {r.stderr.strip()[:500]}')
        return r

    def push(self):
        r = self.run('push', '-q', 'origin', 'HEAD:main', check=False)
        if r.returncode == 0:
            return True
        self.run('pull', '-q', '--rebase', 'origin', 'main')
        self.run('push', '-q', 'origin', 'HEAD:main')
        return True


def rand16():
    a = string.ascii_lowercase + string.digits
    return ''.join(secrets.choice(a) for _ in range(16))


def verify(urls, wait=60):
    """push 직후 raw 주소가 열리는지 확인(HEAD). 모두 200 이면 True."""
    left, end = list(urls), time.time() + wait
    while left and time.time() < end:
        for u in list(left):
            try:
                req = urllib.request.Request(u, method='HEAD', headers={'User-Agent': 'daechion-img-publish'})
                with urllib.request.urlopen(req, timeout=10) as r:
                    if r.status == 200:
                        left.remove(u)
            except Exception:
                pass
        if left:
            time.sleep(3)
    return not left


def publish(files, repo, dry, check=True):
    files = [Path(f) for f in files]
    if not files:
        raise SystemExit('올릴 파일이 없습니다')
    if len(files) > MAX_FILES:
        raise SystemExit(f'한 번에 최대 {MAX_FILES}장(대치온 images 제한) — {len(files)}장 받음')
    for f in files:
        if not f.is_file():
            raise SystemExit(f'파일 없음: {f}')
        if f.suffix.lower() not in ALLOWED:
            raise SystemExit(f'허용되지 않는 형식: {f.name} (PNG·JPEG·WebP·GIF)')
    git = Git(repo, dry)
    sub = f'img/{datetime.now(KST):%Y%m}'
    key = rand16()
    (repo / sub).mkdir(parents=True, exist_ok=True)
    paths = []
    for i, f in enumerate(files, 1):
        rel = f'{sub}/{key}-{i:02d}{f.suffix.lower()}'
        shutil.copyfile(f, repo / rel)
        paths.append(rel)
    git.run('add', '--', *paths)
    git.run('commit', '-q', '-m', f'img: add {len(paths)}')
    pushed = False if dry else git.push()
    urls = [f'{RAW_BASE}/{p}' for p in paths]
    ok_url = None if (dry or not check) else verify(urls)
    return {'ok': True, 'dryRun': dry, 'urls': urls, 'paths': paths, 'pushed': pushed, 'verified': ok_url, 'git': git.log}


def added_times(repo, git_ok):
    """img/ 아래 파일 → 저장소에 처음 들어온 시각(epoch). git 이 없으면(로컬 dry-run) 파일 수정 시각."""
    files = [p.relative_to(repo).as_posix() for p in (repo / 'img').rglob('*') if p.is_file()] if (repo / 'img').exists() else []
    if not git_ok:
        return {f: (repo / f).stat().st_mtime for f in files}
    r = subprocess.run(['git', 'log', '--format=@%ct', '--name-only', '--diff-filter=A', '--', 'img'],
                       cwd=repo, capture_output=True, text=True, encoding='utf-8', errors='replace', check=True)
    t, out = None, {}
    for line in r.stdout.splitlines():
        if line.startswith('@'):
            t = int(line[1:])
        elif line.strip() and line.strip() not in out:
            out[line.strip()] = t  # log 는 최신부터 → 처음 본 값이 가장 최근 추가 시각
    return {f: out.get(f, time.time()) for f in files}


def cleanup(repo, days, dry):
    git_ok = shutil.which('git') is not None
    if not dry:
        Git(repo, False).run('pull', '-q', '--rebase', 'origin', 'main', check=False)
    cut = time.time() - days * 86400
    old = sorted(f for f, t in added_times(repo, git_ok).items() if t < cut)
    git = Git(repo, dry)
    if old:
        for i in range(0, len(old), 200):
            git.run('rm', '-q', '--', *old[i:i + 200])
        git.run('commit', '-q', '-m', f'img: remove {len(old)} older than {days}d')
        if not dry:
            git.push()
    return {'ok': True, 'dryRun': dry, 'removed': old, 'count': len(old), 'git': git.log,
            'ageSource': 'git log' if git_ok else 'mtime(git 없음)'}


def main():
    ap = argparse.ArgumentParser(description='daechion-img 저장소에 이미지 올리기/정리')
    ap.add_argument('files', nargs='*')
    ap.add_argument('--repo', default=None)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--cleanup', action='store_true')
    ap.add_argument('--days', type=float, default=2)
    ap.add_argument('--no-verify', action='store_true', help='push 뒤 raw 주소 확인을 건너뜀')
    a = ap.parse_args()
    repo = Path(a.repo) if a.repo else default_repo()
    if not repo.is_dir():
        raise SystemExit(f'저장소 폴더 없음: {repo}')
    try:
        res = cleanup(repo, a.days, a.dry_run) if a.cleanup else publish(a.files, repo, a.dry_run, not a.no_verify)
    except (RuntimeError, OSError) as e:
        print(json.dumps({'ok': False, 'error': str(e)}, ensure_ascii=False))
        sys.exit(1)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if res.get('verified') is False:
        sys.exit(2)


if __name__ == '__main__':
    main()
