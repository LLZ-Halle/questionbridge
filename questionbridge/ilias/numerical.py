"""ILIAS-QTI: numerische Fragen."""

import re
from decimal import Decimal
from questionbridge.common import plain, require
from questionbridge.model import NumericalQuestion

def read_numerical_question(item, title):
    error = f"{title}: Nicht unterstuetzte numerische QTI-Struktur."

    def tags(node):
        return [child.tag for child in node]

    def number(node):
        text = (node.text or "").strip()
        require(len(node) == 0
                and re.fullmatch(r"[+-]?[0-9]{1,9}(?:[.][0-9]{1,6})?", text),
                f"{title}: Nicht unterstuetzter Dezimalwert: {text!r}.")
        return Decimal(text)

    presentations = item.findall("presentation")
    require(len(presentations) == 1 and tags(presentations[0]) == ["flow"], error)
    flow = presentations[0][0]
    require(tags(flow) == ["material", "response_num"], error)
    material, response = flow
    require(tags(material) == ["mattext"], error)
    prompt = plain(material[0])

    ident = response.get("ident")
    require(bool(ident) and response.attrib == {
        "ident": ident, "rcardinality": "Single", "numtype": "Decimal",
    } and tags(response) == ["render_fib"], error)
    render = response[0]
    require(len(render) == 0 and render.get("fibtype") == "Decimal"
            and set(render.attrib) <= {"fibtype", "maxchars"}, error)

    blocks = item.findall("resprocessing")
    require(len(blocks) == 1 and tags(blocks[0]) == ["outcomes", "respcondition"],
            error)
    outcomes, rule = blocks[0]
    require(tags(outcomes) == ["decvar"] and len(outcomes[0]) == 0
            and not outcomes[0].attrib, error)
    require(rule.get("continue", "Yes") == "Yes"
            and tags(rule) == ["conditionvar", "setvar", "displayfeedback"], error)
    condition, scoring, link = rule
    require(tags(condition) == ["vargte", "varlte"]
            and all(bound.attrib == {"respident": ident} for bound in condition),
            error)
    lower, upper = map(number, condition)
    require(lower <= upper, f"{title}: Untergrenze liegt ueber der Obergrenze.")
    require(scoring.get("action") == "Add"
            and scoring.get("varname", "SCORE") == "SCORE"
            and set(scoring.attrib) <= {"action", "varname"}, error)
    score = number(scoring)
    require(score > 0, f"{title}: Numerische Frage braucht positive Punkte.")

    entries = item.findall("itemfeedback")
    require(link.attrib == {"feedbacktype": "Response", "linkrefid": "Correct"}
            and len(entries) == 1 and entries[0].get("ident") == "Correct",
            error)
    feedback = entries[0]
    require(tags(feedback) == ["flow_mat"]
            and tags(feedback[0]) == ["material"]
            and tags(feedback[0][0]) == ["mattext"]
            and not plain(feedback[0][0][0]).strip(),
            f"{title}: Numerisches Feedback mit Text wird noch nicht unterstuetzt.")

    return NumericalQuestion(title, prompt, score,
                             (lower + upper) / 2, (upper - lower) / 2)
