"""ILIAS-QTI: Zuordnungsfragen."""

from decimal import Decimal
from questionbridge.common import plain, require
from questionbridge.model import MatchingQuestion

def read_matching_question(item, title, meta):
    error = f"{title}: Nicht unterstuetzte Zuordnungsstruktur."
    mode = meta.get("matching_mode")
    require(mode == "1:1",
            f"{title}: Zuordnungsmodus {mode!r} wird nicht unterstuetzt (nur 1:1).")

    presentation = item.find("presentation")
    require(presentation is not None, error)
    prompts = presentation.findall("./flow/material/mattext")
    groups = presentation.findall("./flow/response_grp")
    require(len(prompts) == 1 and len(groups) == 1, error)
    prompt = plain(prompts[0])
    group = groups[0]
    ident = group.get("ident")
    require(ident and group.get("rcardinality") == "Multiple", error)
    render = group.find("render_choice")
    require(render is not None and len(group) == 1
            and len(render.findall("response_label")) == len(render), error)
    shuffle = render.get("shuffle", "No")
    require(shuffle in {"Yes", "No"}, "Unbekannte Mischoption.")

    definitions, terms, term_groups = {}, {}, []
    for label in render.findall("response_label"):
        key = label.get("ident")
        texts = label.findall("./material/mattext")
        require(key and len(texts) == 1 and len(label) == 1
                and set(label.attrib) <= {"ident", "match_max", "match_group"}, error)
        require(key not in definitions and key not in terms,
                f"{title}: Doppelte Antwortkennung.")
        text = plain(texts[0])
        require(text.strip(), f"{title}: Leerer Zuordnungstext.")
        if "match_group" in label.attrib or "match_max" in label.attrib:
            require(label.get("match_max") == "1" and label.get("match_group"), error)
            term_groups.append(set(label.get("match_group").split(",")))
            terms[key] = text
        else:
            definitions[key] = text
    require(all(g == set(definitions) for g in term_groups), error)

    blocks = item.findall("resprocessing")
    require(len(blocks) == 1
            and all(c.tag in {"outcomes", "respcondition"} for c in blocks[0]), error)
    feedback_ids = {e.get("ident") for e in item.findall("itemfeedback")}
    pairs, scores = [], []
    seen_definitions, seen_terms = set(), set()
    for rule in blocks[0].findall("respcondition"):
        require(rule.get("continue", "Yes") == "Yes"
                and [c.tag for c in rule] == ["conditionvar", "setvar", "displayfeedback"],
                error)
        condition, scoring, link = rule
        require(len(condition) == 1 and condition[0].tag == "varsubset"
                and condition[0].attrib == {"respident": ident}, error)
        parts = [part.strip() for part in (condition[0].text or "").split(",")]
        require(len(parts) == 2 and parts[0] in definitions and parts[1] in terms, error)
        require(parts[0] not in seen_definitions and parts[1] not in seen_terms,
                f"{title}: Mehrfachzuordnungen werden nicht unterstuetzt.")
        require(scoring.get("action") == "Add"
                and scoring.get("varname", "SCORE") == "SCORE"
                and set(scoring.attrib) <= {"action", "varname"}, error)
        score = Decimal((scoring.text or "").strip())
        require(score.is_finite() and len(score.as_tuple().digits) <= 30
                and abs(score.as_tuple().exponent) <= 30,
                f"{title}: Ungueltige Punktzahl oder zu viele Stellen.")
        require(link.get("linkrefid") in feedback_ids, error)
        seen_definitions.add(parts[0])
        seen_terms.add(parts[1])
        pairs.append((definitions[parts[0]], terms[parts[1]]))
        scores.append(score)

    require(len(pairs) >= 2 and seen_definitions == set(definitions)
            and seen_terms == set(terms),
            f"{title}: Jede Definition und jeder Term braucht genau ein Paar.")
    require(len(set(scores)) == 1,
            f"{title}: Zuordnung abgebrochen, da ungleiche Punkte pro Paar "
            "nicht unterstuetzt werden.")
    require(scores[0] > 0, f"{title}: Punkte pro Paar muessen positiv sein.")
    for entry in item.findall("itemfeedback"):
        require(not any((t.text or "").strip() for t in entry.iter("mattext")),
                f"{title}: Feedback bei Zuordnungsfragen wird noch nicht unterstuetzt.")
    return MatchingQuestion(title, prompt, pairs, scores[0], shuffle == "Yes")
