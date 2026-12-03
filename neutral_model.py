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
    kind: str = "text"  # text | select | numeric
    points: float = 0.0
    value: float | None = None
    min_value: float | None = None
    max_value: float | None = None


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



def ilias_to_neutral_cloze(qti_xml: str, question_id: str, title: str) -> Question:
    """Konvertiert eine ILIAS-Lückentextfrage (assClozeTest) ins neutrale Modell."""
    import xml.etree.ElementTree as ET

    root = ET.fromstring(qti_xml)
    q = Question(id=question_id, type="cloze", title=title, text="")
    for fld in root.findall(".//qtimetadatafield"):
        label = (fld.findtext("fieldlabel") or "").strip()
        if label == "QUESTIONTYPE":
            q.metadata["ilias_type"] = (fld.findtext("fieldentry") or "").strip()
        elif label == "textgaprating":
            q.metadata["textgaprating"] = (fld.findtext("fieldentry") or "").strip()

    conds = {}
    for cond in root.findall(".//respcondition"):
        ve = cond.find("conditionvar/varequal")
        if ve is None:
            continue
        sv = cond.find("setvar")
        try:
            pts = float(sv.text) if sv is not None and sv.text else 0.0
        except ValueError:
            pts = 0.0
        conds.setdefault(ve.get("respident"), []).append(((ve.text or "").strip(), pts))

    def _f(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    parts, pos, last_material = [], 0, False
    flow = root.find(".//presentation/flow")
    for el in flow:
        if el.tag == "material":
            mt = el.find(".//mattext")
            if last_material and parts:
                parts.append("\n")
            parts.append((mt.text or "") if mt is not None else "")
            last_material = True
        elif el.tag in ("response_str", "response_num"):
            last_material = False
            ident = el.get("ident", "")
            entries = conds.get(ident, [])
            correct = [(v, p) for v, p in entries if p > 0]
            blank = Blank(id=ident, question_id=question_id, position=pos,
                          answer_options=[], correct_answer=None)
            blank.points = max((p for _, p in entries), default=0.0)
            if el.tag == "response_num":
                blank.kind = "numeric"
                fib = el.find(".//render_fib")
                blank.min_value = _f(fib.get("minnumber")) if fib is not None else None
                blank.max_value = _f(fib.get("maxnumber")) if fib is not None else None
                if correct:
                    blank.value = _f(correct[0][0])
                    blank.correct_answer = correct[0][0]
            elif el.find(".//render_choice") is not None:
                blank.kind = "select"
                for lab in el.findall(".//response_label"):
                    mt = lab.find(".//mattext")
                    blank.answer_options.append((mt.text or "").strip() if mt is not None else "")
                if correct:
                    blank.correct_answer = max(correct, key=lambda x: x[1])[0]
            else:
                blank.kind = "text"
                blank.answer_options = [v for v, _ in correct]
                blank.correct_answer = blank.answer_options[0] if blank.answer_options else None
            q.blanks.append(blank)
            parts.append(f"[[gap:{pos}]]")
            pos += 1
    q.text = "".join(parts)
    return q


def neutral_to_moodle_cloze(q: Question) -> str:
    """Konvertiert eine neutrale Lückentextfrage in Moodle-XML (cloze/multianswer)."""
    import re
    from xml.sax.saxutils import escape

    def esc(s):
        return re.sub(r'([\\}#~/])', r'\\\1', s)

    body = escape(q.text).replace("\n", "<br>")
    sa = "SHORTANSWER_C" if q.metadata.get("textgaprating") == "cs" else "SHORTANSWER"
    total = 0
    for b in q.blanks:
        w = max(1, round(b.points))
        total += w
        if b.kind == "numeric":
            tol = 0.0
            if b.value is not None and b.min_value is not None and b.max_value is not None:
                tol = max(b.value - b.min_value, b.max_value - b.value)
            marker = "{%d:NUMERICAL:=%g:%g}" % (w, b.value or 0, tol)
        elif b.kind == "select":
            opts = "~".join(("=" if o == b.correct_answer else "") + esc(o) for o in b.answer_options)
            marker = "{%d:MULTICHOICE:%s}" % (w, opts)
        else:
            opts = "~".join("=" + esc(o) for o in b.answer_options)
            marker = "{%d:%s:%s}" % (w, sa, opts)
        body = body.replace(f"[[gap:{b.position}]]", marker)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<quiz>',
        '  <question type="cloze">',
        f'    <name><text>{escape(q.title)}</text></name>',
        f'    <questiontext format="html"><text><![CDATA[<p>{body}</p>]]></text></questiontext>',
        '    <generalfeedback format="html"><text></text></generalfeedback>',
        f'    <defaultgrade>{total}</defaultgrade>',
        '    <penalty>0.3333333</penalty>',
        '    <hidden>0</hidden>',
        '  </question>',
        '</quiz>',
    ]
    return "\n".join(lines) + "\n"


