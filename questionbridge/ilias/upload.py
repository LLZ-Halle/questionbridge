"""ILIAS-QTI: Datei-Upload."""

import re
from decimal import Decimal
from questionbridge.common import plain, require
from questionbridge.model import UploadQuestion

UPLOAD_MB = 1048576


def read_upload_question(item, title, meta):
    error = f"{title}: Nicht unterstuetzte Datei-hochladen-Struktur."
    presentation = item.find("presentation")
    require(presentation is not None and len(presentation) == 1, error)
    flow = presentation.find("flow")
    require(flow is not None and [c.tag for c in flow] == ["material"], error)
    nodes = flow[0].findall("mattext")
    require(len(flow[0]) == 1 and len(nodes) == 1, error)
    prompt = plain(nodes[0])
    require(item.find("resprocessing") is None, error)
    require(not any((t.text or "").strip()
                    for e in item.findall("itemfeedback") for t in e.iter("mattext")),
            f"{title}: Feedback bei Datei hochladen wird noch nicht unterstuetzt.")

    raw = (meta.get("points") or "").strip()
    require(re.fullmatch(r"[0-9]{1,6}(?:[.][0-9]{1,3})?", raw) and Decimal(raw) > 0,
            f"{title}: Ungueltige Punktzahl bei Datei hochladen.")
    size = (meta.get("maxsize") or "").strip()
    if size:
        require(re.fullmatch(r"[0-9]{1,10}", size) and 0 < int(size) <= 1024 * UPLOAD_MB
                and int(size) % UPLOAD_MB == 0,
                f"{title}: Maximale Dateigroesse {size!r} wird nicht unterstuetzt "
                "(nur ganze MB bis 1024).")
    exts = []
    text = (meta.get("allowedextensions") or "").strip()
    for part in (text.split(",") if text else []):
        ext = part.strip().lower()
        require(re.fullmatch(r"[a-z0-9]{1,10}", ext) and ext not in exts,
                f"{title}: Dateiendung {part.strip()!r} wird nicht unterstuetzt.")
        exts.append(ext)
    require(len(exts) <= 20, f"{title}: Zu viele Dateiendungen.")
    return UploadQuestion(title, prompt, Decimal(raw), int(size or 0), tuple(exts))
