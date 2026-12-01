"""ILIAS-QTI: Eingabe lesen und Fragen verteilen."""

import html
import re
import xml.etree.ElementTree as ET
import zipfile
from decimal import Decimal
from pathlib import Path
from questionbridge.common import answer_fraction, max_points, plain, require
from questionbridge.ilias.cloze import read_cloze_question
from questionbridge.ilias.errortext import read_errortext_question
from questionbridge.ilias.essay import read_essay_question
from questionbridge.ilias.feedback import RESULT_FEEDBACK, read_answer_feedback, read_mc_result_rule
from questionbridge.ilias.keyword import read_keyword_question
from questionbridge.ilias.kprim import read_kprim_question
from questionbridge.ilias.longmenu import read_longmenu_question
from questionbridge.ilias.matching import read_matching_question
from questionbridge.ilias.numerical import read_numerical_question
from questionbridge.ilias.ordering import read_ordering_horizontal_question, read_ordering_question
from questionbridge.ilias.subset import read_subset_question
from questionbridge.ilias.upload import read_upload_question
from questionbridge.ilias.errortext import php_unserialize
from questionbridge.media import MEDIA_TAGS, MediaSet, clean_html, html_text, image_tag, read_embedded_image, read_page_media
from questionbridge.model import FormulaQuestion, FormulaResult, FormulaVariable, Origin, Answer, Question

def read_formula_question(item, title, meta):
    """Liest eine ILIAS-Formelfrage (assFormulaQuestion)."""
    require(meta.get("points"), f"{title}: Punktzahl fehlt.")
    variables, results = [], []
    for label, entry in meta.items():
        if not label.startswith("$"):
            continue
        data = php_unserialize(entry, title)
        if "formula" in data:
            require(data.get("formula"), f"{title}: Formel fehlt fuer {label}.")
            results.append(FormulaResult(
                label, data["formula"], Decimal(str(data.get("points", 0))),
                Decimal(str(data.get("tolerance", 0)))))
        else:
            require(data.get("rangemin") is not None and data.get("rangemax") is not None,
                    f"{title}: Bereich fehlt fuer {label}.")
            variables.append(FormulaVariable(
                label, Decimal(str(data["rangemin"])), Decimal(str(data["rangemax"])),
                int(data.get("intprecision", 0))))
    require(variables, f"{title}: Keine Variablen.")
    require(results, f"{title}: Kein Ergebnis.")
    prompts = item.findall("./presentation/flow/material/mattext")
    require(len(prompts) == 1, f"{title}: Unbekannte Fragetextstruktur.")
    text = html_text(clean_html(prompts[0].text or ""))
    total = sum((r.points for r in results), Decimal(0))
    require(total == Decimal(meta["points"]), f"{title}: Punktzahl passt nicht zu Ergebnissen.")
    return FormulaQuestion(title, text, variables, results, total)


def read_input(path):
    path = Path(path)
    if path.suffix.lower() != ".zip":
        return path.read_bytes()

    limit = 10 * 1024 * 1024
    try:
        with zipfile.ZipFile(path) as archive:
            candidates = [
                entry for entry in archive.infolist()
                if not entry.is_dir()
                and re.fullmatch(
                    r".+__qti_.+\.xml",
                    entry.filename.rsplit("/", 1)[-1],
                    re.IGNORECASE,
                )
            ]
            if len(candidates) != 1:
                raise SystemExit(
                    f"{path.name}: Genau eine QTI-XML erwartet, "
                    f"{len(candidates)} gefunden."
                )

            entry = candidates[0]
            if entry.file_size > limit:
                raise SystemExit(f"{path.name}: QTI-XML ist groesser als 10 MiB.")
            with archive.open(entry) as handle:
                raw = handle.read(limit + 1)
            if len(raw) > limit:
                raise SystemExit(f"{path.name}: QTI-XML ist groesser als 10 MiB.")
            return raw
    except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
        raise SystemExit(f"{path.name}: ZIP konnte nicht gelesen werden: {exc}")