def ilias_to_neutral_numeric(qti_xml: str, question_id: str, title: str) -> Question:
    """Konvertiert eine ILIAS-Numerikfrage (assNumeric) ins neutrale Modell."""
    import xml.etree.ElementTree as ET
    from xml.sax.saxutils import escape

    root = ET.fromstring(qti_xml)
    q = Question(id=question_id, type="numeric", title=title, text="")
    for fld in root.findall(".//qtimetadatafield"):
        if (fld.findtext("fieldlabel") or "").strip() == "QUESTIONTYPE":
            q.metadata["ilias_type"] = (fld.findtext("fieldentry") or "").strip()

    mt = root.find(".//presentation/flow/material/mattext")
    raw = (mt.text or "") if mt is not None else ""
    if mt is not None and mt.get("texttype", "") == "text/plain":
        raw = escape(raw).replace("\n", "<br>")
    q.text = raw

    def _f(v):
        try:
            return float((v or "").strip())
        except ValueError:
            return None

    for cond in root.findall(".//respcondition"):
        lo = cond.find("conditionvar/vargte")
        hi = cond.find("conditionvar/varlte")
        if lo is None or hi is None:
            continue
        sv = cond.find("setvar")
        pts = _f(sv.text) if sv is not None else None
        lo_v, hi_v = _f(lo.text), _f(hi.text)
        if lo_v is None or hi_v is None:
            continue
        mid = (lo_v + hi_v) / 2
        q.blanks.append(Blank(id=question_id + "_num", question_id=question_id, position=0,
                              answer_options=[], correct_answer="%g" % mid,
                              kind="numeric", points=pts or 0.0,
                              value=mid, min_value=lo_v, max_value=hi_v))
        break
    return q


def neutral_to_moodle_numeric(q: Question) -> str:
    """Konvertiert eine neutrale Numerikfrage in Moodle-XML (qtype_numerical)."""
    from xml.sax.saxutils import escape

    b = q.blanks[0]
    tol = max(b.value - b.min_value, b.max_value - b.value)
    grade = ("%g" % b.points) if b.points else "1"
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<quiz>',
        '  <question type="numerical">',
        f'    <name><text>{escape(q.title)}</text></name>',
        f'    <questiontext format="html"><text><![CDATA[{q.text}]]></text></questiontext>',
        '    <generalfeedback format="html"><text></text></generalfeedback>',
        f'    <defaultgrade>{grade}</defaultgrade>',
        '    <penalty>0.3333333</penalty>',
        '    <hidden>0</hidden>',
        '    <answer fraction="100" format="plain_text">',
        f'      <text>{b.value:g}</text>',
        f'      <tolerance>{tol:g}</tolerance>',
        '      <feedback format="html"><text></text></feedback>',
        '    </answer>',
        '    <unitgradingtype>0</unitgradingtype>',
        '    <unitpenalty>0.1</unitpenalty>',
        '    <showunits>3</showunits>',
        '    <unitsleft>0</unitsleft>',
        '  </question>',
        '</quiz>',
    ]
    return "\n".join(lines) + "\n"


