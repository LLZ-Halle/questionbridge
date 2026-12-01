"""Gemeinsame Hilfen: Pruefungen, Text, Punkte, Bewertungsstufen."""

from decimal import Decimal
from fractions import Fraction

def require(ok, message):
    if not ok:
        raise ValueError(message)


def plain(node):
    require(node is not None, "Text fehlt.")
    require(node.get("texttype", "text/plain") == "text/plain", "Nur einfacher Text wird unterstuetzt.")
    require(len(node) == 0, "Verschachtelte Textinhalte werden nicht unterstuetzt.")
    return node.text or ""


GRADE_TEXT = "0 5 10 12.5 20 25 30 40 50 60 70 75 80 90 100".split()
GRADE_XML = {Fraction(t): t for t in GRADE_TEXT}
GRADE_XML.update({-Fraction(t): "-" + t for t in GRADE_TEXT if t != "0"})


def max_points(answers, single):
    positive = [a.score for a in answers if a.score > 0]
    if not positive:
        return Decimal(0)
    if single:
        return max(positive)
    # Sum decimal input exactly, independently of the decimal context.
    parts = [p.as_tuple() for p in positive]
    scale = min(p.exponent for p in parts)
    units = sum(int(''.join(map(str, p.digits))) * 10 ** (p.exponent - scale)
                for p in parts)
    return Decimal((0, tuple(map(int, str(units))), scale))


def answer_fraction(score, total, title):
    weight = 100 * Fraction(score) / Fraction(total)
    require(weight in GRADE_XML,
            f"{title}: Antwortgewicht {weight}% wird nicht exakt unterstuetzt.")
    return GRADE_XML[weight]
