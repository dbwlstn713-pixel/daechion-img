"""저장소 기록 비우기(2026-12-07 선생님 지시: 반년에 한 번쯤 기록을 비움).

브랜치의 지금 파일은 그대로 두고, 지난 기록만 부모 없는 커밋 하나로 바꾼다(그림 기록이 저장소 용량의 대부분).
사용: python tools/squash_history.py [브랜치=main] [--dry-run]
- gh-pages 는 비우지 않는다: publish_page.py --cleanup 이 처음 올린 커밋 날짜로 90일을 세기 때문.
- 안전장치: 새 커밋의 파일 트리가 이전 끝 커밋과 같아야 하고, main 이면 tools/render_feedback.py 가 있어야 하며,
  push 는 --force-with-lease=<브랜치>:<방금 받은 sha> — 그사이 다른 실행이 올렸으면 실패하고 아무것도 바꾸지 않는다.
- 파일 이름·내용이 같으므로 브랜치 이름으로 된 주소(raw .../main/img/...)는 그대로. 커밋 해시로 된 옛 주소는 사라진다.
- 비운 직후 publish.py --cleanup 은 그림을 비운 날 올린 것으로 보므로 그림 삭제가 최대 2일 늦어진다.
출력: JSON {ok, branch, dryRun, old, new, tree, commitsBefore, error}
"""
import json
import subprocess
import sys


def git(*a, check=True):
    r = subprocess.run(['git', *a], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f'git {" ".join(a)} 실패: {r.stderr.strip()[:300]}')
    return r.stdout.strip()


def squash(branch, dry):
    res = {'ok': False, 'branch': branch, 'dryRun': dry}
    try:
        if branch == 'gh-pages':
            raise RuntimeError('gh-pages 는 비우지 않음(90일 정리가 커밋 날짜 기준)')
        git('fetch', '-q', 'origin', f'+refs/heads/{branch}:refs/squash/{branch}')
        old = git('rev-parse', f'refs/squash/{branch}')
        tree = git('rev-parse', f'{old}^{{tree}}')
        res.update(old=old, tree=tree, commitsBefore=git('rev-list', '--count', old, check=False))
        if branch == 'main' and git('cat-file', '-t', f'{old}:tools/render_feedback.py', check=False) != 'blob':
            raise RuntimeError('main 에 tools/render_feedback.py 가 없음 — 중단')
        new = git('-c', 'user.name=daechion-img', '-c', 'user.email=daechion-img@users.noreply.github.com',
                  'commit-tree', tree, '-m', f'{branch}: 기록 비우기(지금 파일 그대로, 선생님 지시 반년마다)')
        if git('rev-parse', f'{new}^{{tree}}') != tree:
            raise RuntimeError('새 커밋 트리가 다름 — 중단')
        res['new'] = new
        if not dry:
            r = subprocess.run(['git', 'push', f'--force-with-lease=refs/heads/{branch}:{old}', 'origin',
                                f'{new}:refs/heads/{branch}'], capture_output=True, text=True)
            if r.returncode:
                raise RuntimeError(f'push 실패(바뀐 것 없음): {r.stderr.strip()[-300:]}')
            git('fetch', '-q', 'origin', f'+refs/heads/{branch}:refs/squash/{branch}')
            if git('rev-parse', f'refs/squash/{branch}') != new:
                raise RuntimeError('push 뒤 원격 끝 커밋이 새 커밋과 다름')
        res['ok'] = True
    except RuntimeError as e:
        res['error'] = str(e)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return res['ok']


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '--dry-run']
    sys.exit(0 if squash(args[0] if args else 'main', '--dry-run' in sys.argv) else 1)
