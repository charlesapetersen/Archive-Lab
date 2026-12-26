import XCTest
@testable import ArchiveNotes
import ArchiveNotesCore

final class FrontMatterCodecTests: XCTestCase {

    func testRelatedNotesRoundTripInOrderAndLeaveLegacyNotesUnchanged() throws {
        let first = try XCTUnwrap(UUID(uuidString: "AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA"))
        let second = try XCTUnwrap(UUID(uuidString: "BBBBBBBB-BBBB-BBBB-BBBB-BBBBBBBBBBBB"))
        let original = try FrontMatterCodec.decode(canonicalFixture)
        XCTAssertTrue(original.related.isEmpty)
        XCTAssertFalse(FrontMatterCodec.encode(original).contains("\nrelated:"))

        let linkedMarkdown = canonicalFixture.replacingOccurrences(of: "\nroundup:",
            with: "\nrelated: ['\(second)', \(first), \(second),]\nroundup:")
        var linked = try FrontMatterCodec.decode(linkedMarkdown)
        XCTAssertEqual(linked.related, [second, first])
        XCTAssertEqual(linked.blocks, original.blocks)

        let canonical = FrontMatterCodec.encode(linked)
        XCTAssertTrue(canonical.contains("\nrelated: [\(second.uuidString.lowercased()), \(first.uuidString.lowercased())]\n"))
        XCTAssertEqual(try FrontMatterCodec.decode(canonical), linked)
        linked.related = []
        XCTAssertEqual(FrontMatterCodec.encode(linked), FrontMatterCodec.encode(original))
    }

    func testUnreadableRelatedFieldSurvivesAFrontMatterEdit() throws {
        for field in ["related: [AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA, unknown]", "related:\n  future: value"] {
            let input = minimalFixture.replacingOccurrences(of: "\nroundup:", with: "\n\(field)\nroundup:")
            var item = try FrontMatterCodec.decode(input)
            XCTAssertTrue(item.related.isEmpty)
            item.title = "New title"
            let encoded = FrontMatterCodec.encode(item)
            XCTAssertTrue(encoded.contains("\n\(field)\n"))
            XCTAssertEqual(try FrontMatterCodec.decode(encoded), item)
        }
    }

    // MARK: - Line terminators in flow-list tags (S-457)

    func testTagsWithLineTerminatorsRoundTripWithoutInjectingFrontMatter() throws {
        let hostile = [
            "a\n---\nbody", "x\nroundup: true", "lone\rreturn", "crlf\r\ninside",
            "\nleading", "trailing\n", "\r", "literal\\n", "slash\\\nbreak", "quo\"te\nd, [x]",
            "a\n\u{0301}b", "a\r\u{0301}b", "a,\"\u{0301}b", "\u{0301},b", "\u{0301}lead", "a]\u{0301}",
        ]
        for tag in hostile {
            var item = try FrontMatterCodec.decode(canonicalFixture)
            item.tags = [tag, "important"]
            item.roundup = false
            let encoded = FrontMatterCodec.encode(item)
            let decoded = try FrontMatterCodec.decode(encoded)
            XCTAssertEqual(decoded.tags, item.tags, "tag: \(tag.debugDescription)")
            XCTAssertEqual(decoded, item, "tag: \(tag.debugDescription)")
            XCTAssertEqual(FrontMatterCodec.encode(decoded), encoded, "tag: \(tag.debugDescription)")
        }
    }

    // MARK: - Zotero block preservation (S-458)

    private let zoteroEntry = """
          - selectLink: zotero://select/library/items/ABCD1234
            itemKey: ABCD1234
            library: library
            kind: item
        """

    /// Decodes a note with this `zotero:` block, saves it twice, and returns the two decoded items.
    private func roundTripZotero(_ block: String, value: String = "",
                                 file: StaticString = #filePath, line: UInt = #line) throws -> (Item, String) {
        let input = minimalFixture.replacingOccurrences(of: "\nroundup:",
            with: "\nzotero:\(value)\(block.isEmpty ? "" : "\n")\(block)\nroundup:")
        let first = try FrontMatterCodec.decode(input)
        let saved = FrontMatterCodec.encode(first)
        let second = try FrontMatterCodec.decode(saved)
        XCTAssertEqual(second, first, saved, file: file, line: line)
        XCTAssertEqual(FrontMatterCodec.encode(second), saved, file: file, line: line)
        return (second, saved)
    }

    func testZoteroUnknownKeyOnOpenerLineSurvivesTwoSaves() throws {
        let block = "  - futureKey: foo\n" + zoteroEntry.replacingOccurrences(of: "  - ", with: "    ")
        let (item, saved) = try roundTripZotero(block)
        XCTAssertEqual(item.zotero.map(\.itemKey), ["ABCD1234"])
        XCTAssertEqual(item.zotero.first?.unknown.map(\.key), ["futureKey"])
        XCTAssertTrue(saved.contains("\n    futureKey: foo\n"), saved)
    }

