"""Moodle: XML schreiben."""

import base64
import xml.etree.ElementTree as ET
from dataclasses import field
from questionbridge.common import answer_fraction, max_points
import html
from questionbridge.model import FormulaQuestion, ClozeQuestion, EssayQuestion, HorizontalOrderingQuestion, KeywordQuestion, KprimQuestion, MatchingQuestion, NumericalQuestion, OrderingQuestion, UploadQuestion
from questionbridge.moodle.render import cloze_markup, cloze_points, keyword_answers, kprim_html, ordering_html

def add_media_file(parent, file):
    element = ET.SubElement(parent, "file", name=file.name, path="/", encoding="base64")
    element.text = base64.b64encode(file.data).decode("ascii")


def formula_xml(quiz, question):
    q = ET.SubElement(quiz, "question", type="calculatedsimple")
    ET.SubElement(ET.SubElement(q, "name"), "text").text = question.title
    text = question.text
    for variable in question.variables:
        text = text.replace(variable.name, f"{{{{{variable.name[1:]}}}}}")
    for result in question.results:
        text = text.replace(result.name, f"{{{{{result.name[1:]}}}}}")
    body = ET.SubElement(q, "questiontext", format="html")
    ET.SubElement(body, "text").text = f"<p>{html.escape(text, quote=False)}</p>"
    ET.SubElement(q, "defaultgrade").text = format(question.points, "f")
    ET.SubElement(q, "penalty").text = "0"
    for result in question.results:
        formula = result.formula
        for variable in question.variables:
            formula = formula.replace(variable.name, f"{{{{{variable.name[1:]}}}}}")
        answer = ET.SubElement(q, "answer", fraction=answer_fraction(result.points, question.points, question.title))
        ET.SubElement(answer, "text").text = formula
        ET.SubElement(answer, "feedback").text = ""
    return q


