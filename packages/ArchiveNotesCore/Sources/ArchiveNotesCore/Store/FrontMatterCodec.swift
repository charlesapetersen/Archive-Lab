import Foundation
import ArchiveCore

/// Hand-rolled strict YAML front-matter (de)serializer for the locked
/// Archive Notes schema (00-overview §5). Round-trip preserves unknown keys
/// verbatim and emits a stable canonical field order.
public enum FrontMatterCodec {

    public enum CodecError: Error, Sendable {
        case missingFrontMatter
        case unterminatedFrontMatter
        case missingId
    }

    // MARK: - Decode

    public static func decode(_ text: String) throws -> Item {
        let (frontMatterLines, body) = try splitFrontMatter(text)

        let fields = parseFrontMatter(frontMatterLines)
        let (leadingText, blocks) = BlockParser.parse(body)

        guard let idStr = fields.id, let id = UUID(uuidString: idStr) else {
            throw CodecError.missingId
        }

        return Item(
            id: id,
            kind: Item.Kind(rawValue: fields.kind ?? "note") ?? .note,
            title: fields.title ?? "",
            date: fields.date,
            datePrecision: fields.datePrecision.flatMap(Item.DatePrecision.init(rawValue:)),
            dateUncertain: fields.dateUncertain,
            quality: fields.quality,
            tags: fields.tags,
            zotero: fields.zotero,
            roundup: fields.roundup,
            created: fields.created ?? Date(),
            modified: fields.modified ?? Date(),
            schema: fields.schema,
            blocks: blocks,
            unknownFrontMatter: fields.unknownKeys,
            trailingBodyRaw: leadingText,
            sentWith: fields.sentWith,
            sentWithUncertain: fields.sentWith != nil && fields.sentWithUncertain,
            additionalDates: fields.additionalDates,
            unparsedAdditionalDates: fields.unparsedAdditionalDates,
            displayCalendar: fields.displayCalendar,
            related: distinctRelatedIDs(fields.related),
            unparsedZotero: fields.unparsedZotero
        )
    }

    // MARK: - Encode