    func testZoteroBlankLineBetweenEntriesKeepsBoth() throws {
        let second = zoteroEntry.replacingOccurrences(of: "ABCD1234", with: "WXYZ5678")
        let (item, _) = try roundTripZotero(zoteroEntry + "\n\n" + second)
        XCTAssertEqual(item.zotero.map(\.itemKey), ["ABCD1234", "WXYZ5678"])
    }

    func testZoteroEntriesThisBuildCannotReadAreKeptVerbatim() throws {
        let unreadable = [
            "  - selectLink: zotero://select/library/items/PART0001\n    citation: \"Partial entry\"",
            "  - futureKey: only",
            "  - selectLink: zotero://x\n    itemKey: K\n    library: library\n    kind: annotation",
            "  - selectLink: zotero://x\n    itemKey: K\n    library: shared\n    kind: item",
            "  - selectLink: zotero://x\n    itemKey: K\n    library: library\n    fetchedAt: yesterday",
            "  - selectLink: zotero://x\n    itemKey: K\n    library: library\n    citation: |\n      Two\n      lines",
            "  - selectLink: zotero://x\n    itemKey: K\n    library: library\n    citation: |\n      # Heading",
            "  - selectLink: zotero://x\n    itemKey: K\n    library: library\n    citation: >-",
        ]
        for entry in unreadable {
            for block in [entry + "\n" + zoteroEntry, zoteroEntry + "\n" + entry, entry] {
                let (_, saved) = try roundTripZotero(block)
                XCTAssertTrue(saved.contains("\n\(entry)\n"), "\(block)\n---\n\(saved)")
            }
        }
    }

    func testZoteroNestedUnknownValueSurvives() throws {
        let nested = "    extra:\n      - first\n      - second: 2"
        let (item, saved) = try roundTripZotero(zoteroEntry + "\n" + nested)
        XCTAssertEqual(item.zotero.count, 1)
        XCTAssertTrue(saved.contains("\n\(nested)\n"), saved)
    }

    func testZoteroUnindentedListAndInlineValueAreNotDropped() throws {
        let unindented = zoteroEntry.split(separator: "\n").map { String($0.dropFirst(2)) }.joined(separator: "\n")
        XCTAssertEqual(try roundTripZotero(unindented).0.zotero.map(\.itemKey), ["ABCD1234"])

        let inline = " [{selectLink: zotero://x}]"
        let (_, saved) = try roundTripZotero("", value: inline)
        XCTAssertTrue(saved.contains("\nzotero:\(inline)\n"), saved)

        let scalar = " |\n  line 1\n\n  line: 2"
        let kept = try roundTripZotero("", value: scalar).1
        XCTAssertTrue(kept.contains("\nzotero:\(scalar)\n"), kept)
    }

    // MARK: - Fixtures

    /// The canonical §5 example (note with zotero + two blocks).
    private let canonicalFixture = """
        ---
        schema: 1
        id: 7f3a9c21-4b2e-4d1a-9c33-8e5f0a1b2c3d
        kind: note
        title: Moore on Intel culture
        date: 1968
        date_precision: year
        date_uncertain: false
        quality: 3
        tags: [Silicon Valley, Intel, Corporate Culture]
        roundup: false
        zotero:
          - selectLink: zotero://select/library/items/ABCD1234
            itemKey: ABCD1234
            library: library
            kind: item
            citation: "Moore, Gordon E. Oral History. Chemical Heritage Foundation, 2001."
        created: 2026-07-10T21:00:00Z
        modified: 2026-07-10T21:05:00Z
        ---
        <!-- block: reader-page
             link: archivereader://reveal?root=7F3A&rel=SV/Business/Moore.pdf&page=41
             display: "Gordon E. Moore Oral History - p. 41"
             thumb: assets/p41-thumb.png -->
        ![Gordon E. Moore Oral History - p. 41](assets/p41-thumb.png)

        Moore says he and Noyce were **responsible** for Intel's early egalitarian culture...

        <!-- block: freeform -->
        My own gloss: this cuts against the "Noyce as sole culture-setter" story...

        """

    /// Minimal valid note — only required fields.
    private let minimalFixture = """
        ---
        schema: 1
        id: 00000000-0000-0000-0000-000000000001
        kind: note
        title: Untitled
        roundup: false
        created: 2026-01-01T00:00:00Z
        modified: 2026-01-01T00:00:00Z
        ---

        """

    // MARK: - Decode

