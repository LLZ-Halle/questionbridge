"""Bilder, Medien und HTML-Bereinigung."""

import base64
import binascii
import html
import re
import struct
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from questionbridge.common import require

MEDIA_TAGS = {"matimage", "mataudio", "matvideo", "matref"}
IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/gif": ".gif"}
IMAGE_SUFFIXES = {"image/jpeg": (".jpg", ".jpeg"), "image/png": (".png",), "image/gif": (".gif",)}
MAX_IMAGE = 5 * 1024 * 1024
MAX_QPL = 1024 * 1024


@dataclass
class MediaFile:
    name: str
    data: bytes
    mime: str
    width: int = 0
    height: int = 0


def image_size(data, mime):
    try:
        if mime == "image/png":
            return struct.unpack(">II", data[16:24])
        if mime == "image/gif":
            return struct.unpack("<HH", data[6:10])
        pos = 2
        while pos + 4 <= len(data):
            if data[pos] != 0xFF:
                pos += 1
                continue
            marker = data[pos + 1]
            if marker == 0xFF:
                pos += 1
                continue
            if marker in (0x01, 0xD8) or 0xD0 <= marker <= 0xD7:
                pos += 2
                continue
            if marker in (0xD9, 0xDA):
                break
            length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
                return width, height
            pos += 2 + length
    except struct.error:
        pass
    return 0, 0


def check_image(data, mime, title):
    mime = {"image/jpg": "image/jpeg", "image/pjpeg": "image/jpeg"}.get(mime, mime)
    require(mime in IMAGE_TYPES,
            f"{title}: Bildtyp {mime or '(fehlt)'} wird nicht unterstuetzt (nur JPEG, PNG, GIF).")
    require(0 < len(data) <= MAX_IMAGE, f"{title}: Bild ist leer oder groesser als 5 MiB.")
    if data[:3] == b"\xff\xd8\xff":
        sniffed = "image/jpeg"
    elif data[:8] == b"\x89PNG\r\n\x1a\n":
        sniffed = "image/png"
    elif data[:6] in (b"GIF87a", b"GIF89a"):
        sniffed = "image/gif"
    else:
        sniffed = ""
    require(sniffed == mime, f"{title}: Bildinhalt passt nicht zum Typ {mime}.")
    width, height = image_size(data, mime)
    return mime, int(width), int(height)


class MediaSet:
    def __init__(self, title):
        self.title = title
        self.files = {}

    def add(self, label, data, mime):
        mime, width, height = check_image(data, mime, self.title)
        stem = Path(str(label).replace("\\", "/")).name
        stem = re.sub(r"[^A-Za-z0-9._-]", "_", stem)[:80].strip("._") or "bild"
        if not stem.lower().endswith(IMAGE_SUFFIXES[mime]):
            stem += IMAGE_TYPES[mime]
        name, number = stem, 1
        while name in self.files and self.files[name].data != data:
            number += 1
            base, _, suffix = stem.rpartition(".")
            name = f"{base}-{number}.{suffix}"
        if name not in self.files:
            self.files[name] = MediaFile(name, data, mime, width, height)
        return self.files[name]


