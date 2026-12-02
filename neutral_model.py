"""Neutral question model – Zwischenschicht zwischen ILIAS und Moodle."""

from dataclasses import dataclass, field
from typing import Optional, List


@dataclass
class Media:
    id: str
    url: str
    type: str
    alt_text: Optional[str] = None
    question_id: Optional[str] = None
    answer_id: Optional[str] = None


@dataclass
class Answer:
    id: str
    question_id: str
    text: str
    is_correct: bool = False
    feedback: Optional[str] = None
    fraction: float = 0.0
    media: List[Media] = field(default_factory=list)


@dataclass
class Variable:
    id: str
    question_id: str
    name: str
    expression: str
    value_range: Optional[str] = None


@dataclass
class Result:
    id: str
    question_id: str
    expression: str
    tolerance: Optional[float] = None
    unit: Optional[str] = None


@dataclass
class Pair:
    id: str
    question_id: str
    left_text: str
    right_text: str


@dataclass
class Blank:
    id: str
    question_id: str
    position: int
    answer_options: List[str] = field(default_factory=list)
    correct_answer: Optional[str] = None


@dataclass
class OrderItem:
    id: str
    question_id: str
    text: str
    position: int


@dataclass
class ErrorText:
    id: str
    question_id: str
    text: str
    error_positions: List[int] = field(default_factory=list)


@dataclass
class Question:
    id: str
    type: str
    title: str
    text: str
    format: str = "html"
    metadata: dict = field(default_factory=dict)
    schema_version: int = 1
    answers: List[Answer] = field(default_factory=list)
    variables: List[Variable] = field(default_factory=list)
    results: List[Result] = field(default_factory=list)
    pairs: List[Pair] = field(default_factory=list)
    blanks: List[Blank] = field(default_factory=list)
    order_items: List[OrderItem] = field(default_factory=list)
    error_text: Optional[ErrorText] = None
    media: List[Media] = field(default_factory=list)



def ilias_to_neutral_multiple_choice(qti_xml: str, question_id: str, title: str, text: str) -> Question:
    """Konvertiert eine ILIAS Multiple-Choice-Frage (QTI-1.2-ähnlich) ins neutrale Modell."""
    import xml.etree.ElementTree as ET

    root = ET.fromstring(qti_xml)
    q = Question(id=question_id, type="multiple_choice", title=title, text=text)
    for fld in root.findall(".//qtimetadatafield"):
        if (fld.findtext("fieldlabel") or "").strip() == "QUESTIONTYPE":
            q.metadata["ilias_type"] = (fld.findtext("fieldentry") or "").strip()

    # Antworten aus response_label-Elementen extrahieren
    for label in root.findall(".//response_label"):
        ident = label.get("ident", "")
        mattext = label.find(".//mattext")
        choice_text = mattext.text.strip() if mattext is not None and mattext.text else ""
        # Punkte aus respcondition/setvar ermitteln
        points = 0.0
        for cond in root.findall(".//respcondition"):
            varequal = cond.find("conditionvar/varequal")
            if varequal is not None and varequal.text == ident:
                setvar = cond.find(".//setvar")
                if setvar is not None:
                    try:
                        points = float(setvar.text)
                    except (ValueError, TypeError):
                        points = 0.0
        is_correct = points > 0
        fraction = points  # ILIAS gibt hier direkt Punkte (0 oder 1)
        a = Answer(
            id=ident,
            question_id=question_id,
            text=choice_text,
            is_correct=is_correct,
            fraction=fraction,
        )
        q.answers.append(a)

    return q

