#!/usr/bin/env python3
"""Zerlegt questionbridge_v022.py mechanisch in das Paket questionbridge/ (v0.23).

Nutzung: python3 make_v023.py questionbridge_v022.py <Zielordner>
Das Verhalten bleibt unveraendert; es wird nur verschoben.
"""
import ast
import re
import sys
from pathlib import Path

MODULES = {
    "model": ["Answer", "Question", "NumericalQuestion", "MatchingQuestion", "ClozeGap",
              "ClozeQuestion", "EssayQuestion", "KeywordQuestion", "KprimQuestion",
              "OrderingQuestion", "UploadQuestion", "SubsetQuestion",
              "HorizontalOrderingQuestion", "ErrorTextQuestion"],
    "common": ["require", "plain", "GRADE_TEXT", "GRADE_XML", "max_points", "answer_fraction"],
    "media": ["MEDIA_TAGS", "IMAGE_TYPES", "IMAGE_SUFFIXES", "MAX_IMAGE", "MAX_QPL", "MediaFile",
              "image_size", "check_image", "MediaSet", "read_embedded_image", "image_tag",
              "SafeHtml", "clean_html", "html_text", "read_page_media"],
    "ilias.feedback": ["RESULT_FEEDBACK", "read_mc_result_rule", "read_answer_feedback"],
    "ilias.numerical": ["read_numerical_question"],
    "ilias.matching": ["read_matching_question"],
    "ilias.cloze": ["CLOZE_FORBIDDEN", "cloze_value", "read_cloze_question"],
    "ilias.essay": ["read_essay_question"],
    "ilias.keyword": ["TERM_PATTERN", "read_terms", "terms_overlap", "read_keyword_question"],
    "ilias.kprim": ["kprim_value", "read_kprim_question"],
    "ilias.longmenu": ["LONGMENU_PLACEHOLDER", "read_longmenu_question"],
    "ilias.ordering": ["read_ordering_question", "read_ordering_horizontal_question"],
    "ilias.upload": ["UPLOAD_MB", "read_upload_question"],
    "ilias.subset": ["read_subset_question"],
    "ilias.errortext": ["php_unserialize", "read_errortext_question"],
    "ilias.questions": ["read_input", "read_questions"],
    "moodle.render": ["cloze_markup", "cloze_points", "keyword_answers", "kprim_html", "ordering_html"],
    "moodle.writer": ["add_media_file", "write_moodle"],
    "cli": ["main"],
}
DOCS = {
    "model": "Neutrale Fragemodelle (Dataclasses).",
    "common": "Gemeinsame Hilfen: Pruefungen, Text, Punkte, Bewertungsstufen.",
    "media": "Bilder, Medien und HTML-Bereinigung.",
    "ilias.feedback": "ILIAS-QTI: Bewertungsregeln und Antwort-Rueckmeldungen.",
    "ilias.numerical": "ILIAS-QTI: numerische Fragen.",
    "ilias.matching": "ILIAS-QTI: Zuordnungsfragen.",
    "ilias.cloze": "ILIAS-QTI: Lueckentext.",
    "ilias.essay": "ILIAS-QTI: Freitext.",
    "ilias.keyword": "ILIAS-QTI: Stichwortfragen.",
    "ilias.kprim": "ILIAS-QTI: Kprim.",
    "ilias.longmenu": "ILIAS-QTI: Langmenue.",
    "ilias.ordering": "ILIAS-QTI: Ordnen (vertikal und horizontal).",
    "ilias.upload": "ILIAS-QTI: Datei-Upload.",
    "ilias.subset": "ILIAS-QTI: Teilmenge.",
    "ilias.errortext": "ILIAS-QTI: Fehlertext.",
    "ilias.questions": "ILIAS-QTI: Eingabe lesen und Fragen verteilen.",
    "moodle.render": "Moodle: Darstellungshilfen je Fragetyp.",
    "moodle.writer": "Moodle: XML schreiben.",
}
ORDER_OF_STAR = list(MODULES)


def names_defined(n):
    if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
        return [n.name]
    if isinstance(n, ast.Assign):
        return [t.id for t in n.targets if isinstance(t, ast.Name)]
    return []


def used_names(nodes):
    return {x.id for n in nodes for x in ast.walk(n) if isinstance(x, ast.Name)}


def segment(lines, node):
    start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
    while start > 1 and lines[start - 2].startswith("#"):
        start -= 1
    return "\n".join(lines[start - 1:node.end_lineno])