    public static func encode(_ item: Item) -> String {
        var lines: [String] = ["---"]

        lines.append("schema: \(item.schema)")
        lines.append("id: \(item.id.uuidString.lowercased())")
        lines.append("kind: \(item.kind.rawValue)")
        lines.append("title: \(quoteScalar(item.title))")

        if let date = item.date {
            lines.append("date: \(quoteScalar(date))")
        }
        if let dp = item.datePrecision {
            lines.append("date_precision: \(dp.rawValue)")
        }
        if item.date != nil {
            lines.append("date_uncertain: \(item.dateUncertain)")
        }

        // Dates beyond the primary date. The key is omitted entirely when
        // there is nothing to say; entries this build could not interpret follow verbatim.
        let inline = item.unparsedAdditionalDates.filter { $0.key == Self.inlineAdditionalDatesKey }
        let entries = item.unparsedAdditionalDates.filter { $0.key != Self.inlineAdditionalDatesKey }
        // Lines with no `- ` opener of their own (a duplicated `additional_dates:` key whose block starts
        // mid-entry) are read back as part of whatever entry they follow, so they go first, where they
        // read back alone; written after an entry they merged into it and the file changed on the next
        // save (W40.notes-dup-additional-dates).
        let headless = entries.filter { !isListEntryOpener($0.rawLines.first ?? "") }
        let opened = entries.filter { isListEntryOpener($0.rawLines.first ?? "") }
        if item.sentWith != nil || !item.additionalDates.isEmpty || !entries.isEmpty {
            // Match the indentation of verbatim entries so they can share the block sequence.
            let indent = opened.first?.rawLines.first.map { String($0.prefix(while: \.isWhitespace)) } ?? "  "
            let field = indent + "  "
            lines.append("additional_dates:")
            for u in headless { lines.append(contentsOf: u.rawLines) }
            if let sent = item.sentWith {
                let fm = Item.frontMatterDate(sent)
                lines.append("\(indent)- role: \(DateRole.sentWith.rawValue)")
                lines.append("\(field)date: \(quoteScalar(fm.date))")
                lines.append("\(field)precision: \(fm.precision.rawValue)")
                lines.append("\(field)uncertain: \(item.sentWithUncertain)")
            }
            for date in item.additionalDates {
                lines.append("\(indent)- date: \(quoteScalar(date.date))")
                lines.append("\(field)precision: \(date.precision.rawValue)")
                lines.append("\(field)uncertain: \(date.uncertain)")
            }
            for u in opened { lines.append(contentsOf: u.rawLines) }
        }
        // A non-block value kept whole: its raw lines already carry the `additional_dates:` key, so they
        // follow the block rather than joining it. Only a file that already had the key twice gets it
        // twice; dropping the value instead would lose what the file said.
        for u in inline { lines.append(contentsOf: u.rawLines) }

        // W24.cal1-toggle: omitted when the item is shown as stored, so an item nobody chose a calendar
        // for encodes byte-for-byte as before.
        if let cal = item.displayCalendar, cal != .standard {
            lines.append("\(Self.displayCalendarKey): \(cal.rawValue)")
        }

        if let q = item.quality {
            lines.append("quality: \(q)")
        }

        if !item.tags.isEmpty {
            lines.append("tags: \(emitFlowList(item.tags))")
        }

        if !item.related.isEmpty {
            let ids = distinctRelatedIDs(item.related).map { $0.uuidString.lowercased() }
            lines.append("related: [\(ids.joined(separator: ", "))]")
        }

        lines.append("roundup: \(item.roundup)")

        if !item.zotero.isEmpty || !item.unparsedZotero.isEmpty {
            lines.append("zotero:")
            // As for `additional_dates`: lines with no opener go first, and written entries take the
            // indentation of the verbatim ones so they share one block sequence.
            let verbatim = item.unparsedZotero.filter { isListEntryOpener($0.rawLines.first ?? "") }
            let indent = verbatim.first?.rawLines.first.map { String($0.prefix(while: \.isWhitespace)) } ?? "  "
            let field = indent + "  "
            for u in item.unparsedZotero where !isListEntryOpener(u.rawLines.first ?? "") {
                lines.append(contentsOf: u.rawLines)
            }
            for ref in item.zotero {
                lines.append("\(indent)- selectLink: \(quoteScalar(ref.selectLink))")
                lines.append("\(field)itemKey: \(quoteScalar(ref.itemKey))")
                lines.append("\(field)library: \(quoteScalar(ref.library.frontMatterValue))")
                lines.append("\(field)kind: \(ref.kind.rawValue)")
                if let pk = ref.parentKey { lines.append("\(field)parentKey: \(quoteScalar(pk))") }
                if let c = ref.citation   { lines.append("\(field)citation: \(quoteScalar(c))") }
                if let fa = ref.fetchedAt { lines.append("\(field)fetchedAt: \(formatISO(fa))") }
                for u in ref.unknown {
                    for raw in u.rawLines {
                        lines.append(reindent(raw, from: zoteroFieldColumn, to: field.count))
                    }
                }
            }
            for u in verbatim { lines.append(contentsOf: u.rawLines) }
        }

        lines.append("created: \(formatISO(item.created))")
        lines.append("modified: \(formatISO(item.modified))")

        // A `display_calendar` value this build could not read is kept verbatim — unless a calendar has
        // since been chosen, which replaces it (never two `display_calendar` keys).
        for u in item.unknownFrontMatter where !(u.key == Self.displayCalendarKey && item.displayCalendar != nil) {
            for raw in u.rawLines { lines.append(raw) }
        }

        lines.append("---")

        var result = lines.joined(separator: "\n") + "\n"

        // Joining leading prose to the first block header is `BlockParser.serialize`'s job, not ours:
        // it inserts the separating newline a header needs when the prose does not end in one
        // (`BlockParser.swift:92` — a header is only recognized at the start of a line). Appending
        // `trailingBodyRaw` here by hand and then passing `leadingText: nil` made that guard dead code
        // on the ONLY path that reaches disk (`NoteStore.saveEntry`), so a leading body with no trailing
        // newline butted straight up against `<!-- block:` and the first block was swallowed into the
        // prose on reload — provenance and all. (W3.notes-frontmatter-codec-bypasses-the-leading-text-guard.)
        result += BlockParser.serialize(leadingText: item.trailingBodyRaw, blocks: item.blocks)

        return result
    }

    // MARK: - Document split

