# GPT-6.2 Sol on 1945 Kazakh Cyrillic verse print (N160)

Exact `gpt-6.2-sol` at low effort returned text on **30/30 pages**.
Mean normalized edit similarity (NES) was **96.14%** and mean word F1 was
**93.81%**. Median reply time was 14.37 seconds. The four-worker
subscription run took about three minutes and cost $0 in paid API spend.

One page (scan leaf 39) came back as 34 characters of broken text
(NES 2.94%). It is counted as returned. The median page scored 99.49% NES
and 97.39% word F1.

## Measurement card

- **Truth.** Multilingual Wikisource contributors produced and validated the level-4 page bodies. Deterministic extraction keeps the verse, section headings and folio and flattens styling and whitespace, 29,256 characters in all. The reference was frozen before the reader ran. No owner check.
- **Selection.** Thirty evenly spaced leaves from leaves 4-60 that had no footnote, at least 500 wikitext characters and a transcribed folio equal to the leaf number minus one, chosen with no reader output. The folio rule drops leaf 56, where the transcription and the print disagree. The pinned CHURRO-DS audit raised no overlap or duplicate gate.
- **Comparison.** One full page per request with the standard panel prompt. Reference text stayed local. The result covers N160 only; the 96 owner pages were not rerun. [Score data](ext-n160-gpt-6.2-sol.json).
- **Noise.** One broken reply lowers the 30-page means by about three points. No repeat read and no paired comparator. The most frequent differences are between Kazakh letters and their plain Cyrillic shapes (қ/к, ң/н); they were not checked against the scan.
- **Scope.** One narrative poem in one printing. It says nothing about Kazakh handwriting, prose, or Arabic-script or Latin-script Kazakh. Pretraining exposure of general models to the public transcription is unknown.