def read_questions(path):
    raw = read_input(path)
    require(len(raw) <= 5_000_000, "Datei groesser als 5 MB.")
    text = raw.decode("utf-8-sig")
    require("<!ENTITY" not in text.upper(), "XML-Entities sind nicht erlaubt.")
    text = re.sub(r'<!DOCTYPE\s+questestinterop\s+SYSTEM\s+"ims_qtiasiv1p2p1.dtd"\s*>', '', text)
    require("<!DOCTYPE" not in text.upper(), "Unbekannte DTD: Import abgebrochen.")
    root = ET.fromstring(text)
    require(root.tag == "questestinterop", "Erwartet wird eine ILIAS-QTI-Datei ohne XML-Namespace.")
    items = list(root.iter("item"))
    require(items, "Keine Fragen gefunden.")
    info = {}
    for item in items:
        fields = {f.findtext("fieldlabel"): f.findtext("fieldentry")
                  for f in item.findall("./itemmetadata/qtimetadata/qtimetadatafield")}
        info[item.get("ident")] = (item.get("title", "").strip(), fields.get("QUESTIONTYPE"))
    page_media = read_page_media(path, info)
    questions = []
    for item in items:
        title = item.get("title", "").strip()
        require(title, "Fragentitel fehlt.")
        meta = {f.findtext("fieldlabel"): f.findtext("fieldentry") for f in item.findall("./itemmetadata/qtimetadata/qtimetadatafield")}
        questiontype = meta.get("QUESTIONTYPE")
        if questiontype not in {"assSingleChoice", "assMultipleChoice"}:
            require(not any(e.tag in MEDIA_TAGS for e in item.iter()), "Medien werden noch nicht unterstuetzt.")
        if questiontype == "assNumeric":
            questions.append(read_numerical_question(item, title))
            continue
        if questiontype == "assMatchingQuestion":
            questions.append(read_matching_question(item, title, meta))
            continue
        if questiontype == "assClozeTest":
            questions.append(read_cloze_question(item, title, meta))
            continue
        if questiontype == "assTextQuestion":
            if meta.get("termrelation") == "non":
                questions.append(read_essay_question(item, title, meta))
            else:
                questions.append(read_keyword_question(item, title, meta))
            continue
        if questiontype == "assOrderingQuestion":
            questions.append(read_ordering_question(item, title, meta))
            continue
        if questiontype == "assLongMenu":
            questions.append(read_longmenu_question(item, title, meta))
            continue
        if questiontype == "assFileUpload":
            questions.append(read_upload_question(item, title, meta))
            continue
        if questiontype == "assTextSubset":
            questions.append(read_subset_question(item, title, meta))
            continue
        if questiontype == "assOrderingHorizontal":
            questions.append(read_ordering_horizontal_question(item, title, meta))
            continue
        if questiontype == "assFormulaQuestion":
            questions.append(read_formula_question(item, title, meta))
            continue
        if questiontype == "assErrorText":
            questions.append(read_errortext_question(item, title, meta))
            continue
        if questiontype == "assKprimChoice":
            questions.append(read_kprim_question(item, title, meta))
            continue
        require(questiontype in {"assSingleChoice", "assMultipleChoice"},
                f"{title}: Nicht unterstuetzter Fragetyp.")
        single = questiontype == "assSingleChoice"
        presentation = item.find("presentation")
        require(presentation is not None, f"{title}: Darstellung fehlt.")
        response = presentation.findall(".//response_lid")
        cardinality = "Single" if single else "Multiple"
        require(len(response) == 1 and
                response[0].get("rcardinality") == cardinality,
                f"{title}: Unerwartete Antwortgruppe.")
        prompts = presentation.findall("./flow/material/mattext")
        require(len(prompts) == 1, f"{title}: Unbekannte Fragetextstruktur.")
        if prompts[0].get("texttype") == "text/xhtml":
            require(len(prompts[0]) == 0, f"{title}: Verschachtelte Textinhalte werden nicht unterstuetzt.")
            try:
                prompt_html = clean_html(prompts[0].text or "")
            except ValueError as exc:
                raise ValueError(f"{title}: {exc}")
            prompt = html_text(prompt_html)
        else:
            prompt_html = ""
            prompt = plain(prompts[0])
        render = response[0].find("render_choice")
        require(render is not None, f"{title}: Antwortliste fehlt.")
        require(render.get("shuffle", "No") in {"Yes", "No"}, "Unbekannte Mischoption.")
        labels = render.findall("response_label")
        require(len(labels) >= 2, f"{title}: Mindestens zwei Antworten erforderlich.")
        allowed_media = {id(n) for label in labels for n in label.findall("./material/matimage")}
        require(all(e.tag not in MEDIA_TAGS or id(e) in allowed_media for e in item.iter()),
                "Medien werden noch nicht unterstuetzt.")
        media = MediaSet(title)
        scores = {}
        unselected_scores = {}
        processing = item.find("resprocessing")
        require(processing is not None, "Bewertung fehlt.")
        require(all(c.tag in {"outcomes", "respcondition"} for c in processing), "Unbekannte Bewertungsstruktur.")
        result_rules = {}
        for cond in processing.findall("respcondition"):
            require(cond.get("continue", "Yes") == "Yes", "Nicht unterstuetzte Bewertungssteuerung.")
            require(all(c.tag in {"conditionvar", "setvar", "displayfeedback"} for c in cond)
                    and len(cond.findall("conditionvar")) == 1,
                    "Unbekannte Bewertungsstruktur.")
            cv = cond.find("conditionvar")
            sets = cond.findall("setvar")
            if single or sets:
                require(len(cv) == 1,
                        "Komplexe Bewertungsbedingungen werden nicht unterstuetzt.")
            if not sets:
                links = cond.findall("displayfeedback")
                require(len(links) == 1,
                        f"{title}: Genau ein Verweis fuer Ergebnisfeedback erwartet.")
                link = links[0]
                ref = link.get("linkrefid")
                require(ref in RESULT_FEEDBACK and ref not in result_rules
                        and link.get("feedbacktype") == "Response",
                        f"{title}: Unbekannte oder doppelte Ergebnisfeedback-Regel.")
                if not single:
                    result_rules[ref] = read_mc_result_rule(
                        cv, response[0].get("ident"), RESULT_FEEDBACK[ref], title)
                    continue
                condition = cv[0]
                if RESULT_FEEDBACK[ref]:
                    require(condition.tag == "not" and len(condition) == 1,
                            f"{title}: Nichtauswahl der richtigen Antwort erwartet.")
                    eq = condition[0]
                else:
                    eq = condition
                require(eq.tag == "varequal" and len(eq) == 0
                        and eq.get("respident") == response[0].get("ident"),
                        f"{title}: Unbekannte Bedingung fuer Ergebnisfeedback.")
                result_rules[ref] = (eq.text or "").strip()
                continue
            condition = cv[0]
            unselected = condition.tag == "not"
            if unselected:
                require(not single and len(condition) == 1 and
                        condition[0].tag == "varequal",
                        "Nicht unterstuetzte Nichtauswahl-Bedingung.")
                eq = condition[0]
            else:
                require(condition.tag == "varequal",
                        "Nicht unterstuetzte Bewertungsbedingung.")
                eq = condition
            require(eq.get("respident") == response[0].get("ident"), "Bewertung verweist auf unbekannte Antwortgruppe.")
            require(len(sets) == 1 and sets[0].get("action") == "Add", "Nicht unterstuetzte Punkteberechnung.")
            require(sets[0].get("varname", "SCORE") == "SCORE", "Unbekannte Bewertungsvariable.")
            key = (eq.text or "").strip()
            destination = unselected_scores if unselected else scores
            require(key not in destination,
                    "Mehrere Bewertungsregeln pro Antwort und Auswahlzustand.")
            score = Decimal((sets[0].text or "").strip())
            require(score.is_finite() and len(score.as_tuple().digits) <= 30
                    and abs(score.as_tuple().exponent) <= 30,
                    "Ungueltige Punktzahl oder zu viele Stellen.")
            if unselected:
                require(score == 0,
                        "Punkte fuer Nichtauswahl werden noch nicht unterstuetzt.")
            destination[key] = score
        feedback_by_answer, result_texts = read_answer_feedback(
            item, processing, title, result_rules)
        answers = []
        for label in labels:
            key = label.get("ident")
            require(key is not None and key in scores, "Antwort ohne Bewertungsregel.")
            texts = label.findall("./material/mattext")
            require(len(texts) == 1, "Unbekannte Antwortstruktur.")
            require(all(k.tag in {"mattext", "matimage"} for k in label.find("material")),
                    "Unbekannte Antwortstruktur.")
            answer = Answer(key, plain(texts[0]), scores[key], feedback_by_answer.get(key, ""))
            images = label.findall("./material/matimage")
            require(len(images) <= 1, f"{title}: Hoechstens ein Bild pro Antwort.")
            if images:
                image = read_embedded_image(images[0], title, media)
                answer.files = [image]
                answer.html = ("<p>" + image_tag(image)
                               + html.escape(answer.text, quote=False).replace("\n", "<br>") + "</p>")
            answers.append(answer)
        require(len({a.ident for a in answers}) == len(answers), "Doppelte Antwortkennung.")
        require(set(scores) == {a.ident for a in answers}, "Bewertung fuer unbekannte Antwort.")
        if not single:
            require(set(unselected_scores) == {a.ident for a in answers},
                    "Fuer jede MC-Antwort wird eine Nichtauswahl-Regel erwartet.")
        total = max_points(answers, single)
        require(total > 0, f"{title}: Mindestens eine positive Antwort erforderlich.")
        for answer in answers:
            answer_fraction(answer.score, total, title)
        if result_rules and not single:
            require(all(a.score != 0 for a in answers),
                    f"{title}: MC-Ergebnisfeedback mit Null-Punkte-Antwort "
                    "wird nicht unterstuetzt.")
            for ref, terms in result_rules.items():
                incomplete = RESULT_FEEDBACK[ref]
                expected = {
                    a.ident: (a.score > 0) != incomplete for a in answers
                }
                require(terms == expected,
                        f"{title}: MC-Ergebnisfeedback passt nicht zur Bewertung: {ref}.")
        if result_rules and single:
            full_credit = {a.ident for a in answers if a.score == total}
            require(len(full_credit) == 1
                    and all({key} == full_credit for key in result_rules.values()),
                    f"{title}: Ergebnisfeedback muss auf die einzige Antwort "
                    "mit voller Punktzahl verweisen.")
        question = Question(
            title, prompt, answers, render.get("shuffle") == "Yes", single,
            result_texts.get("response_allcorrect", ""),
            result_texts.get("response_onenotcorrect", ""),
        )
        page = page_media.get(item.get("ident"), {"before": [], "after": []})
        before = [media.add(*entry) for entry in page["before"]]
        after = [media.add(*entry) for entry in page["after"]]
        if before or after or prompt_html:
            body = prompt_html or ("<p>" + html.escape(prompt, quote=False).replace("\n", "<br>") + "</p>")
            question.text_html = ("".join(f"<p>{image_tag(f)}</p>" for f in before) + body
                                  + "".join(f"<p>{image_tag(f)}</p>" for f in after))
        question.files = before + after
        used = {f.name: f for f in question.files}
        for answer in answers:
            used.update({f.name: f for f in answer.files})
        for f in used.values():
            question.notes.append(f"Bild {f.name} uebernommen, Alternativtext fehlt (alt leer).")
        questions.append(question)
    require(len(questions) == len(items), "Interner Fehler: Fragen und Items passen nicht zusammen.")
    for item, question in zip(items, questions):
        fields = {f.findtext("fieldlabel"): f.findtext("fieldentry")
                  for f in item.findall("./itemmetadata/qtimetadata/qtimetadatafield")}
        question.origin = Origin("ilias", fields.get("QUESTIONTYPE") or "", item.get("ident") or "")
    return questions
