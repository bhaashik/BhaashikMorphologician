# Input Data

This directory contains source corpora, lexicons, paradigm files, and reference monodix data
used by the current Bhaashik Morphologician workflows. It is intentionally versioned in-repo so
the current build, test, and release workflows stay reproducible without an external data bundle.

## Layout

- `hindi/` contains the verified Hindi Apertium monodix reference.
- `bhojpuri/`, `maithili/`, and `magahi/` contain language-specific raw, tagged, chunked,
  lexicon, and paradigm material when available.
- `paradigms/` contains normalized short-path paradigm copies used by build and test
  workflows.

Editor backup files ending in `~` are ignored by the repository and should not be treated as
source data.
