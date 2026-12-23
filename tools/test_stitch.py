"""띠 이어 붙이기 시험: python tools/test_stitch.py (학생 사진 없이 만든 그림만 씀, PIL 만 필요)."""
import random
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageStat

sys.path.insert(0, str(Path(__file__).parent))
from add_solutions import W, stitch  # noqa: E402


def page(h, seed=1, blank=()):
    """글씨 같은 짧은 획을 흩뿌린 종이. blank=(위, 아래) 구간은 비운다."""
    r = random.Random(seed)
    im = Image.new('RGB', (W, h), (205, 205, 200))
    d = ImageDraw.Draw(im)
    for y in range(10, h - 10, 34):
        for x in range(60, W - 60, 26):
            if r.random() < .6 and not (blank and blank[0] <= y <= blank[1]):
                d.line([(x + r.randint(-9, 9), y + r.randint(-12, 12)) for _ in range(3)], fill=(40, 40, 45), width=3)
    return im


class Stitch(unittest.TestCase):
    def run_strips(self, im, cuts, widths=None):
        with tempfile.TemporaryDirectory() as t:
            ps = []
            for i, (a, b) in enumerate(cuts):
                s = im.crop((0, a, W, b))
                w = (widths or [W] * len(cuts))[i]
                s = s if w == W else s.resize((w, round(s.height * w / W)), Image.LANCZOS)
                ps.append(f'{t}/{i}.jpg')
                s.save(ps[-1], quality=85)
            return stitch(ps)

    def same(self, im, cuts, widths=None, tol=4):
        out, off, _ = self.run_strips(im, cuts, widths)
        for o, (a, _) in zip(off, cuts):
            self.assertLessEqual(abs(o - a), tol, (off, cuts))
        return out

    def test_short_strips(self):  # 어긋났던 사진과 같은 띠 크기(461px)
        im = page(2090)
        out = self.same(im, [(0, 461), (340, 801), (590, 1497), (1288, 2090)])
        self.assertLess(ImageStat.Stat(ImageChops.difference(out.crop((0, 0, W, 2080)), im.crop((0, 0, W, 2080))).convert('L')).mean[0], 12)

    def test_mixed_widths(self):
        self.same(page(2090, 2), [(0, 802), (592, 1498), (1288, 2090)], [1400, 1280, W])

    def test_shadow(self):  # 띠마다 밝기가 달라도 글씨로 맞춘다
        im = page(1200, 3)
        im.paste(im.crop((0, 0, W, 330)).point(lambda v: v * 6 // 10), (0, 0))
        self.same(im, [(0, 461), (340, 1200)])

    def assert_kept(self, im, cuts):
        _, off, hs = self.run_strips(im, cuts)
        self.assertEqual(off[1], hs[0])  # 덮지 않고 그대로 이어 붙임

    def test_blank_overlap_is_not_erased(self):
        self.assert_kept(page(1400, 4, blank=(560, 860)), [(0, 802), (592, 1400)])

    def test_vertical_line_only_is_not_erased(self):  # 단 나눔 세로줄은 어느 자리에서나 맞으므로 믿지 않는다
        im = page(1400, 5, blank=(300, 1000))
        ImageDraw.Draw(im).line([(780, 0), (780, 1400)], fill=(60, 60, 60), width=3)
        self.assert_kept(im, [(0, 802), (592, 1400)])

    def test_no_overlap_is_not_erased(self):
        self.assert_kept(page(1500, 6), [(0, 700), (700, 1500)])

    def test_tiny_strip(self):
        self.run_strips(page(420, 7), [(0, 400), (380, 420)])


if __name__ == '__main__':
    unittest.main()