    /// Split the document into its front-matter LINES and its body, rewriting neither.
    ///
    /// The fence is located with LF, CR LF and a lone CR all counting as one terminator
    /// (`BlockParser.splitLines`), the front matter is handed on already split into lines (that half is
    /// line-oriented — see `parseFrontMatter`), and the body is a **verbatim slice of the original
    /// text**.
    ///
    /// This replaced `text.replacingOccurrences(of: "\r\n", with: "\n")` over the WHOLE document
    /// (W3.notes-cr-line-start-fu1). That call was load-bearing only for the front matter, which is
    /// split structurally now; over the body it was destructive in two ways. It rewrote a CRLF body to
    /// LF on every read — while leaving a CR-delimited one verbatim, since `BlockParser` handles all
    /// three terminators (`W3.notes-cr-line-start`) — so the same prose came back punctuated one way
    /// or the other depending on which key the operator's other editor had written. And on MIXED
    /// endings it lost a line break per read and kept going: measured, `"A\r\r\nB"` → `"A\r\nB"` →
    /// `"A\nB"`, i.e. a blank line between two paragraphs disappearing across an autosaving editor's
    /// saves. That is the part that made this more than cosmetic.
    ///
    /// Rejected alternative, recorded because it is the tempting one: normalize as before, then map the
    /// body's offset back into the original text. Swift merges `CR LF` into ONE `Character`, so the
    /// normalized string usually has the same `count` and the offsets do line up — except at `"\r\r\n"`,
    /// where the replacement leaves `\r` and `\n` adjacent and they merge into a single grapheme,
    /// shrinking the string by one (measured: 18 characters → 17). The mapping skews silently on
    /// exactly the input this fix is about.
    ///
    /// One pre-existing crash went with the old arithmetic: a file that is just `"---"` passed the
    /// opener guard (`norm == "---"` was accepted on purpose) and then hit
    /// `index(startIndex, offsetBy: 4)` on a 3-character string, which is a precondition failure, not a
    /// thrown error — verified before this change. It has an opener and no closer, so it now reports
    /// `.unterminatedFrontMatter` like every other unclosed front matter.
    private static func splitFrontMatter(_ text: String) throws -> (frontMatter: [String], body: String) {
        let lines = BlockParser.splitLines(text)

        guard let opener = lines.first, opener == "---" else {
            throw CodecError.missingFrontMatter
        }
        guard let closerIdx = lines.dropFirst().firstIndex(of: "---") else {
            throw CodecError.unterminatedFrontMatter
        }

        let frontMatter = lines[1..<closerIdx].map(String.init)

        // The closer's `endIndex` is its terminator; stepping over it with `index(after:)` consumes
        // the whole `"\r\n"` grapheme — one line break, not two. A closer at EOF has no terminator.
        let closerEnd = lines[closerIdx].endIndex
        let body = closerEnd < text.endIndex ? String(text[text.index(after: closerEnd)...]) : ""

        return (frontMatter, body)
    }

    /// Append only serialized blocks. Retain all earlier bytes, including line endings, YAML
    /// extensions and Markdown the current parser does not recognize.
    static func appending(_ blocks: [Block], to original: String) throws -> String {
        _ = try splitFrontMatter(original)
        let separator = BlockParser.endsWithLineTerminator(original) ? "" : "\n"
        return original + separator + BlockParser.serialize(leadingText: nil, blocks: blocks)
    }

    // MARK: - Front-matter parser

    private struct ParsedFields {
        var schema: Int = 1
        var id: String?
        var kind: String?
        var title: String?
        var date: String?
        var datePrecision: String?
        var dateUncertain: Bool = false
        var sentWith: ArchiveDate?
        var sentWithUncertain: Bool = false
        var additionalDates: [DateValue] = []
        var unparsedAdditionalDates: [UnknownKey] = []
        var displayCalendar: DisplayCalendar?
        var quality: Int?
        var tags: [String] = []
        var related: [UUID] = []
        var roundup: Bool = false
        var zotero: [ZoteroRef] = []
        var unparsedZotero: [UnknownKey] = []
        var created: Date?
        var modified: Date?
        var unknownKeys: [UnknownKey] = []
    }

    private static let knownKeys: Set<String> = [
        "schema", "id", "kind", "title", "date",
        "date_precision", "date_uncertain", "additional_dates", "quality", "tags",
        "roundup", "zotero", "created", "modified", displayCalendarKey, relatedKey
    ]

    /// W24.cal1-toggle: the item's display calendar, a `DisplayCalendar` raw value.
    public static let displayCalendarKey = "display_calendar"
    public static let relatedKey = "related"

