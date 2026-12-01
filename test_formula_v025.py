import unittest
from pathlib import Path

import questionbridge_v025 as qb

BASE = Path(__file__).parent


class FormulaTests(unittest.TestCase):
    def test_formula_question_is_read(self):
        path = BASE / "1796132319__0__qti_339.xml"
        if not path.exists():
            self.skipTest("Referenzdatei fehlt")
        questions = qb.read_questions(path)
        self.assertEqual(len(questions), 1)
        question = questions[0]
        self.assertIsInstance(question, qb.FormulaQuestion)
        self.assertEqual(question.title, "QB-FORM-V023-REFERENZ")
        self.assertEqual(question.origin, qb.Origin("ilias", "assFormulaQuestion", "il_0_qst_38"))
        self.assertEqual([v.name for v in question.variables], ["$v1", "$v2"])
        self.assertEqual([(v.minimum, v.maximum) for v in question.variables],
                         [(qb.Decimal(1), qb.Decimal(10))] * 2)
        self.assertEqual(len(question.results), 1)
        result = question.results[0]
        self.assertEqual(result.name, "$r1")
        self.assertEqual(result.formula, "$v1 * $v2")
        self.assertEqual(result.points, qb.Decimal(2))
        self.assertEqual(question.points, qb.Decimal(2))

    def test_formula_question_is_written(self):
        path = BASE / "1796132319__0__qti_339.xml"
        if not path.exists():
            self.skipTest("Referenzdatei fehlt")
        questions = qb.read_questions(path)
        import tempfile
        import xml.etree.ElementTree as ET
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "moodle.xml"
            qb.write_moodle(questions, out)
            root = ET.parse(out)
        items = list(root.getroot().iter("question"))
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item.get("type"), "calculatedsimple")
        text = item.find("questiontext/text").text or ""
        self.assertIn("{{v1}}", text)
        self.assertIn("{{v2}}", text)
        answers = item.findall("answer")
        self.assertEqual(len(answers), 1)
        self.assertEqual(answers[0].find("text").text, "{{v1}} * {{v2}}")


if __name__ == "__main__":
    unittest.main()
