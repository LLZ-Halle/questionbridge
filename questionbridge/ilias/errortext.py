"""ILIAS-QTI: Fehlertext."""

import html
import re
from decimal import Decimal, InvalidOperation
from questionbridge.common import plain, require
from questionbridge.ilias.cloze import cloze_value
from questionbridge.model import ClozeGap, ErrorTextQuestion

def php_unserialize(text, title):
    data = text.encode("utf-8")
    error = f"{title}: Fehlertext-Daten koennen nicht gelesen werden."
    pos = 0

    def read_until(char):
        nonlocal pos
        end = data.index(char, pos)
        chunk = data[pos:end]
        pos = end + 1
        return chunk.decode("ascii")

    def parse(depth):
        nonlocal pos
        require(depth <= 4, error)
        kind = chr(data[pos])
        if kind == "N":
            require(data[pos:pos + 2] == b"N;", error)
            pos += 2
            return None
        require(kind in "ibdsa" and data[pos + 1:pos + 2] == b":", error)
        pos += 2
        if kind in "ibd":
            raw = read_until(b";")
            if kind == "i":
                return int(raw)
            if kind == "b":
                return raw == "1"
            return Decimal(raw)
        if kind == "s":
            length = int(read_until(b":"))
            require(0 <= length <= 100_000 and data[pos:pos + 1] == b'"', error)
            pos += 1
            value = data[pos:pos + length]
            pos += length
            require(data[pos:pos + 2] == b'";', error)
            pos += 2
            return value.decode("utf-8")
        count = int(read_until(b":"))
        require(0 <= count <= 5000 and data[pos:pos + 1] == b"{", error)
        pos += 1
        result = {}
        for _ in range(count):
            key = parse(depth + 1)
            require(isinstance(key, (int, str)) and key not in result, error)
            result[key] = parse(depth + 1)
        require(data[pos:pos + 1] == b"}", error)
        pos += 1
        return result

    try:
        value = parse(0)
    except (IndexError, ValueError, InvalidOperation, UnicodeDecodeError):
        raise ValueError(error)
    require(pos == len(data), error)
    return value


def read_errortext_question(item, title, meta):
    error = f"{title}: Nicht unterstuetzte Fehlertext-Struktur."
    require(re.fullmatch(r"-?[0-9]{1,3}(\.[0-9]{1,3})?", meta.get("points_wrong") or ""), error)
    require((meta.get("textsize") or "100").strip() == "100",
            f"{title}: Abweichende Schriftgroesse wird nicht unterstuetzt.")
    require(item.find("resprocessing") is None, error)
    require(not any((t.text or "").strip() for e in item.findall("itemfeedback") for t in e.iter("mattext")),
            f"{title}: Feedback bei Fehlertext wird noch nicht unterstuetzt.")
    presentation = item.find("presentation")
    require(presentation is not None and len(presentation) == 1, error)
    flow = presentation.find("flow")
    require(flow is not None and len(flow) == 1 and flow[0].tag == "material", error)
    nodes = flow[0].findall("mattext")
    require(len(flow[0]) == 1 and len(nodes) == 1 and len(nodes[0]) == 0, error)
    raw_prompt = (nodes[0].text or "").strip()
    if nodes[0].get("texttype") == "text/xhtml":
        found = re.fullmatch(r"<p>([^<>&]*)</p>", raw_prompt)
        require(found, f"{title}: Nur ein einfacher Absatz als Fragetext wird bei Fehlertext unterstuetzt.")
        raw_prompt = found.group(1).strip()
    else:
        require(nodes[0].get("texttype", "text/plain") == "text/plain", error)
    require(raw_prompt, error)

    parsed = php_unserialize(meta.get("parsederrortext") or "", title)
    errordata = php_unserialize(meta.get("errordata") or "", title)
    require(isinstance(parsed, dict) and list(parsed) == [0] and isinstance(parsed[0], dict), error)
    words = parsed[0]
    require(words and list(words) == list(range(len(words))) and len(words) <= 500, error)
    require(all(isinstance(w, dict) and isinstance(w.get("text"), str) and w["text"].strip()
                and not (set(w["text"]) & set("{}")) and len(w["text"].split()) == 1
                for w in words.values()), error)
    require(isinstance(errordata, dict) and errordata and list(errordata) == list(range(len(errordata))), error)

    plain = re.sub(r"\(\(|\)\)|#", "", meta.get("errortext") or "")
    require(" ".join(plain.split()) == " ".join(w["text"] for w in words.values()),
            f"{title}: Fehlertext und Wortliste passen nicht zusammen.")

    entries = {}
    for entry in errordata.values():
        require(isinstance(entry, dict) and list(entry) == [0, 1, 2, 3]
                and isinstance(entry[0], str) and isinstance(entry[1], str)
                and isinstance(entry[2], Decimal) and isinstance(entry[3], int), error)
        correct, wrong, points, position = entry[0], entry[1], entry[2], entry[3]
        require(position in words and position not in entries, error)
        require(points.is_finite() and points == points.to_integral_value() and 0 < points < 1000,
                f"{title}: Punkte pro Fehler muessen ganzzahlig und positiv sein.")
        entries[position] = (cloze_value(correct, title), wrong, int(points))

    parts, current, index, used = [html.escape(raw_prompt, quote=False).replace("\n", "<br>") + "<br><br>"], "", 0, set()
    while index < len(words):
        word = words[index]
        kind = word.get("error_type")
        if index in entries:
            correct, wrong, weight = entries[index]
            if kind == "word":
                require(word["text"] == wrong == word.get("text_wrong") and word.get("text_correct") == correct, error)
                end = index
            else:
                require(kind == "passage_start" and word.get("text_wrong") == wrong
                        and word.get("text_correct") == correct, error)
                end = index + 1
                while end < len(words) and words[end].get("error_type") != "passage_end":
                    require(end not in entries and words[end].get("error_type") == "none", error)
                    end += 1
                require(end < len(words), error)
                require(" ".join(words[k]["text"] for k in range(index, end + 1)) == wrong, error)
            used.add(index)
            current += (" " if current.strip() else "") + "[" + html.escape(wrong, quote=False) + "] \u2192 "
            parts.append(current)
            parts.append(ClozeGap("text", weight=weight, answers=(correct,), case_sensitive=True))
            current = " "
            index = end + 1
            continue
        require(kind == "none", error)
        current += (" " if current.strip() else "") + html.escape(word["text"], quote=False)
        index += 1
    require(used == set(entries), error)
    parts.append(current)
    return ErrorTextQuestion(title, parts)