def ilias_to_neutral_ordering(qti_xml: str, question_id: str, title: str = None) -> Question:
    """Konvertiert eine ILIAS-Anordnungsfrage (assOrderingQuestion) ins neutrale Modell."""
    import xml.etree.ElementTree as ET
    from xml.sax.saxutils import escape

    root = ET.fromstring(qti_xml)
    item = root.find(".//item")
    if item is None:
        raise ValueError("Kein item gefunden")
    title = title or item.get("title", "")

    meta = {}
    for fld in item.findall(".//qtimetadatafield"):
        meta[(fld.findtext("fieldlabel") or "").strip()] = (fld.findtext("fieldentry") or "").strip()
    if meta.get("QUESTIONTYPE") != "assOrderingQuestion":
        raise ValueError("Kein assOrderingQuestion")

    mt = item.find("presentation/flow/material/mattext")
    raw = (mt.text or "") if mt is not None else ""
    if mt is None or mt.get("texttype", "text/plain") == "text/plain":
        raw = escape(raw).replace("\n", "<br>")

    group = item.find("presentation/flow/response_lid")
    if group is None or group.get("ident") != "OQT" or group.get("rcardinality") != "Ordered":
        raise ValueError("Unerwartete Antwortgruppe bei Anordnungsfrage")

    texts = []
    for label in group.findall("render_choice/response_label"):
        found = [m.text or "" for m in label.iter("mattext") if m.get("label") is None]
        if len(found) != 1 or not found[0].strip():
            raise ValueError("Leeres oder uneindeutiges Element in der Anordnungsfrage")
        texts.append((label.get("ident"), found[0].strip()))
    if len(texts) < 2 or len({t for _, t in texts}) != len(texts):
        raise ValueError("Mindestens zwei verschiedene Elemente erforderlich")

    total = 0.0
    conds = item.findall("resprocessing/respcondition")
    if len(conds) != len(texts):
        raise ValueError("Bewertungsregeln passen nicht zur Elementzahl")
    for i, cond in enumerate(conds):
        ve = cond.find("conditionvar/varequal")
        sv = cond.find("setvar")
        if ve is None or sv is None or ve.get("index") != str(i) or (ve.text or "").strip() != str(i):
            raise ValueError("Nur die Dokumentreihenfolge als Loesung wird unterstuetzt")
        total += float((sv.text or "0").strip())
    if meta.get("points") and abs(float(meta["points"]) - total) > 1e-9:
        raise ValueError("Positionspunkte passen nicht zur Gesamtpunktzahl")

    q = Question(id=question_id, type="ordering", title=title, text=raw)
    q.metadata["ilias_type"] = "assOrderingQuestion"
    per = total / len(texts)
    for pos, (ident, text) in enumerate(texts):
        q.blanks.append(Blank(id=ident, question_id=question_id, position=pos,
                              answer_options=[], correct_answer=text, kind="order_item",
                              points=per, value=None, min_value=None, max_value=None))
    return q


def neutral_to_moodle_ordering(q: Question) -> str:
    """Moodle-XML fuer das Ordering-Plugin (qtype_ordering), Bewertung alles-oder-nichts."""
    from xml.sax.saxutils import escape

    items = sorted(q.blanks, key=lambda b: b.position)
    total = sum(b.points for b in items)
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<quiz>',
        '  <question type="ordering">',
        f'    <name><text>{escape(q.title)}</text></name>',
        f'    <questiontext format="html"><text><![CDATA[<p>{q.text}</p>]]></text></questiontext>',
        '    <generalfeedback format="html"><text></text></generalfeedback>',
        f'    <defaultgrade>{total:g}</defaultgrade>',
        '    <penalty>0.3333333</penalty>',
        '    <hidden>0</hidden>',
        '    <layouttype>VERTICAL</layouttype>',
        '    <selecttype>ALL</selecttype>',
        f'    <selectcount>{len(items)}</selectcount>',
        '    <gradingtype>ALL_OR_NOTHING</gradingtype>',
        '    <showgrading>SHOW</showgrading>',
        '    <numberingstyle>none</numberingstyle>',
    ]
    for tag in ("correctfeedback", "partiallycorrectfeedback", "incorrectfeedback"):
        out.append(f'    <{tag} format="html"><text></text></{tag}>')
    out.append('    <shownumcorrect/>')
    for n, b in enumerate(items, 1):
        out.append(f'    <answer fraction="{n}" format="moodle_auto_format"><text>{escape(b.correct_answer)}</text></answer>')
    out += ['  </question>', '</quiz>']
    return "\n".join(out) + "\n"


