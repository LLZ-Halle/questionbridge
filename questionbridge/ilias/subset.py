"""ILIAS-QTI: Teilmenge."""

import html
import re
from dataclasses import field
from questionbridge.common import plain, require
from questionbridge.ilias.cloze import cloze_value
from questionbridge.model import ClozeGap, SubsetQuestion

def read_subset_question(item, title, meta):
    error = f"{title}: Nicht unterstuetzte Begriffe-benennen-Struktur."
    rating = meta.get("textrating")
    require(rating in {"ci", "cs"},
            f"{title}: Textvergleich {rating!r} wird nicht unterstuetzt.")
    count_text = (meta.get("correctanswers") or "").strip()
    require(re.fullmatch(r"[0-9]{1,3}", count_text) and int(count_text) >= 1, error)
    count = int(count_text)

    presentation = item.find("presentation")
    require(presentation is not None and len(presentation) == 1, error)
    flow = presentation.find("flow")
    require(flow is not None
            and [c.tag for c in flow] == ["material"] + ["response_str"] * count, error)
    nodes = flow[0].findall("mattext")
    require(len(flow[0]) == 1 and len(nodes) == 1, error)
    prompt = plain(nodes[0])
    for number, field in enumerate(flow[1:], 1):
        require(field.attrib == {"ident": f"TEXTSUBSET_{number}", "rcardinality": "Single"}
                and len(field) == 1 and field[0].tag == "render_fib"
                and field[0].get("fibtype") == "String" and len(field[0]) == 0, error)

    blocks = item.findall("resprocessing")
    require(len(blocks) == 1 and all(c.tag in {"outcomes", "respcondition"} for c in blocks[0]),
            error)
    terms_by_field, scores = {}, set()
    for rule in blocks[0].findall("respcondition"):
        require(rule.get("continue", "Yes") == "Yes"
                and [c.tag for c in rule] == ["conditionvar", "setvar", "displayfeedback"]
                and len(rule[0]) == 1, error)
        term, scoring = rule[0][0], rule[1]
        require(term.tag == "varsubset" and set(term.attrib) == {"respident"}
                and re.fullmatch(r"TEXTSUBSET_[0-9]{1,3}", term.get("respident") or "")
                and 1 <= int(term.get("respident").split("_")[1]) <= count, error)
        require(scoring.get("varname") == "matches" and scoring.get("action") == "Add"
                and set(scoring.attrib) == {"varname", "action"}, error)
        value = (scoring.text or "").strip()
        require(re.fullmatch(r"[0-9]{1,4}", value) and int(value) > 0,
                f"{title}: Punkte pro Begriff muessen ganzzahlig und positiv sein.")
        scores.add(int(value))
        field = terms_by_field.setdefault(term.get("respident"), [])
        for text in (term.text or "").split(","):
            field.append(cloze_value(text, title))
    require(len(scores) == 1,
            f"{title}: Ungleiche Punkte pro Begriff werden bei Begriffe benennen "
            "nicht unterstuetzt.")
    weight = next(iter(scores))
    require(set(terms_by_field) == {f"TEXTSUBSET_{n}" for n in range(1, count + 1)}, error)
    reference = terms_by_field["TEXTSUBSET_1"]
    require(all(sorted(v) == sorted(reference) for v in terms_by_field.values()), error)
    folded = [t if rating == "cs" else t.lower() for t in reference]
    require(len(set(folded)) == len(folded), f"{title}: Doppelte Begriffe.")
    require(len(reference) >= count,
            f"{title}: Weniger richtige Begriffe als Eingabefelder.")
    total = (meta.get("points") or "").strip()
    require(re.fullmatch(r"[0-9]{1,6}", total) and int(total) == count * weight,
            f"{title}: Gesamtpunktzahl passt nicht zur Bewertung.")
    for entry in item.findall("itemfeedback"):
        require(not any((t.text or "").strip() for t in entry.iter("mattext")),
                f"{title}: Feedback bei Begriffe benennen wird noch nicht unterstuetzt.")

    parts = [html.escape(prompt, quote=False).replace("\n", "<br>") + "<br>"]
    for number in range(count):
        if number:
            parts.append("<br>")
        parts.append(ClozeGap("text", weight=weight, answers=tuple(reference),
                              case_sensitive=(rating == "cs")))
    return SubsetQuestion(title, parts)
