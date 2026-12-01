import base64, contextlib, io, struct, sys, tempfile, unittest, zipfile, zlib
from pathlib import Path
import questionbridge_v024 as qb

BASE = Path(__file__).parent
QPL_HEAD = ('<?xml version="1.0" encoding="utf-8"?><!DOCTYPE Test SYSTEM '
            '"http://www.ilias.uni-koeln.de/download/dtd/ilias_co.dtd"><ContentObject Type="Questionpool_Test">')


def png(width=2, height=3, color=b"\xff\x00\x00"):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + color * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def b64(data):
    return base64.b64encode(data).decode("ascii")


def img(data, label="a.png", mime="image/png", attrs=None):
    extra = {"imagtype": mime, "label": label, "embedded": "base64"}
    extra.update(attrs or {})
    parts = " ".join(f'{k}="{v}"' for k, v in extra.items() if v is not None)
    return f"<matimage {parts}>{b64(data) if data is not None else ''}</matimage>"


def label(ident, text, image=""):
    return (f'<response_label ident="{ident}"><material><mattext texttype="text/plain">{text}</mattext>'
            f"{image}</material></response_label>")


def field(k, v):
    return f"<qtimetadatafield><fieldlabel>{k}</fieldlabel><fieldentry>{v}</fieldentry></qtimetadatafield>"


def choice(labels=None, prompt='<mattext texttype="text/plain">Frage</mattext>', ident="il_0_qst_1",
           title="T", qtype="assSingleChoice", after=""):
    labels = labels or [label(0, "Hund"), label(1, "Katze")]
    conds = "".join(
        f'<respcondition continue="Yes"><conditionvar><varequal respident="MCSR">{i}</varequal></conditionvar>'
        f'<setvar action="Add">{1 if i == 0 else 0}</setvar></respcondition>' for i in range(len(labels)))
    return ('<?xml version="1.0" encoding="utf-8"?><questestinterop>'
            f'<item ident="{ident}" title="{title}"><itemmetadata><qtimetadata>{field("QUESTIONTYPE", qtype)}'
            "</qtimetadata></itemmetadata>"
            f'<presentation label="{title}"><flow><material>{prompt}</material>'
            f'<response_lid ident="MCSR" rcardinality="Single"><render_choice shuffle="Yes">{"".join(labels)}'
            f"</render_choice></response_lid></flow></presentation>"
            f"<resprocessing><outcomes><decvar/></outcomes>{conds}</resprocessing>{after}</item></questestinterop>")


def page_qpl(contents, mobs):
    pages = "".join(f'<PageObject>{"".join(c)}</PageObject>' for c in contents)
    return QPL_HEAD + pages + mobs + "</ContentObject>"


def alias(mob):
    return f'<PageContent><MediaObject><MediaAlias OriginId="{mob}"/></MediaObject></PageContent>'


def question_ref(ident="il_0_qst_1"):
    return f'<PageContent><Question QRef="{ident}"/></PageContent>'


def mob_def(mob="il_0_mob_5", name="p.png", fmt="image/png"):
    return (f'<MediaObject><Identifier Entry="{mob}"/><Title>{name}</Title><MediaItem Purpose="Standard">'
            f'<Location Type="LocalFile">{name}</Location><Format>{fmt}</Format></MediaItem></MediaObject>')


class Base(unittest.TestCase):
    def read_xml(self, xml):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "q.xml")
            p.write_text(xml, encoding="utf-8")
            return qb.read_questions(p)

    def make_zip(self, d, qti, qpl=None, files=None, root="pool__0__qpl_1"):
        z = Path(d, "pool.zip")
        with zipfile.ZipFile(z, "w") as archive:
            archive.writestr(f"{root}/{root.replace('qpl', 'qti')}.xml", qti)
            if qpl is not None:
                archive.writestr(f"{root}/{root}.xml", qpl)
            for name, data in (files or {}).items():
                archive.writestr(f"{root}/{name}", data)
        return z

    def read_zip(self, qti, qpl=None, files=None):
        with tempfile.TemporaryDirectory() as d:
            return qb.read_questions(self.make_zip(d, qti, qpl, files))

    def convert(self, path):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d, "o.xml")
            old, buf = sys.argv, io.StringIO()
            sys.argv = ["qb", str(path), str(out)]
            try:
                with contextlib.redirect_stdout(buf):
                    code = qb.main()
            finally:
                sys.argv = old
            return code, (out.read_text(encoding="utf-8") if out.exists() else ""), buf.getvalue()