def ilias_to_neutral_subset(qti_xml: str, question_id: str, title: str = None) -> Question:
    """Konvertiert eine ILIAS-Begriffe-benennen-Frage (assTextSubset) ins neutrale Modell."""
    import re
    import xml.etree.ElementTree as ET
    from xml.sax.saxutils import escape

    root = ET.fromstring(qti_xml)
    item = root.find(".//item")
    if item is None:
        raise ValueError("Kein item gefunden")
    title = title or item.get("title", "")

    meta = {}
    for fld in item.findall(".//qtimetadatafield"):
        meta[(fld.findtext("fieldlabel") or "").strip()] = (fld.findtext("fieldentry") or "").strip()
    if meta.get("QUESTIONTYPE") != "assTextSubset":
        raise ValueError("Kein assTextSubset")
    rating = meta.get("textrating", "ci")
    if rating not in ("ci", "cs"):
        raise ValueError("Textvergleich %r wird nicht unterstuetzt" % rating)
    if not re.fullmatch(r"[0-9]{1,3}", meta.get("correctanswers", "")) or int(meta["correctanswers"]) < 1:
        raise ValueError("Ungueltige Anzahl richtiger Antworten")
    count = int(meta["correctanswers"])

    mt = item.find("presentation/flow/material/mattext")
    prompt = (mt.text or "") if mt is not None else ""
    fields = item.findall("presentation/flow/response_str")
    if len(fields) != count:
        raise ValueError("Zahl der Eingabefelder passt nicht zu correctanswers")
    for n, f in enumerate(fields, 1):
        if f.get("ident") != "TEXTSUBSET_%d" % n or f.get("rcardinality") != "Single":
            raise ValueError("Unerwartete Feldstruktur")

    terms_by_field, scores = {}, set()
    for cond in item.findall("resprocessing/respcondition"):
        vs = cond.find("conditionvar/varsubset")
        sv = cond.find("setvar")
        if vs is None or sv is None or sv.get("varname") != "matches" or sv.get("action") != "Add":
            raise ValueError("Unbekannte Bewertungsstruktur")
        val = (sv.text or "").strip()
        if not re.fullmatch(r"[0-9]{1,4}", val) or int(val) <= 0:
            raise ValueError("Punkte pro Begriff muessen ganzzahlig und positiv sein")
        scores.add(int(val))
        terms_by_field[vs.get("respident")] = [t.strip() for t in (vs.text or "").split(",") if t.strip()]
    if len(scores) != 1:
        raise ValueError("Ungleiche Punkte pro Begriff werden nicht unterstuetzt")
    weight = scores.pop()
    expected = ["TEXTSUBSET_%d" % n for n in range(1, count + 1)]
    if set(terms_by_field) != set(expected):
        raise ValueError("Bewertungsregel fehlt fuer ein Eingabefeld")
    ref = terms_by_field[expected[0]]
    if any(sorted(v) != sorted(ref) for v in terms_by_field.values()):
        raise ValueError("Felder haben unterschiedliche Begriffslisten")
    folded = [t if rating == "cs" else t.lower() for t in ref]
    if len(set(folded)) != len(folded):
        raise ValueError("Doppelte Begriffe")
    if len(ref) < count:
        raise ValueError("Weniger richtige Begriffe als Eingabefelder")
    if meta.get("points") and int(float(meta["points"])) != count * weight:
        raise ValueError("Gesamtpunktzahl passt nicht zur Bewertung")

    q = Question(id=question_id, type="subset", title=title, text=escape(prompt).replace("\n", "<br>"))
    q.metadata["ilias_type"] = "assTextSubset"
    q.metadata["case_sensitive"] = (rating == "cs")
    for pos in range(count):
        q.blanks.append(Blank(id="TEXTSUBSET_%d" % (pos + 1), question_id=question_id, position=pos,
                              answer_options=list(ref), correct_answer=ref[0], kind="text",
                              points=float(weight), value=None, min_value=None, max_value=None))
    return q


def neutral_to_moodle_subset(q: Question) -> str:
    """Moodle-Cloze: ein Kurzantwort-Feld pro Eingabe, jedes akzeptiert alle richtigen Begriffe."""
    from xml.sax.saxutils import escape

    def esc(t):
        for ch in ("\\", "}", "~", "#", "/"):
            t = t.replace(ch, "\\" + ch)
        return t

    kind = "SHORTANSWER_C" if q.metadata.get("case_sensitive") else "SHORTANSWER"
    blanks = sorted(q.blanks, key=lambda b: b.position)
    gaps = ["{%d:%s:%s}" % (int(b.points), kind, "~".join("=" + esc(t) for t in b.answer_options))
            for b in blanks]
    total = sum(int(b.points) for b in blanks)
    html = q.text + "<br>" + "<br>".join(gaps)
    return "\n".join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<quiz>',
        '  <question type="cloze">',
        f'    <name><text>{escape(q.title)}</text></name>',
        f'    <questiontext format="html"><text><![CDATA[<p>{html}</p>]]></text></questiontext>',
        '    <generalfeedback format="html"><text></text></generalfeedback>',
        f'    <defaultgrade>{total}</defaultgrade>',
        '    <penalty>0.3333333</penalty>',
        '    <hidden>0</hidden>',
        '  </question>',
        '</quiz>',
    ]) + "\n"
