"""ILIAS-QTI: Langmenue."""

import html
import json
import re
from decimal import Decimal
from questionbridge.common import plain, require
from questionbridge.ilias.cloze import cloze_value
from questionbridge.model import ClozeGap, ClozeQuestion

LONGMENU_PLACEHOLDER = re.compile(r"\[Longmenu ([0-9]+)\]")


def read_longmenu_question(item, title, meta):
    error = f"{title}: Nicht unterstuetzte Long-Menu-Struktur."
    try:
        types = json.loads(meta.get("gapTypes") or "")
    except ValueError:
        types = None
    require(isinstance(types, list) and types
            and all(type(t) is int and t in (0, 1) for t in types),
            f"{title}: Long-Menu-Lueckentyp wird nicht unterstuetzt.")
    require((meta.get("identical_scoring") or "").strip() in {"", "0"},
            f"{title}: Identische Bewertung wird bei Long Menu nicht unterstuetzt.")

    presentation = item.find("presentation")
    require(presentation is not None and len(presentation) == 1, error)
    flow = presentation.find("flow")
    require(flow is not None and len(flow) == 2 + len(types)
            and [c.tag for c in flow] == ["material", "material"] + ["response_str"] * len(types),
            error)
    parts_text = []
    for material in flow[:2]:
        nodes = material.findall("mattext")
        require(len(material) == 1 and len(nodes) == 1, error)
        text = plain(nodes[0])
        require("{" not in text and "}" not in text,
                f"{title}: Geschweifte Klammern im Text werden nicht unterstuetzt.")
        parts_text.append(text)
    prompt, gap_text = parts_text

    numbers = LONGMENU_PLACEHOLDER.findall(gap_text)
    require(numbers == [str(n) for n in range(1, len(types) + 1)],
            f"{title}: Platzhalter [Longmenu n] passen nicht zu den Luecken.")

    options = {}
    for number, response in enumerate(flow[2:], 1):
        ident = f"LongMenu_{number}"
        require(response.attrib == {"ident": ident, "rcardinality": "Single"}
                and len(response) >= 1
                and all(c.tag == "response_label" for c in response), error)
        values = []
        for label in response:
            nodes = label.findall("./material/fieldentry")
            require(len(nodes) == 1 and len(label) == 1 and len(label[0]) == 1
                    and set(label.attrib) == {"ident"}, error)
            value = nodes[0].text or ""
            require(value.strip(), f"{title}: Leere Antwortoption in Luecke {number}.")
            values.append(value)
        require(len(set(values)) == len(values),
                f"{title}: Doppelte Antwortoption in Luecke {number}.")
        options[ident] = values

    blocks = item.findall("resprocessing")
    require(len(blocks) == 1 and all(c.tag in {"outcomes", "respcondition"} for c in blocks[0]),
            error)
    outcomes = blocks[0].findall("outcomes")
    require(len(outcomes) == 1 and [c.tag for c in outcomes[0]] == ["decvar"], error)
    scores = {}
    for rule in blocks[0].findall("respcondition"):
        require(rule.get("continue", "Yes") == "Yes"
                and [c.tag for c in rule] == ["conditionvar", "setvar", "displayfeedback"]
                and len(rule[0]) == 1, error)
        term, scoring = rule[0][0], rule[1]
        require(term.tag == "varequal" and set(term.attrib) == {"respident"}
                and term.get("respident") in options, error)
        require(scoring.get("action") == "Add"
                and scoring.get("varname", "SCORE") == "SCORE"
                and set(scoring.attrib) <= {"action", "varname"}, error)
        score = Decimal((scoring.text or "").strip())
        require(score.is_finite() and score == score.to_integral_value()
                and 0 <= score <= 1000,
                f"{title}: Punkte pro Luecke muessen ganzzahlig sein.")
        key = (term.get("respident"), term.text or "")
        require(key[1] in options[key[0]] and key not in scores, error)
        scores[key] = int(score)
    require(len(scores) == sum(len(v) for v in options.values()),
            f"{title}: Antwortoption ohne Bewertungsregel.")
    for entry in item.findall("itemfeedback"):
        require(not any((t.text or "").strip() for t in entry.iter("mattext")),
                f"{title}: Feedback bei Long Menu wird noch nicht unterstuetzt.")

    gaps = []
    for number, kind in enumerate(types, 1):
        ident = f"LongMenu_{number}"
        positive = [(o, scores[(ident, o)]) for o in options[ident] if scores[(ident, o)] > 0]
        require(positive, f"{title}: Luecke {number} hat keine richtige Antwort.")
        require(len({s for _, s in positive}) == 1,
                f"{title}: Luecke {number}: ungleiche Punkte der richtigen Antworten "
                "werden nicht unterstuetzt.")
        weight = positive[0][1]
        if kind == 0:
            require(len(positive) == 1,
                    f"{title}: Auswahlluecke {number} braucht genau eine richtige Antwort.")
            all_options = tuple(cloze_value(o, title) for o in options[ident])
            gaps.append(ClozeGap("choice", weight=weight, answers=all_options,
                                 correct=positive[0][0], shuffle=False))
        else:
            gaps.append(ClozeGap("text", weight=weight, case_sensitive=True,
                                 answers=tuple(cloze_value(o, title) for o, _ in positive)))

    def clean(text):
        return html.escape(text, quote=False).replace("\n", "<br>")

    parts = [clean(prompt) + "<br>"]
    position = 0
    for match, gap in zip(LONGMENU_PLACEHOLDER.finditer(gap_text), gaps):
        parts.append(clean(gap_text[position:match.start()]))
        parts.append(gap)
        position = match.end()
    parts.append(clean(gap_text[position:]))
    return ClozeQuestion(title, parts)
