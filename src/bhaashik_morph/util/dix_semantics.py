from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import xml.etree.ElementTree as ET


@dataclass(frozen=True, slots=True)
class SemanticDifference:
    section: str
    message: str


@dataclass(slots=True)
class SemanticComparisonReport:
    equivalent: bool
    differences: list[SemanticDifference] = field(default_factory=list)


def normalize_dix_file(input_path: Path, output_path: Path) -> None:
    root = ET.parse(input_path).getroot()
    normalized_root = _normalize_dictionary(root)
    _indent(normalized_root)
    ET.ElementTree(normalized_root).write(output_path, encoding="utf-8", xml_declaration=True)


def compare_dix_files(left_path: Path, right_path: Path) -> SemanticComparisonReport:
    left_root = _normalize_dictionary(ET.parse(left_path).getroot())
    right_root = _normalize_dictionary(ET.parse(right_path).getroot())

    left_repr = ET.tostring(left_root, encoding="unicode")
    right_repr = ET.tostring(right_root, encoding="unicode")

    if left_repr == right_repr:
        return SemanticComparisonReport(equivalent=True)

    differences: list[SemanticDifference] = []

    left_alphabet = left_root.findtext("alphabet", default="")
    right_alphabet = right_root.findtext("alphabet", default="")
    if sorted(left_alphabet) != sorted(right_alphabet):
        differences.append(SemanticDifference("alphabet", "Alphabet character sets differ"))

    left_sdefs = [element.get("n", "") for element in left_root.findall("./sdefs/sdef")]
    right_sdefs = [element.get("n", "") for element in right_root.findall("./sdefs/sdef")]
    if left_sdefs != right_sdefs:
        differences.append(SemanticDifference("sdefs", "Symbol definitions differ"))

    left_pardefs = [element.get("n", "") for element in left_root.findall("./pardefs/pardef")]
    right_pardefs = [element.get("n", "") for element in right_root.findall("./pardefs/pardef")]
    if left_pardefs != right_pardefs:
        differences.append(SemanticDifference("pardefs", "Pardef name sets differ"))

    left_main = [ET.tostring(element, encoding="unicode") for element in left_root.findall("./section[@id='main']/e")]
    right_main = [ET.tostring(element, encoding="unicode") for element in right_root.findall("./section[@id='main']/e")]
    if left_main != right_main:
        differences.append(SemanticDifference("main", "Main section entries differ"))

    if not differences:
        differences.append(
            SemanticDifference("xml", "Normalized XML differs in a way not classified separately")
        )

    return SemanticComparisonReport(equivalent=False, differences=differences)


def _normalize_dictionary(root: ET.Element) -> ET.Element:
    normalized_root = ET.Element("dictionary")

    alphabet_text = root.findtext("alphabet", default="")
    alphabet = ET.SubElement(normalized_root, "alphabet")
    alphabet.text = "".join(sorted(set(alphabet_text)))

    sdefs_element = ET.SubElement(normalized_root, "sdefs")
    sdefs = sorted({element.get("n", "") for element in root.findall("./sdefs/sdef") if element.get("n", "")})
    for name in sdefs:
        ET.SubElement(sdefs_element, "sdef", {"n": name})

    pardefs_element = ET.SubElement(normalized_root, "pardefs")
    pardef_elements = []
    for pardef in root.findall("./pardefs/pardef"):
        name = pardef.get("n", "")
        entries = sorted(
            ET.tostring(entry, encoding="unicode") for entry in pardef.findall("e")
        )
        pardef_elements.append((name, entries))
    for name, entry_strings in sorted(pardef_elements, key=lambda item: item[0]):
        pardef_element = ET.SubElement(pardefs_element, "pardef", {"n": name})
        for entry_string in entry_strings:
            pardef_element.append(ET.fromstring(entry_string))

    main_element = ET.SubElement(normalized_root, "section", {"id": "main", "type": "standard"})
    main_entries = sorted(
        ET.tostring(entry, encoding="unicode")
        for entry in root.findall("./section[@id='main']/e")
    )
    for entry_string in main_entries:
        main_element.append(ET.fromstring(entry_string))

    return normalized_root


def _indent(element: ET.Element, level: int = 0) -> None:
    indent_text = "\n" + level * "  "
    child_indent = "\n" + (level + 1) * "  "
    if len(element):
        if not element.text or not element.text.strip():
            element.text = child_indent
        for child in element:
            _indent(child, level + 1)
        if not element[-1].tail or not element[-1].tail.strip():
            element[-1].tail = indent_text
    if level and (not element.tail or not element.tail.strip()):
        element.tail = indent_text