def read_embedded_image(node, title, media):
    require(node.get("embedded") == "base64" and len(node) == 0,
            f"{title}: Nur eingebettete Bilder (base64) werden unterstuetzt.")
    encoded = "".join((node.text or "").split())
    require(len(encoded) <= MAX_IMAGE * 4 // 3 + 16, f"{title}: Bild ist groesser als 5 MiB.")
    try:
        data = base64.b64decode(encoded, validate=True)
    except binascii.Error:
        raise ValueError(f"{title}: Bilddaten sind kein gueltiges Base64.")
    mime = (node.get("imagtype") or node.get("imagetype") or "").strip().lower()
    return media.add(node.get("label") or "bild", data, mime)


def image_tag(file):
    size = f' width="{file.width}" height="{file.height}"' if file.width and file.height else ""
    return (f'<img class="img-fluid" src="@@PLUGINFILE@@/{html.escape(file.name, quote=True)}" '
            f'alt=""{size}>')


class SafeHtml(HTMLParser):
    ALLOWED = {"p", "strong", "b", "em", "i", "u", "sub", "sup"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.stack = [], []

    def handle_starttag(self, tag, attrs):
        require(not attrs and (tag == "br" or tag in self.ALLOWED),
                f"HTML-Element <{tag}> im Fragetext wird nicht unterstuetzt.")
        if tag == "br":
            self.out.append("<br>")
        else:
            self.stack.append(tag)
            self.out.append(f"<{tag}>")

    def handle_endtag(self, tag):
        if tag == "br":
            return
        require(self.stack and self.stack[-1] == tag, "HTML im Fragetext ist nicht wohlgeformt.")
        self.stack.pop()
        self.out.append(f"</{tag}>")

    def handle_data(self, data):
        self.out.append(html.escape(data, quote=False))

    def handle_comment(self, data):
        raise ValueError("HTML-Kommentare im Fragetext werden nicht unterstuetzt.")

    def handle_decl(self, decl):
        raise ValueError("HTML-Deklarationen im Fragetext werden nicht unterstuetzt.")

    def handle_pi(self, data):
        raise ValueError("HTML-Anweisungen im Fragetext werden nicht unterstuetzt.")


def clean_html(text):
    parser = SafeHtml()
    parser.feed(text)
    parser.close()
    require(not parser.stack, "HTML im Fragetext ist nicht wohlgeformt.")
    return "".join(parser.out)


def html_text(markup):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def read_page_media(path, info):
    """Bilder auf der ILIAS-Fragenseite (qpl) im ZIP; info: ident -> (title, questiontype)."""
    path = Path(path)
    if path.suffix.lower() != ".zip":
        return {}
    try:
        with zipfile.ZipFile(path) as archive:
            entries = [e for e in archive.infolist()
                       if not e.is_dir()
                       and re.fullmatch(r".+__qpl_.+\.xml", e.filename.rsplit("/", 1)[-1], re.IGNORECASE)]
            if not entries:
                return {}
            require(len(entries) == 1, f"{path.name}: Hoechstens eine QPL-XML erwartet, {len(entries)} gefunden.")
            entry = entries[0]
            require(entry.file_size <= MAX_QPL, f"{path.name}: QPL-XML ist groesser als 1 MiB.")
            with archive.open(entry) as handle:
                raw = handle.read(MAX_QPL + 1)
            require(len(raw) <= MAX_QPL, f"{path.name}: QPL-XML ist groesser als 1 MiB.")
            if b"MediaObject" not in raw:
                return {}
            text = raw.decode("utf-8-sig")
            require("<!ENTITY" not in text.upper(), "XML-Entities sind nicht erlaubt.")
            text = re.sub(r'<!DOCTYPE\s+Test\s+SYSTEM\s+"http://www\.ilias\.uni-koeln\.de/download/dtd/ilias_co\.dtd"\s*>',
                          "", text)
            require("<!DOCTYPE" not in text.upper(), "Unbekannte DTD in der QPL-XML.")
            root = ET.fromstring(text)
            definitions = {}
            for mob in root.findall("MediaObject"):
                identifier = mob.find("Identifier")
                items = mob.findall("MediaItem")
                require(identifier is not None and len(items) == 1, "Unbekannte Medienobjekt-Struktur.")
                location = items[0].find("Location")
                require(location is not None and location.get("Type") == "LocalFile",
                        "Nur lokale Mediendateien werden unterstuetzt.")
                definitions[identifier.get("Entry")] = (
                    (location.text or "").strip(), (items[0].findtext("Format") or "").strip().lower())
            base = entry.filename.rsplit("/", 1)[0] + "/" if "/" in entry.filename else ""
            result = {}
            for page in root.findall("PageObject"):
                contents = page.findall("PageContent")
                if not any(c.find("MediaObject") is not None for c in contents):
                    continue
                sequence = []
                for content in contents:
                    kids = list(content)
                    require(len(kids) == 1 and kids[0].tag in {"Question", "MediaObject"},
                            "Fragenseite mit Medien enthaelt nicht unterstuetzte Inhalte.")
                    if kids[0].tag == "Question":
                        sequence.append(("q", kids[0].get("QRef")))
                    else:
                        alias = kids[0].find("MediaAlias")
                        require(alias is not None and alias.get("OriginId") in definitions,
                                "Medienverweis ohne Medienobjekt.")
                        sequence.append(("m", alias.get("OriginId")))
                refs = [value for kind, value in sequence if kind == "q"]
                require(len(refs) == 1, "Eine Fragenseite mit Bild muss genau eine Frage enthalten.")
                if refs[0] not in info:
                    continue
                title, questiontype = info[refs[0]]
                require(questiontype in {"assSingleChoice", "assMultipleChoice"},
                        f"{title}: Bilder auf der Fragenseite werden fuer diesen Fragetyp noch nicht unterstuetzt.")
                slot = result.setdefault(refs[0], {"before": [], "after": []})
                side = "before"
                for kind, value in sequence:
                    if kind == "q":
                        side = "after"
                        continue
                    label, mime = definitions[value]
                    require(re.fullmatch(r"il_[0-9]+_mob_[0-9]+", value or "")
                            and label and "/" not in label and "\\" not in label
                            and label not in {".", ".."} and "\x00" not in label,
                            f"{title}: Ungueltiger Medienpfad.")
                    target = f"{base}objects/{value}/{label}"
                    try:
                        info_entry = archive.getinfo(target)
                    except KeyError:
                        raise ValueError(f"{title}: Mediendatei fehlt im ZIP: {target}")
                    require(info_entry.file_size <= MAX_IMAGE, f"{title}: Bild ist groesser als 5 MiB.")
                    with archive.open(info_entry) as handle:
                        data = handle.read(MAX_IMAGE + 1)
                    slot[side].append((label, data, mime))
            return result
    except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
        raise ValueError(f"{path.name}: ZIP konnte nicht gelesen werden: {exc}")