    /// Takes the region's lines rather than its text: `splitFrontMatter` has already split them on any
    /// of the three line terminators, so this half no longer needs the document normalized to LF first
    /// (W3.notes-cr-line-start-fu1 — and a CR-delimited file, which used to be rejected outright as
    /// `.missingFrontMatter`, parses as a result).
    private static func parseFrontMatter(_ lines: [String]) -> ParsedFields {
        var fields = ParsedFields()
        var i = 0

        while i < lines.count {
            let line = lines[i]
            let trimmed = line.trimmingCharacters(in: .whitespaces)
            if trimmed.isEmpty { i += 1; continue }

            guard let colonIdx = line.firstIndex(of: ":"),
                  colonIdx > line.startIndex else {
                i += 1; continue
            }

            let keyPart = line[line.startIndex..<colonIdx]
            guard !keyPart.contains(" "), !keyPart.isEmpty else { i += 1; continue }
            let key = String(keyPart)
            let valuePart = String(line[line.index(after: colonIdx)...]).trimmingCharacters(in: .whitespaces)

            guard knownKeys.contains(key) else {
                var j = i + 1
                // Empty lines can separate paragraphs or be part of a trailing `|+` value.
                // Keep them with the indented lines or unindented list entries up to the next unindented content.
                while j < lines.count && (lines[j].isEmpty || isIndented(lines[j]) || blockContinues(lines, at: j)) {
                    j += 1
                }
                fields.unknownKeys.append(UnknownKey(key: key, rawLines: Array(lines[i..<j])))
                i = j
                continue
            }

            switch key {
            case "schema":
                fields.schema = Int(valuePart) ?? 1
                i += 1

            case "id":
                fields.id = unquoteScalar(valuePart)
                i += 1

            case "kind":
                fields.kind = unquoteScalar(valuePart)
                i += 1

            case "title":
                fields.title = unquoteScalar(valuePart)
                i += 1

            case "date":
                fields.date = unquoteScalar(valuePart)
                i += 1

            case "date_precision":
                fields.datePrecision = unquoteScalar(valuePart)
                i += 1

            case "date_uncertain":
                fields.dateUncertain = parseBool(valuePart)
                i += 1

            case "additional_dates":
                i += parseAdditionalDates(valuePart, lines: lines, from: i, into: &fields)

            case displayCalendarKey:
                // A value this build does not read — a newer calendar, a typo, a block value with
                // indented lines — is kept verbatim, continuation lines included, and the item shows
                // as stored.
                var rawLines = [line]
                var j = i + 1
                while blockContinues(lines, at: j) {
                    rawLines.append(lines[j])
                    j += 1
                }
                if rawLines.count == 1, let cal = DisplayCalendar(rawValue: unquoteScalar(valuePart)) {
                    fields.displayCalendar = cal
                } else {
                    fields.unknownKeys.append(UnknownKey(key: key, rawLines: rawLines))
                }
                i = j

            case "quality":
                fields.quality = Int(valuePart)
                i += 1

            case "tags":
                let (list, consumed) = parseList(valuePart, lines: lines, from: i)
                fields.tags = list
                i += consumed

            case relatedKey:
                var end = i + 1
                while blockContinues(lines, at: end) { end += 1 }
                if end == i + 1, let ids = parseRelatedIDs(valuePart) {
                    fields.related.append(contentsOf: ids)
                } else {
                    // Preserve an unsupported shape or value whole, including any continuation lines.
                    fields.unknownKeys.append(UnknownKey(key: key, rawLines: Array(lines[i..<end])))
                }
                i = end

            case "roundup":
                fields.roundup = parseBool(valuePart)
                i += 1

            case "zotero":
                if !valuePart.isEmpty, !valuePart.hasPrefix("#") {
                    var end = i + 1
                    while end < lines.count && (lines[end].isEmpty || isIndented(lines[end]) || blockContinues(lines, at: end)) { end += 1 }
                    if valuePart != "[]" || end > i + 1 {
                        fields.unknownKeys.append(UnknownKey(key: key, rawLines: Array(lines[i..<end])))
                    }
                    i = end
                } else {
                    i += parseZoteroBlock(lines, from: i + 1, into: &fields) + 1
                }

            case "created":
                fields.created = parseISO(unquoteScalar(valuePart))
                i += 1

            case "modified":
                fields.modified = parseISO(unquoteScalar(valuePart))
                i += 1

            default:
                i += 1
            }
        }

        return fields
    }

    private static func parseRelatedIDs(_ value: String) -> [UUID]? {
        guard value.hasPrefix("["), value.hasSuffix("]") else { return nil }
        let inner = value.dropFirst().dropLast().trimmingCharacters(in: .whitespaces)
        if inner.isEmpty { return [] }
        let entries = inner.split(separator: ",", omittingEmptySubsequences: false)
        let scalars = inner.hasSuffix(",") ? entries.dropLast() : entries[...]
        let ids = scalars.compactMap { UUID(uuidString: unquoteScalar($0.trimmingCharacters(in: .whitespaces))) }
        return ids.count == scalars.count ? ids : nil
    }

    private static func distinctRelatedIDs(_ ids: [UUID]) -> [UUID] {
        var seen = Set<UUID>()
        return ids.filter { seen.insert($0).inserted }
    }

    // MARK: - List parsing (flow + block)

