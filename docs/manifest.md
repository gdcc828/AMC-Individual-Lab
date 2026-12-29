# Public evidence and provenance

Read [publication-manifest.csv](../publication-manifest.csv) as a set of source-to-publication relationships. Several inputs can support one file. Source SHA-256 covers original bytes or the named extracted report field. Staged SHA-256 covers the public destination. [SHA256SUMS](../SHA256SUMS) covers all distributed files including the manifest except itself. The manifest omits its own digest and the root checksum file to avoid recursion.

* **unchanged** preserves source bytes. **sanitized** denotes changed identifiers, omitted fields or adapted links. **derived** covers new documentation, tables and checks. **field extraction** identifies the metrics source containing the response. **source citation** identifies an input to the prompt bibliography.
* Research paths cite the frozen source archive. CML, monitoring-v2, video, Final3 and RC1 identify source collections. Service intervals use anonymous chronological numbers. Previous-edition/ and numbered Phase prefixes identify earlier publication bytes. Reproducibility rows record inputs used to prepare the [offline workflow](../REPRODUCIBILITY.md). For an input also edited during this phase, the source digest refers to the previous edition. The staged column always identifies the current destination. These labels are provenance references, never requirements to run the public checks. No restricted inventory, raw operational sessions, access records, reversal keys or planned destinations are included.
* Final3 files use D plus the dispatch number, padded to two digits. A T-number consistently replaces an opaque tool part identifier. The [substitution log](../workstream-a/evidence/substitutions.csv) lists every changed report line and public replacement. Each CML or NIC alias is stable across responses. Lab IP addresses and the virtual redundancy protocol address are substantive network evidence. The frozen report hash is distinct from the sanitized file hash. See the [report index](../workstream-a/evidence/index.csv).
* Multimedia uses R01–R12 and the original evidence codes K7D, Q2F and B9N. Its [index](../workstream-b/evidence/index.csv) and [ledger](../workstream-b/adjudication/final_ledger.csv) link exact report bytes to every judgment. The reference header and internal links were updated in place without shifting cited line numbers. Reference calculations, observed series, UDP intervals, inputs, original rubric and report text retain their source bytes.
* The public Explorer JSON is a derivative of the final dataset. Internal run and part identifiers are replaced consistently, and provider access, transport and serving details are excluded. Its original provenance digests describe the frozen inputs. The package checksum file describes the public copy. Its rubric has a publication heading. For byte-level comparison use the [frozen rubric](../workstream-b/methodology/rubric.md).
* Preserve newlines and encoding when checking hashes. Scientific documents may contain historical wording, commands and model errors. Treat them as historical evidence. Use the reproduction guide for executable instructions.

## Experimental source supplement

Experimental tool rows map research paths to public source files. The external proxy has the logical source name `external/thki_proxy.py`. Unchanged files match original bytes. Sanitized files include source excerpts, local bindings, pseudonyms and removal of credential defaults. Derived rows identify publication templates, tests and documentation. Phase-4-offline/ identifies the preceding document version. The original pins embedded in controller code apply only to the historic execution.

## Explorer distribution

The [standalone ZIP](../packages/AMC-Experiment-Explorer-Final.zip) contains the [Explorer data](../explorer/README.md) and its local checksum inventory. Extracted member hashes cover the sanitized publication files. The root inventory also covers the ZIP container. Internal preparation reports are outside the distribution.

## Phase 7A

Phase-7A-input/ identifies the preceding publication version. License rows cite the original text URLs. The MIT template digest precedes insertion of the author and year. New documentation and credential templates cite a relevant input. For license assignments and exclusions see [LICENSING.md](../LICENSING.md).

## Phase 7B

`Author-supplied/` identifies the approved CML screenshots, including the refreshed VoIP image. Their source and staged hashes cover the same PNG bytes. `Phase-7B-input/` identifies the previous edition of documentation updated during the final review.