def write_moodle(questions, path):
    quiz = ET.Element("quiz")
    for src in questions:
        if isinstance(src, FormulaQuestion):
            formula_xml(quiz, src)
            continue
        if isinstance(src, NumericalQuestion):
            q = ET.SubElement(quiz, "question", type="numerical")
            ET.SubElement(ET.SubElement(q, "name"), "text").text = src.title
            body = ET.SubElement(q, "questiontext", format="plain_text")
            ET.SubElement(body, "text").text = src.text
            ET.SubElement(q, "defaultgrade").text = format(src.score, "f")
            ET.SubElement(q, "penalty").text = "0"
            answer = ET.SubElement(q, "answer", fraction="100")
            ET.SubElement(answer, "text").text = format(src.target, "f")
            ET.SubElement(answer, "tolerance").text = format(src.tolerance, "f")
            continue
        if isinstance(src, KeywordQuestion):
            q = ET.SubElement(quiz, "question", type="shortanswer")
            ET.SubElement(ET.SubElement(q, "name"), "text").text = src.title
            body = ET.SubElement(q, "questiontext", format="plain_text")
            ET.SubElement(body, "text").text = src.text
            ET.SubElement(q, "defaultgrade").text = format(src.points, "f")
            ET.SubElement(q, "penalty").text = "0"
            ET.SubElement(q, "usecase").text = "1" if src.case_sensitive else "0"
            for text, fraction in keyword_answers(src):
                answer = ET.SubElement(q, "answer", fraction=fraction, format="plain_text")
                ET.SubElement(answer, "text").text = text
            continue
        if isinstance(src, EssayQuestion):
            q = ET.SubElement(quiz, "question", type="essay")
            ET.SubElement(ET.SubElement(q, "name"), "text").text = src.title
            body = ET.SubElement(q, "questiontext", format="plain_text")
            ET.SubElement(body, "text").text = src.text
            ET.SubElement(q, "defaultgrade").text = format(src.points, "f")
            ET.SubElement(q, "penalty").text = "0"
            ET.SubElement(q, "responseformat").text = "plain"
            ET.SubElement(q, "responserequired").text = "1"
            ET.SubElement(q, "responsefieldlines").text = "15"
            ET.SubElement(q, "attachments").text = "0"
            ET.SubElement(q, "attachmentsrequired").text = "0"
            continue
        if isinstance(src, ClozeQuestion):
            q = ET.SubElement(quiz, "question", type="cloze")
            ET.SubElement(ET.SubElement(q, "name"), "text").text = src.title
            body = ET.SubElement(q, "questiontext", format="html")
            ET.SubElement(body, "text").text = cloze_markup(src)
            ET.SubElement(q, "defaultgrade").text = str(cloze_points(src))
            ET.SubElement(q, "penalty").text = "0"
            continue
        if isinstance(src, MatchingQuestion):
            q = ET.SubElement(quiz, "question", type="matching")
            ET.SubElement(ET.SubElement(q, "name"), "text").text = src.title
            body = ET.SubElement(q, "questiontext", format="plain_text")
            ET.SubElement(body, "text").text = src.text
            ET.SubElement(q, "defaultgrade").text = format(src.points * len(src.pairs), "f")
            ET.SubElement(q, "penalty").text = "0"
            ET.SubElement(q, "shuffleanswers").text = "1" if src.shuffle else "0"
            for definition, term in src.pairs:
                sub = ET.SubElement(q, "subquestion", format="plain_text")
                ET.SubElement(sub, "text").text = definition
                ET.SubElement(ET.SubElement(sub, "answer"), "text").text = term
            continue
        if isinstance(src, KprimQuestion):
            q = ET.SubElement(quiz, "question", type="kprime")
            ET.SubElement(ET.SubElement(q, "name"), "text").text = src.title
            body = ET.SubElement(q, "questiontext", format="html")
            ET.SubElement(body, "text").text = kprim_html(src.text)
            general = ET.SubElement(q, "generalfeedback", format="html")
            ET.SubElement(general, "text").text = ""
            ET.SubElement(q, "defaultgrade").text = format(src.points, "f")
            ET.SubElement(q, "penalty").text = "0"
            ET.SubElement(q, "hidden").text = "0"
            ET.SubElement(ET.SubElement(q, "scoringmethod"), "text").text = "kprimeonezero"
            ET.SubElement(q, "shuffleanswers").text = "true" if src.shuffle else "false"
            ET.SubElement(q, "numberofrows").text = str(len(src.statements))
            ET.SubElement(q, "numberofcolumns").text = "2"
            for number, (text, _) in enumerate(src.statements, 1):
                row = ET.SubElement(q, "row", number=str(number))
                option = ET.SubElement(row, "optiontext", format="html")
                ET.SubElement(option, "text").text = kprim_html(text)
                feedback = ET.SubElement(row, "feedbacktext", format="html")
                ET.SubElement(feedback, "text").text = ""
            for number, label in enumerate(("Richtig", "Falsch"), 1):
                column = ET.SubElement(q, "column", number=str(number))
                response = ET.SubElement(column, "responsetext", format="moodle_auto_format")
                ET.SubElement(response, "text").text = label
            for number, (_, right) in enumerate(src.statements, 1):
                for column, value in ((1, right), (2, not right)):
                    weight = ET.SubElement(q, "weight", rownumber=str(number),
                                           columnnumber=str(column))
                    ET.SubElement(weight, "value").text = "1.000" if value else "0.000"
            continue
        if isinstance(src, UploadQuestion):
            q = ET.SubElement(quiz, "question", type="essay")
            ET.SubElement(ET.SubElement(q, "name"), "text").text = src.title
            body = ET.SubElement(q, "questiontext", format="plain_text")
            ET.SubElement(body, "text").text = src.text
            ET.SubElement(q, "defaultgrade").text = format(src.points, "f")
            ET.SubElement(q, "penalty").text = "0"
            ET.SubElement(q, "responseformat").text = "noinline"
            ET.SubElement(q, "responserequired").text = "1"
            ET.SubElement(q, "responsefieldlines").text = "10"
            ET.SubElement(q, "attachments").text = "2"
            ET.SubElement(q, "attachmentsrequired").text = "1"
            ET.SubElement(q, "maxbytes").text = str(src.max_bytes)
            ET.SubElement(q, "filetypeslist").text = ",".join("." + e for e in src.extensions)
            continue
        if isinstance(src, OrderingQuestion):
            q = ET.SubElement(quiz, "question", type="ordering")
            ET.SubElement(ET.SubElement(q, "name"), "text").text = src.title
            body = ET.SubElement(q, "questiontext", format="html")
            ET.SubElement(body, "text").text = ordering_html(src.text)
            general = ET.SubElement(q, "generalfeedback", format="html")
            ET.SubElement(general, "text").text = ""
            ET.SubElement(q, "defaultgrade").text = format(src.points, "f")
            ET.SubElement(q, "penalty").text = "0"
            ET.SubElement(q, "hidden").text = "0"
            ET.SubElement(q, "layouttype").text = (
                "HORIZONTAL" if isinstance(src, HorizontalOrderingQuestion) else "VERTICAL")
            ET.SubElement(q, "selecttype").text = "ALL"
            ET.SubElement(q, "selectcount").text = "2"
            ET.SubElement(q, "gradingtype").text = "ALL_OR_NOTHING"
            ET.SubElement(q, "showgrading").text = "SHOW"
            ET.SubElement(q, "numberingstyle").text = "none"
            for tag in ("correctfeedback", "partiallycorrectfeedback", "incorrectfeedback"):
                field = ET.SubElement(q, tag, format="html")
                ET.SubElement(field, "text").text = ""
            ET.SubElement(q, "shownumcorrect").text = "1"
            for number, text in enumerate(src.items, 1):
                answer = ET.SubElement(q, "answer", fraction=str(number), format="moodle_auto_format")
                ET.SubElement(answer, "text").text = text
            continue
        q = ET.SubElement(quiz, "question", type="multichoice")
        ET.SubElement(ET.SubElement(q, "name"), "text").text = src.title
        qtext = ET.SubElement(q, "questiontext", format="html" if src.text_html else "plain_text")
        ET.SubElement(qtext, "text").text = src.text_html or src.text
        for f in src.files:
            add_media_file(qtext, f)
        total = max_points(src.answers, src.single)
        ET.SubElement(q, "defaultgrade").text = format(total, "f")
        ET.SubElement(q, "penalty").text = "0"
        ET.SubElement(q, "single").text = "true" if src.single else "false"
        ET.SubElement(q, "shuffleanswers").text = "1" if src.shuffle else "0"
        ET.SubElement(q, "answernumbering").text = "abc"
        for tag, text in (
            ("correctfeedback", src.correct_feedback),
            ("partiallycorrectfeedback", src.incomplete_feedback),
            ("incorrectfeedback", src.incomplete_feedback),
        ):
            if text:
                field = ET.SubElement(q, tag, format="plain_text")
                ET.SubElement(field, "text").text = text
        for answer in src.answers:
            fraction = answer_fraction(answer.score, total, src.title)
            a = ET.SubElement(q, "answer", fraction=fraction, format="html" if answer.html else "plain_text")
            ET.SubElement(a, "text").text = answer.html or answer.text
            for f in answer.files:
                add_media_file(a, f)
            if answer.feedback:
                feedback = ET.SubElement(a, "feedback", format="plain_text")
                ET.SubElement(feedback, "text").text = answer.feedback
    ET.indent(quiz, space="  ")
    ET.ElementTree(quiz).write(path, encoding="utf-8", xml_declaration=True)
