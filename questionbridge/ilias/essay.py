"""ILIAS-QTI: Freitext."""

import re
from decimal import Decimal
from questionbridge.common import plain, require
from questionbridge.model import EssayQuestion

def read_essay_question(item, title, meta):
    error = f"{title}: Nicht unterstuetzte Freitext-Struktur."
    require(meta.get("wordcounter") == "0",
            f"{title}: Wortzaehler wird nicht unterstuetzt.")
    require(meta.get("matchcondition") == "0" and meta.get("termrelation") == "non"
            and meta.get("termscoring") == "YTowOnt9",
            f"{title}: Stichwortbewertung wird nicht unterstuetzt.")
    require(meta.get("specificfeedback") == "non",
            f"{title}: Feedback bei Freitext wird noch nicht unterstuetzt.")

    presentation = item.find("presentation")
    require(presentation is not None and len(presentation) == 1, error)
    flow = presentation.find("flow")
    require(flow is not None and [c.tag for c in flow] == ["material", "response_str"],
            error)
    material, response = flow
    nodes = material.findall("mattext")
    require(len(material) == 1 and len(nodes) == 1, error)
    prompt = plain(nodes[0])
    require(response.attrib == {"ident": "TEXT", "rcardinality": "Ordered"}
            and len(response) == 1, error)
    render = response[0]
    require(render.tag == "render_fib" and render.get("fibtype") == "String"
            and set(render.attrib) <= {"fibtype", "prompt"}
            and len(render) == 1 and render[0].tag == "response_label"
            and render[0].attrib == {"ident": "A"} and len(render[0]) == 0, error)

    blocks = item.findall("resprocessing")
    require(len(blocks) == 1 and blocks[0].get("scoremodel") == "HumanRater",
            f"{title}: Nur manuelle Bewertung wird unterstuetzt.")
    require([c.tag for c in blocks[0]] == ["outcomes", "respcondition"], error)
    outcomes, rule = blocks[0]
    require([c.tag for c in outcomes] == ["decvar"], error)
    variable = outcomes[0]
    require(len(variable) == 0 and variable.get("varname") == "WritingScore"
            and variable.get("vartype") == "Integer"
            and variable.get("minvalue") == "0"
            and set(variable.attrib) <= {"varname", "vartype", "minvalue", "maxvalue"},
            error)
    maximum = (variable.get("maxvalue") or "").strip()
    require(re.fullmatch(r"[0-9]{1,6}(?:[.][0-9]{1,3})?", maximum)
            and Decimal(maximum) > 0, f"{title}: Ungueltige Maximalpunktzahl.")
    require([c.tag for c in rule] == ["conditionvar"]
            and [c.tag for c in rule[0]] == ["other"]
            and (rule[0][0].text or "").strip() == "tutor_rated", error)
    require(not item.findall("itemfeedback"),
            f"{title}: Feedback bei Freitext wird noch nicht unterstuetzt.")
    return EssayQuestion(title, prompt, Decimal(maximum))
