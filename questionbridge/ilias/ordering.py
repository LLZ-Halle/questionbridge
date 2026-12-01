"""ILIAS-QTI: Ordnen (vertikal und horizontal)."""

import re
from decimal import Decimal
from questionbridge.common import plain, require
from questionbridge.model import HorizontalOrderingQuestion, OrderingQuestion

def read_ordering_question(item, title, meta):
    error = f"{title}: Nicht unterstuetzte Anordnungsstruktur."
    number = r"[0-9]{1,6}(?:[.][0-9]{1,3})?"
    points_text = (meta.get("points") or "").strip()
    require(re.fullmatch(number, points_text) and Decimal(points_text) > 0,
            f"{title}: Ungueltige Punktzahl bei Anordnungsfrage.")
    points = Decimal(points_text)

    presentation = item.find("presentation")
    require(presentation is not None and len(presentation) == 1, error)
    flow = presentation.find("flow")
    require(flow is not None and [c.tag for c in flow] == ["material", "response_lid"], error)
    material, group = flow
    nodes = material.findall("mattext")
    require(len(material) == 1 and len(nodes) == 1, error)
    prompt = plain(nodes[0])
    require(group.attrib == {"ident": "OQT", "rcardinality": "Ordered",
                             "output": "javascript"} and len(group) == 1, error)
    render = group.find("render_choice")
    require(render is not None and set(render.attrib) <= {"shuffle"}, error)
    require(render.get("shuffle") == "Yes",
            f"{title}: Mischen der Elemente muss aktiv sein (Moodle mischt immer).")
    labels = render.findall("response_label")
    require(len(labels) == len(render) and len(labels) >= 2,
            f"{title}: Mindestens zwei Elemente erforderlich.")
    items = []
    for label in labels:
        require(set(label.attrib) == {"ident"} and [c.tag for c in label] == ["material", "material"],
                error)
        first, second = label
        require(len(first) == 1 and first[0].tag == "material" and len(first[0]) == 1
                and first[0][0].tag == "mattext", error)
        text = plain(first[0][0])
        require(text.strip(), f"{title}: Leeres Element in der Anordnungsfrage.")
        require(len(second) == 1 and second[0].tag == "mattext"
                and second[0].attrib == {"label": "answerdepth"}
                and (second[0].text or "").strip() == "0",
                f"{title}: Verschachtelte Anordnung wird nicht unterstuetzt.")
        items.append(text)
    require(len(set(items)) == len(items), f"{title}: Doppelte Elemente werden nicht unterstuetzt.")

    blocks = item.findall("resprocessing")
    require(len(blocks) == 1 and [c.tag for c in blocks[0]]
            == ["outcomes"] + ["respcondition"] * len(items), error)
    outcomes = blocks[0].find("outcomes")
    require([c.tag for c in outcomes] == ["decvar"] and not outcomes[0].attrib, error)
    total = Decimal(0)
    for index, rule in enumerate(blocks[0].findall("respcondition")):
        require(rule.get("continue", "Yes") == "Yes"
                and [c.tag for c in rule] == ["conditionvar", "setvar", "displayfeedback"]
                and len(rule[0]) == 1, error)
        term, scoring = rule[0][0], rule[1]
        require(term.tag == "varequal"
                and term.attrib == {"respident": "OQT", "index": str(index)}
                and (term.text or "").strip() == str(index),
                f"{title}: Nur die Reihenfolge der Elemente als Loesung wird unterstuetzt.")
        value = (scoring.text or "").strip()
        require(scoring.get("action") == "Add"
                and scoring.get("varname", "SCORE") == "SCORE"
                and set(scoring.attrib) <= {"action", "varname"}
                and re.fullmatch(number, value), error)
        total += Decimal(value)
    require(total == points,
            f"{title}: Positionspunkte passen nicht zur Gesamtpunktzahl.")
    for entry in item.findall("itemfeedback"):
        require(not any((t.text or "").strip() for t in entry.iter("mattext")),
                f"{title}: Feedback bei Anordnung wird noch nicht unterstuetzt.")
    return OrderingQuestion(title, prompt, items, points)


def read_ordering_horizontal_question(item, title, meta):
    error = f"{title}: Nicht unterstuetzte horizontale Anordnungsstruktur."
    points_text = (meta.get("points") or "").strip()
    require(re.fullmatch(r"[0-9]{1,6}(?:[.][0-9]{1,3})?", points_text)
            and Decimal(points_text) > 0,
            f"{title}: Ungueltige Punktzahl bei horizontaler Anordnung.")
    require((meta.get("separator") or "").strip() == "::",
            f"{title}: Trennzeichen {meta.get('separator')!r} wird nicht unterstuetzt.")
    require((meta.get("textsize") or "").strip() == "100",
            f"{title}: Abweichende Schriftgroesse wird nicht unterstuetzt.")

    presentation = item.find("presentation")
    require(presentation is not None and len(presentation) == 1, error)
    flow = presentation.find("flow")
    require(flow is not None and [c.tag for c in flow] == ["material"], error)
    nodes = flow[0].findall("mattext")
    require(len(flow[0]) == 1 and len(nodes) == 1, error)
    prompt = plain(nodes[0])
    require(item.find("resprocessing") is None, error)
    require(not any((t.text or "").strip()
                    for e in item.findall("itemfeedback") for t in e.iter("mattext")),
            f"{title}: Feedback bei horizontaler Anordnung wird noch nicht unterstuetzt.")

    text = meta.get("ordertext") or ""
    parts = text.split("::") if "::" in text else text.split()
    items = [part.strip() for part in parts]
    require(len(items) >= 2 and all(items),
            f"{title}: Mindestens zwei nicht leere Elemente erforderlich.")
    require(len(items) <= 50 and all(len(i) <= 200 for i in items),
            f"{title}: Zu viele oder zu lange Elemente.")
    require(len(set(items)) == len(items),
            f"{title}: Doppelte Elemente werden nicht unterstuetzt.")
    return HorizontalOrderingQuestion(title, prompt, items, Decimal(points_text))
