import unittest
import fitz
from reader_core import extract_words, interval_ms, nearest_word, group_bounds


class ReaderTests(unittest.TestCase):
    def test_speed(self):
        self.assertEqual(interval_ms(300, 3), 600)
        self.assertEqual(interval_ms(600, 5), 500)
        self.assertEqual(interval_ms(300, 1), 200)
        with self.assertRaises(ValueError):
            interval_ms(0, 3)

    def test_group_bounds(self):
        self.assertEqual(group_bounds(6, 3, 8), (6, 8))

    def test_text_and_click(self):
        with fitz.open() as doc:
            page = doc.new_page()
            page.insert_text((60, 60), "Vision language models")
            words = extract_words(page)
            self.assertEqual([w.text for w in words], ["Vision", "language", "models"])
            x0, y0, x1, y1 = words[1].rect
            self.assertEqual(nearest_word(words, (x0+x1)/2, (y0+y1)/2), 1)
            self.assertIsNone(nearest_word(words, 500, 500))

    def test_two_column(self):
        with fitz.open() as doc:
            page = doc.new_page(width=600, height=800)
            page.insert_text((50, 40), "A wide title spanning both columns of this test document", fontsize=15)
            page.insert_text((330, 90), "Right first")
            page.insert_text((50, 90), "Left first")
            page.insert_text((50, 115), "Left second")
            words = [w.text for w in extract_words(page, "Two columns")]
            self.assertLess(words.index("Left"), words.index("Right"))
            self.assertLess(words.index("second"), words.index("Right"))

    def test_rotated_page(self):
        with fitz.open() as doc:
            page = doc.new_page()
            page.insert_text((100, 100), "Rotated")
            raw = page.get_text("words")[0]
            page.set_rotation(90)
            expected = fitz.Rect(*raw[:4]) * page.rotation_matrix
            self.assertEqual(extract_words(page)[0].rect, tuple(expected))

    def test_empty_page(self):
        with fitz.open() as doc:
            self.assertEqual(extract_words(doc.new_page()), [])


if __name__ == "__main__":
    unittest.main()
