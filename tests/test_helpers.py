"""Tests that prettified output preserves text content faithfully.

Regression tests: the pretty-printing of generated files used to rewrite
every two-space run in *any* text value as four spaces (indent conversion was
applied to the whole serialized document), and silently dropped the last
three characters of a value that looked like an unclosed CDATA marker.
"""

import xml.etree.ElementTree as ET


from scenariogeneration.helpers import prettify


def test_prettify_preserves_consecutive_spaces_in_text():
    element = ET.Element("root")
    child = ET.SubElement(element, "value")
    child.text = "a  b   c"

    output = prettify(element).decode()

    assert ET.fromstring(output).find("value").text == "a  b   c"


def test_prettify_preserves_consecutive_spaces_in_attributes():
    element = ET.Element("root")
    child = ET.SubElement(element, "value")
    child.set("name", "double  spaced  name")

    output = prettify(element).decode()

    assert (
        ET.fromstring(output).find("value").attrib["name"]
        == "double  spaced  name"
    )


def test_prettify_indentation_is_four_spaces():
    element = ET.Element("root")
    ET.SubElement(element, "child")

    output = prettify(element).decode()

    assert "<root>\n    <child/>\n</root>" in output


def test_prettify_cdata_marker_becomes_cdata_node():
    element = ET.Element("root")
    geo = ET.SubElement(element, "geo")
    geo.text = "<![CDATA[+proj=utm +zone=32]]>"

    output = prettify(element).decode()

    assert "<![CDATA[+proj=utm +zone=32]]>" in output


def test_prettify_unclosed_cdata_marker_is_kept_verbatim():
    element = ET.Element("root")
    geo = ET.SubElement(element, "geo")
    geo.text = "<![CDATA[+proj=utm +zone=32"

    output = prettify(element).decode()

    # The value must not lose its last characters just because it resembles
    # an unclosed CDATA marker.
    assert (
        ET.fromstring(output).find("geo").text == "<![CDATA[+proj=utm +zone=32"
    )
