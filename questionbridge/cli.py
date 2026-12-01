"""QuestionBridge 0.23: ILIAS QTI choice (with images), file upload, text subset, horizontal ordering, Kprim, Long Menu, ordering, numerical, matching, cloze, essay and keyword text questions to Moodle XML."""

import argparse
import sys
import xml.etree.ElementTree as ET
from decimal import InvalidOperation
from pathlib import Path
from questionbridge.common import max_points, require
from questionbridge.ilias.questions import read_questions
from questionbridge.model import ClozeQuestion, ErrorTextQuestion, EssayQuestion, HorizontalOrderingQuestion, KeywordQuestion, KprimQuestion, MatchingQuestion, NumericalQuestion, OrderingQuestion, SubsetQuestion, UploadQuestion
from questionbridge.moodle.render import cloze_points
from questionbridge.moodle.writer import write_moodle

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        require(args.source.resolve() != args.destination.resolve(), "Quelle und Ziel muessen verschieden sein.")
        require(not args.destination.exists(), "Zieldatei existiert bereits; anderen Namen verwenden.")
        questions = read_questions(args.source)
        write_moodle(questions, args.destination)
        for q in questions:
            if isinstance(q, NumericalQuestion):
                print(f"OK: {q.title}: NUM, {q.score} Punkt(e)")
                continue
            if isinstance(q, KeywordQuestion):
                print(f"OK: {q.title}: SHORTANSWER ({q.mode}), {len(q.terms)} Begriffe, "
                      f"{q.points} Punkt(e)")
                continue
            if isinstance(q, EssayQuestion):
                print(f"OK: {q.title}: ESSAY, {q.points} Punkt(e), manuelle Bewertung")
                continue
            if isinstance(q, ErrorTextQuestion):
                gap_count = sum(1 for part in q.parts if not isinstance(part, str))
                print(f"OK: {q.title}: ERRORTEXT, {gap_count} Fehler, "
                      f"{cloze_points(q)} Punkt(e), als Lueckentext")
                print(f"HINWEIS: {q.title}: In ILIAS werden Fehler angeklickt, in Moodle "
                      "tippen die Lernenden die Korrektur ein; Abzug fuer falsche "
                      "Selektionen entfaellt.")
                continue
            if isinstance(q, SubsetQuestion):
                gap_count = sum(1 for part in q.parts if not isinstance(part, str))
                print(f"OK: {q.title}: SUBSET, {gap_count} Felder, "
                      f"{cloze_points(q)} Punkt(e)")
                print(f"HINWEIS: {q.title}: ILIAS zaehlt einen Begriff nur einmal, "
                      "Moodle bewertet jedes Feld einzeln (derselbe Begriff in zwei "
                      "Feldern gibt dort doppelte Punkte).")
                continue
            if isinstance(q, ClozeQuestion):
                gap_count = sum(1 for part in q.parts if not isinstance(part, str))
                print(f"OK: {q.title}: CLOZE, {gap_count} Luecken, "
                      f"{cloze_points(q)} Punkt(e)")
                continue
            if isinstance(q, MatchingQuestion):
                print(f"OK: {q.title}: MATCH, {len(q.pairs)} Paare, "
                      f"{q.points * len(q.pairs)} Punkt(e)")
                continue
            if isinstance(q, KprimQuestion):
                print(f"OK: {q.title}: KPRIM, {len(q.statements)} Aussagen, "
                      f"{q.points} Punkt(e), alles-oder-nichts")
                continue
            if isinstance(q, HorizontalOrderingQuestion):
                print(f"OK: {q.title}: ORDERING (horizontal), {len(q.items)} Elemente, "
                      f"{q.points} Punkt(e), alles-oder-nichts")
                continue
            if isinstance(q, OrderingQuestion):
                print(f"OK: {q.title}: ORDERING, {len(q.items)} Elemente, "
                      f"{q.points} Punkt(e), alles-oder-nichts")
                continue
            if isinstance(q, UploadQuestion):
                print(f"OK: {q.title}: UPLOAD, {q.points} Punkt(e), manuelle Bewertung")
                print(f"HINWEIS: {q.title}: 'Completed by Submission' ist im Export "
                      "nicht lesbar; in ILIAS gibt es dann automatisch volle Punkte, "
                      "in Moodle wird manuell bewertet.")
                continue
            kind = "SC" if q.single else "MC"
            total = max_points(q.answers, q.single)
            images = {f.name for f in q.files} | {f.name for a in q.answers for f in a.files}
            extra = f", {len(images)} Bild(er)" if images else ""
            print(f"OK: {q.title}: {kind}, {len(q.answers)} Antworten, {total} Punkt(e){extra}")
            for note in q.notes:
                print(f"HINWEIS: {q.title}: {note}")
        print(f"Exportiert: {len(questions)} Frage(n). Quelle unveraendert.")
        return 0
    except (ValueError, OSError, ET.ParseError, InvalidOperation) as exc:
        print(f"ABBRUCH: {exc}", file=sys.stderr)
        return 1



if __name__ == "__main__":
    sys.exit(main())
