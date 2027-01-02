"""대치온 제출 사진을 원본 그대로 받아, 바로 세운 JPG 로 저장한다(2027-01-02 선생님 지시: 자동 루틴 사진 받기 고치기).

대치온은 2026-12-29 부터 get_submission 응답에 사진을 붙이지 않고 '원본 주소(1시간)' 만 준다.
이 도구는 이번 실행의 기록에서 그 주소를 찾아 받는다. 주소를 손으로 옮겨 적지 않는다.

사용(먼저 get_submission 을 imageOffset 0 부터 끝까지 모두 부르고, 결과가 온 다음 차례에 실행):
  python tools/get_photos.py <scoreId 또는 retakeId> [--rotate 3=90,5=270] [--out <폴더>]
결과: /tmp/fb/photos/<번호>/p01.jpg, p02.jpg … (회전 정보 적용, 긴 쪽 3000 이하)
      옆으로 넓은 사진은 좌우 반쪽도 함께: p01L.jpg(왼쪽 54%), p01R.jpg(오른쪽 54%). PDF 로 낸 것은 p01.pdf.
--rotate: 회전 정보가 틀려 아직 누운 사진만 다시 돌린다. 90 은 반시계 방향, 거꾸로면 270.
출력 JSON(주소·학생 이름은 적지 않음):
  ok         N장 중 N장을 모두 받아 열었으면 true(끝 코드 0). 아니면 false(끝 코드 1)
  recall     받지 못한 사진의 imageOffset. 그 번호만 get_submission 을 다시 부르고 같은 명령을 한 번 더 돌린다(받은 사진은 다시 받지 않음)
  failed     사진 번호별 이유,  same  내용이 똑같은 사진 번호 묶음(학생이 같은 사진을 두 번 낸 것)
"""
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HOST = re.compile(r'https://mcp\.daechion\.com/f/[^\s"\\<>]+')
MAX = 3000


def need(mod, pkg):
    """파이썬 모듈을 불러오고, 없으면 한 번 설치한다."""
    try:
        return __import__(mod)
    except ImportError:
        subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', pkg], capture_output=True)
        return __import__(mod)


def find(sid, root):
    """이번 실행(하위 작업 포함)의 기록에서 이 응시의 (사진 장수, {사진 번호: 가장 나중에 받은 주소})."""
    hits = []
    for f in glob.glob(os.path.join(root, '**', '*.jsonl'), recursive=True):
        for line in open(f, encoding='utf-8', errors='replace'):
            if sid not in line or '"tool_result"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            c = (d.get('message') or {}).get('content')
            for b in c if isinstance(c, list) else []:
                if not isinstance(b, dict) or b.get('type') != 'tool_result':
                    continue
                t = b.get('content')
                t = [x.get('text', '') for x in t if isinstance(x, dict)] if isinstance(t, list) else [str(t or '')]
                if re.match(r'# 답안 [^\n]*\b\w+Id=%s\b' % sid, t[0] if t else ''):
                    hits.append((d.get('timestamp') or '', t))
    total, urls = 0, {}
    for _, t in sorted(hits, key=lambda h: h[0]):
        m = re.search(r'사진 (\d+)장 중 \d+번째', t[0]) or re.search(r'올린 사진 (\d+)장', t[0])
        total = int(m[1]) if m else total
        n = None
        # 학생 메모가 들어 있는 앞부분은 빼고, 대치온이 붙인 사진 이름표와 주소만 본다
        for s in t[1:] if len(t) > 1 else t[0].split('## 제출 파일')[-1].split('\n'):
            k = re.match(r'\[제출 사진 (\d+)', s)
            n = int(k[1]) if k else n
            u = HOST.search(s) if s.startswith('원본 주소') else None
            if u and n:
                urls[n] = u[0]
    return len(hits), total, {n: u for n, u in urls.items() if n <= total}