    func testDecodeCanonical() throws {
        let item = try FrontMatterCodec.decode(canonicalFixture)

        XCTAssertEqual(item.id, UUID(uuidString: "7f3a9c21-4b2e-4d1a-9c33-8e5f0a1b2c3d"))
        XCTAssertEqual(item.kind, .note)
        XCTAssertEqual(item.title, "Moore on Intel culture")
        XCTAssertEqual(item.date, "1968")
        XCTAssertEqual(item.datePrecision, .year)
        XCTAssertEqual(item.dateUncertain, false)
        XCTAssertEqual(item.quality, 3)
        XCTAssertEqual(item.tags, ["Silicon Valley", "Intel", "Corporate Culture"])
        XCTAssertEqual(item.roundup, false)
        XCTAssertEqual(item.schema, 1)

        XCTAssertEqual(item.zotero.count, 1)
        let z = item.zotero[0]
        XCTAssertEqual(z.selectLink, "zotero://select/library/items/ABCD1234")
        XCTAssertEqual(z.itemKey, "ABCD1234")
        XCTAssertEqual(z.library, .user)
        XCTAssertEqual(z.kind, .item)
        XCTAssertEqual(z.citation, "Moore, Gordon E. Oral History. Chemical Heritage Foundation, 2001.")

        XCTAssertEqual(item.blocks.count, 2)
        XCTAssertEqual(item.blocks[0].kind, .readerPage)
        XCTAssertEqual(item.blocks[0].source?.link,
                       "archivereader://reveal?root=7F3A&rel=SV/Business/Moore.pdf&page=41")
        XCTAssertEqual(item.blocks[0].source?.display, "Gordon E. Moore Oral History - p. 41")
        XCTAssertEqual(item.blocks[0].source?.thumbRef, "assets/p41-thumb.png")
        XCTAssertEqual(item.blocks[1].kind, .freeform)
        XCTAssertNil(item.blocks[1].source)
    }

    /// Notes have no authors (W40.notes-remove-authors): an `authors:` line in a file is no longer a field. It is
    /// kept verbatim as any unknown key is, and the encoder never writes one of its own.
    func testAuthorsLineIsAnUnknownKey() throws {
        let text = minimalFixture.replacingOccurrences(of: "title:", with: "authors: [Gordon E. Moore]\ntitle:")
        let item = try FrontMatterCodec.decode(text)
        XCTAssertEqual(item.unknownFrontMatter, [UnknownKey(key: "authors", rawLines: ["authors: [Gordon E. Moore]"])])
        var plain = item
        plain.unknownFrontMatter = []
        XCTAssertFalse(FrontMatterCodec.encode(plain).contains("authors"))
    }

    func testDecodeMinimal() throws {
        let item = try FrontMatterCodec.decode(minimalFixture)

        XCTAssertEqual(item.id, UUID(uuidString: "00000000-0000-0000-0000-000000000001"))
        XCTAssertEqual(item.kind, .note)
        XCTAssertEqual(item.title, "Untitled")
        XCTAssertNil(item.date)
        XCTAssertNil(item.datePrecision)
        XCTAssertNil(item.quality)
        XCTAssertTrue(item.tags.isEmpty)
        XCTAssertTrue(item.zotero.isEmpty)
        XCTAssertTrue(item.blocks.isEmpty)
    }

    func testDecodeMissingIdThrows() {
        let text = """
            ---
            schema: 1
            kind: note
            title: No ID
            created: 2026-01-01T00:00:00Z
            modified: 2026-01-01T00:00:00Z
            ---

            """
        XCTAssertThrowsError(try FrontMatterCodec.decode(text))
    }

    func testDecodeNoFrontMatterThrows() {
        XCTAssertThrowsError(try FrontMatterCodec.decode("Just some text"))
    }

    func testDecodeMissingKindDefaultsNote() throws {
        let text = """
            ---
            schema: 1
            id: 00000000-0000-0000-0000-000000000002
            title: No Kind
            roundup: false
            created: 2026-01-01T00:00:00Z
            modified: 2026-01-01T00:00:00Z
            ---

            """
        let item = try FrontMatterCodec.decode(text)
        XCTAssertEqual(item.kind, .note)
    }

    func testDecodeExtract() throws {
        let text = """
            ---
            schema: 1
            id: 00000000-0000-0000-0000-000000000003
            kind: extract
            title: An Extract
            roundup: false
            created: 2026-01-01T00:00:00Z
            modified: 2026-01-01T00:00:00Z
            ---

            """
        let item = try FrontMatterCodec.decode(text)
        XCTAssertEqual(item.kind, .extract)
    }

    // MARK: - Unknown key preservation

    func testUnknownKeysPreserved() throws {
        let text = """
            ---
            schema: 1
            id: 00000000-0000-0000-0000-000000000004
            kind: note
            title: With Unknown
            future_field: some value
            roundup: false
            created: 2026-01-01T00:00:00Z
            modified: 2026-01-01T00:00:00Z
            ---

            """
        let item = try FrontMatterCodec.decode(text)
        XCTAssertEqual(item.unknownFrontMatter.count, 1)
        XCTAssertEqual(item.unknownFrontMatter[0].key, "future_field")
        XCTAssertEqual(item.unknownFrontMatter[0].rawLines, ["future_field: some value"])
    }