    /// Returns parsed elements and how many lines were consumed (starting at `from`).
    private static func parseList(_ value: String, lines: [String], from idx: Int) -> ([String], Int) {
        if let flow = parseFlowList(value) {
            return (flow, 1)
        }
        if value.isEmpty || value.hasPrefix("#") {
            var items: [String] = []
            var j = idx + 1
            while blockContinues(lines, at: j) {
                let trimmed = lines[j].trimmingCharacters(in: .whitespaces)
                if trimmed.hasPrefix("- ") {
                    items.append(unquoteScalar(String(trimmed.dropFirst(2))))
                } else if trimmed == "-" {
                    items.append("")
                }
                j += 1
            }
            return (items, j - idx)
        }
        return ([unquoteScalar(value)], 1)
    }

    private static func parseFlowList(_ value: String) -> [String]? {
        // Scalars, not `Character`s: a combining mark would otherwise fuse with a quote, comma or escape.
        let t = value.trimmingCharacters(in: .whitespaces).unicodeScalars
        guard t.first == "[", t.last == "]" else { return nil }
        let inner = String(String.UnicodeScalarView(t.dropFirst().dropLast()))
            .trimmingCharacters(in: .whitespaces)
        if inner.isEmpty { return [] }

        var elements: [String] = []
        var current: [Unicode.Scalar] = []
        // Length of `current` up to its last scalar read inside quotes: only whitespace OUTSIDE
        // the quotes is trimmed, so a quoted element keeps an edge space (`" Draft"`; W40.e7 N11).
        var keptLength = 0
        var inDouble = false
        var inSingle = false
        var escape = false

        func isSpace(_ c: Unicode.Scalar) -> Bool { CharacterSet.whitespaces.contains(c) }
        func finish() -> String {
            var s = current
            while s.count > keptLength, let c = s.last, isSpace(c) { s.removeLast() }
            return String(String.UnicodeScalarView(s))
        }

        for ch in inner.unicodeScalars {
            if escape {
                switch ch {
                case "n": current.append("\n")
                case "r": current.append("\r")
                default: current.append(ch)
                }
                keptLength = current.count
                escape = false
                continue
            }
            if ch == "\\" && inDouble { escape = true; continue }
            if ch == "\"" && !inSingle { inDouble.toggle(); continue }
            if ch == "'" && !inDouble { inSingle.toggle(); continue }
            if ch == "," && !inDouble && !inSingle {
                elements.append(finish())
                current = []
                keptLength = 0
                continue
            }
            let quoted = inDouble || inSingle
            if !quoted && current.isEmpty && isSpace(ch) { continue }
            current.append(ch)
            if quoted { keptLength = current.count }
        }
        let last = finish()
        if !last.isEmpty || !elements.isEmpty { elements.append(last) }

        return elements.filter { !$0.isEmpty }
    }

    // MARK: - additional_dates (W37.dual-date)

    private static let knownAdditionalDateKeys: Set<String> = ["role", "date", "precision", "uncertain"]
    /// `UnknownKey.key` of a kept entry whose role is `sent_with`, so a user edit of that role can retire
    /// it (otherwise clearing the date would let a second hand-written entry take its place on reload).
    public static let sentWithAdditionalDateKey = "additional_dates.sent_with"
    /// `UnknownKey.key` of a whole non-block `additional_dates:` value kept verbatim (header line included).
    public static let inlineAdditionalDatesKey = "additional_dates.inline"
    private static let strictBools: Set<String> = ["true", "false", "yes", "no", "on", "off"]

