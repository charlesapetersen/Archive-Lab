#!/usr/bin/env python3
"""The app's item-field call is the measured one (W47.item-fields-build): ItemFieldExtractor.template is
item_fields_retruth.PROMPT byte for byte, its page caps, image side, text cap, token cap and model are the bench's, its
kinds and the kinds each field fills on are item_fields' KINDS, CORRESP and PUBLISHED.

    python3 -m unittest test_item_fields_app
"""
import os
import re
import unittest

import item_fields as IF
import item_fields_retruth as R
import item_fields_mac as M

SWIFT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "ProcessorCore", "Sources",
                     "ProcessorCore", "ItemFieldExtractor.swift")

APP_REQUEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "macOS", "Sources",
                           "ArchiveProcessor", "Tagging", "ItemFieldExtractor+Run.swift")

MAC_PROFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "ProcessorCore", "Sources",
                           "ProcessorCore", "MacLocalModelProfile.swift")


def swift_source(path=SWIFT):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def swift_template():
    """ItemFieldExtractor.template's literal with Swift's indentation and line-continuation rules applied."""
    src = swift_source()
    body = src[src.index("static let template = \"\"\"\n"):]
    start = body.index('"""\n') + 4
    end = body.index('\n        """', start)
    lines = body[start:end].split("\n")
    assert all(not l or l.startswith("        ") for l in lines)
    text = "\n".join(l[8:] for l in lines).replace("\\\n", "")
    assert "\\" not in text, "an escape this test does not know about"
    return text


def swift_set(name):
    m = re.search(name + r": (?:Set<String>|\[String\]) = \[(.*?)\]", swift_source(), re.S)
    return set(re.findall(r'"([^"]+)"', m.group(1)))


class Prompt(unittest.TestCase):
    def test_template_is_the_measured_prompt(self):
        self.assertEqual(swift_template(), R.PROMPT)

    def test_caps_match(self):
        src = swift_source()
        self.assertIn(f"static let headPages = {R.HEAD_PAGES}", src)
        self.assertIn(f"static let tailPages = {R.TAIL_PAGES}", src)
        self.assertIn(f"static let imageLongSide = {R.SEND_SIDE}", src)
        self.assertIn(f"static let textCap = {R.TEXT_CAP}", src)
        self.assertIn(f"static let maxTokens = {R.MAX_TOKENS}", swift_source(APP_REQUEST))
        self.assertIn("static let gatewayModel = DateRoute.gatewayModel", swift_source(APP_REQUEST))
        self.assertEqual(R.MODELS["gemini"], "gemini-3.7-flash")

    def test_mac_prompt_changes_only_the_measured_text_opening(self):
        src = swift_source()

        def opening(name):
            expr = src.split(f"static let {name} = ", 1)[1]
            expr = re.split(r"\n    (?:static|private|public)", expr, maxsplit=1)[0]
            return "".join(re.findall(r'"([^"]+)"', expr))

        image, text = opening("imageOpening"), opening("textOpening")
        self.assertEqual(image, M.IMAGE_OPENING)
        self.assertEqual(text, M.TEXT_OPENING)
        self.assertEqual(swift_template().replace(image, text), M.TEXT_PROMPT)
        src = swift_source(APP_REQUEST)
        profile_src = swift_source(MAC_PROFILE)
        self.assertIn(f"static let fullItemFieldImageLongSide = {M.IMAGE_SIDE}", profile_src)
        self.assertIn(f"static let macMaxTokens = {M.MAX_TOKENS}", src)

    def test_mac_page_cap_and_resolution_adapt_by_ram_profile(self):
        # W52.proc-mac-adaptive-ram-profiles: compact Macs (16-18 GB) use 1024 px + 4+2 pages;
        # larger Macs (24+ GB) use 1280 px + 8+2 pages.
        import item_fields_peak as P
        side_p6, head_p6, tail_p6 = P.ARMS["pages6"]
        side_1024, head_1024, tail_1024 = P.ARMS["side1024"]
        profile_src = swift_source(MAC_PROFILE)
        self.assertIn(f"static let compactItemFieldHeadPages = {head_p6}", profile_src)
        self.assertIn(f"static let compactItemFieldImageLongSide = {side_1024}", profile_src)
        self.assertIn(f"static let fullItemFieldHeadPages = {head_1024}", profile_src)
        self.assertIn(f"static let fullItemFieldImageLongSide = {side_p6}", profile_src)
        self.assertEqual(tail_p6, R.TAIL_PAGES)
        self.assertEqual(tail_1024, R.TAIL_PAGES)
        self.assertEqual(side_p6, M.IMAGE_SIDE)
        req_src = swift_source(APP_REQUEST)
        self.assertIn("capped(Array(input.pages.enumerated()), head: head)", req_src)
        self.assertIn("longEdge: longSide", req_src)

    def test_kinds_and_scopes_match(self):
        self.assertEqual(swift_set("kinds"), set(IF.KINDS))
        self.assertEqual(swift_set("correspondence"), IF.CORRESP)
        self.assertEqual(swift_set("published"), IF.PUBLISHED)
        self.assertEqual(IF.SCOPE["byline"], IF.PUBLISHED)
        self.assertEqual(IF.SCOPE["publication_date"], IF.PUBLISHED)
        self.assertEqual(IF.SCOPE["recipient_place"], IF.CORRESP)
        self.assertIsNone(IF.SCOPE["kind"])
        self.assertIsNone(IF.SCOPE["publication"])


if __name__ == "__main__":
    unittest.main()
