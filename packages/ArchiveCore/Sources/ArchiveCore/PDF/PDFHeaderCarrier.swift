import CoreGraphics
import Foundation

/// W42.int-s5-searchable / W52.pdf-drop-burned-in-header — where a page's metadata header and role live in XMP
/// (`SPEC/tag-format.md`). The document's XMP carries two per-page sequences in page order:
/// - `archivesuite:pageHeaders`: the page's processing provenance header block (the `Extracted text.` sentinel to
///   its last field, LF-separated, no blank separator) for a `.text` or `.searchable` page, or empty for an `.image`
///   page (or a page with no header).
/// - `archivesuite:pageRoles`: each physical page's explicit role (`image`, `text`, or `searchable`).
/// XMP and not the Info dictionary: PDF/A-2 requires every Info entry to match an XMP property anyway, the lists are
/// per page, and PDFium's Improve OCR revisions keep the XMP stream byte for byte.
public enum PDFHeaderCarrier {
    public static let namespace = "https://github.com/charlesapetersen/Archive-Suite/ns/pdf/1.0/"
    public static let prefix = "archivesuite"
    public static let property = "pageHeaders"
    public static let rolesProperty = "pageRoles"

    /// One XMP `rdf:Description` holding `pages` (one entry per physical page; nil for an empty slot) and optional
    /// explicit `roles`, plus the PDF/A extension schema that declares them (PDF/A-2 6.6.2.3.3), to go inside `rdf:RDF`.
    public static func xmpDescriptions(pages: [String?], roles: [PDFPageRole]? = nil) -> String {
        valueDescription(pages: pages, roles: roles) + """
        <rdf:Description rdf:about="" xmlns:pdfaExtension="http://www.aiim.org/pdfa/ns/extension/" \
        xmlns:pdfaSchema="http://www.aiim.org/pdfa/ns/schema#" xmlns:pdfaProperty="http://www.aiim.org/pdfa/ns/property#">\
        <pdfaExtension:schemas><rdf:Bag>\(schemaEntry(includeRoles: roles != nil))</rdf:Bag>\
        </pdfaExtension:schemas></rdf:Description>
        """
    }

    private static func valueDescription(pages: [String?], roles: [PDFPageRole]?) -> String {
        let headerXML = headersElement(pages: pages)
        let rolesXML = roles.map(rolesElement(roles:)) ?? ""
        return """
        <rdf:Description rdf:about="" xmlns:\(prefix)="\(namespace)">\
        \(headerXML)\(rolesXML)</rdf:Description>
        """
    }

    private static func headersElement(pages: [String?]) -> String {
        let items = pages.map { "<rdf:li>\(escaped($0 ?? ""))</rdf:li>" }.joined()
        return "<\(prefix):\(property)><rdf:Seq>\(items)</rdf:Seq></\(prefix):\(property)>"
    }

    private static func rolesElement(roles: [PDFPageRole]) -> String {
        let items = roles.map { "<rdf:li>\($0.rawValue)</rdf:li>" }.joined()
        return "<\(prefix):\(rolesProperty)><rdf:Seq>\(items)</rdf:Seq></\(prefix):\(rolesProperty)>"
    }

    private static let rolesPropertySchema = """
    <rdf:li rdf:parseType="Resource">\
    <pdfaProperty:name>\(rolesProperty)</pdfaProperty:name><pdfaProperty:valueType>Seq Text</pdfaProperty:valueType>\
    <pdfaProperty:category>external</pdfaProperty:category>\
    <pdfaProperty:description>Each page's role (image, text, or searchable), in page order</pdfaProperty:description></rdf:li>
    """

    private static func schemaEntry(includeRoles: Bool) -> String {
        let rolesProp = includeRoles ? rolesPropertySchema : ""
        return """
        <rdf:li rdf:parseType="Resource">\
        <pdfaSchema:schema>Archive Suite page headers</pdfaSchema:schema>\
        <pdfaSchema:namespaceURI>\(namespace)</pdfaSchema:namespaceURI><pdfaSchema:prefix>\(prefix)</pdfaSchema:prefix>\
        <pdfaSchema:property><rdf:Seq><rdf:li rdf:parseType="Resource">\
        <pdfaProperty:name>\(property)</pdfaProperty:name><pdfaProperty:valueType>Seq Text</pdfaProperty:valueType>\
        <pdfaProperty:category>external</pdfaProperty:category>\
        <pdfaProperty:description>Each page's metadata header, in page order; empty for an image page</pdfaProperty:description></rdf:li>\(rolesProp)</rdf:Seq></pdfaSchema:property></rdf:li>
        """
    }

