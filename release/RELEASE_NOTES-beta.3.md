# Draft · Archive Lab 1.0.0-beta.3

Archive Lab helps historians turn photographs and scans into a working collection they can search,
read, and cite. This draft summarizes the user-facing changes since Beta 2.

## What’s new since Beta 2

- **Scanned PDFs mode.** Work directly with scanned books, articles, and pre-compressed PDFs headed
  for Zotero or a general PDF reader. A guided three-step **Set up Scanned PDFs** wizard picks a
  reader, destination, and size settings. Options include **Split facing-page spreads** (with page
  order and a reachable **Stop** button during review), **per-page-kind readers** (leaving any kind
  on **Default reader** uses your main reader), optional annotation preservation, footnote/contents
  linking, and **Resume unfinished…** crash-resume for long books.
- **Unified Setup Wizard.** Describe your materials, languages, scripts, era, and budget to see a
  live reading plan and estimate. The wizard routes model and effort from your preference, era, and
  script mix (Low by default, Medium for difficult historical handwriting), and clearly flags when a
  route lacks complete public measurements for your requested material instead of substituting an
  unrelated score.
- **Settings organized by task.** **Settings** (⌘,) groups every option into one home tab with
  **Search Settings** across all tabs. The window now has eight tabs in toolbar order — **General**,
  **Processing**, **Output**, **Capture**, **Models**, **Subscriptions**, **APIs**, and
  **Advanced** — separating subscription sign-ins and API keys from the original six tabs.
- **Sideways box and folder labels on by default.** When Collection ID is enabled, **Find sideways
  box and folder photos** in **Settings ▸ Processing** now starts on so box and folder labels
  photographed sideways or upside down are checked at all four turns instead of being mistaken for
  document pages.
- **Gemini through Antigravity (`agy`) guidance.** There is no single fixed default between Gemini
  Helium and Gemini Hydrogen. Use **Gemini Helium** for clear printed, typed, modern Latin, and
  East or Southeast Asian printed pages (it saves weekly quota where it ties Hydrogen). Use
  **Gemini Hydrogen** for Hebrew, handwritten ledgers, and harder non-Latin scripts. Keep **Low**
  as the default effort and use **Medium** for difficult historical handwriting; avoid **High**.
- **Optional Agent Tools download.** The main DMG now contains only **Archive Processor**,
  **Archive Reader**, and **Archive Notebook** (plus the **Applications** shortcut). If you want to
  connect an AI client, download the separate `ArchiveLab-Agent-Tools-<version>.zip` beside the DMG.
  [Agent Tools instructions](../README.md#archive-lab-with-an-agent)

## Install and try it

Use an Apple silicon Mac (M1 or later) with macOS 14 Sonoma or later. Open the disk image provided
by the organizer, drag **Archive Processor**, **Archive Reader**, and **Archive Notebook** into
**Applications**, and open them there.
On Android 8 or newer, use the signed installer provided by the organizer. On iPhone with iOS 17 or
newer, open the invitation in Apple’s **TestFlight** app.
[Quick Start](../docs/QUICK_START.md) · [Archive Processor guide](../ArchiveProcessor/README.md) · [Settings Handbook](../ArchiveProcessor/REFERENCE.md#settings-handbook) · [Practice scans](../docs/sample-mini-archive.zip?raw=true)

Use copies of your materials or the practice scans. Please tell us what you tried, what you
expected, and what happened. On the Mac choose **Help ▸ Report a Bug / Send Feedback…** or
**Help ▸ Export Logs…**, and check attachments for private material before sending.
[Tester guide](BETA_INVITE.md)
