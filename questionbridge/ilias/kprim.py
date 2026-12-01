"""ILIAS-QTI: Kprim."""

import re
from decimal import Decimal
from questionbridge.common import plain, require
from questionbridge.model import KprimQuestion

def kprim_value(node, title):
    value = (node.text or "").strip()
    require(len(node) == 0 and value in {"0", "1"},
            f"{title}: Kprim-Bewertung wird nur als alles-oder-nichts unterstuetzt.")
    return value == "1"


def read_kprim_question(item, title, meta):
    error = f"{title}: Nicht unterstuetzte Kprim-Struktur."
    scoring_error = f"{title}: Kprim-Bewertung wird nur als alles-oder-nichts unterstuetzt."
    answer_type = meta.get("answer_type")
    require(answer_type == "singleLine",
            f"{title}: Kprim-Antworttyp {answer_type!r} wird nicht unterstuetzt.")
    labels_setting = meta.get("option_label_setting")
    require(labels_setting == "right_wrong",
            f"{title}: Kprim-Beschriftung {labels_setting!r} wird nicht unterstuetzt "
            "(nur right_wrong).")

    presentation = item.find("presentation")
    require(presentation is not None, error)
    prompts = presentation.findall("./flow/material/mattext")
    groups = presentation.findall("./flow/response_lid")
    require(len(prompts) == 1 and len(groups) == 1, error)
    prompt = plain(prompts[0])
    group = groups[0]
    require(group.get("ident") and group.get("rcardinality") == "Multiple", error)
    render = group.find("render_choice")
    require(render is not None and len(group) == 1
            and len(render.findall("response_label")) == len(render), error)
    shuffle = render.get("shuffle", "No")
    require(shuffle in {"Yes", "No"}, "Unbekannte Mischoption.")
    labels = render.findall("response_label")
    require(len(labels) >= 2, f"{title}: Mindestens zwei Aussagen erforderlich.")
    texts = {}
    for label in labels:
        key = label.get("ident")
        nodes = label.findall("./material/mattext")
        require(key and key not in texts and len(nodes) == 1 and len(label) == 1
                and set(label.attrib) == {"ident"}, error)
        text = plain(nodes[0])
        require(text.strip(), f"{title}: Leere Kprim-Aussage.")
        texts[key] = text

    blocks = item.findall("resprocessing")
    require(len(blocks) == 1 and blocks[0].get("scoremodel") is None
            and all(c.tag in {"outcomes", "respcondition"} for c in blocks[0]), error)
    outcomes = blocks[0].findall("outcomes")
    require(len(outcomes) == 1 and [c.tag for c in outcomes[0]] == ["decvar"]
            and outcomes[0][0].get("varname", "SCORE") == "SCORE", error)

    each, all_rules, none_rules = {}, [], []
    for rule in blocks[0].findall("respcondition"):
        require(rule.get("continue", "Yes") == "Yes"
                and rule.find("conditionvar") is not None
                and [c.tag for c in rule][0] == "conditionvar"
                and len(rule[0]) == 1, error)
        term = rule[0][0]
        if term.tag == "varequal":
            require([c.tag for c in rule] == ["conditionvar", "displayfeedback"]
                    and set(term.attrib) == {"respident"}
                    and term.get("respident") in texts
                    and term.get("respident") not in each, error)
            each[term.get("respident")] = kprim_value(term, title)
        elif term.tag == "and":
            all_rules.append(rule)
        elif term.tag == "or":
            none_rules.append(rule)
        else:
            require(False, scoring_error)
    require(len(all_rules) == 1 and len(none_rules) == 1, scoring_error)
    all_rule, none_rule = all_rules[0], none_rules[0]
    require([c.tag for c in all_rule] == ["conditionvar", "setvar"]
            and [c.tag for c in none_rule] == ["conditionvar", "setvar"], scoring_error)

    all_term, none_term = all_rule[0][0], none_rule[0][0]
    require(len(all_term) == len(texts) and len(none_term) == len(texts)
            and all(t.tag == "varequal" and set(t.attrib) == {"respident"}
                    for t in all_term)
            and all(t.tag == "not" and not t.attrib and len(t) == 1
                    and t[0].tag == "varequal" and set(t[0].attrib) == {"respident"}
                    for t in none_term), scoring_error)
    all_values = {t.get("respident"): kprim_value(t, title) for t in all_term}
    none_values = {t[0].get("respident"): kprim_value(t[0], title) for t in none_term}
    require(set(all_values) == set(texts) and len(all_values) == len(texts)
            and none_values == all_values, scoring_error)
    require(each == all_values, f"{title}: Kprim-Loesung ist widerspruechlich.")

    def points(rule):
        scoring = rule.find("setvar")
        value = (scoring.text or "").strip()
        require(scoring.get("action") == "Add"
                and scoring.get("varname", "SCORE") == "SCORE"
                and set(scoring.attrib) <= {"action", "varname"}
                and re.fullmatch(r"[0-9]{1,6}(?:[.][0-9]{1,3})?", value), scoring_error)
        return Decimal(value)

    full = points(all_rule)
    require(full > 0 and points(none_rule) == 0, scoring_error)
    maximum = outcomes[0][0].get("maxvalue")
    if maximum is not None:
        require(re.fullmatch(r"[0-9]{1,6}(?:[.][0-9]{1,3})?", maximum.strip())
                and Decimal(maximum.strip()) == full,
                f"{title}: Kprim-Maximalpunktzahl passt nicht zur Bewertung.")

    for entry in item.findall("itemfeedback"):
        require(not any((t.text or "").strip() for t in entry.iter("mattext")),
                f"{title}: Feedback bei Kprim wird noch nicht unterstuetzt.")
    return KprimQuestion(title, prompt, [(texts[k], each[k]) for k in texts],
                         full, shuffle == "Yes")
