# Keeping the count with its Yiddish headline

Use [The Triangle Fire in Yiddish download](the-triangle-fire-in-yiddish.zip?raw=true).
Unzip it and open page 1 of the March 28 and March 29, 1911 issues of
*Der Morgen Zshurnal* in **Archive**. Both pages place the lead story at the
upper right. Read each Yiddish line from the right.

| Issue | Where to look on the scan | What the paper reported |
| --- | --- | --- |
| March 28 | The large **30** starts the first headline line. The second large line says “unidentified.” | Thirty victims remained unidentified. |
| March 29 | The smaller line beginning with **20** sits directly below the two-line headline about Friday’s funeral. | Twenty victims were still at the morgue. |

## Check what survives text extraction

Run these commands from the unzipped pack folder. The first two print the March 28
page in default and layout modes. The third prints the March 29 page for comparison.

```sh
pdftotext -f 1 -l 1 "Archive/1911-03-28 Der Morgen Zshurnal.pdf" -
pdftotext -layout -f 1 -l 1 "Archive/1911-03-28 Der Morgen Zshurnal.pdf" -
pdftotext -f 1 -l 1 "Archive/1911-03-29 Der Morgen Zshurnal.pdf" -
```

- **March 28.** In Poppler 26.07.0, default extraction finds **30** in the lead
  headline’s first line. The next nonblank line begins a neighbouring story.
  Layout mode places the two headline lines in the same area on the right,
  with text from other columns between them in the output.
- **March 29.** Default extraction keeps **20** on the line about the morgue.
  The page also contains another **20** in an age. Check the surrounding words
  before assigning a meaning to the number.

In **How the paper counted the victims**, record each number with the category
printed beside it. Use the note’s two source blocks to return to the pages.
Cite the issue date and page 1 for each count. The scan identifiers are **0593**
and **0601** in the pack’s **CREDITS.md**. This exercise checks extraction from
the PDFs’ existing text layers.