    func testUnknownKeyWithNestedLinesPreserved() throws {
        let text = """
            ---
            schema: 1
            id: 00000000-0000-0000-0000-000000000005
            kind: note
            title: Nested Unknown
            sources:
              - link: something
                display: "A Source"
            roundup: false
            created: 2026-01-01T00:00:00Z
            modified: 2026-01-01T00:00:00Z
            ---

            """
        let item = try FrontMatterCodec.decode(text)
        XCTAssertEqual(item.unknownFrontMatter.count, 1)
        XCTAssertEqual(item.unknownFrontMatter[0].key, "sources")
        XCTAssertEqual(item.unknownFrontMatter[0].rawLines.count, 3)

        let encoded = FrontMatterCodec.encode(item)
        XCTAssertTrue(encoded.contains("sources:"))
        XCTAssertTrue(encoded.contains("  - link: something"))
    }

    // MARK: - Round-trip (model level): decode(encode(x)) == x

    func testRoundTripModel() throws {
        let ref = Date(timeIntervalSinceReferenceDate: 804_070_200) // fixed date
        let item = Item(
            id: UUID(uuidString: "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")!,
            kind: .note,
            title: "Round-trip test: with colon",
            date: "1968-03",
            datePrecision: .month,
            dateUncertain: true,
            quality: 3,
            tags: ["History", "Silicon Valley"],
            zotero: [ZoteroRef(selectLink: "zotero://select/library/items/ABCD1234",
                               itemKey: "ABCD1234", library: .user, citation: "Cite A")],
            roundup: false,
            created: ref,
            modified: ref,
            schema: 1,
            blocks: [
                Block(kind: .readerPage, source: SourceAnchor(link: "archivereader://x", display: "Doc p.1", page: 1),
                      markdown: "Some text\n\n", unknownHeaderFields: []),
                Block(kind: .freeform, source: nil, markdown: "Free text\n", unknownHeaderFields: []),
            ],
            unknownFrontMatter: [],
            trailingBodyRaw: nil
        )

        let encoded = FrontMatterCodec.encode(item)
        let decoded = try FrontMatterCodec.decode(encoded)

        XCTAssertEqual(decoded.id, item.id)
        XCTAssertEqual(decoded.kind, item.kind)
        XCTAssertEqual(decoded.title, item.title)
        XCTAssertEqual(decoded.date, item.date)
        XCTAssertEqual(decoded.datePrecision, item.datePrecision)
        XCTAssertEqual(decoded.dateUncertain, item.dateUncertain)
        XCTAssertEqual(decoded.quality, item.quality)
        XCTAssertEqual(decoded.tags, item.tags)
        XCTAssertEqual(decoded.roundup, item.roundup)
        XCTAssertEqual(decoded.schema, item.schema)
        XCTAssertEqual(decoded.zotero.count, 1)
        XCTAssertEqual(decoded.zotero[0].selectLink, item.zotero[0].selectLink)
        XCTAssertEqual(decoded.zotero[0].citation, item.zotero[0].citation)
        XCTAssertEqual(decoded.blocks.count, 2)
        XCTAssertEqual(decoded.blocks[0].kind, .readerPage)
        XCTAssertEqual(decoded.blocks[0].source?.page, 1)
        XCTAssertEqual(decoded.blocks[1].kind, .freeform)
    }

    // MARK: - Byte-stable round-trip: encode(decode(text)) == text

    func testByteStableMinimal() throws {
        let item = try FrontMatterCodec.decode(minimalFixture)
        let reencoded = FrontMatterCodec.encode(item)
        XCTAssertEqual(reencoded, minimalFixture)
    }

    // MARK: - List parsing (flow + block style)

    func testBlockStyleList() throws {
        let text = """
            ---
            schema: 1
            id: 00000000-0000-0000-0000-000000000006
            kind: note
            title: Block List
            tags:
              - Alpha
              - Beta
              - Gamma
            roundup: false
            created: 2026-01-01T00:00:00Z
            modified: 2026-01-01T00:00:00Z
            ---

            """
        let item = try FrontMatterCodec.decode(text)
        XCTAssertEqual(item.tags, ["Alpha", "Beta", "Gamma"])
    }

    func testQuotedFlowElements() throws {
        let text = """
            ---
            schema: 1
            id: 00000000-0000-0000-0000-000000000007
            kind: note
            title: Quoted Flow
            tags: ["A, B", C]
            roundup: false
            created: 2026-01-01T00:00:00Z
            modified: 2026-01-01T00:00:00Z
            ---

            """
        let item = try FrontMatterCodec.decode(text)
        XCTAssertEqual(item.tags, ["A, B", "C"])
    }

    // MARK: - CRLF tolerance

    func testCRLFNormalized() throws {
        let text = "---\r\nschema: 1\r\nid: 00000000-0000-0000-0000-000000000008\r\nkind: note\r\ntitle: CRLF\r\nroundup: false\r\ncreated: 2026-01-01T00:00:00Z\r\nmodified: 2026-01-01T00:00:00Z\r\n---\r\n\r\n"
        let item = try FrontMatterCodec.decode(text)
        XCTAssertEqual(item.title, "CRLF")
    }

    // MARK: - Line endings are the operator's, not ours (W3.notes-cr-line-start-fu1)