    /// `xmp` with `pages` (and optional `roles`) added inside its `rdf:RDF`; nil when the packet has no `</rdf:RDF>`,
    /// already has a list, or `roles` does not match `pages.count`.
    public static func adding(pages: [String?], roles: [PDFPageRole]? = nil, to xmp: Data) -> Data? {
        if let roles, roles.count != pages.count { return nil }
        guard var text = String(data: xmp, encoding: .utf8),
              !text.contains("xmlns:\(prefix)=") else { return nil }
        let closingBag = "</rdf:Bag></pdfaExtension:schemas>"
        let description: String
        if let bagEnd = text.range(of: closingBag) {
            guard !text[bagEnd.upperBound...].contains(closingBag) else { return nil }
            text.insert(contentsOf: schemaEntry(includeRoles: roles != nil), at: bagEnd.lowerBound)
            description = valueDescription(pages: pages, roles: roles)
        } else {
            description = xmpDescriptions(pages: pages, roles: roles)
        }
        guard let close = text.range(of: "</rdf:RDF>", options: .backwards) else { return nil }
        text.insert(contentsOf: description, at: close.lowerBound)
        return Data(text.utf8)
    }

    /// `xmp` with `pages` (and optional `roles`) replacing any existing `archivesuite` lists, or added if absent.
    /// Preserves other XMP descriptions (such as `pdfaid` and `ascat:identity`).
    public static func replacing(pages: [String?], roles: [PDFPageRole]? = nil, in xmp: Data) -> Data? {
        if let roles, roles.count != pages.count { return nil }
        guard var text = String(data: xmp, encoding: .utf8) else { return nil }
        if !text.contains("xmlns:\(prefix)=") {
            return adding(pages: pages, roles: roles, to: xmp)
        }
        let openHeaders = "<\(prefix):\(property)>"
        let closeHeaders = "</\(prefix):\(property)>"
        guard let hStart = text.range(of: openHeaders),
              let hEnd = text.range(of: closeHeaders, range: hStart.upperBound..<text.endIndex),
              !text[hEnd.upperBound...].contains(openHeaders) else { return nil }
        let newHeaders = headersElement(pages: pages)
        text.replaceSubrange(hStart.lowerBound..<hEnd.upperBound, with: newHeaders)

        if let roles {
            let newRoles = rolesElement(roles: roles)
            let openRoles = "<\(prefix):\(rolesProperty)>"
            let closeRoles = "</\(prefix):\(rolesProperty)>"
            if let rStart = text.range(of: openRoles),
               let rEnd = text.range(of: closeRoles, range: rStart.upperBound..<text.endIndex),
               !text[rEnd.upperBound...].contains(openRoles) {
                text.replaceSubrange(rStart.lowerBound..<rEnd.upperBound, with: newRoles)
            } else {
                guard let afterHeaders = text.range(of: closeHeaders) else { return nil }
                text.insert(contentsOf: newRoles, at: afterHeaders.upperBound)
                // Also declare `pageRoles` in the `archivesuite` extension schema if not already declared.
                if !text.contains("<pdfaProperty:name>\(rolesProperty)</pdfaProperty:name>") {
                    let marker = "<pdfaSchema:namespaceURI>\(namespace)</pdfaSchema:namespaceURI>"
                    let closeSeq = "</rdf:Seq></pdfaSchema:property>"
                    guard let nsRange = text.range(of: marker),
                          let seqEnd = text.range(of: closeSeq, range: nsRange.upperBound..<text.endIndex) else {
                        return nil
                    }
                    text.insert(contentsOf: rolesPropertySchema, at: seqEnd.lowerBound)
                }
            }
        }
        let candidate = Data(text.utf8)
        let parsed = metadata(inXMP: candidate)
        let wantedPages = pages.map { $0.flatMap { let s = storable($0); return s.isEmpty ? nil : s } }
        guard parsed.headers == wantedPages else { return nil }
        if let roles, parsed.roles != roles { return nil }
        return candidate
    }

    /// Both lists from an XMP packet in a single XML parse.
    public static func metadata(inXMP xmp: Data) -> (headers: [String?]?, roles: [PDFPageRole]?) {
        let reader = Reader()
        let parser = XMLParser(data: xmp)
        parser.shouldProcessNamespaces = true
        parser.delegate = reader
        guard parser.parse() else { return (nil, nil) }
        let headers = reader.pages?.map { $0.isEmpty ? nil : $0 }
        let roles: [PDFPageRole]?
        if let rawRoles = reader.roles, !rawRoles.isEmpty {
            let parsed = rawRoles.compactMap(PDFPageRole.init(rawValue:))
            roles = parsed.count == rawRoles.count ? parsed : nil
        } else {
            roles = nil
        }
        return (headers, roles)
    }

