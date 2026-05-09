# Mappings

These mapping files are plain TOML and are intended to be edited directly in a text editor.

Guidelines:

- treat these files as data, not code,
- update existing mappings in place as the annotation design evolves,
- add new `*.toml` files here for new target schemas,
- use `template-morph.toml` as a starting point for new mappings,
- use `HindiUniMorph.toml` as the ready-made Hindi preset for UniMorph export and validation,
- run the CLI coverage command after changes to see what remains unmapped.

Examples:

```bash
python -m bhaashik_morph.cli.main list-mappings
python -m bhaashik_morph.cli.main map-af input.txt --mapping mappings/ShaktiToUDV2-morph.toml
python -m bhaashik_morph.cli.main mapping-coverage input.txt --mapping mappings/ShaktiToUDV2-morph.toml
python -m bhaashik_morph.cli.main custom-to-hindi-monodix input.txt --mapping mappings/CustomToHindiMonodix.toml
python -m bhaashik_morph.cli.main ud-to-hindi-monodix input-feats.txt --mapping mappings/UDToHindiMonodix.toml
python -m bhaashik_morph.cli.main cpg-to-hindi-monodix input-feats.txt --mapping mappings/CPGToHindiMonodix.toml
python -m bhaashik_morph.cli.main hindi-monodix-to-ud input-tags.txt --mapping mappings/HindiMonodixToUD.toml
python -m bhaashik_morph.cli.main hindi-monodix-to-cpg input-tags.txt --mapping mappings/HindiMonodixToCPG.toml
python -m bhaashik_morph.cli.main export-unimorph --feature-mapping mappings/HindiUniMorph.toml
python -m bhaashik_morph.cli.main audit-hindi-notation --output reports/hindi-notation-audit.txt
```
