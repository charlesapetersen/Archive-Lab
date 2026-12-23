# Finding a word split across lines in Fraktur

Use the [Opening the 1893 Chicago World’s Fair download](chicagos-1893-worlds-fair.zip?raw=true).
Unzip it and open page 1 of **Archive/1893-05-01 Abendblatt.pdf**. The paper’s title
is *Abendblatt der Illinois Staats-Zeitung*.

## Find the headline

1. Find **Eröffnungstag** (“opening day”) at the top of the first column. The
   subhead underneath breaks the word **Weltausstellung** (“World’s Fair”) across two lines.
   Read from the end of the first line to the start of the second. The mark at
   the break tells you to continue the word.
2. Copy the PDF’s searchable text and search for **Weltausſtellung** as a whole
   word. With Poppler 26.07.0, the extracted first page contains that whole
   word farther down the page. The subhead itself comes out as **Weltausſtel-**
   followed on the next text line by **lung jeßt in vollem**. The character
   **ſ** is the long s used in Fraktur. The forms here are the PDF text layer’s
   spellings, which you can paste when searching copied text.
3. Search the copied text for **Weltausſtel-** and return to the image to verify
   the continuation. When recording the subhead in a note, join the two pieces
   of the word. Cite the May 1, 1893 issue, page 1, first column, so a reader can
   find this occurrence even if their PDF viewer searches across line breaks
   differently.

You can repeat the extraction from the unzipped pack folder.

```sh
pdftotext -f 1 -l 1 "Archive/1893-05-01 Abendblatt.pdf" -
```

The example checks the bundled searchable text against the scan. See the pack’s
**CREDITS.md** for the source record and the Library of Congress scan identifier
**0117**.