    /// Parse the `additional_dates:` block list starting at line `idx`; returns the lines consumed.
    /// A complete date map with no role is an additional own date. The first valid `sent_with` map
    /// remains separate. Unsupported roles, keys, and values are kept verbatim, including any
    /// non-block value other than an empty `[]`.
    private static func parseAdditionalDates(_ value: String, lines: [String], from idx: Int,
                                             into fields: inout ParsedFields) -> Int {
        var j = idx + 1
        if !value.isEmpty, !value.hasPrefix("#") {
            var raw = [lines[idx]]
            while blockContinues(lines, at: j, unindentedEntries: false) { raw.append(lines[j]); j += 1 }
            if value != "[]" || raw.count > 1 {
                fields.unparsedAdditionalDates.append(UnknownKey(key: inlineAdditionalDatesKey, rawLines: raw))
            }
            return j - idx
        }

        var entryLines: [String] = []
        var entry: [String: String] = [:]
        var entryHasUnknownKey = false
        var entryIndent: Int?

        func flushEntry() {
            defer { entryLines = []; entry = [:]; entryHasUnknownKey = false }
            // A gap before the next entry is not part of this one, and would not survive a second save.
            while let last = entryLines.last, isBlankOrComment(last) { entryLines.removeLast() }
            guard !entryLines.isEmpty else { return }
            let isSentWith = entry["role"] == DateRole.sentWith.rawValue
            if !entryHasUnknownKey, let date = entry["date"],
               let precision = entry["precision"].flatMap(Item.DatePrecision.init(rawValue:)),
               entry["uncertain"].map({ strictBools.contains($0.lowercased()) }) ?? true {
                let uncertain = entry["uncertain"].map(parseBool) ?? false
                if entry["role"] == nil, let value = DateValue(date: date, precision: precision, uncertain: uncertain) {
                    fields.additionalDates.append(value)
                    return
                }
                if isSentWith, fields.sentWith == nil, let value = Item.archiveDate(date, precision: precision) {
                    fields.sentWith = value
                    fields.sentWithUncertain = uncertain
                    return
                }
            }
            let key = isSentWith ? sentWithAdditionalDateKey : "additional_dates"
            fields.unparsedAdditionalDates.append(UnknownKey(key: key, rawLines: entryLines))
        }

        func take(_ pair: String) {
            guard let (k, v) = parseKV(pair) else { entryHasUnknownKey = true; return }
            if knownAdditionalDateKeys.contains(k), entry[k] == nil { entry[k] = v }
            else { entryHasUnknownKey = true }
        }

        // YAML also permits the list markers at the same indentation as the key.
        while blockContinues(lines, at: j) {
            let trimmed = lines[j].trimmingCharacters(in: .whitespaces)
            // A deeper `- ` is text or a list inside the current entry.
            let indent = leadingWhitespace(lines[j])
            if isListEntryOpener(lines[j]), indent <= entryIndent ?? indent {
                entryIndent = entryIndent ?? indent
                flushEntry()
                entryLines = [lines[j]]
                if trimmed.count > 2 { take(String(trimmed.dropFirst(2))) }
            } else if trimmed.isEmpty || lines[j].hasPrefix("#") {
                // Kept for a verbatim entry's block text, but says nothing about the date.
                if !entryLines.isEmpty { entryLines.append(lines[j]) }
            } else {
                // A continuation line before any `- ` opener still belongs to the key: keep it.
                if entryLines.isEmpty { entryHasUnknownKey = true }
                entryLines.append(lines[j])
                take(trimmed)
            }
            j += 1
        }
        flushEntry()
        return j - idx
    }

    // MARK: - Zotero nested map parsing

    private static let knownZoteroKeys: Set<String> = [
        "selectLink", "itemKey", "library", "kind", "parentKey", "citation", "fetchedAt"
    ]

    /// The column `ZoteroRef.unknown` lines are stored at, whatever the file's indentation was.
    private static let zoteroFieldColumn = 4

    /// Parse the `zotero:` block list starting at line `start`; returns the lines consumed. An entry this
    /// build cannot represent exactly is kept verbatim (S-458).
    private static func parseZoteroBlock(_ lines: [String], from start: Int,
                                         into fields: inout ParsedFields) -> Int {
        var entry: [String] = []
        var entryIndent: Int?

        func flushEntry() {
            defer { entry = [] }
            guard entry.contains(where: { !$0.trimmingCharacters(in: .whitespaces).isEmpty }) else { return }
            if let ref = zoteroRef(from: entry) {
                fields.zotero.append(ref)
            } else {
                fields.unparsedZotero.append(UnknownKey(key: "zotero", rawLines: entry))
            }
        }

        var j = start
        // Blank lines, comments and unindented `- ` markers do not end the block.
        while j < lines.count {
            let line = lines[j]
            guard line.trimmingCharacters(in: .whitespaces).isEmpty || line.hasPrefix("#")
                    || isIndented(line) || isListEntryOpener(line) else { break }
            if isListEntryOpener(line) {
                // A deeper `- ` is a list inside the current entry, not the next entry.
                let indent = leadingWhitespace(line)
                if indent <= entryIndent ?? indent {
                    flushEntry()
                    entryIndent = entryIndent ?? indent
                }
            }
            entry.append(line)
            j += 1
        }
        flushEntry()
        return j - start
    }

