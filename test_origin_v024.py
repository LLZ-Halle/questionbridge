import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import questionbridge_v025 as qb

BASE = Path(__file__).parent


def item_info(path):
    root = ET.parse(path).getroot()
    result = []
    for item in root.iter("item"):
        meta = {f.findtext("fieldlabel"): f.findtext("fieldentry")
                for f in item.findall("./itemmetadata/qtimetadata/qtimetadatafield")}
        result.append((meta.get("QUESTIONTYPE"), item.get("ident")))
    return result


class OriginTests(unittest.TestCase):
    def test_origin_matches_source_items(self):
        checked = 0
        for path in sorted(BASE.glob("*__0__qti_*.xml")):
            try:
                questions = qb.read_questions(path)
            except (ValueError, ET.ParseError):
                continue
            expected = item_info(path)
            self.assertEqual(len(questions), len(expected), path.name)
            for question, (qtype, ident) in zip(questions, expected):
                self.assertEqual(question.origin, qb.Origin("ilias", qtype, ident), path.name)
                checked += 1
        if not checked:
            self.skipTest("keine QTI-Referenzdateien")

    def test_origin_does_not_affect_equality(self):
        a = qb.UploadQuestion("T", "x", qb.Decimal(1), 0, ())
        b = qb.UploadQuestion("T", "x", qb.Decimal(1), 0, ())
        b.origin = qb.Origin("ilias", "assFileUpload", "abc")
        self.assertEqual(a, b)
        self.assertEqual(a.origin, qb.Origin())

    def test_origin_is_keyword_only(self):
        q = qb.UploadQuestion("T", "x", qb.Decimal(1), 0, (), origin=qb.Origin("ilias", "assFileUpload", "1"))
        self.assertEqual(q.origin.qtype, "assFileUpload")
        with self.assertRaises(TypeError):
            qb.UploadQuestion("T", "x", qb.Decimal(1), 0, (), qb.Origin())

    def test_every_question_class_has_origin(self):
        for name in ("Question", "NumericalQuestion", "MatchingQuestion", "ClozeQuestion",
                     "EssayQuestion", "KeywordQuestion", "KprimQuestion", "OrderingQuestion",
                     "UploadQuestion", "SubsetQuestion", "HorizontalOrderingQuestion",
                     "ErrorTextQuestion"):
            self.assertTrue(issubclass(getattr(qb, name), qb.HasOrigin), name)


if __name__ == "__main__":
    unittest.main()
