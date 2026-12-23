# Greek searches that look alike and behave differently

Use the [Cyrus in Polytonic Greek download](cyrus-in-polytonic-greek.zip?raw=true).
Its page 2 ends with **μυρίους δαρεικούς** (ten thousand darics), the sum Cyrus
gives Clearchus. A computer can store the accented letters in this phrase in
more than one way, and they look the same on screen.

## Compare four forms of one phrase

With Python 3 and Poppler installed, run this from the unzipped **Cyrus in
Polytonic Greek** folder.

```sh
python3 - <<'PY'
import subprocess, unicodedata as u

pdf = "Archive/Xenophon - Anabasis I.pdf"
page = subprocess.run(["pdftotext", "-f", "2", "-l", "2", pdf, "-"],
                      capture_output=True, text=True, check=True).stdout

def bare(s):
    return "".join(c for c in u.normalize("NFD", s) if not u.combining(c))

phrase = u.normalize("NFC", "μυρίους δαρεικούς")
forms = {
    "composed": phrase,
    "decomposed": u.normalize("NFD", phrase),
    "oxia": phrase.replace("\u03af", "\u1f77").replace("\u03cd", "\u1f7b"),
    "no accents": bare(phrase),
}
for name, query in forms.items():
    print(name,
          query in page,
          u.normalize("NFC", query) in u.normalize("NFC", page),
          bare(query) in bare(page))
PY
```

The three columns show an exact comparison, a comparison after Unicode
normalization (NFC) and a comparison with all marks removed. With Poppler
26.07.0 the results are:

| Form of the search | Exact | Normalized | Marks removed |
| --- | --- | --- | --- |
| Composed letters, as the pack stores them | found | found | found |
| Letter followed by separate marks | missed | found | found |
| Acute accents entered as *oxia* code points | missed | found | found |
| Typed without accents | missed | missed | found |

If a phrase you can see on the page returns no result, check how your search
tool treats these forms before concluding that the phrase is absent.

## See what removing the marks costs

Open page 2 and find line 20, **μᾶλλον ἢ Τισσαφέρνην ἄρχειν αὐτῶν, καὶ ἡ
μήτηρ**. Here **ἢ** means “than” and **ἡ** means “the” (with **μήτηρ**, the
mother). Without their marks both become **η**.

In the five pages of extracted text, the whole word **η** with marks removed
occurs eight times. Those eight are three **ἡ**, four **ἢ** and one **ᾗ** (on
page 4). Use a search without accents to gather candidates, then read each
one on the scan before counting or quoting it. In a note, copy the Greek with
its marks and cite book, chapter, section and printed page. This line is
*Anabasis* 1.1.8, page 2.

These results compare the text extracted from the bundled PDF. A PDF viewer or
database may normalize or ignore accents on its own, so try the same four forms
in the tool you use. See **CREDITS.md** in the download for the edition and scans.
