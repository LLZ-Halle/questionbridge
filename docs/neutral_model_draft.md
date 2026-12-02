# Neutral Question Model – Draft

## Ziel
Ein zwischengeschaltetes, plattformneutrales Datenmodell, das ILIAS- und Moodle-Fragetypen abbildet, um spätere Moodle→ILIAS-Migrationen zu ermöglichen.

## Architektur
ILIAS → Neutrales Modell → Moodle
Moodle → Neutrales Modell → ILIAS

## Kernentitäten
- Question: id, type, title, text, format, metadata, schema_version
- Answer: id, question_id, text, is_correct, feedback, fraction
- Variable: id, question_id, name, expression, value_range
- Result: id, question_id, expression, tolerance, unit
- Media: id, question_id, answer_id, url, type, alt_text (an Question und/oder Answer bindbar)
- Pair: id, question_id, left_text, right_text (für Matching)
- Blank: id, question_id, position, answer_options, correct_answer (für Cloze)
- OrderItem: id, question_id, text, position (für Ordering / OrderingHorizontal)
- ErrorText: id, question_id, text, error_positions (für ErrorText)

## Fragetypen (bereits implementiert)
- assSingleChoice / assMultipleChoice → multiple_choice
- assNumeric → numeric
- assMatchingQuestion → matching
- assClozeTest → cloze
- assOrderingQuestion → ordering
- assTextSubset → text_subset
- assOrderingHorizontal → ordering_horizontal
- assFormulaQuestion → formula
- assErrorText → error_text

## Mapping ILIAS → neutral → Moodle
### Multiple Choice
- ILIAS assSingleChoice / assMultipleChoice → neutral Question(type=multiple_choice) → Moodle qtype_multichoice
- Antworten inkl. correct/incorrect, feedback, fraction

### Numerisch
- ILIAS assNumeric → neutral Question(type=numeric) → Moodle qtype_numerical
- tolerance, unit, range

### Matching
- ILIAS assMatchingQuestion → neutral Question(type=matching) → Moodle qtype_matching
- Paare (links/rechts) inkl. Zuordnung

### Cloze (Lückentext)
- ILIAS assClozeTest → neutral Question(type=cloze) → Moodle qtype_cloze
- Struktur: Text mit Platzhaltern (z.B. [[1]], [[2]]) + Liste von Blank-Objekten
- Jede Blank kann eigenen Antworttyp haben (Multiple Choice, numerisch, Freitext)

### Ordering / OrderingHorizontal
- ILIAS assOrderingQuestion / assOrderingHorizontal → neutral Question(type=ordering / ordering_horizontal) → Moodle qtype_ordering
- Elemente mit Position

### TextSubset
- ILIAS assTextSubset → neutral Question(type=text_subset) → Moodle qtype_shortanswer (oder ähnlich)
- Freitext mit erlaubten Antworten

### Formelfrage
- ILIAS assFormulaQuestion → neutral Question(type=formula) → Moodle qtype_calculatedsimple
- Variablen, Ergebnisse, Toleranzen

### ErrorText
- ILIAS assErrorText → neutral Question(type=error_text) → Moodle: vorerst NICHT unterstützt (Export überspringen oder mit Warnung)
- Später: Workaround (z.B. als Cloze) oder Moodle-Plugin-Ansatz

## Metadaten / Besonderheiten
- Shuffle (Antworten mischen): im Modell aufnehmen, Moodle-seitig ggf. ignorieren/adaptieren
- Points: als fraction (0.0–1.0) modelliert
- Feedback pro Antwort: ja, wird unterstützt

## Versionierung
- Feld schema_version in Question, Startwert 1

## Medien
- Media kann an Question und/oder Answer gebunden sein (flexibel für Bild-Antworten)
- Felder: question_id, answer_id, url, type, alt_text

## Offene Entscheidungen
- (keine mehr – alle 3 ursprünglichen Punkte sind entschieden)
