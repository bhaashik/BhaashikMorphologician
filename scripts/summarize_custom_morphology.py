from __future__ import annotations

import sys

from bhaashik.morph.reports.morphology_summary import main as af_main
from bhaashik.morph.reports.paradigm_summary import main as paradigm_main


def _extract_summary_source(argv: list[str]) -> tuple[str, list[str]]:
    summary_source = "af"
    remaining: list[str] = []
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg == "--summary-source" and index + 1 < len(argv):
            summary_source = argv[index + 1]
            index += 2
            continue
        if arg.startswith("--summary-source="):
            summary_source = arg.split("=", 1)[1]
            index += 1
            continue
        remaining.append(arg)
        index += 1
    return summary_source, remaining


def main(argv: list[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    summary_source, remaining = _extract_summary_source(args)
    if summary_source == "paradigms":
        paradigm_main(remaining)
    else:
        af_main(remaining)


if __name__ == "__main__":
    main()
