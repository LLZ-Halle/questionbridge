"""ILIAS-QTI: Bewertungsregeln und Antwort-Rueckmeldungen."""

from questionbridge.common import plain, require

RESULT_FEEDBACK = {
    "response_allcorrect": False,
    "response_onenotcorrect": True,
}


def read_mc_result_rule(cv, respident, incomplete, title):
    terms = {}
    error = f"{title}: Nicht unterstuetzte MC-Ergebnisfeedback-Bedingung."
    require(len(cv) > 0, error)
    for index, term in enumerate(cv):
        if incomplete and index > 0:
            require(term.tag == "or" and len(term) == 1 and not term.attrib,
                    error)
            term = term[0]
        selected = term.tag != "not"
        if not selected:
            require(len(term) == 1 and not term.attrib, error)
            term = term[0]
        require(term.tag == "varequal" and len(term) == 0
                and term.attrib == {"respident": respident}, error)
        key = (term.text or "").strip()
        require(key and key not in terms, error)
        terms[key] = selected
    return terms


def read_answer_feedback(item, processing, title, result_rules):
    by_id = {}
    for entry in item.findall("itemfeedback"):
        ident = entry.get("ident")
        nodes = entry.findall("./flow_mat/material/mattext")
        require(ident and ident not in by_id,
                f"{title}: Fehlende oder doppelte Feedback-Kennung.")
        require(len(nodes) == 1 and list(entry.iter("mattext")) == nodes,
                f"{title}: Nicht unterstuetzte Feedback-Struktur.")
        text = plain(nodes[0])
        by_id[ident] = text if text.strip() else ""

    by_answer = {}
    used = set(result_rules)
    for ref in result_rules:
        require(ref in by_id, f"{title}: Unbekannte Feedback-Referenz: {ref!r}.")
    for condition in processing.findall("respcondition"):
        for link in condition.findall("displayfeedback"):
            selected = condition.find("conditionvar/varequal")
            ref = link.get("linkrefid")
            require(ref in by_id, f"{title}: Unbekannte Feedback-Referenz: {ref!r}.")
            if ref in RESULT_FEEDBACK:
                require(ref in result_rules and not condition.findall("setvar"),
                        f"{title}: Ergebnisfeedback in einer Bewertungsregel.")
                continue
            if not by_id[ref]:
                continue
            require(selected is not None and link.get("feedbacktype") == "Response",
                    f"{title}: Nur Feedback bei Auswahl einer Antwort wird unterstuetzt.")
            answer_id = (selected.text or "").strip()
            require(answer_id not in by_answer,
                    f"{title}: Mehrere Feedbacktexte fuer dieselbe Antwort.")
            by_answer[answer_id] = by_id[ref]
            used.add(ref)

    require(all(not text or ref in used for ref, text in by_id.items()),
            f"{title}: Nicht zugeordnetes Feedback wird nicht unterstuetzt.")
    return by_answer, {ref: by_id[ref] for ref in result_rules}