class AnswerImageTests(Base):
    def test_answer_image(self):
        data = png(4, 5)
        q, = self.read_xml(choice([label(0, "Hund", img(data, "abc.png")), label(1, "Katze")]))
        self.assertEqual(q.answers[0].files[0].data, data)
        self.assertEqual((q.answers[0].files[0].width, q.answers[0].files[0].height), (4, 5))
        self.assertIn('src="@@PLUGINFILE@@/abc.png"', q.answers[0].html)
        self.assertEqual(q.answers[1].html, "")
        self.assertEqual(q.text_html, "")
        self.assertTrue(q.answers[0].html.startswith("<p><img "))
        self.assertTrue(q.answers[0].html.endswith(">Hund</p>"))

    def test_output_moodle(self):
        data = png()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "q.xml")
            p.write_text(choice([label(0, "Hund", img(data)), label(1, "Katze")]), encoding="utf-8")
            code, xml, out = self.convert(p)
        self.assertEqual(code, 0)
        self.assertIn('<file name="a.png" path="/" encoding="base64">' + b64(data) + "</file>", xml)
        self.assertIn('<answer fraction="100" format="html">', xml)
        self.assertIn('<answer fraction="0" format="plain_text">', xml)
        self.assertIn("OK: T: SC, 2 Antworten, 1 Punkt(e), 1 Bild(er)", out)
        self.assertIn("HINWEIS: T: Bild a.png uebernommen", out)

    def test_same_label_different_data_gets_new_name(self):
        q, = self.read_xml(choice([label(0, "A", img(png(1, 1), "x.png")), label(1, "B", img(png(2, 2), "x.png"))]))
        self.assertEqual({a.files[0].name for a in q.answers}, {"x.png", "x-2.png"})

    def test_same_data_shares_file(self):
        data = png()
        q, = self.read_xml(choice([label(0, "A", img(data, "x.png")), label(1, "B", img(data, "x.png"))]))
        self.assertIs(q.answers[0].files[0], q.answers[1].files[0])

    def test_unsafe_label_is_sanitised(self):
        q, = self.read_xml(choice([label(0, "A", img(png(), "../../etc/pass wd")), label(1, "B")]))
        self.assertEqual(q.answers[0].files[0].name, "pass_wd.png")

    def test_rejections(self):
        data = png()
        bad = {
            "not embedded": choice([label(0, "A", img(data, attrs={"embedded": None, "uri": "x.png"})), label(1, "B")]),
            "bad base64": choice([label(0, "A", "<matimage imagtype=\"image/png\" label=\"a.png\" embedded=\"base64\">%%%</matimage>"), label(1, "B")]),
            "type mismatch": choice([label(0, "A", img(data, "a.jpg", "image/jpeg")), label(1, "B")]),
            "svg": choice([label(0, "A", img(b"<svg/>", "a.svg", "image/svg+xml")), label(1, "B")]),
            "empty": choice([label(0, "A", img(b"", "a.png")), label(1, "B")]),
            "two images": choice([label(0, "A", img(data) + img(data, "b.png")), label(1, "B")]),
            "audio": choice([label(0, "A", '<mataudio/>'), label(1, "B")]),
            "video in prompt": choice(prompt='<mattext texttype="text/plain">x</mattext><matvideo/>'),
            "image in prompt": choice(prompt='<mattext texttype="text/plain">x</mattext>' + img(data)),
            "too large": choice([label(0, "A", img(b"\x89PNG\r\n\x1a\n" + b"0" * (qb.MAX_IMAGE + 1))), label(1, "B")]),
        }
        for name, xml in bad.items():
            with self.subTest(name), self.assertRaises(ValueError):
                self.read_xml(xml)

    def test_other_types_still_reject_media(self):
        with self.assertRaisesRegex(ValueError, "Medien werden noch nicht unterstuetzt"):
            self.read_xml(choice(qtype="assNumeric", after=img(png())))


class PromptHtmlTests(Base):
    def prompt(self, markup):
        return '<mattext texttype="text/xhtml">' + markup.replace("&", "&amp;").replace("<", "&lt;") + "</mattext>"

    def test_simple_xhtml(self):
        q, = self.read_xml(choice(prompt=self.prompt("<p>Welches <strong>Tier</strong>?<br />Zeile &amp; zwei</p>")))
        self.assertEqual(q.text_html, "<p>Welches <strong>Tier</strong>?<br>Zeile &amp; zwei</p>")
        self.assertEqual(q.text, "Welches Tier ? Zeile & zwei")

    def test_xhtml_rejections(self):
        for name, markup in {
            "link": '<p><a href="x">x</a></p>', "attribute": '<p style="x">x</p>', "script": "<script>x</script>",
            "comment": "<p>x</p><!-- c -->", "unclosed": "<p>x", "image": '<img src="x">',
        }.items():
            with self.subTest(name), self.assertRaises(ValueError):
                self.read_xml(choice(prompt=self.prompt(markup)))

    def test_plain_prompt_unchanged(self):
        q, = self.read_xml(choice())
        self.assertEqual((q.text, q.text_html, q.files, q.notes), ("Frage", "", [], []))