    /// `decode` used to normalize `\r\n` → `\n` across the WHOLE file, so a Windows-delimited body came
    /// back rewritten — while a CR-delimited one was preserved verbatim
    /// (`NoteStoreTests.carriageReturnDelimitedBodySurvivesDiskRoundTrip` pins that half). The body is
    /// sliced out of the original text untouched now; only the front matter is split.
    func testCRLFBodyPreservedVerbatim() throws {
        let text = "---\r\nschema: 1\r\nid: 00000000-0000-0000-0000-000000000009\r\nkind: note\r\ntitle: CRLF Body\r\nroundup: false\r\ncreated: 2026-01-01T00:00:00Z\r\nmodified: 2026-01-01T00:00:00Z\r\n---\r\nLine one.\r\nLine two.\r\n"
        let item = try FrontMatterCodec.decode(text)
        XCTAssertEqual(item.title, "CRLF Body")
        XCTAssertEqual(item.trailingBodyRaw, "Line one.\r\nLine two.\r\n")
    }

    /// The reachable damage, and why this outlived "cosmetic": on MIXED endings the old whole-document
    /// rewrite lost one line break per read and kept going — `"A\r\r\nB"` → `"A\r\nB"` → `"A\nB"` — so
    /// the blank line between two paragraphs vanished over an autosaving editor's saves. Two
    /// decode→encode cycles are the smallest test that shows the progression.
    func testMixedLineEndingBodyDoesNotDecayAcrossSaves() throws {
        let front = "---\nschema: 1\nid: 00000000-0000-0000-0000-00000000000a\nkind: note\ntitle: Mixed\nroundup: false\ncreated: 2026-01-01T00:00:00Z\nmodified: 2026-01-01T00:00:00Z\n---\n"
        let body = "Para one.\r\r\nPara two.\r\n"

        let once = try FrontMatterCodec.decode(front + body)
        XCTAssertEqual(once.trailingBodyRaw, body)

        let twice = try FrontMatterCodec.decode(FrontMatterCodec.encode(once))
        XCTAssertEqual(twice.trailingBodyRaw, body)
        // Scalar-level, because the two line breaks decay into ONE `"\r\n"` grapheme first: a
        // `Character` count would already have looked stable at the halfway point.
        XCTAssertEqual(twice.trailingBodyRaw?.unicodeScalars.count, body.unicodeScalars.count)
    }

    /// A CR-delimited file used not to decode at all: the normalization did not touch a lone `\r`, so
    /// `hasPrefix("---\n")` failed and the whole note was rejected as `.missingFrontMatter`.
    func testCarriageReturnDelimitedFrontMatterDecodes() throws {
        let text = "---\rschema: 1\rid: 00000000-0000-0000-0000-00000000000b\rkind: note\rtitle: Classic Mac\rroundup: false\rcreated: 2026-01-01T00:00:00Z\rmodified: 2026-01-01T00:00:00Z\r---\rBody.\r"
        let item = try FrontMatterCodec.decode(text)
        XCTAssertEqual(item.title, "Classic Mac")
        XCTAssertEqual(item.trailingBodyRaw, "Body.\r")
    }

    /// A file that is just the opening fence used to **trap**, not throw: `norm == "---"` was accepted
    /// on purpose by the opener guard, and the next line computed `index(startIndex, offsetBy: 4)` on a
    /// 3-character string (an out-of-bounds String index is a precondition failure — verified against
    /// the old code before changing it). Pre-existing; the structural split removed the arithmetic.
    func testBareOpeningFenceThrowsTypedErrorRatherThanTrapping() {
        XCTAssertThrowsError(try FrontMatterCodec.decode("---")) { error in
            XCTAssertEqual(error as? FrontMatterCodec.CodecError, .unterminatedFrontMatter)
        }
    }

    // MARK: - Scalar quoting edge cases

    func testTitleWithColonQuoted() throws {
        let item = try FrontMatterCodec.decode(minimalFixture)
        var modified = item
        modified.title = "Part 1: The Beginning"
        let encoded = FrontMatterCodec.encode(modified)
        XCTAssertTrue(encoded.contains("title: \"Part 1: The Beginning\""))

        let roundTripped = try FrontMatterCodec.decode(encoded)
        XCTAssertEqual(roundTripped.title, "Part 1: The Beginning")
    }

    /// The decoder trims unquoted values, so a value with a space at ONE edge only must be quoted or
    /// the space is lost on reload (W40.e7 mutant N11 turned `||` into `&&` and nothing noticed).
    func testSingleEdgeSpaceRoundTrips() throws {
        let item = try FrontMatterCodec.decode(minimalFixture)
        for title in ["Draft ", " Draft", " Draft "] {
            var modified = item
            modified.title = title
            modified.tags = [title]
            let encoded = FrontMatterCodec.encode(modified)
            XCTAssertTrue(encoded.contains("title: \"\(title)\""), "unquoted: \(title.debugDescription)")
            let roundTripped = try FrontMatterCodec.decode(encoded)
            XCTAssertEqual(roundTripped.title, title)
            XCTAssertEqual(roundTripped.tags, [title])
        }
        // Whitespace OUTSIDE a flow element's quotes is still layout, not content.
        let handWritten = minimalFixture.replacingOccurrences(
            of: "title:", with: "tags: [  \" A\" ,  B  , 'C '  ]\ntitle:")
        XCTAssertEqual(try FrontMatterCodec.decode(handWritten).tags, [" A", "B", "C "])
    }

