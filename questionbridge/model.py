"""Neutrale Fragemodelle (Dataclasses)."""

import html
from dataclasses import dataclass, field
from decimal import Decimal

# Herkunft einer Frage im Quellsystem (fuer Abgleich und Rueckrichtung).
@dataclass(frozen=True)
class Origin:
    system: str = ""
    qtype: str = ""
    ident: str = ""


@dataclass
class HasOrigin:
    origin: Origin = field(default_factory=Origin, kw_only=True, compare=False)


@dataclass
class Answer:
    ident: str
    text: str
    score: Decimal
    feedback: str = ""
    html: str = ""
    files: list = field(default_factory=list)


@dataclass
class Question(HasOrigin):
    title: str
    text: str
    answers: list
    shuffle: bool
    single: bool
    correct_feedback: str = ""
    incomplete_feedback: str = ""
    text_html: str = ""
    files: list = field(default_factory=list)
    notes: list = field(default_factory=list)


@dataclass
class NumericalQuestion(HasOrigin):
    title: str
    text: str
    score: Decimal
    target: Decimal
    tolerance: Decimal


@dataclass
class MatchingQuestion(HasOrigin):
    title: str
    text: str
    pairs: list
    points: Decimal
    shuffle: bool


@dataclass
class ClozeGap:
    kind: str
    weight: int = 0
    answers: tuple = ()
    correct: str = ""
    shuffle: bool = False
    case_sensitive: bool = False
    target: Decimal = Decimal(0)
    tolerance: Decimal = Decimal(0)


@dataclass
class ClozeQuestion(HasOrigin):
    title: str
    parts: list


@dataclass
class EssayQuestion(HasOrigin):
    title: str
    text: str
    points: Decimal


@dataclass
class KeywordQuestion(HasOrigin):
    title: str
    text: str
    points: Decimal
    mode: str
    terms: list
    case_sensitive: bool


@dataclass
class KprimQuestion(HasOrigin):
    title: str
    text: str
    statements: list
    points: Decimal
    shuffle: bool


@dataclass
class OrderingQuestion(HasOrigin):
    title: str
    text: str
    items: list
    points: Decimal


@dataclass
class UploadQuestion(HasOrigin):
    title: str
    text: str
    points: Decimal
    max_bytes: int
    extensions: tuple


@dataclass
class SubsetQuestion(ClozeQuestion):
    pass


@dataclass
class HorizontalOrderingQuestion(OrderingQuestion):
    pass


@dataclass
class FormulaVariable:
    name: str
    minimum: Decimal
    maximum: Decimal
    precision: int = 0


@dataclass
class FormulaResult:
    name: str
    formula: str
    points: Decimal
    tolerance: Decimal = Decimal(0)


@dataclass
class FormulaQuestion(HasOrigin):
    title: str
    text: str
    variables: list
    results: list
    points: Decimal


class ErrorTextQuestion(ClozeQuestion):
    pass