class PageImageTests(Base):
    def zip_case(self, contents, mobs=None, files=None, qti=None):
        qpl = page_qpl(contents, mobs if mobs is not None else mob_def())
        return self.read_zip(qti or choice(), qpl, files if files is not None else
                             {"objects/il_0_mob_5/p.png": png(3, 2)})

    def test_image_before_question(self):
        q, = self.zip_case([[alias("il_0_mob_5"), question_ref()]])
        self.assertTrue(q.text_html.startswith('<p><img class="img-fluid" src="@@PLUGINFILE@@/p.png"'))
        self.assertTrue(q.text_html.endswith("<p>Frage</p>"))
        self.assertEqual((q.files[0].width, q.files[0].height), (3, 2))

    def test_image_after_question(self):
        q, = self.zip_case([[question_ref(), alias("il_0_mob_5")]])
        self.assertTrue(q.text_html.startswith("<p>Frage</p><p><img"))

    def test_output_has_file_in_questiontext(self):
        with tempfile.TemporaryDirectory() as d:
            qpl = page_qpl([[alias("il_0_mob_5"), question_ref()]], mob_def())
            z = self.make_zip(d, choice(), qpl, {"objects/il_0_mob_5/p.png": png(3, 2)})
            code, xml, out = self.convert(z)
        self.assertEqual(code, 0)
        self.assertIn('<questiontext format="html">', xml)
        self.assertIn('<file name="p.png" path="/" encoding="base64">', xml)
        self.assertIn("1 Bild(er)", out)

    def test_qpl_without_media_is_ignored(self):
        qpl = QPL_HEAD + f"<PageObject>{question_ref()}</PageObject></ContentObject>"
        q, = self.read_zip(choice(), qpl)
        self.assertEqual((q.text_html, q.files), ("", []))

    def test_other_pages_and_unknown_questions_ignored(self):
        q, = self.zip_case([[alias("il_0_mob_5"), question_ref("il_0_qst_99")], [question_ref()]])
        self.assertEqual(q.files, [])

    def test_rejections(self):
        mobs = mob_def()
        cases = {
            "non-choice type": dict(qti=choice(qtype="assNumeric"), contents=[[alias("il_0_mob_5"), question_ref()]]),
            "missing file": dict(files={}, contents=[[alias("il_0_mob_5"), question_ref()]]),
            "two questions": dict(contents=[[alias("il_0_mob_5"), question_ref(), question_ref("il_0_qst_2")]]),
            "text on page": dict(contents=[[alias("il_0_mob_5"), "<PageContent><Paragraph>x</Paragraph></PageContent>", question_ref()]]),
            "unknown media": dict(contents=[[alias("il_0_mob_9"), question_ref()]]),
            "traversal": dict(mobs=mob_def(name="../p.png"), files={"objects/il_0_mob_5/../p.png": png()}, contents=[[alias("il_0_mob_5"), question_ref()]]),
            "bad type": dict(mobs=mob_def(fmt="video/mp4"), contents=[[alias("il_0_mob_5"), question_ref()]]),
            "type mismatch": dict(mobs=mob_def(fmt="image/jpeg"), contents=[[alias("il_0_mob_5"), question_ref()]]),
            "no question": dict(contents=[[alias("il_0_mob_5")]]),
        }
        for name, kw in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                self.zip_case(kw.pop("contents"), **kw)
        self.assertTrue(mobs)

    def test_xml_input_without_zip_has_no_page_media(self):
        q, = self.read_xml(choice())
        self.assertEqual(q.files, [])


class ImageSizeTests(unittest.TestCase):
    def test_png(self):
        self.assertEqual(qb.image_size(png(7, 9), "image/png"), (7, 9))

    def test_jpeg(self):
        data = b"\xff\xd8\xff\xe0\x00\x04\x00\x00" + b"\xff\xc0\x00\x11\x08\x00\x10\x00\x20" + b"\x00" * 20
        self.assertEqual(qb.image_size(data, "image/jpeg"), (32, 16))

    def test_jpeg_without_size(self):
        self.assertEqual(qb.image_size(b"\xff\xd8\xff", "image/jpeg"), (0, 0))


class RealReferenceTests(Base):
    def test_reference_pool(self):
        qpl, qti = BASE / "1796047893__0__qpl_339.xml", BASE / "1796047893__0__qti_339.xml"
        jpg = BASE / "zoegammon-puppy-4608266_1920.jpg"
        if not (qpl.exists() and qti.exists() and jpg.exists()):
            self.skipTest("Referenz fehlt")
        root = "1796047893__0__qpl_339"
        with tempfile.TemporaryDirectory() as d:
            z = Path(d, "ref.zip")
            with zipfile.ZipFile(z, "w") as archive:
                archive.write(qpl, f"{root}/{qpl.name}")
                archive.write(qti, f"{root}/{qti.name}")
                archive.write(jpg, f"{root}/objects/il_0_mob_343/{jpg.name}")
            answer, text = qb.read_questions(z)
        self.assertEqual((answer.title, text.title), ("QB-BILD-V021-REFERENZ-ANTWORT", "QB-BILD-V021-REFERENZ-TEXT"))
        self.assertEqual(answer.answers[0].files[0].mime, "image/jpeg")
        self.assertEqual(text.files[0].name, jpg.name)
        self.assertTrue(text.text_html.endswith("<p>Welches Tier ist abgebildet?</p>"))


if __name__ == "__main__":
    unittest.main()
