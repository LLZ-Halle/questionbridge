"""Neutrale Fragemodelle (Dataclasses)."""

import html
from dataclasses import dataclass, field
from decimal import Decimal

@dataclass
class Answer:
    ident: str
    text: str
    score: Decimal
    feedback: str = ""
    html: str = ""
    files: list = field(default_factory=list)


@dataclass
class Question:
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
class NumericalQuestion:
    title: str
    text: str
    score: Decimal
    target: Decimal
    tolerance: Decimal


@dataclass
class MatchingQuestion:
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
class ClozeQuestion:
    title: str
    parts: list


@dataclass
class EssayQuestion:
    title: str
    text: str
    points: Decimal


@dataclass
class KeywordQuestion:
    title: str
    text: str
    points: Decimal
    mode: str
    terms: list
    case_sensitive: bool


@dataclass
class KprimQuestion:
    title: str
    text: str
    statements: list
    points: Decimal
    shuffle: bool


@dataclass
class OrderingQuestion:
    title: str
    text: str
    items: list
    points: Decimal


@dataclass
class UploadQuestion:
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


class ErrorTextQuestion(ClozeQuestion):
    pass
