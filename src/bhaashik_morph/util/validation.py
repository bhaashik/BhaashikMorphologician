from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    severity: str
    message: str


@dataclass(slots=True)
class ValidationReport:
    ok: bool
    issues: list[ValidationIssue] = field(default_factory=list)
    lt_comp_output: str = ""


class DixValidator:
    def validate_xml_structure(self, dix_file: Path) -> ValidationReport:
        issues: list[ValidationIssue] = []
        try:
            root = ET.parse(dix_file).getroot()
        except ET.ParseError as exc:
            return ValidationReport(
                ok=False,
                issues=[ValidationIssue("error", f"XML parse error: {exc}")],
            )

        if root.tag != "dictionary":
            issues.append(ValidationIssue("error", "Root element is not <dictionary>"))

        alphabet = root.find("alphabet")
        if alphabet is None:
            issues.append(ValidationIssue("error", "Missing <alphabet>"))

        sdefs = root.find("sdefs")
        if sdefs is None:
            issues.append(ValidationIssue("error", "Missing <sdefs>"))
        else:
            for sdef in sdefs.findall("sdef"):
                if "n" not in sdef.attrib:
                    issues.append(ValidationIssue("error", "<sdef> missing 'n' attribute"))

        pardefs = root.find("pardefs")
        pardef_names: set[str] = set()
        if pardefs is None:
            issues.append(ValidationIssue("error", "Missing <pardefs>"))
        else:
            for pardef in pardefs.findall("pardef"):
                name = pardef.get("n", "")
                if not name:
                    issues.append(ValidationIssue("error", "<pardef> missing 'n' attribute"))
                    continue
                pardef_names.add(name)

        main_section = None
        for section in root.findall("section"):
            if section.get("id") == "main":
                main_section = section
                break
        if main_section is None:
            issues.append(ValidationIssue("error", 'Missing <section id="main">'))
        else:
            for entry in main_section.findall("e"):
                for par in entry.findall("par"):
                    ref = par.get("n", "")
                    if ref and ref not in pardef_names:
                        issues.append(
                            ValidationIssue("error", f"Reference to undefined <pardef>: {ref}")
                        )

        return ValidationReport(ok=not issues, issues=issues)

    def validate_with_lt_comp(self, dix_file: Path) -> ValidationReport:
        lt_comp = shutil.which("lt-comp")
        if lt_comp is None:
            return ValidationReport(
                ok=False,
                issues=[ValidationIssue("warning", "lt-comp not found in PATH")],
            )

        try:
            result = subprocess.run(
                [lt_comp, "lr", str(dix_file), "/dev/null"],
                capture_output=True,
                text=True,
                check=False,
            )
        except Exception as exc:
            return ValidationReport(
                ok=False,
                issues=[ValidationIssue("error", f"Error running lt-comp: {exc}")],
            )

        output = "\n".join(part for part in [result.stdout, result.stderr] if part).strip()
        if result.returncode != 0:
            return ValidationReport(
                ok=False,
                issues=[ValidationIssue("error", "lt-comp validation failed")],
                lt_comp_output=output,
            )

        return ValidationReport(ok=True, lt_comp_output=output)


class CombinedValidator:
    def __init__(self) -> None:
        self.dix_validator = DixValidator()

    def validate(
        self, dix_file: Path, run_lt_comp: bool = False
    ) -> tuple[ValidationReport, ValidationReport | None]:
        xml_report = self.dix_validator.validate_xml_structure(dix_file)
        lt_report = self.dix_validator.validate_with_lt_comp(dix_file) if run_lt_comp else None
        return xml_report, lt_report
