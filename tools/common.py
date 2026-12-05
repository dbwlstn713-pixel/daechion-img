"""클라우드 렌더러 공통 부분: 브라우저 실행, KaTeX 경로, 글꼴, 이미지 저장(WebP/PNG).

환경변수
  KATEX_DIR      KaTeX dist 폴더(katex.min.js·katex.min.css·fonts/). 기본 /tmp/katex/package/dist
  CHROMIUM       Chromium 실행 파일 경로. 없으면 /opt/pw-browsers/chromium(있을 때), 그것도 없으면 playwright 기본
  CHROME_CHANNEL 로컬 시험용 브라우저 채널(예: chrome). CHROMIUM 이 없을 때만 씀
"""
import io
import os
from pathlib import Path

DEFAULT_KATEX = '/tmp/katex/package/dist'
CLOUD_CHROMIUM = '/opt/pw-browsers/chromium'  # CHROMIUM 이 없고 이 파일이 있으면 자동으로 씀
# 한글 글꼴: 클라우드에는 시스템 한글 글꼴이 없으므로 Google Fonts 를 불러온다. 로컬 시험 때는 Malgun Gothic 이 대체.
FONT_LINK = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
             '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
             '<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;600;700;800&display=block" rel="stylesheet">')
FONT_FAMILY = "'Noto Sans KR','Malgun Gothic','Apple SD Gothic Neo',sans-serif"

# 글꼴(웹 글꼴의 한글 조각 파일 포함)을 다 받은 뒤에 페이지 나누기를 해야 높이가 맞는다.
WAIT_FONTS = """
async function __waitFonts(){
 try{await Promise.all(['400','700','800'].map(w=>document.fonts.load(w+' 16px "Noto Sans KR"','가나다abc123')));}catch(e){}
 await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
 try{await Promise.race([document.fonts.ready,new Promise(r=>setTimeout(r,15000))]);}catch(e){}
}
"""


def katex_dir(arg=None):
    d = Path(arg or os.environ.get('KATEX_DIR') or DEFAULT_KATEX)
    if not (d / 'katex.min.js').exists():
        raise SystemExit(f'KaTeX 없음: {d} (bash tools/setup.sh 를 먼저 실행하거나 KATEX_DIR 지정)')
    return d


def launch(p, channel=None):
    exe = os.environ.get('CHROMIUM')
    if not exe and not channel and Path(CLOUD_CHROMIUM).exists():
        exe = CLOUD_CHROMIUM
    if exe:
        return p.chromium.launch(executable_path=exe, headless=True)
    ch = channel or os.environ.get('CHROME_CHANNEL')
    if ch:
        return p.chromium.launch(channel=ch, headless=True)
    return p.chromium.launch(headless=True)


def save_image(png_bytes, target_stem, fmt='webp', quality=85):
    """스크린샷(PNG 바이트)을 WebP(기본) 또는 PNG 로 저장하고 경로를 돌려준다."""
    target_stem = Path(target_stem)
    if fmt == 'png':
        out = target_stem.with_suffix('.png')
        out.write_bytes(png_bytes)
        return out
    from PIL import Image
    out = target_stem.with_suffix('.webp')
    im = Image.open(io.BytesIO(png_bytes)).convert('RGB')
    im.save(out, 'WEBP', quality=quality, method=6)
    return out


def add_common_args(ap):
    ap.add_argument('input', help='입력 json')
    ap.add_argument('outdir', help='출력 폴더')
    ap.add_argument('--format', choices=['webp', 'png'], default='webp')
    ap.add_argument('--quality', type=int, default=85, help='WebP 품질(기본 85)')
    ap.add_argument('--scale', type=float, default=2, help='배율(기본 2 → 폭 800px)')
    ap.add_argument('--channel', default=None, help='로컬 시험용 브라우저 채널(예: chrome)')
    ap.add_argument('--no-webfont', action='store_true', help='Google Fonts 를 불러오지 않음(로컬 시험·오프라인)')
    return ap
