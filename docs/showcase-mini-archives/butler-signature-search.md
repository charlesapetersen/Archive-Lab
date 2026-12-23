# Find General Butler's orders

Download [Louisiana's Civil War in French](louisianas-civil-war-in-french.zip?raw=true)
and unzip it into a local folder. *Le Meschacébé* printed Union military orders
in French. You want to collect those issued in the name of Major General Butler.
A search for **Butler** is the obvious start, and it leaves most of them out.

With Poppler installed, run this from the unzipped
**Louisiana's Civil War in French** folder.

```sh
for f in Archive/*.pdf; do pdftotext "$f" - | grep -H --label="$f" -E 'Butler|Batler'; done
```

With Poppler 26.07.0, **Butler** appears in six places. Two are signature lines
and four are mentions of the general in news items. **Batler** appears in five
more places, all signature lines. The scans print **Butler** in each of them.

Open each page and check these seven signature lines, which begin
**Par ordre du**.

| Issue | Where to look | Name in the searchable text |
| --- | --- | --- |
| July 19 | First column, about a quarter of the way down | Batler |
| July 19 | Same column, a little lower | Butler |
| August 2 | First column, about a quarter of the way down | Batler |
| August 2 | Same column, about two-fifths down | Butler |
| August 2 | Same column, about halfway down | Batler |
| August 9 | Second column, a little over a quarter of the way down | Batler |
| August 23 | First column, about two-thirds down | Batler |

Searching for **major-général** instead brings in other officers. The August 23
front page also has an order in the name of **U. S. Grant**, about halfway down
the first column. Read the signature on the scan before assigning an order to
either general.

When you record an order, give the issue date, page, heading and the signature
as printed. Note the search spelling that led you there separately, so someone
repeating your search can find it. These seven lines are the ones checked for
this exercise. Read the columns yourself before saying a set of orders is
complete.
