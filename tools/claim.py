#!/usr/bin/env python3
"""같은 응시를 두 실행이 함께 만들지 않게 '작업 중' 표시를 남긴다(2026-12-23).

사용: python tools/claim.py <scoreId 또는 retake-번호>
  → {"mine": true}                     이 실행이 맡음. 이어서 진행
  → {"mine": false, "minutes": n}      다른 실행이 n분 전에 맡음. 이 응시는 건너뜀(건너뜀 기록·알림 없음)
  → {"mine": true, "how": "no-lock"}   표시를 못 남김(접속 오류 등). 그대로 진행
저장소 claims 브랜치에 표시 파일을 하나 올린다. 먼저 올린 실행만 성공하고, 늦은 실행은 push 가 거절되어 다시 읽고 물러난다.
표시는 HOLD 분이 지나면 무효(멈춘 실행 대비), 하루가 지나면 지운다. 번호는 해시로만 적는다. force push 하지 않는다.
같은 실행이 다시 부르면 mine=true 가 나온다(실행 표시 /tmp/claim-run-id).
"""
import hashlib, json, os, secrets, shutil, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRANCH = 'claims'
HOLD = 90
RUN = Path(os.environ.get('CLAIM_RUN_FILE', str(Path(tempfile.gettempdir()) / 'claim-run-id')))


def git(*a, cwd):
    return subprocess.run(['git', '-c', 'user.name=daechion-img', '-c', 'user.email=daechion-img@users.noreply.github.com', *a],
                          cwd=str(cwd), capture_output=True, text=True, timeout=60)


def attempt(key, me, url, work):
    """True=맡음, 숫자=다른 실행이 맡은 뒤 지난 분, None=경쟁에서 밀림(다시)."""
    has = git('ls-remote', '--heads', url, BRANCH, cwd=ROOT)
    if has.returncode:
        raise RuntimeError(has.stderr[:200])
    if has.stdout.strip():
        r = git('clone', '-q', '--depth', '1', '--branch', BRANCH, url, str(work), cwd=ROOT)
        if r.returncode:
            raise RuntimeError(r.stderr[:200])
    else:
        work.mkdir(parents=True)
        git('init', '-q', cwd=work); git('checkout', '-q', '--orphan', BRANCH, cwd=work); git('remote', 'add', 'origin', url, cwd=work)
    now, f = time.time(), work / 'c' / (key + '.json')
    if f.is_file():
        d = json.loads(f.read_text(encoding='utf-8'))
        if d['run'] == me:
            return True
        if now - d['at'] < HOLD * 60:
            return round((now - d['at']) / 60)
    f.parent.mkdir(exist_ok=True)
    for old in f.parent.glob('*.json'):
        if now - json.loads(old.read_text(encoding='utf-8'))['at'] > 86400:
            old.unlink()
    f.write_text(json.dumps({'run': me, 'at': int(now)}), encoding='utf-8')
    git('add', '-A', cwd=work)
    if git('commit', '-q', '-m', 'claim', cwd=work).returncode:
        raise RuntimeError('commit 실패')
    r = git('push', '-q', 'origin', f'HEAD:refs/heads/{BRANCH}', cwd=work)
    if r.returncode == 0:
        return True
    if any(w in r.stderr for w in ('rejected', 'fetch first', 'non-fast-forward', 'failed to lock', 'cannot lock')):
        return None
    raise RuntimeError(r.stderr[:200])


def main(score):
    if not RUN.is_file():
        RUN.write_text(secrets.token_hex(8), encoding='utf-8')
    me = RUN.read_text(encoding='utf-8').strip()
    key = hashlib.sha256(('daechion:' + score).encode()).hexdigest()[:24]
    work = Path(tempfile.mkdtemp(prefix='claim-'))
    try:
        url = os.environ.get('CLAIM_REMOTE') or git('remote', 'get-url', 'origin', cwd=ROOT).stdout.strip()
        for i in range(8):
            r = attempt(key, me, url, work / str(i))
            if r is True:
                return {'mine': True}
            if r is not None:
                return {'mine': False, 'minutes': r}
            time.sleep(0.5 + secrets.randbelow(2000) / 1000)
        return {'mine': True, 'how': 'no-lock', 'error': '경쟁이 계속됨'}
    except Exception as e:
        return {'mine': True, 'how': 'no-lock', 'error': str(e)[:200]}
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print(json.dumps(main(sys.argv[1]), ensure_ascii=False))