def fetch(n, url, raw):
    """원본을 받는다. (파일, 이유). 같은 주소의 파일을 이미 받았으면 그대로 쓴다."""
    f = raw / f'{n:02d}-{hashlib.sha256(url.split("?")[0].encode()).hexdigest()[:10]}'
    if f.is_file():
        return f, ''
    tmp = f.with_suffix('.part')
    # 주소는 명령줄이 아니라 표준입력으로 넘긴다(기록·프로세스 목록에 남지 않게)
    r = subprocess.run(['curl', '-sS', '-f', '--retry', '3', '--retry-delay', '2', '--max-time', '120', '-o', str(tmp), '-w', '%{http_code}', '-K', '-'],
                       input=f'url = "{url}"\n', capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode == 0 and tmp.is_file() and tmp.stat().st_size:
        tmp.replace(f)
        return f, ''
    tmp.unlink(missing_ok=True)
    code = r.stdout.strip()[-3:]
    if code in ('400', '403', '404'):
        return None, f'주소가 만료됐거나 맞지 않음(HTTP {code})'
    return None, f'내려받기 실패(HTTP {code}, curl {r.returncode})' + (' - 이 환경에서 mcp.daechion.com 이 막혀 있음' if r.returncode == 56 else '')


def save(n, f, out, turn):
    """원본을 열어 바로 세운 JPG 로 저장한다."""
    from PIL import Image, ImageOps
    if f.read_bytes()[:5] == b'%PDF-':
        p = out / f'p{n:02d}.pdf'
        p.write_bytes(f.read_bytes())
        return {'n': n, 'file': str(p)}
    try:
        im = Image.open(f)
    except Exception:
        need('pillow_heif', 'pillow-heif').register_heif_opener()   # 아이폰 사진(HEIC)
        im = Image.open(f)
    im = ImageOps.exif_transpose(im).convert('RGB')
    if turn:
        im = im.rotate(turn, expand=True)
    for old in out.glob(f'p{n:02d}[LR.]*'):
        old.unlink()
    w, h = im.size

    def put(part, tag):
        part.thumbnail((MAX, MAX), Image.LANCZOS)
        p = out / f'p{n:02d}{tag}.jpg'
        part.save(p, quality=90)
        return str(p)
    r = {'n': n}
    if w > h * 1.1:
        r['L'] = put(im.crop((0, 0, w * 54 // 100, h)), 'L')
        r['R'] = put(im.crop((w * 46 // 100, 0, w, h)), 'R')
    r['file'] = put(im, '')
    r['size'] = [w, h]
    return r


def main():
    a = sys.argv[1:]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    sid = re.sub(r'\D', '', a[0]) if a else ''
    if not sid:
        sys.exit(__doc__)
    turn = {int(k): int(v) for k, v in (x.split('=') for x in opt('--rotate', '').split(',') if x)}
    out = Path(opt('--out', f'/tmp/fb/photos/{sid}'))
    raw = out / 'raw'
    raw.mkdir(parents=True, exist_ok=True)
    need('PIL', 'pillow')
    calls, total, urls = find(sid, opt('--log', os.path.expanduser('~/.claude/projects')))
    if not total:
        print(json.dumps({'ok': False, 'total': 0, 'error': '사진 안내가 있는 get_submission 결과를 찾지 못함' if calls else
                          '이 번호의 get_submission 결과가 기록에 없음. 먼저 부르고, 결과가 온 다음 차례에 실행'}, ensure_ascii=False))
        sys.exit(1)
    memo = out / 'photos.json'
    done = json.loads(memo.read_text(encoding='utf-8')) if memo.is_file() else {}
    with ThreadPoolExecutor(5) as ex:
        got = dict(zip(urls, ex.map(lambda n: fetch(n, urls[n], raw), urls)))
    failed, recall, sha = {}, [], {}
    for n in range(1, total + 1):
        f, why = got.get(n, (None, '아직 부르지 않은 사진'))
        if f:
            sha.setdefault(hashlib.sha256(f.read_bytes()).hexdigest(), []).append(n)
            old = done.get(str(n))
            if old and old['raw'] == f.name and n not in turn:
                continue
            try:
                done[str(n)] = {**save(n, f, out, turn.get(n, 0)), 'raw': f.name}
                continue
            except ImportError:
                why = '받았지만 아이폰 사진 변환 도구(pillow-heif)를 설치하지 못함'
            except Exception as e:
                why = f'받았지만 열지 못함({type(e).__name__})'
                f.unlink()                       # 깨진 파일일 수 있어 다음에 새로 받는다
        else:
            recall.append(n - 1)
        done.pop(str(n), None)
        failed[n] = why
    memo.write_text(json.dumps(done, ensure_ascii=False), encoding='utf-8')
    photos = [{k: v for k, v in done[str(n)].items() if k != 'raw'} for n in range(1, total + 1) if str(n) in done]
    print(json.dumps({'ok': not failed, 'total': total, 'got': len(photos), 'recall': recall, 'failed': failed,
                      'same': [v for v in sha.values() if len(v) > 1], 'photos': photos}, ensure_ascii=False))
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