def main():
    src_path, out = Path(sys.argv[1]), Path(sys.argv[2])
    text = src_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    tree = ast.parse(text)
    owner = {nm: mod for mod, names in MODULES.items() for nm in names}
    imports, items, docstring, main_guard = [], [], None, None
    last = None
    for n in tree.body:
        if isinstance(n, ast.Expr) and isinstance(getattr(n, "value", None), ast.Constant) and n.lineno == 2:
            docstring = n.value.value
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            imports.append(n)
        elif isinstance(n, ast.If):
            main_guard = n
        else:
            nms = names_defined(n)
            if nms:
                last = nms[0]
                items.append((owner[nms[0]], n))
            else:
                items.append((owner[last], n))
    assert docstring and main_guard is not None
    std = {}
    for n in imports:
        for a in n.names:
            std[(a.asname or a.name).split(".")[0]] = (n, a)

    per_mod = {m: [n for mm, n in items if mm == m] for m in MODULES}
    defined_by = {nm: owner[nm] for nm in owner}
    graph = {}
    for mod, nodes in per_mod.items():
        used = used_names(nodes) | (used_names([main_guard]) if mod == "cli" else set())
        own = {nm for n in nodes for nm in names_defined(n)}
        lines_out = []
        std_used = sorted(u for u in used if u in std)
        plain_imp, from_imp = [], {}
        for u in std_used:
            n, a = std[u]
            if isinstance(n, ast.Import):
                plain_imp.append(f"import {a.name} as {a.asname}" if a.asname else f"import {a.name}")
            else:
                from_imp.setdefault(n.module, []).append(a.name)
        for m in sorted(from_imp):
            lines_out.append(f"from {m} import {', '.join(sorted(from_imp[m]))}")
        lines_out = sorted(plain_imp) + lines_out
        deps = {}
        for u in sorted(used - own):
            if u in defined_by:
                deps.setdefault(defined_by[u], []).append(u)
        graph[mod] = set(deps)
        cross = [f"from questionbridge.{m} import {', '.join(sorted(v))}" for m, v in sorted(deps.items())]
        body = []
        for n in nodes:
            body.append(segment(lines, n))
        doc = DOCS.get(mod)
        if mod == "cli":
            doc = docstring.replace("QuestionBridge 0.22", "QuestionBridge 0.23")
        head = f'"""{doc}"""\n'
        parts = [head]
        imp = "\n".join(lines_out + cross)
        if imp:
            parts.append(imp + "\n")
        sep = "\n\n" if any(isinstance(n, (ast.FunctionDef, ast.ClassDef)) for n in nodes) else "\n"
        text_body = ""
        for i, n in enumerate(nodes):
            seg = body[i]
            if i == 0:
                text_body = seg
            else:
                big = isinstance(n, (ast.FunctionDef, ast.ClassDef)) or isinstance(nodes[i - 1], (ast.FunctionDef, ast.ClassDef))
                text_body += ("\n\n\n" if big else "\n") + seg
        parts.append(text_body + "\n")
        if mod == "cli":
            parts.append("\n\n" + segment(lines, main_guard) + "\n")
        rel = Path("questionbridge", *mod.split("."))
        target = out / rel.with_suffix(".py")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("\n".join(parts), encoding="utf-8")

    done, remaining = set(), dict(graph)
    while remaining:
        ready = [m for m, d in remaining.items() if d <= done]
        assert ready, f"Zyklus: {remaining}"
        done |= set(ready)
        for m in ready:
            del remaining[m]

    for pkg, doc in (("questionbridge", "QuestionBridge: ILIAS-Fragen nach Moodle."),
                     ("questionbridge/ilias", "Leser fuer ILIAS-QTI."),
                     ("questionbridge/moodle", "Schreiber fuer Moodle-XML.")):
        d = out / pkg
        d.mkdir(parents=True, exist_ok=True)
        (d / "__init__.py").write_text(f'"""{doc}"""\n', encoding="utf-8")
    (out / "questionbridge" / "__main__.py").write_text(
        '"""python3 -m questionbridge QUELLE ZIEL"""\nimport sys\n\nfrom questionbridge.cli import main\n\n'
        'sys.exit(main())\n', encoding="utf-8")
    star = "\n".join(f"from questionbridge.{m} import *  # noqa: F401,F403" for m in ORDER_OF_STAR)
    (out / "questionbridge_v023.py").write_text(
        '"""QuestionBridge 0.23: Kompatibilitaetsweiche.\n\n'
        'Stellt alle Namen von questionbridge_v022 aus dem Paket questionbridge bereit,\n'
        'damit Tests und Aufrufe unveraendert funktionieren.\n"""\n'
        "import sys\nfrom pathlib import Path\n\n"
        "sys.path.insert(0, str(Path(__file__).resolve().parent))\n\n"
        + star + "\n\n\nif __name__ == \"__main__\":\n    sys.exit(main())\n", encoding="utf-8")

    for t in sorted(src_path.parent.glob("test_*_v0[12][0-9].py")):
        s = t.read_text(encoding="utf-8")
        if not re.search(r"^import questionbridge_v0\d\d as qb$", s, re.M) and "questionbridge_v022.py" not in s:
            continue
        s = re.sub(r"^import questionbridge_v0\d\d as qb$", "import questionbridge_v023 as qb", s, flags=re.M)
        s = s.replace(
            'Path(__file__).with_name("questionbridge_v022.py").read_text(encoding="utf-8")',
            '"".join(p.read_text(encoding="utf-8") for p in sorted(Path(__file__).parent.glob("questionbridge/**/*.py")))')
        name = re.sub(r"_v0\d\d\.py$", "_v023.py", t.name)
        (out / name).write_text(s, encoding="utf-8")
        print("Test:", name)
    print("Paket geschrieben nach", out / "questionbridge")


if __name__ == "__main__":
    main()