    /// Both lists from `document`'s catalog XMP.
    public static func metadata(of document: CGPDFDocument) -> (headers: [String?]?, roles: [PDFPageRole]?) {
        guard let data = xmpData(of: document) else { return (nil, nil) }
        return metadata(inXMP: data)
    }

    /// The list in an XMP packet: one entry per physical page, nil for an empty slot. Nil when the packet has none.
    public static func pages(inXMP xmp: Data) -> [String?]? {
        metadata(inXMP: xmp).headers
    }

    /// The list in `document`'s catalog XMP, or nil.
    public static func pages(of document: CGPDFDocument) -> [String?]? {
        metadata(of: document).headers
    }

    /// The explicit page-role list in an XMP packet, or nil when absent or invalid.
    public static func roles(inXMP xmp: Data) -> [PDFPageRole]? {
        metadata(inXMP: xmp).roles
    }

    /// The explicit page-role list in `document`'s catalog XMP, or nil.
    public static func roles(of document: CGPDFDocument) -> [PDFPageRole]? {
        metadata(of: document).roles
    }

    private static func xmpData(of document: CGPDFDocument) -> Data? {
        var stream: CGPDFStreamRef?
        guard let catalog = document.catalog, CGPDFDictionaryGetStream(catalog, "Metadata", &stream), let stream else {
            return nil
        }
        var format = CGPDFDataFormat.raw
        guard let data = CGPDFStreamCopyData(stream, &format) as Data?, format == .raw else { return nil }
        return data
    }

    /// `s` as the list holds it once read back: characters XML cannot hold dropped, CR made LF. A writer stores this,
    /// so what it verifies on read-back is what it wrote.
    public static func storable(_ s: String) -> String {
        var out = ""
        for scalar in s.unicodeScalars {
            if scalar == "\r" { out += "\n"; continue }
            if scalar == "\t" || scalar == "\n" { out.unicodeScalars.append(scalar); continue }
            if scalar.value < 0x20 || scalar.value == 0xFFFE || scalar.value == 0xFFFF { continue }
            out.unicodeScalars.append(scalar)
        }
        return out
    }

    /// XML 1.0 text: markup escaped, and characters XML cannot hold (C0 controls other than tab and LF) dropped.
    static func escaped(_ s: String) -> String {
        var out = ""
        for scalar in s.unicodeScalars {
            switch scalar {
            case "&": out += "&amp;"
            case "<": out += "&lt;"
            case ">": out += "&gt;"
            case "\t", "\n": out.unicodeScalars.append(scalar)
            case "\r": out += "\n"
            default:
                if scalar.value < 0x20 || scalar.value == 0xFFFE || scalar.value == 0xFFFF { continue }
                out.unicodeScalars.append(scalar)
            }
        }
        return out
    }

    private final class Reader: NSObject, XMLParserDelegate {
        enum ActiveList { case headers, roles }
        var pages: [String]?
        var roles: [String]?
        private var active: ActiveList?
        private var item: String?

        func parser(_ parser: XMLParser, didStartElement name: String, namespaceURI: String?, qualifiedName: String?,
                    attributes: [String: String] = [:]) {
            if namespaceURI == PDFHeaderCarrier.namespace, name == PDFHeaderCarrier.property, pages == nil {
                active = .headers; pages = []
            } else if namespaceURI == PDFHeaderCarrier.namespace, name == PDFHeaderCarrier.rolesProperty, roles == nil {
                active = .roles; roles = []
            } else if active != nil, name == "li" {
                item = ""
            }
        }

        func parser(_ parser: XMLParser, foundCharacters string: String) { item? += string }

        func parser(_ parser: XMLParser, didEndElement name: String, namespaceURI: String?, qualifiedName: String?) {
            if let active, name == "li", let item {
                switch active {
                case .headers: pages?.append(item)
                case .roles: roles?.append(item)
                }
                self.item = nil
            } else if namespaceURI == PDFHeaderCarrier.namespace, name == PDFHeaderCarrier.property, active == .headers {
                active = nil
            } else if namespaceURI == PDFHeaderCarrier.namespace, name == PDFHeaderCarrier.rolesProperty, active == .roles {
                active = nil
            }
        }
    }
}