    func testEmptyTitleQuoted() throws {
        let item = try FrontMatterCodec.decode(minimalFixture)
        var modified = item
        modified.title = ""
        let encoded = FrontMatterCodec.encode(modified)
        XCTAssertTrue(encoded.contains("title: \"\""))
    }

    // MARK: - Zotero with unknown sub-keys

    func testZoteroUnknownSubKeysPreserved() throws {
        let text = """
            ---
            schema: 1
            id: 00000000-0000-0000-0000-000000000009
            kind: note
            title: Zotero Unknown
            roundup: false
            zotero:
              - selectLink: zotero://select/library/items/ABCD1234
                itemKey: ABCD1234
                library: library
                kind: item
                future_zotero_key: surprise
            created: 2026-01-01T00:00:00Z
            modified: 2026-01-01T00:00:00Z
            ---

            """
        let item = try FrontMatterCodec.decode(text)
        XCTAssertEqual(item.zotero.count, 1)
        XCTAssertEqual(item.zotero[0].unknown.count, 1)
        XCTAssertEqual(item.zotero[0].unknown[0].key, "future_zotero_key")
    }

    // MARK: - Leading body text (trailingBodyRaw)

    func testLeadingBodyTextPreserved() throws {
        let text = """
            ---
            schema: 1
            id: 00000000-0000-0000-0000-00000000000a
            kind: note
            title: Leading Text
            roundup: false
            created: 2026-01-01T00:00:00Z
            modified: 2026-01-01T00:00:00Z
            ---
            Some intro text here.

            <!-- block: freeform -->
            Block content.

            """
        let item = try FrontMatterCodec.decode(text)
        XCTAssertEqual(item.trailingBodyRaw, "Some intro text here.\n\n")
        XCTAssertEqual(item.blocks.count, 1)
        XCTAssertEqual(item.blocks[0].kind, .freeform)

        let reencoded = FrontMatterCodec.encode(item)
        XCTAssertEqual(reencoded, text)
    }

    /// W3.notes-frontmatter-codec-bypasses-the-leading-text-guard. `encode` used to append
    /// `trailingBodyRaw` itself and then call `BlockParser.serialize(leadingText: nil, …)`, so the
    /// guard that inserts the separating newline before a header (`BlockParser.swift:92`) never ran on
    /// the only path that reaches disk. A leading body with NO trailing newline therefore butted
    /// straight up against `<!-- block:`, which `BlockParser.parse` only recognizes at a line start —
    /// so on reload the header was plain prose and the block (with its provenance) was gone.
    /// Every producer of `trailingBodyRaw` in the app today is `BlockParser.parse`, whose leading text
    /// always ends in `\n`, so this was latent; a template/importer/migration setting it directly is
    /// all it would have taken. This test writes that value directly, which is the point.
    func testLeadingBodyWithoutTrailingNewlineKeepsItsFirstBlockOnReload() throws {
        let ref = Date(timeIntervalSinceReferenceDate: 804_070_200)
        let item = Item(
            id: UUID(uuidString: "00000000-0000-0000-0000-0000000000c1")!,
            kind: .note, title: "No trailing newline",
            date: nil, datePrecision: nil, dateUncertain: false, quality: nil,
            tags: [], zotero: [], roundup: false, created: ref, modified: ref, schema: 1,
            blocks: [
                Block(kind: .readerPage,
                      source: SourceAnchor(link: "archivereader://open?doc=abc", display: "Doc p.7", page: 7),
                      markdown: "Quoted passage.\n", unknownHeaderFields: []),
            ],
            unknownFrontMatter: [],
            trailingBodyRaw: "Intro prose with no trailing newline."
        )

        let encoded = FrontMatterCodec.encode(item)
        // The corruption shape: prose and header fused into one line.
        XCTAssertFalse(encoded.contains("newline.<!-- block:"),
                       "leading prose must not butt up against the block header")
        XCTAssertTrue(encoded.contains("\n<!-- block: reader-page"),
                      "the header must begin its own line")

        let decoded = try FrontMatterCodec.decode(encoded)
        // `first`, not `[0]`: on the pre-fix code `blocks` is EMPTY, and subscripting it would trap and
        // take the whole app-hosted bundle down with it instead of reporting one red test.
        XCTAssertEqual(decoded.blocks.count, 1, "the block must survive the reload")
        XCTAssertEqual(decoded.blocks.first?.kind, .readerPage)
        XCTAssertEqual(decoded.blocks.first?.source?.page, 7)
        XCTAssertEqual(decoded.blocks.first?.source?.link, "archivereader://open?doc=abc")
        // The separating newline is the only difference the fix introduces.
        XCTAssertEqual(decoded.trailingBodyRaw, "Intro prose with no trailing newline.\n")
    }