    /// The reference one list entry describes, or nil when reading it would lose something it says.
    private static func zoteroRef(from entry: [String]) -> ZoteroRef? {
        guard let marker = entry.first, isListEntryOpener(marker) else { return nil }
        let content = marker.dropFirst(leadingWhitespace(marker) + 1).drop(while: \.isWhitespace)
        var body = Array(entry.dropFirst())
        let column: Int
        if content.isEmpty {
            guard let next = body.first(where: { !$0.trimmingCharacters(in: .whitespaces).isEmpty }) else {
                return nil
            }
            column = leadingWhitespace(next)
        } else {
            column = marker.count - content.count
            body.insert(String(repeating: " ", count: column) + content, at: 0)
        }

        var values: [String: String] = [:]
        var unknown: [UnknownKey] = []
        // Index of the unknown key that deeper and blank lines continue; a known key takes none.
        var continued: Int?
        for line in body {
            let trimmed = line.trimmingCharacters(in: .whitespaces)
            let shifted = reindent(line, from: column, to: zoteroFieldColumn)
            let indent = leadingWhitespace(line)
            let continues = trimmed.isEmpty || indent > column
                || (indent == column && isListEntryOpener(line))
            if let index = continued, continues {
                unknown[index] = UnknownKey(key: unknown[index].key, rawLines: unknown[index].rawLines + [shifted])
            } else if trimmed.isEmpty {
                continue
            } else if !continues, trimmed.hasPrefix("#") {
                continued = nil
                let comment = String(repeating: " ", count: zoteroFieldColumn) + trimmed
                unknown.append(UnknownKey(key: "#", rawLines: [comment]))
            } else {
                guard !continues, indent == column, let (k, v) = parseKV(trimmed) else { return nil }
                if knownZoteroKeys.contains(k), values[k] == nil {
                    // A block scalar's text is on the following lines, which a known key cannot hold.
                    let raw = trimmed.drop(while: { $0 != ":" }).dropFirst().drop(while: \.isWhitespace)
                    if raw.hasPrefix("|") || raw.hasPrefix(">") { return nil }
                    values[k] = v
                    continued = nil
                } else {
                    unknown.append(UnknownKey(key: k, rawLines: [shifted]))
                    continued = unknown.count - 1
                }
            }
        }

        guard let selectLink = values["selectLink"], let itemKey = values["itemKey"],
              let library = values["library"],
              library.caseInsensitiveCompare("library") == .orderedSame || Int(library) != nil,
              let kind = ZoteroRefKind(rawValue: values["kind"] ?? "item") else { return nil }
        let fetchedAt = values["fetchedAt"].flatMap(parseISO)
        if values["fetchedAt"] != nil, fetchedAt == nil { return nil }
        return ZoteroRef(selectLink: selectLink, itemKey: itemKey,
                         library: ZoteroLibrary.from(frontMatter: library), kind: kind,
                         parentKey: values["parentKey"], citation: values["citation"],
                         fetchedAt: fetchedAt, unknown: unknown)
    }

    private static func leadingWhitespace(_ line: String) -> Int {
        line.prefix(while: \.isWhitespace).count
    }

    /// Move a line from one field column to another, keeping its indentation relative to the field.
    private static func reindent(_ line: String, from: Int, to: Int) -> String {
        let indent = leadingWhitespace(line)
        guard from != to, indent < line.count else { return line }
        return String(repeating: " ", count: max(to, indent - from + to)) + line.dropFirst(indent)
    }

    // MARK: - Helpers

    /// A line that starts a block-list entry, the test `parseAdditionalDates` splits entries on.
    private static func isListEntryOpener(_ line: String) -> Bool {
        let trimmed = line.trimmingCharacters(in: .whitespaces)
        return trimmed.hasPrefix("- ") || trimmed == "-"
    }

    private static func isBlankOrComment(_ line: String) -> Bool {
        line.hasPrefix("#") || line.trimmingCharacters(in: .whitespaces).isEmpty
    }

    /// Whether a block value goes on at `j`. Blank lines and unindented comments do not end it when more
    /// of it follows them (S-459).
    private static func blockContinues(_ lines: [String], at j: Int, unindentedEntries: Bool = true) -> Bool {
        guard j < lines.count, let next = lines[j...].first(where: { !isBlankOrComment($0) }) else { return false }
        return isIndented(next) || (unindentedEntries && isListEntryOpener(next))
    }

    private static func isIndented(_ line: String) -> Bool {
        guard let first = line.first else { return false }
        return first == " " || first == "\t"
    }

    private static func parseKV(_ s: String) -> (String, String)? {
        guard let idx = s.firstIndex(of: ":") else { return nil }
        let key = s[s.startIndex..<idx].trimmingCharacters(in: .whitespaces)
        guard !key.isEmpty else { return nil }
        let val = s[s.index(after: idx)...].trimmingCharacters(in: .whitespaces)
        return (key, unquoteScalar(val))
    }

    private static func parseBool(_ s: String) -> Bool {
        let lower = s.lowercased().trimmingCharacters(in: .whitespaces)
        return lower == "true" || lower == "yes" || lower == "on"
    }

