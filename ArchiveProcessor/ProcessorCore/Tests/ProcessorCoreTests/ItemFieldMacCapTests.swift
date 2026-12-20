import XCTest
@testable import ProcessorCore

/// W52.proc-mac-adaptive-ram-profiles: compact Macs (16–18 GB) read the first 4 and last 2 pages,
/// larger Macs (24+ GB) read the first 8 and last 2 pages, and the prompt matches the active cap;
/// the gateway's cap and prompt stay 8 + 2.
final class ItemFieldMacCapTests: XCTestCase {
    func testCompactAndFullMacCapsAndGatewayEightPlusTwo() {
        let eleven = Array(0..<11)
        let compactHead = ItemFieldExtractor.macHeadPages(for: .forMemoryGB(18))
        let fullHead = ItemFieldExtractor.macHeadPages(for: .forMemoryGB(32))
        XCTAssertEqual(compactHead, 4)
        XCTAssertEqual(fullHead, 8)
        XCTAssertEqual(ItemFieldExtractor.capped(eleven, head: compactHead), [0, 1, 2, 3, 9, 10])
        XCTAssertEqual(ItemFieldExtractor.capped(eleven, head: fullHead), [0, 1, 2, 3, 4, 5, 6, 7, 9, 10])
        XCTAssertEqual(ItemFieldExtractor.capped(eleven), [0, 1, 2, 3, 4, 5, 6, 7, 9, 10])
        XCTAssertEqual(ItemFieldExtractor.capped(Array(0..<6), head: compactHead), Array(0..<6))
        XCTAssertEqual(ItemFieldExtractor.capped(Array(0..<7), head: compactHead), [0, 1, 2, 3, 5, 6])
    }

    func testMacPromptsNameTheActiveMacCap() {
        let compactImage = ItemFieldExtractor.macPrompt(marked: "TEXT", images: true, headPages: 4)
        let compactText = ItemFieldExtractor.macPrompt(marked: "TEXT", images: false, headPages: 4)
        for prompt in [compactImage, compactText] {
            XCTAssertTrue(prompt.contains("for a long document the first 4 and the last 2)"), prompt)
            XCTAssertFalse(prompt.contains("first 8"), prompt)
            XCTAssertTrue(prompt.hasSuffix("---\nTEXT\n---"), prompt)
        }
        XCTAssertTrue(compactImage.contains("Read the images as well as the text."))
        XCTAssertTrue(compactText.contains("No images are given: read the text."))
        // Only the opening differs from the gateway's measured prompt.
        let gateway = ItemFieldExtractor.template.replacingOccurrences(of: "{text}", with: "TEXT")
        XCTAssertEqual(compactImage.replacingOccurrences(of: "first 4", with: "first 8"), gateway)
        XCTAssertEqual(ItemFieldExtractor.macPrompt(marked: "TEXT", images: true, headPages: 8), gateway)
        XCTAssertTrue(ItemFieldExtractor.prompt(texts: ["a"]).contains("the first 8 and the last 2"))
    }
}