    /// The other half of the fix: with NO blocks there is no header to separate, so the newline must
    /// NOT be added — a body that is pure prose still round-trips byte-for-byte.
    func testLeadingBodyWithoutTrailingNewlineAndNoBlocksIsNotPadded() throws {
        let ref = Date(timeIntervalSinceReferenceDate: 804_070_200)
        let item = Item(
            id: UUID(uuidString: "00000000-0000-0000-0000-0000000000c2")!,
            kind: .note, title: "Prose only",
            date: nil, datePrecision: nil, dateUncertain: false, quality: nil,
            tags: [], zotero: [], roundup: false, created: ref, modified: ref, schema: 1,
            blocks: [], unknownFrontMatter: [],
            trailingBodyRaw: "Prose with no trailing newline."
        )

        let encoded = FrontMatterCodec.encode(item)
        XCTAssertTrue(encoded.hasSuffix("---\nProse with no trailing newline."),
                      "no spurious trailing newline; got: \(String(encoded.suffix(60)).debugDescription)")

        let decoded = try FrontMatterCodec.decode(encoded)
        XCTAssertEqual(decoded.trailingBodyRaw, "Prose with no trailing newline.")
        XCTAssertEqual(FrontMatterCodec.encode(decoded), encoded)
    }

    // MARK: - Zotero fetchedAt date

    func testZoteroFetchedAt() throws {
        let text = """
            ---
            schema: 1
            id: 00000000-0000-0000-0000-00000000000b
            kind: note
            title: Fetched
            roundup: false
            zotero:
              - selectLink: zotero://select/library/items/ABCD1234
                itemKey: ABCD1234
                library: library
                kind: attachment
                fetchedAt: 2026-07-10T21:00:00Z
            created: 2026-01-01T00:00:00Z
            modified: 2026-01-01T00:00:00Z
            ---

            """
        let item = try FrontMatterCodec.decode(text)
        XCTAssertNotNil(item.zotero[0].fetchedAt)
        XCTAssertEqual(item.zotero[0].kind, .attachment)
    }

    // MARK: - Quality omitted when nil

    func testQualityOmittedWhenNil() {
        let text = minimalFixture
        XCTAssertFalse(text.contains("quality"))
        let item = try! FrontMatterCodec.decode(text)
        XCTAssertNil(item.quality)
        let encoded = FrontMatterCodec.encode(item)
        XCTAssertFalse(encoded.contains("quality"))
    }

    // MARK: - Multiple zotero refs

    func testMultipleZoteroRefs() throws {
        let text = """
            ---
            schema: 1
            id: 00000000-0000-0000-0000-00000000000c
            kind: note
            title: Multi Zotero
            roundup: false
            zotero:
              - selectLink: zotero://select/library/items/AAAAAAAA
                itemKey: AAAAAAAA
                library: library
                kind: item
              - selectLink: zotero://select/groups/42/items/BBBBBBBB
                itemKey: BBBBBBBB
                library: 42
                kind: attachment
            created: 2026-01-01T00:00:00Z
            modified: 2026-01-01T00:00:00Z
            ---

            """
        let item = try FrontMatterCodec.decode(text)
        XCTAssertEqual(item.zotero.count, 2)
        XCTAssertEqual(item.zotero[0].itemKey, "AAAAAAAA")
        XCTAssertEqual(item.zotero[0].library, .user)
        XCTAssertEqual(item.zotero[1].itemKey, "BBBBBBBB")
        XCTAssertEqual(item.zotero[1].library, .group(42))
        XCTAssertEqual(item.zotero[1].kind, .attachment)
    }

    // MARK: - Blank lines inside block lists (S-459)

    private func blockListNote(_ block: String) -> String {
        "---\nschema: 1\nid: 00000000-0000-0000-0000-00000000000d\nkind: note\ntitle: t\n\(block)\n"
            + "roundup: false\ncreated: 2026-01-01T00:00:00Z\nmodified: 2026-01-01T00:00:00Z\n---\n"
    }

    func testBlankLinesInBlockTagsKeepEveryTag() throws {
        for block in ["tags:\n  - a\n\n  - b\n\n\n  - c", "tags:\n\n  - a\n   \n  - b\n\n  - c",
                      "tags:\n- a\n\n- b\n# aside\n- c"] {
            let item = try FrontMatterCodec.decode(blockListNote(block))
            XCTAssertEqual(item.tags, ["a", "b", "c"], block)
            XCTAssertEqual(try FrontMatterCodec.decode(FrontMatterCodec.encode(item)).tags, item.tags, block)
        }
    }

