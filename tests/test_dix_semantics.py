from pathlib import Path

from bhaashik_morph.util.dix_semantics import compare_dix_files, normalize_dix_file


def test_compare_dix_files_semantically_equivalent(tmp_path: Path) -> None:
    left = tmp_path / "left.dix"
    right = tmp_path / "right.dix"

    left.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
<dictionary>
  <alphabet>cba</alphabet>
  <sdefs><sdef n="b"/><sdef n="a"/></sdefs>
  <pardefs>
    <pardef n="y"><e><p><l>b</l><r><s n="x"/></r></p></e></pardef>
    <pardef n="x"><e><p><l>a</l><r><s n="x"/></r></p></e></pardef>
  </pardefs>
  <section id="main" type="standard">
    <e lm="b"><i>b</i><par n="y"/></e>
    <e lm="a"><i>a</i><par n="x"/></e>
  </section>
</dictionary>
""",
        encoding="utf-8",
    )

    right.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
<dictionary>
  <alphabet>abc</alphabet>
  <sdefs><sdef n="a"/><sdef n="b"/></sdefs>
  <pardefs>
    <pardef n="x"><e><p><l>a</l><r><s n="x"/></r></p></e></pardef>
    <pardef n="y"><e><p><l>b</l><r><s n="x"/></r></p></e></pardef>
  </pardefs>
  <section id="main" type="standard">
    <e lm="a"><i>a</i><par n="x"/></e>
    <e lm="b"><i>b</i><par n="y"/></e>
  </section>
</dictionary>
""",
        encoding="utf-8",
    )

    report = compare_dix_files(left, right)
    assert report.equivalent


def test_normalize_dix_file(tmp_path: Path) -> None:
    input_file = tmp_path / "input.dix"
    output_file = tmp_path / "output.dix"
    input_file.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
<dictionary>
  <alphabet>cba</alphabet>
  <sdefs><sdef n="b"/><sdef n="a"/></sdefs>
  <pardefs><pardef n="y"/></pardefs>
  <section id="main" type="standard"><e lm="b"><i>b</i><par n="y"/></e></section>
</dictionary>
""",
        encoding="utf-8",
    )

    normalize_dix_file(input_file, output_file)
    text = output_file.read_text(encoding="utf-8")

    assert "<alphabet>abc</alphabet>" in text
    assert '<sdef n="a" />' in text or '<sdef n="a"/>' in text