def neutral_to_moodle_multiple_choice(q: Question) -> str:
    """Konvertiert eine neutrale SC/MC-Frage in Moodle-XML (qtype_multichoice)."""
    from xml.sax.saxutils import escape
    n_correct = sum(1 for a in q.answers if a.is_correct)
    ilias_type = q.metadata.get("ilias_type", "")
    single = (ilias_type == "assSingleChoice") if ilias_type else (n_correct == 1)
    if single or n_correct == 0:
        pos, neg = 100.0, 0.0
    else:
        pos = round(100.0 / n_correct, 5)
        neg = -pos
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<quiz>',
        '  <question type="multichoice">',
        f'    <name><text>{escape(q.title)}</text></name>',
        f'    <questiontext format="html"><text><![CDATA[{q.text}]]></text></questiontext>',
        '    <generalfeedback format="html"><text></text></generalfeedback>',
        '    <defaultgrade>1</defaultgrade>',
        '    <penalty>0.3333333</penalty>',
        '    <hidden>0</hidden>',
        f'    <single>{"true" if single else "false"}</single>',
        '    <shuffleanswers>true</shuffleanswers>',
        '    <answernumbering>abc</answernumbering>',
        '    <correctfeedback format="html"><text></text></correctfeedback>',
        '    <partiallycorrectfeedback format="html"><text></text></partiallycorrectfeedback>',
        '    <incorrectfeedback format="html"><text></text></incorrectfeedback>',
    ]
    for a in q.answers:
        frac = pos if a.is_correct else neg
        fb = a.feedback or ""
        lines.append(f'    <answer fraction="{frac:g}" format="html">')
        lines.append(f'      <text><![CDATA[{a.text}]]></text>')
        lines.append(f'      <feedback format="html"><text><![CDATA[{fb}]]></text></feedback>')
        lines.append('    </answer>')
    lines += ['  </question>', '</quiz>']
    return "\n".join(lines) + "\n"

def ilias_to_neutral_matching(qti_xml: str, question_id: str, title: str, text: str) -> Question:
    """Konvertiert eine ILIAS-Matching-Frage (assMatchingQuestion) ins neutrale Modell."""
    import xml.etree.ElementTree as ET

    root = ET.fromstring(qti_xml)
    q = Question(id=question_id, type="matching", title=title, text=text)

    labels = {}
    left_ids = []
    right_ids = []

    for label in root.findall(".//response_label"):
        ident = label.get("ident", "")
        mattext = label.find(".//mattext")
        txt = mattext.text.strip() if mattext is not None and mattext.text else ""
        labels[ident] = txt
        if label.get("match_group"):
            left_ids.append(ident)
        else:
            right_ids.append(ident)

    pair_no = 0
    for cond in root.findall(".//respcondition"):
        subset = cond.find("conditionvar/varsubset")
        if subset is None:
            continue
        value = (subset.text or "").strip()
        parts = [p.strip() for p in value.split(",")]
        if len(parts) != 2:
            continue
        right_id, left_id = parts
        setvar = cond.find("setvar")
        try:
            points = float(setvar.text) if setvar is not None and setvar.text else 0.0
        except ValueError:
            points = 0.0
        pair = Pair(
            id=f"pair_{pair_no}",
            question_id=question_id,
            left_text=labels.get(left_id, left_id),
            right_text=labels.get(right_id, right_id),
        )
        q.pairs.append(pair)
        pair_no += 1

    return q

    root = ET.Element("quiz")
    item = ET.SubElement(root, "question", type="matching")
    ET.SubElement(item, "questiontext", format="html").text = f"<![CDATA[{q.text}]]>"
    ET.SubElement(item, "defaultgrade").text = "1"
    ET.SubElement(item, "generalfeedback", format="html").text = "<![CDATA[]]>"

    for i, pair in enumerate(q.pairs):
        sub = ET.SubElement(item, "subquestion", format="html")
        sub.set("format", "html")
        ET.SubElement(sub, "text").text = f"<![CDATA[{pair.left_text}]]>"
        ans = ET.SubElement(sub, "answer")
        ans.text = f"<![CDATA[{pair.right_text}]]>"

    rough = ET.tostring(root, encoding="unicode")
    pretty = minidom.parseString(rough).toprettyxml(indent="  ")
    return pretty

def neutral_to_moodle_matching(q: Question) -> str:
    """Konvertiert eine neutrale Matching-Frage in Moodle-XML (qtype_matching)."""
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<quiz>',
        '  <question type="matching">',
        f'    <name><text>{q.title}</text></name>',
        f'    <questiontext format="html"><text><![CDATA[{q.text}]]></text></questiontext>',
        '    <generalfeedback format="html"><text></text></generalfeedback>',
        '    <defaultgrade>1</defaultgrade>',
        '    <penalty>0.3333333</penalty>',
        '    <hidden>0</hidden>',
        '    <shuffleanswers>true</shuffleanswers>',
    ]
    for pair in q.pairs:
        lines.append('    <subquestion format="html">')
        lines.append(f'      <text><![CDATA[{pair.left_text}]]></text>')
        lines.append(f'      <answer><text>{pair.right_text}</text></answer>')
        lines.append('    </subquestion>')
    lines += ['  </question>', '</quiz>']
    return "\n".join(lines) + "\n"

