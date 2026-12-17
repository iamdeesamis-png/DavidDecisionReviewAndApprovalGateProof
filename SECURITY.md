# Security and limitations

## Security invariants

- Default state is unanswered, unapproved, disconnected and execution-disabled.
- The live evaluation is a fixed conservative baseline: 0/10 answers, 0/4 approval gates, Muse checkpoint missing, ceremony NO_GO_UNCHANGED, production BLOCKED_L0.
- Question answers are validated, bounded, checked for control characters and obvious private-key PEM markers, and bound into a SHA-256 event chain.
- Approval intents are scope-digest-bound and ordered selection -> adapter -> connection -> first anchor.
- Each approval gate requires distinct Muse-checkpoint and David-confirmation records, exact gate wording, a non-transferable intent reference and cooling-off time.
- A revocation invalidates the selected gate and all downstream gates.
- Synthetic confirmations are explicitly labeled SIMULATION:FIXTURE and cannot count as David confirmations.
- All outputs state execution_enabled: false.

## Threats addressed

Malformed answers, oversized text, control characters, obvious PEM private-key disclosure, unknown question IDs, duplicate state transitions, contradictory approval claims, out-of-order gates, wrong scope digests, intent reuse, mismatched confirmation wording, forged actor labels in negative tests, stale/naive timestamps, event tampering, event reordering, and altered chain heads.

## Explicit limitations

1. SHA-256 hash chaining is tamper-evident only when a trusted prior head is independently retained. This local ledger is not WORM storage and is not rollback-resistant by itself.
2. The ledger has no cryptographic signatures, trusted timestamp authority, external witness quorum, or production identity provider.
3. OWNER:DAVID and MUSE:CHECKPOINT are caller-supplied labels. The package does not authenticate either principal. A local event must never be represented as an authenticated David approval or Muse checkpoint.
4. The 24-hour cooling-off interval is a conservative local policy default, not a legal or owner-approved rule.
5. No provider candidates are evaluated, selected, connected, or registered. No account, credentials, API token, secret, cost, contract, or jurisdiction data is present.
6. This package cannot authorize execution, provider connection, anchor submission, deployment, release, or any external action.
7. JSON Schema files document record shapes; runtime validation is performed by the Python package and tests.

## Operational boundary

The package is offline and standard-library-only. Do not add provider SDKs, network clients, credential loaders, subprocess execution, external identity claims, or production approval paths without a separately reviewed design and explicit owner authorization. Upstream repositories are read-only.
