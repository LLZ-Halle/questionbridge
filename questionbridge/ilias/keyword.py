"""ILIAS-QTI: Stichwortfragen."""

import base64
import copy
import re
from decimal import Decimal
from questionbridge.common import require
from questionbridge.ilias.essay import read_essay_question
from questionbridge.model import KeywordQuestion

TERM_PATTERN = re.compile(
    r'i:(\d+);O:\d+:"ASS_AnswerMultipleResponseImage":6:\{'
    r's:\d+:"\x00\*\x00answertext";s:(\d+):"(.*?)";'
    r's:\d+:"\x00\*\x00points";s:\d+:"([0-9]{1,6})";'
    r's:\d+:"\x00\*\x00order";i:\d+;'
    r's:\d+:"\x00\*\x00id";i:-?\d+;'
    r's:\d+:"points_unchecked";N;'
    r's:\d+:"image";N;\}', re.S)


def read_terms(encoded, title):
    error = f"{title}: Stichwortbewertung kann nicht gelesen werden."
    try:
        raw = base64.b64decode(encoded, validate=True).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        raise ValueError(error)
    head = re.match(r"a:(\d+):\{", raw)
    require(head is not None and int(head.group(1)) <= 50, error)
    position, terms = head.end(), []
    for index in range(int(head.group(1))):
        match = TERM_PATTERN.match(raw, position)
        require(match is not None and int(match.group(1)) == index, error)
        text = match.group(3)
        require(len(text.encode("utf-8")) == int(match.group(2)), error)
        terms.append((text, Decimal(match.group(4))))
        position = match.end()
    require(raw[position:] == "}", error)
    return terms


def terms_overlap(a, b):
    if a in b or b in a:
        return True
    return any(a.endswith(b[:k]) or b.endswith(a[:k])
               for k in range(1, min(len(a), len(b)) + 1))


def read_keyword_question(item, title, meta):
    terms = read_terms(meta.get("termscoring") or "", title)
    require(terms, f"{title}: Stichwortbewertung ohne Begriffe wird nicht unterstuetzt.")
    mode = meta.get("termrelation")
    require(mode in {"one", "all", "any"} and meta.get("specificfeedback") == mode,
            f"{title}: Stichwortmodus {mode!r} wird nicht unterstuetzt.")
    rating = meta.get("textrating")
    require(rating in {"ci", "cs"},
            f"{title}: Textvergleich {rating!r} wird nicht unterstuetzt.")

    clone = copy.deepcopy(item)
    for entry in clone.findall("itemfeedback"):
        require(not any((t.text or "").strip() for t in entry.iter("mattext")),
                f"{title}: Feedback bei Freitext wird noch nicht unterstuetzt.")
        clone.remove(entry)
    essay = read_essay_question(clone, title, dict(
        meta, termrelation="non", termscoring="YTowOnt9", specificfeedback="non"))

    texts = [text for text, _ in terms]
    for text in texts:
        require(text and text == text.strip() and not (set(text) & set("*\\\r\n")),
                f"{title}: Sonderzeichen in Begriffen werden nicht unterstuetzt.")
    folded = [text.lower() for text in texts]
    require(len(set(folded)) == len(folded), f"{title}: Doppelte Begriffe.")
    points = [value for _, value in terms]
    unsupported = f"{title}: Punkte pro Begriff werden in diesem Modus nicht unterstuetzt."
    if mode == "one":
        require(len(terms) <= 20 and not any(points), unsupported)
    else:
        require(len(terms) == 2,
                f"{title}: In diesem Modus werden genau zwei Begriffe unterstuetzt.")
        require(not terms_overlap(*folded),
                f"{title}: Sich ueberlappende Begriffe werden nicht unterstuetzt.")
        if mode == "all":
            require(not any(points), unsupported)
        else:
            require(all(value > 0 for value in points) and sum(points) == essay.points,
                    f"{title}: Begriffspunkte muessen sich zur Maximalpunktzahl addieren.")
    return KeywordQuestion(title, essay.text, essay.points, mode, terms, rating == "cs")
