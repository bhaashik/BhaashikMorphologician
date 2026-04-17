from pathlib import Path

import pytest

from bhaashik_morph.util.monodix_script_converter import (
    MonodixScriptConverter,
    MonodixScriptConverterStreaming,
)


def test_streaming_converter_same_encoding_line_preserves_xml() -> None:
    line = '<e lm="Gara"><i>Gar</i><par n="Gar/a__Noun_m"/></e>'
    converted = MonodixScriptConverterStreaming().convert_line(line, "WX")
    assert 'lm="Gara"' in converted
    assert "<i>Gar</i>" in converted


def test_converter_requires_dependency_for_real_conversion(tmp_path: Path) -> None:
    input_file = tmp_path / "sample.dix"
    output_file = tmp_path / "sample-deva.dix"
    input_file.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
<dictionary>
  <alphabet>Gara</alphabet>
  <sdefs><sdef n="n"/></sdefs>
  <pardefs><pardef n="Gar/a__Noun_m"><e><p><l>a</l><r>a<s n="n"/></r></p></e></pardef></pardefs>
  <section id="main" type="standard"><e lm="Gara"><i>Gar</i><par n="Gar/a__Noun_m"/></e></section>
</dictionary>
""",
        encoding="utf-8",
    )

    try:
        MonodixScriptConverter().convert_file(input_file, output_file, "Devanagari")
    except RuntimeError as exc:
        assert "indic-transliteration" in str(exc)
        pytest.skip("indic-transliteration not installed in environment")

    assert "<dictionary>" in output_file.read_text(encoding="utf-8")