    func testBlankLinesInAdditionalDatesKeepEveryEntry() throws {
        let first = "  - date: 1958-03\n    precision: month"
        let second = "  - date: 1959\n    precision: year"
        for block in ["additional_dates:\n\(first)\n\n\(second)",
                      "additional_dates:\n\n  - date: 1958-03\n\n    precision: month\n# aside\n\n\(second)"] {
            let item = try FrontMatterCodec.decode(blockListNote(block))
            XCTAssertEqual(item.additionalDates.map(\.date), ["1958-03", "1959"], block)
            XCTAssertTrue(item.unparsedAdditionalDates.isEmpty, block)
        }
    }

    func testBlankLinesInUnreadableAdditionalDatesSurviveASave() throws {
        let kept = "  - role: received\n    date: 1960\n    note: |\n      one\n\n      - two"
        for block in ["additional_dates:\n\(kept)\n\n  - date: 1959\n    precision: year",
                      "additional_dates: [\n  {role: received},\n\n  {role: filed}\n  ]"] {
            let item = try FrontMatterCodec.decode(blockListNote(block))
            let saved = FrontMatterCodec.encode(item)
            XCTAssertTrue(saved.contains(block.hasPrefix("additional_dates: [") ? block : kept), saved)
            XCTAssertEqual(FrontMatterCodec.encode(try FrontMatterCodec.decode(saved)), saved, block)
        }
    }

    // MARK: - Other block values and comment-only tags header (S-468)

    func testUnknownKeyKeepsUnindentedListAndWhitespaceSeparatedLines() throws {
        for block in [
            "aliases:\n- one\n\n- two\n# aside\n- three",
            "aliases:\n  - one\n   \n  - two",
            "notes_raw: |\n  para 1\n   \n  para 2\n",
            "notes_raw: |+\n  a\n    \n",
        ] {
            let item = try FrontMatterCodec.decode(blockListNote(block))
            let saved = FrontMatterCodec.encode(item)
            XCTAssertTrue(saved.contains("\n\(block)\n"), "block:\n\(block)\n---\nsaved:\n\(saved)")
            XCTAssertEqual(FrontMatterCodec.encode(try FrontMatterCodec.decode(saved)), saved, block)
        }
        // Trailing indented whitespace right before the closing fence (end of front matter).
        let atEnd = "---\nschema: 1\nid: 00000000-0000-0000-0000-00000000000d\nkind: note\ntitle: t\n"
            + "roundup: false\ncreated: 2026-01-01T00:00:00Z\nmodified: 2026-01-01T00:00:00Z\n"
            + "notes_raw: |+\n  a\n    \n\n---\n"
        let endItem = try FrontMatterCodec.decode(atEnd)
        let endSaved = FrontMatterCodec.encode(endItem)
        XCTAssertTrue(endSaved.contains("\nnotes_raw: |+\n  a\n    \n\n---\n"), endSaved)
        XCTAssertEqual(FrontMatterCodec.encode(try FrontMatterCodec.decode(endSaved)), endSaved)
    }

    func testInlineZoteroKeepsUnindentedListAndCommentSeparatedLines() throws {
        for block in [
            "zotero: !!seq\n- selectLink: zotero://select/library/items/ABCD1234\n  itemKey: ABCD1234",
            "zotero: [\n  {itemKey: A},\n# aside\n  {itemKey: B}\n  ]",
        ] {
            let item = try FrontMatterCodec.decode(blockListNote(block))
            let saved = FrontMatterCodec.encode(item)
            XCTAssertTrue(saved.contains("\n\(block)\n"), "block:\n\(block)\n---\nsaved:\n\(saved)")
            XCTAssertEqual(FrontMatterCodec.encode(try FrontMatterCodec.decode(saved)), saved, block)
        }
    }

    func testUnreadableRelatedAndDisplayCalendarKeepBlockLinesAcrossBlankLines() throws {
        for block in [
            "related:\n  - 00000000-0000-0000-0000-000000000010\n\n  - 00000000-0000-0000-0000-000000000011",
            "related:\n- a\n\n- b",
            "display_calendar:\n  future: one\n\n  other: two",
            "display_calendar:\n- a\n# aside\n- b",
        ] {
            let item = try FrontMatterCodec.decode(blockListNote(block))
            let saved = FrontMatterCodec.encode(item)
            XCTAssertTrue(saved.contains("\n\(block)\n"), "block:\n\(block)\n---\nsaved:\n\(saved)")
            XCTAssertEqual(FrontMatterCodec.encode(try FrontMatterCodec.decode(saved)), saved, block)
        }
    }

    func testCommentOnlyTagsHeaderParsesBlockListBelow() throws {
        let block = "tags:  # comment\n  - alpha\n\n  - beta"
        let item = try FrontMatterCodec.decode(blockListNote(block))
        XCTAssertEqual(item.tags, ["alpha", "beta"])
        XCTAssertEqual(try FrontMatterCodec.decode(FrontMatterCodec.encode(item)).tags, ["alpha", "beta"])

        let emptyComment = "tags: # none"
        XCTAssertEqual(try FrontMatterCodec.decode(blockListNote(emptyComment)).tags, [])
    }
}
