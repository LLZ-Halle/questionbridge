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
    """Konvertiert eine neutrale Multiple-Choice-Frage in Moodle-XML (qtype_multichoice)."""
    import xml.etree.ElementTree as ET
    from xml.dom import minidom

    root = ET.Element("question", {"type": "multichoice"})

    name = ET.SubElement(root, "name")
    ET.SubElement(name, "text").text = q.title

    questiontext = ET.SubElement(root, "questiontext", {"format": "html"})
    ET.SubElement(questiontext, "text").text = q.text

    for a in q.answers:
        fraction = int(a.fraction * 100)  # 0.0–1.0 → 0–100
        answer = ET.SubElement(root, "answer", {"fraction": str(fraction), "format": "html"})
        ET.SubElement(answer, "text").text = a.text
        if a.feedback:
            feedback = ET.SubElement(answer, "feedback")
            ET.SubElement(feedback, "text").text = a.feedback

    # Shuffle als Metadatum (Moodle-seitig optional)
    ET.SubElement(root, "shuffleanswers").text = "1"

    xml_str = ET.tostring(root, encoding="unicode")
    # Pretty-print für Lesbarkeit
    pretty = minidom.parseString(xml_str).toprettyxml(indent="  ")
    return pretty
