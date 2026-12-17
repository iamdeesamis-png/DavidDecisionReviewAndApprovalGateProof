# DavidDecisionReviewAndApprovalGateProof (Repo45)

A local, Python-standard-library decision-review package for the ten provider/WORM questions defined by Repo44 and four strictly ordered approval gates. It prepares a review record; it does not select a provider, create an account, connect a service, submit an anchor, deploy, or execute anything.

## Scope and safety

- Offline Python standard library only. No dependencies, network calls, signup, account creation, or provider discovery.
- No provider is selected or connected. Candidate, account, price, contract, and evidence values remain blank placeholders.
- No real David answers, approvals, signatures, or Muse checkpoints are created by the live baseline or synthetic simulation.
- No real identity is authenticated by this package. Actor labels such as OWNER:DAVID and MUSE:CHECKPOINT are input labels only; they are not cryptographic identity proofs.
- Execution is hard-coded disabled in all decision outputs.
- Upstream repositories are read-only; this package has no upstream write adapter.

## Package layout

| Path | Purpose |
|---|---|
| decisionproof/questions.py | Ten Repo44 review questions and required evidence |
| decisionproof/questionnaire.py | Per-question UNANSWERED -> ANSWERED -> CONFIRMED state machine; validation and consistency checks |
| decisionproof/gates.py | Four sequential, scope-bound, dual-gated approvals; cooling-off and revocation model |
| decisionproof/ledger.py | SHA-256 hash-chained local event ledger and verifier |
| decisionproof/session.py | Review session, sealed record, live baseline, fixture-only simulation |
| decisionproof/brief.py | Plain-language decision brief with options, risks and cost placeholders |
| decisionproof/cli.py | Single CLI entry point |
| schemas/ | JSON schema descriptions for questionnaire, approval state and sealed record |
| tests/ | Unit, integration, negative and CLI tests |
| .ci/run-tests.sh | Offline CI test runner |

## Review questions

1. Provider and exact legal entity/account under consideration.
2. Compliance-mode retention and non-shortenable retention controls.
3. Object-lock and legal-hold guarantees.
4. Separation of writer, retention administrator, provider administrator and auditors.
5. Receipt signing, key pinning, rotation and revocation.
6. Split-view, omission and equivocation detection.
7. Recovery/export using provider receipts alone.
8. Jurisdiction, region, residency and cross-border rules.
9. Full cost and exit model.
10. Remaining evidence gaps and independent verifier for each claim.

The live session starts with all ten questions UNANSWERED. Each question advances independently. Contradictory decision claims are rejected; for example, a connection approval cannot be recorded as consistent if selection was not approved.

## Approval gates

The gate order is fixed:

1. DAVID_PROVIDER_SELECTION — selection for evaluation only.
2. DAVID_ADAPTER_IMPLEMENTATION — vendor-specific adapter work.
3. DAVID_PROVIDER_CONNECTION — a separately scoped provider connection.
4. DAVID_FIRST_ANCHOR — one specifically identified first anchor.

Every gate binds an intent to a SHA-256 scope digest and exact wording template. It requires both a separate Muse checkpoint and a separate David confirmation; neither substitutes for the other. A 24-hour cooling-off interval is the conservative local default. Reusing an intent or confirmation for another gate is rejected. Revoking a gate also revokes downstream gates.

The gate model is not an authentication system: it records local, caller-supplied actor references and explicitly reports NOT_VERIFIED_IN_THIS_LOCAL_MODEL. Production use would require independent authentication and externally verifiable receipts, none of which are implemented here. No approval is inferred from the existence of a question answer.

## CLI

Run from this directory:

    python3 -m decisionproof live-evaluate
    python3 -m decisionproof decision-brief
    python3 -m decisionproof blank-session
    python3 -m decisionproof simulate
    python3 -m decisionproof verify-record --record examples/record.json

blank-session prints a new empty sealed review record to stdout. Save it manually if required. simulate uses only SIMULATION:FIXTURE question confirmations and returns PASS_DECISION_RECORD_ONLY; it creates no David or Muse approval, no signature, and no provider selection/connection.

## Current live baseline

- Questions answered: 0/10
- Questions confirmed: 0/10
- David approval gates: 0/4
- Muse checkpoint: MISSING
- Provider selected/connected: NO / NO
- Ceremony: NO_GO_UNCHANGED
- Production: BLOCKED_L0
- Execution: DISABLED

## Test

    .ci/run-tests.sh

All tests use synthetic data and local in-memory records. No network or external provider is contacted.
