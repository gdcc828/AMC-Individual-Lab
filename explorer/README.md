# AMC Experiment Explorer — Final Edition

**Hosted access is private.** The [Final Edition](https://amc-experiment-explorer-final.valiantmangrove.chatgpt.site) awaits synchronization with this sanitized dataset and separate approval for public access. Hosted and local bytes may differ. The files here are the publication data for visualization. This package contains no frontend, deployment credentials or live service dependency.

## Reading the data

Open [dataset.json](dataset.json) with a JSON viewer and use the [data dictionary](DATA_DICTIONARY.md) to identify tables, keys and units. Resolve file paths relative to this directory.

| Collection | Coverage | Join to repository evidence |
|---|---|---|
| `workstream_a` | 60 accepted Final3 runs, 54 in complete blocks | Use dispatch numbers and D-prefixed report IDs with `workstream-a/evidence/index.csv` and `workstream-a/prompt-and-scoring/scoring-ledger.csv`. |
| `workstream_b` | 12 multimedia reports from three recordings, 72 dimension judgments | Match R01–R12 and evidence IDs to `workstream-b/results/report_scores.csv` and `workstream-b/adjudication/final_ledger.csv`. |

Final3 micro-F1 and multimedia rubric points answer separate questions. The matched Final3 subset retains the same four observed Sol TOP-03 runs. The multimedia observations cover one recording per load in fixed order. Consult the workstream methods and final decisions before interpreting differences.

* [Topology notes](evidence/topologies.md) accompany the Final3 observations and excerpts embedded in JSON.
* [Multimedia evidence](evidence/multimedia/) includes the prompt, case inputs, publication rubric and selected report lines. K7D, Q2F and B9N correspond to MM-01, MM-02 and MM-03 respectively.
* [Telemetry](telemetry/) contains recorded series, labeled utilization ratios and native UDP intervals. Keep the case ID when joining relative times.

The full repository preserves the complete accepted reports and authoritative scoring decisions. The visualization copy uses pseudonyms and omits provider transport metadata. Report excerpts retain their line numbering. Original source digests in `provenance` are citations. The local checksums cover distributed bytes.

## Verify the download

Extract `AMC-Experiment-Explorer-Final.zip` and run the following from the extracted `explorer` directory with GNU Coreutils.

```bash
sha256sum -c SHA256SUMS
```

All entries should report `OK`. The checksum file excludes itself. The repository’s root checksums cover the ZIP. Preserve names, encoding and line endings when transferring the package.

Before any hosted update, compare the proposed upload with these checksums, check the displayed cohorts and case mappings against the published ledgers, and obtain redistribution and privacy approval. No blanket reuse license is granted. See `docs/rights.md` in the full repository.
