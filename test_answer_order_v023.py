import unittest
from pathlib import Path

SOURCE = "".join(p.read_text(encoding="utf-8") for p in sorted(Path(__file__).parent.glob("questionbridge/**/*.py")))


class AnswerImageOrderTests(unittest.TestCase):
    def test_image_before_text(self):
        self.assertIn('answer.html = ("<p>" + image_tag(image)', SOURCE)
        self.assertNotIn('+ ("<br>" if answer.text else "") + image_tag(image)', SOURCE)


if __name__ == "__main__":
    unittest.main()