    // MARK: - Scalar quoting

    public static func unquoteScalar(_ s: String) -> String {
        let t = s.trimmingCharacters(in: .whitespaces)
        if t.count >= 2 {
            let scalars = t.unicodeScalars
            if scalars.first == "\"", scalars.last == "\"" {
                // Read escapes once so an escaped backslash followed by n or r stays literal.
                var contents = scalars.dropFirst().dropLast().makeIterator()
                var decoded = String.UnicodeScalarView()
                while let scalar = contents.next() {
                    guard scalar == "\\", let escaped = contents.next() else {
                        decoded.append(scalar)
                        continue
                    }
                    switch escaped {
                    case "n": decoded.append("\n")
                    case "r": decoded.append("\r")
                    case "\\", "\"": decoded.append(escaped)
                    default:
                        decoded.append(scalar)
                        decoded.append(escaped)
                    }
                }
                return String(decoded)
            }
            if t.hasPrefix("'") && t.hasSuffix("'") {
                return String(t.dropFirst().dropLast())
                    .replacingOccurrences(of: "''", with: "'")
            }
        }
        return t
    }

    public static func quoteScalar(_ s: String) -> String {
        needsQuoting(s) ? doubleQuoted(s) : s
    }

    /// The front-matter parser reads one physical line per field, so terminators are escaped.
    private static func doubleQuoted(_ s: String) -> String {
        let escaped = s
            .replacingOccurrences(of: "\\", with: "\\\\", options: .literal)
            .replacingOccurrences(of: "\"", with: "\\\"", options: .literal)
            .replacingOccurrences(of: "\r", with: "\\r", options: .literal)
            .replacingOccurrences(of: "\n", with: "\\n", options: .literal)
        return "\"\(escaped)\""
    }

    private static let yamlLiterals: Set<String> = [
        "true", "false", "null", "~", "yes", "no", "on", "off",
        "True", "False", "Null", "Yes", "No", "On", "Off",
        "TRUE", "FALSE", "NULL", "YES", "NO", "ON", "OFF",
    ]

    private static func needsQuoting(_ s: String) -> Bool {
        if s.isEmpty { return true }
        if yamlLiterals.contains(s) { return true }
        let first = s.first!
        let indicators: Set<Character> = ["!", "&", "*", "?", "|", ">", "%", "@", "`", "\"", "'", "#", ",", "[", "]", "{", "}"]
        if indicators.contains(first) { return true }
        if first == ":" && s.count > 1 && s[s.index(after: s.startIndex)] == " " { return true }
        if first == "-" && s.count > 1 && s[s.index(after: s.startIndex)] == " " { return true }
        // `decode` trims an unquoted value with `.whitespaces` (space, tab, and every Zs
        // character such as NBSP), so any of those at an edge is quoted to survive the round-trip.
        if let head = s.unicodeScalars.first, let tail = s.unicodeScalars.last,
           CharacterSet.whitespaces.contains(head) || CharacterSet.whitespaces.contains(tail) { return true }
        if s.contains(": ") || s.contains(" #") || BlockParser.containsLineTerminator(s) { return true }
        return false
    }

    private static func needsQuotingInFlow(_ s: String) -> Bool {
        if needsQuoting(s) { return true }
        // A quote char anywhere in an UNquoted flow element is treated as a delimiter by
        // `parseFlowList` (it toggles in-single/in-double state mid-stream), which drops a
        // single-quote (e.g. a tag "O'Brien" → "OBrien") or merges elements across a stray
        // double-quote. Double-quoting the element (quoteFlowElement escapes `\` and `"`) makes
        // the parser treat both quote kinds as literal content. (Found by NotesFrontMatterTests fuzz.)
        return s.unicodeScalars.contains { ",[]\"'".unicodeScalars.contains($0) }
    }

    private static func quoteFlowElement(_ s: String) -> String {
        needsQuotingInFlow(s) ? doubleQuoted(s) : s
    }

    private static func emitFlowList(_ items: [String]) -> String {
        "[\(items.map { quoteFlowElement($0) }.joined(separator: ", "))]"
    }

    // MARK: - ISO-8601 dates

    private static let isoWhole = Date.ISO8601FormatStyle()
    private static let isoFractional = Date.ISO8601FormatStyle(includingFractionalSeconds: true)

    private static func parseISO(_ s: String) -> Date? {
        (try? isoWhole.parse(s)) ?? (try? isoFractional.parse(s))
    }

    private static func formatISO(_ d: Date) -> String {
        isoWhole.format(d)
    }
}
