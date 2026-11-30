# Freshness and evaluation contracts

## Missing expiry is different from malformed expiry

Normalized records carry `expiry_state`: `missing` for an absent/null source
`expiryDate`, `valid` for successfully parsed Unix seconds, or `invalid` for a
supplied value that cannot be parsed. Invalid values remain in `raw_payload`,
with a diagnostic, while `expires_at` remains null. They are classified as
`invalid_timestamp` and excluded before keyword or semantic retrieval.

Legacy snapshots have no marker. The shared classifier checks their retained
expiry diagnostic and source payload, so an invalid value previously normalized
to null cannot become current. SQL import derives the missing marker from the
original payload and keeps all other provenance checks. The marker is stored in
the existing JSONB record; no schema migration, destructive rewrite or provider
refresh is required. Unknown or inconsistent markers also fail closed.

Ingestion withholds an otherwise open job with invalid expiry, reports a status
failure, and respects the existing ten-minute retry boundary. A later permitted
valid detail response can restore eligibility. Truly missing expiry still allows
an open, active and recently verified job to qualify.

## Separate fingerprints for separate purposes

`semantic.content_hash()` is unchanged. It hashes the embedding document and
continues to support cached-vector reuse when salary, eligibility or status
changes without changing that document.

`evaluate.evaluation_fingerprint()` hashes canonical JSON containing source
identity, full ranking text, application URL, categories, employment type,
seniority, country/timezone restrictions, remote type, salary bounds/currency/
period, expiry and its validity, status, active flag, verification time and the
source-update tie breaker. It ignores ingestion-only bookkeeping and irrelevant
raw metadata. Changes conservatively invalidate labels, even if a particular
query would produce the same result.

The label contract now requires:

- `fingerprint_version: 1`;
- `snapshot_as_of`: the captured snapshot's timezone-aware `run_at` instant;
- `corpus`: source ID to **evaluation fingerprint**, not embedding hash;
- the existing `source`, `label_source` and query `cases` with explicit grades.

Binding the clock matters: unchanged rows can expire or cross the verification
TTL. Equivalent timezone offsets represent the same instant. Both deterministic
and hybrid evaluation reject stale/mismatched labels before ranking.

The historical `evaluations/real_jobs.json` is intentionally unchanged and is
rejected under this contract. Its Codex-authored judgments remain **unreviewed**.
No replacement real-corpus labels or revised quality metrics were generated.
An independent reviewer must inspect a genuine captured corpus and its timestamp,
confirm or replace the relevance grades, and then record the new fingerprints and
version. Merely rehashing old judgments is not evidence of review. Synthetic
labels in unit tests verify mechanics only; they do not measure job relevance.
