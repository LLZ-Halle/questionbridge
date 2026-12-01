"""ILIAS-QTI: Lueckentext."""

import html
import re
from decimal import Decimal
from questionbridge.common import plain, require
from questionbridge.model import ClozeGap, ClozeQuestion

CLOZE_FORBIDDEN = set('{}~#\\/"%<>&')


def cloze_value(value, title):
    require(value and not (set(value) & CLOZE_FORBIDDEN),
            f"{title}: Sonderzeichen oder leerer Wert in einer Luecke "
            "werden nicht unterstuetzt.")
    return value


def read_cloze_question(item, title, meta):
    error = f"{title}: Nicht unterstuetzte Lueckentext-Struktur."
    rating = meta.get("textgaprating")
    require(rating in {"ci", "cs"},
            f"{title}: Textluecken-Bewertung {rating!r} wird nicht unterstuetzt.")
    require((meta.get("combinations") or "") in {"", "W10="}
            and not (meta.get("identicalScoring") or "").strip("0"),
            f"{title}: Kombinationen oder identische Bewertung werden nicht unterstuetzt.")

    def dec(text):
        text = (text or "").strip()
        require(re.fullmatch(r"[+-]?[0-9]{1,9}(?:[.][0-9]{1,6})?", text),
                f"{title}: Nicht unterstuetzter Dezimalwert: {text!r}.")
        return Decimal(text)

    presentation = item.find("presentation")
    require(presentation is not None and len(presentation) == 1, error)
    flow = presentation.find("flow")
    require(flow is not None and len(flow) >= 2 and flow[0].tag == "material", error)

    parts, gaps, bounds = [], {}, {}
    for index, child in enumerate(flow):
        if child.tag == "material":
            nodes = child.findall("mattext")
            require(len(child) == 1 and len(nodes) == 1, error)
            text = plain(nodes[0])
            require("{" not in text and "}" not in text,
                    f"{title}: Geschweifte Klammern im Text werden nicht unterstuetzt.")
            parts.append(html.escape(text, quote=False).replace("\n", "<br>")
                         + ("<br>" if index == 0 else ""))
            continue
        ident = child.get("ident")
        require(child.tag in {"response_str", "response_num"} and ident
                and ident not in gaps and len(child) == 1
                and child.get("rcardinality") == "Single", error)
        render = child[0]
        if child.tag == "response_str" and render.tag == "render_fib":
            require(len(render) == 0 and render.get("fibtype", "String") == "String", error)
            gap = ClozeGap("text", case_sensitive=(rating == "cs"))
        elif child.tag == "response_str" and render.tag == "render_choice":
            labels = render.findall("response_label")
            require(len(labels) >= 2 and len(labels) == len(render)
                    and render.get("shuffle", "No") in {"Yes", "No"}, error)
            options = []
            for label in labels:
                nodes = label.findall("./material/mattext")
                require(len(nodes) == 1 and len(label) == 1, error)
                options.append(cloze_value(plain(nodes[0]), title))
            require(len(set(options)) == len(options), f"{title}: Doppelte Auswahloption.")
            gap = ClozeGap("choice", answers=tuple(options),
                           shuffle=render.get("shuffle") == "Yes")
        elif (child.tag == "response_num" and render.tag == "render_fib"
              and render.get("fibtype") == "Decimal" and len(render) == 0):
            gap = ClozeGap("numeric")
            bounds[ident] = (dec(render.get("minnumber")), dec(render.get("maxnumber")))
        else:
            require(False, error)
        gaps[ident] = gap
        parts.append(gap)
    require(gaps, f"{title}: Keine Luecken gefunden.")

    blocks = item.findall("resprocessing")
    require(len(blocks) == 1
            and all(c.tag in {"outcomes", "respcondition"} for c in blocks[0]), error)
    rules = {}
    for rule in blocks[0].findall("respcondition"):
        tags = [c.tag for c in rule]
        require(rule.get("continue", "Yes") == "Yes"
                and tags in (["conditionvar", "setvar"],
                             ["conditionvar", "setvar", "displayfeedback"]), error)
        condition, scoring = rule[0], rule[1]
        require(len(condition) == 1 and condition[0].tag == "varequal"
                and set(condition[0].attrib) == {"respident"}
                and condition[0].get("respident") in gaps, error)
        require(scoring.get("action") == "Add"
                and scoring.get("varname", "SCORE") == "SCORE"
                and set(scoring.attrib) <= {"action", "varname"}, error)
        score = Decimal((scoring.text or "").strip())
        require(score.is_finite() and score == score.to_integral_value()
                and 0 <= score <= 1000,
                f"{title}: Punkte pro Luecke muessen ganzzahlig sein.")
        rules.setdefault(condition[0].get("respident"), []).append(
            ((condition[0].text or "").strip(), int(score)))
    for entry in item.findall("itemfeedback"):
        require(not any((t.text or "").strip() for t in entry.iter("mattext")),
                f"{title}: Feedback bei Lueckentext wird noch nicht unterstuetzt.")

    for ident, gap in gaps.items():
        entries = rules.get(ident, [])
        require(entries, f"{title}: Luecke {ident} ohne Bewertungsregel.")
        if gap.kind == "text":
            scores = {score for _, score in entries}
            texts = [cloze_value(text, title) for text, _ in entries]
            score = next(iter(scores))
            require(len(scores) == 1 and score > 0,
                    f"{title}: Textluecke {ident}: ungleiche oder fehlende Punkte "
                    "werden nicht unterstuetzt.")
            require(len(set(texts)) == len(texts), f"{title}: Doppelte Loesung in {ident}.")
            gap.answers, gap.weight = tuple(texts), score
        elif gap.kind == "choice":
            by_text = dict(entries)
            require(len(by_text) == len(entries) and set(by_text) == set(gap.answers), error)
            positive = [text for text, score in by_text.items() if score > 0]
            require(len(positive) == 1,
                    f"{title}: Auswahlluecke {ident} braucht genau eine richtige Antwort.")
            gap.correct, gap.weight = positive[0], by_text[positive[0]]
        else:
            require(len(entries) == 1, error)
            text, score = entries[0]
            target = dec(text)
            lower, upper = bounds[ident]
            require(score > 0 and lower <= target <= upper
                    and target - lower == upper - target,
                    f"{title}: Numerische Luecke {ident} braucht positive Punkte und "
                    "einen symmetrischen Bereich um den Sollwert.")
            gap.target, gap.tolerance, gap.weight = target, upper - target, score
    return ClozeQuestion(title, parts)
