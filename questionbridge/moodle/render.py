"""Moodle: Darstellungshilfen je Fragetyp."""

import html
from questionbridge.common import answer_fraction

def cloze_markup(question):
    out = []
    for part in question.parts:
        if isinstance(part, str):
            out.append(part)
            continue
        if part.kind == "text":
            tag = "SHORTANSWER_C" if part.case_sensitive else "SHORTANSWER"
            body = "~".join("=" + answer for answer in part.answers)
        elif part.kind == "choice":
            tag = "MULTICHOICE_S" if part.shuffle else "MULTICHOICE"
            body = "~".join(("=" if option == part.correct else "") + option
                            for option in part.answers)
        else:
            tag = "NUMERICAL"
            body = f"={format(part.target, 'f')}:{format(part.tolerance, 'f')}"
        out.append("{%d:%s:%s}" % (part.weight, tag, body))
    return "".join(out)


def cloze_points(question):
    return sum(part.weight for part in question.parts if not isinstance(part, str))


def keyword_answers(question):
    texts = [text for text, _ in question.terms]
    if question.mode == "one":
        return [(f"*{text}*", "100") for text in texts]
    first, second = texts
    both = [(f"*{first}*{second}*", "100"), (f"*{second}*{first}*", "100")]
    if question.mode == "all":
        return both
    total = sum(value for _, value in question.terms)
    return both + [(f"*{text}*", answer_fraction(value, total, question.title))
                   for text, value in question.terms]


def kprim_html(text):
    return "<p>" + html.escape(text, quote=False).replace("\n", "<br>") + "</p>"


def ordering_html(text):
    return "<p>" + html.escape(text, quote=False).replace("\n", "<br>") + "</p>"
