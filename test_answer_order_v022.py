import unittest
from pathlib import Path

SOURCE = Path(__file__).with_name("questionbridge_v022.py").read_text(encoding="utf-8")


class AnswerImageOrderTests(unittest.TestCase):
    def test_image_before_text(self):
        self.assertIn('answer.html = ("<p>" + image_tag(image)', SOURCE)
        self.assertNotIn('+ ("<br>" if answer.text else "") + image_tag(image)', SOURCE)


if __name__ == "__main__":
    unittest.main()
