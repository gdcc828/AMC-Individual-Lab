# Final3 Unified v2.0 · Verified prompt and scoring evidence

TH Köln · Advanced Multimedia Communications · Individual Lab  
Scientific decisions frozen 21 December 2026 · Publication supplement prepared 28 December 2026

**Original material.** Only `diagnostic-v2.0.md` is the original, byte-for-byte diagnostic template (S01). Use that file alone as the prompt. The rubric, fault inventory and review decisions were withheld from the diagnostic task.

**Publication material.** Read [scoring.md](scoring.md) for the consolidated method. [sources.csv](sources.csv) gives repository-relative archival citations and SHA-256 digests of the original files. The references identify provenance and need no checkout to read this package. The 60-row [ledger](scoring-ledger.csv) and 23-row [decision register](adjudications.csv) retain frozen TP sets, false causes, line locators and rationales. The export omits opaque run IDs and historical review questions. E-numbers refer to the original review evidence. Dispatch numbers join to the Final Edition dataset. The decision register is a subset of the ledger.

## How the prompt was verified

The IOL branch of S02 reads the template as bytes and requires exactly one placeholder. For each accepted dispatch, use the title TOP-01, TOP-02 or TOP-03 and its corresponding CML lab ID. Preserve capitalization, spaces, parentheses, encoding and every other byte, including the final newline.

```python
assert template.count(b"[LAB_REFERENCE]") == 1
submitted = template.replace(b"[LAB_REFERENCE]", f"{title} ({lab_id})".encode("utf-8"))
```

For each of the 60 accepted rows in S17, the archive comparison checked the run's metrics and final report hashes, the lab binding in its request and metrics against the baseline, the rendered bytes against prompt.md and both recorded prompt digests. Following S03, it required exactly one user text part in the exported session and compared its UTF-8 bytes with the submission. All checks passed. There were 21, 21 and 18 accepted rows respectively and three distinct rendered digests.

[verification.csv](verification.csv) records dispatch-level results. The hash columns for request and metrics are the stored prompt digests, not the digests of entire JSON files. Real lab identifiers and raw sessions remain with the controller. A new lab ID necessarily changes the rendered hash.

## Offline check

Run `python3 -B verify.py` from the extracted directory using Python 3.10 or later. This checks package integrity, the template, digest agreement and joins between accepted evidence and decisions. Repeating the original session comparison requires the restricted source archive. Checksums support integrity checking without authenticating authorship.

For Explorer integration, present the template verbatim in a prompt tab, the consolidation in a separate scoring tab and the two CSV tables as evidence. Preserve the final D61 ruling. This supplement contains no new observations.
