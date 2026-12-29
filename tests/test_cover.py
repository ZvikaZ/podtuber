"""A series' cover: how its name is set (podtuber.presentation.make_artwork)."""
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from podtuber.presentation import ART_SIZE, TITLE, _font, _title_lines, _visual, cover_parts, make_artwork


class CoverTest(unittest.TestCase):
    def test_the_year_and_a_bracketed_end_are_apart(self):
        self.assertEqual(('יסורים ממרקים', '(הוד הקרח הנורא)', 'תשפ״ג'),
                         cover_parts('יסורים ממרקים (הוד הקרח הנורא) · תשפ"ג'))
        self.assertEqual(('חושן משפט וממונות', '', ''), cover_parts('חושן משפט וממונות'))
        self.assertEqual(('(בני דוד)', '', ''), cover_parts('(בני דוד)'))  # no title left without the brackets

    def test_title_lines_are_of_about_one_length(self):
        # not 'איגרת הרמב"ם בעניין / האסטרולוגיה', nor 'איגרת / הרמב"ם בעניין / האסטרולוגיה'
        lines, size = _title_lines('איגרת הרמב״ם בעניין האסטרולוגיה', 812, 272)
        self.assertEqual(['איגרת הרמב״ם', 'בעניין האסטרולוגיה'], lines)

    def test_a_short_title_is_rather_two_large_lines_than_one_small(self):
        lines, size = _title_lines('נתיב העבודה', 812, 600, sizes=range(100, 87, -4))
        self.assertEqual(2, len(lines))
        self.assertGreaterEqual(size, 104)

    def test_title_lines_fit_the_width(self):
        for title in ('אורות', 'אגדות פרק חלק', 'מי יהיו המנהיגים של המדינה היהודית וכיצד תתנהג'):
            lines, size = _title_lines(title, 812, 400)
            for line in lines:
                self.assertLessEqual(_font(TITLE, size).getlength(_visual(line)), 812)

    def test_a_cover_with_and_without_a_portrait(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            portrait = folder / 'rav.jpg'
            Image.new('RGB', (400, 400), '#a08070').save(portrait)
            for number, (rav, picture) in enumerate((('הרב אליעזר קשתיאל', portrait), ('הרב גיורא רדלר', None))):
                make_artwork(folder / f'{number}.jpg', 'נתיב העבודה · תשע"ה', rav, '', picture)
                with Image.open(folder / f'{number}.jpg') as cover:
                    self.assertEqual((ART_SIZE, ART_SIZE), cover.size)
            # a rav's cloth is the same on all his covers: its weave isn't random
            make_artwork(folder / 'again.jpg', 'נתיב העבודה · תשע"ה', 'הרב גיורא רדלר', '', None)
            self.assertEqual((folder / '1.jpg').read_bytes(), (folder / 'again.jpg').read_bytes())


if __name__ == '__main__':
    unittest.main()
