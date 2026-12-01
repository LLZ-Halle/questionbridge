#!/usr/bin/env python3
# v0.24: Herkunft (Origin) im Fragemodell.
#
# Aendert questionbridge/model.py und questionbridge/ilias/questions.py,
# legt questionbridge_v024.py und test_origin_v024.py an und stellt die
# Tests von v023 auf v024 um. Bricht ab, wenn schon angewendet.
#
# Nutzung: python3 make_v024.py <Projektordner>
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
MODEL = ROOT / "questionbridge" / "model.py"
QUESTIONS = ROOT / "questionbridge" / "ilias" / "questions.py"

ORIGIN_BLOCK = """# Herkunft einer Frage im Quellsystem (fuer Abgleich und Rueckrichtung).
@dataclass(frozen=True)
class Origin:
    system: str = ""
    qtype: str = ""
    ident: str = ""


@dataclass
class HasOrigin:
    origin: Origin = field(default_factory=Origin, kw_only=True, compare=False)


"""

TAIL = """    require(len(questions) == len(items), "Interner Fehler: Fragen und Items passen nicht zusammen.")
    for item, question in zip(items, questions):
        fields = {f.findtext("fieldlabel"): f.findtext("fieldentry")
                  for f in item.findall("./itemmetadata/qtimetadata/qtimetadatafield")}
        question.origin = Origin("ilias", fields.get("QUESTIONTYPE") or "", item.get("ident") or "")
    return questions
"""

TEST = """import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import questionbridge_v024 as qb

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
"""


def replace_once(text, old, new, what):
    if text.count(old) != 1:
        sys.exit(f"ABBRUCH: {what}: {text.count(old)} Treffer statt 1 (schon angewendet?).")
    return text.replace(old, new)


def main():
    model = MODEL.read_text(encoding="utf-8")
    if "class Origin" in model:
        sys.exit("ABBRUCH: model.py enthaelt schon Origin.")
    model = replace_once(model, "@dataclass\nclass Answer:", ORIGIN_BLOCK + "@dataclass\nclass Answer:", "Origin-Block")
    for name in ("Question", "NumericalQuestion", "MatchingQuestion", "ClozeQuestion", "EssayQuestion",
                 "KeywordQuestion", "KprimQuestion", "OrderingQuestion", "UploadQuestion"):
        model = replace_once(model, f"class {name}:", f"class {name}(HasOrigin):", f"Basisklasse {name}")
    MODEL.write_text(model, encoding="utf-8")

    q = QUESTIONS.read_text(encoding="utf-8")
    q = replace_once(q, "from questionbridge.model import ", "from questionbridge.model import Origin, ", "Import Origin")
    q = replace_once(q, "\n    return questions\n", "\n" + TAIL, "return questions")
    QUESTIONS.write_text(q, encoding="utf-8")

    shim = (ROOT / "questionbridge_v023.py").read_text(encoding="utf-8").replace("0.23", "0.24")
    (ROOT / "questionbridge_v024.py").write_text(shim, encoding="utf-8")
    (ROOT / "test_origin_v024.py").write_text(TEST, encoding="utf-8")
    for t in sorted(ROOT.glob("test_*_v023.py")):
        s = t.read_text(encoding="utf-8")
        if "import questionbridge_v023 as qb" in s:
            t.write_text(s.replace("import questionbridge_v023 as qb", "import questionbridge_v024 as qb"), encoding="utf-8")
            print("Test umgestellt:", t.name)
    print("v0.24 angewendet.")


main()
