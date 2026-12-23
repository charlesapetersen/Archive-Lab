# How many times does this source name cholera?

Use the [Cholera in Meiji Japan download](cholera-in-meiji-japan.zip?raw=true)
to build a list of places where five spreads name the disease. A search can
start the list. The printed pages show what still needs adding.

1. Unzip the download and open the three PDFs in **Archive**. Search each one
   for **コレラ**, then for **虎列刺**. Record the publication, PDF page and
   spelling of every passage you find.
2. Check your list against the scans. The table counts each spelling in the
   main printed text and in the searchable layer.

   | Publication | PDF page | コレラ | 虎列刺 |
   | --- | --- | --- | --- |
   | 1877 Cholera Notices | 1 | 1 | 5 |
   | 1877 Cholera Notices | 2 | 0 | 1 |
   | 1878 Hospital Guide | 1 | 1 | 0 |
   | 1884 Cholera Prevention Song | 1 | 0 | 2 |
   | 1884 Cholera Prevention Song | 2 | 0 | 1 |
   | Total | | 2 | 9 |

3. On PDF page 1 of the song, look at the left leaf. In the **ゐ** verse, find
   **流行病** (epidemic disease) and read the small guide beside it:
   **これらびやう**, “cholera disease.” Neither of your two searches finds this
   passage, and the searchable text leaves out the small guides. Add it to your
   list from the scan.
4. Now look beside each **虎列刺** in the song. The guide reads **これら**, in
   hiragana. In your notes, keep the characters printed in the main column and
   the reading beside them in separate fields.
5. The opening verses on the right leaf of the same page also print **これら**,
   which can mean “these.” Read the **ほ** and **へ** verses and decide whether
   the song is also playing on the disease name. Mark a reading of this kind as
   your interpretation.

## An added space can hide a match

If you extract text with Poppler, run this in the **Archive** folder:

```sh
pdftotext -raw -f 1 -l 1 "1884 Cholera Prevention Song.pdf" - | grep -c 虎列刺
```

With Poppler 26.07.0 the count is 0, although the scan prints the name twice.
The extracted text has a space inside each name. Remove spaces before counting.

```sh
pdftotext -raw -f 1 -l 1 "1884 Cholera Prevention Song.pdf" - | tr -d ' ' | grep -o 虎列刺 | wc -l
```

This gives 2. Removing spaces can also join separate words, so check each result
on the scan.
