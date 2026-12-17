"""The exact ten Repo44 review questions, kept unanswered in live state."""
QUESTIONS=(
 {"id":"Q1","question":"Which provider and exact legal entity/account are being considered?",
  "required_evidence":"Official provider identity and account-ownership evidence","topic":"provider_identity"},
 {"id":"Q2","question":"Does the service enforce compliance-mode retention with no privileged shortening or deletion?",
  "required_evidence":"Authoritative contract, configuration and independent test evidence","topic":"compliance_retention"},
 {"id":"Q3","question":"What object-lock and legal-hold guarantees apply, including expiry and governance?",
  "required_evidence":"Authoritative retention/object-lock documentation and independent verification","topic":"object_lock"},
 {"id":"Q4","question":"Are writer, retention administrator, provider administrator and two auditors operationally independent?",
  "required_evidence":"Role matrix, distinct operators and recovery-path evidence","topic":"admin_separation"},
 {"id":"Q5","question":"How are receipts signed, keys pinned, rotated and revoked?",
  "required_evidence":"Issuer-bound attestation, key fingerprints and revocation/rotation process","topic":"receipt_signing"},
 {"id":"Q6","question":"How are split views, omissions and equivocation detected?",
  "required_evidence":"Signed head API contract and two-verifier test evidence","topic":"split_view"},
 {"id":"Q7","question":"Can the anchor chain be recovered and exported using provider receipts alone?",
  "required_evidence":"Complete export format and independently witnessed recovery test","topic":"recovery_export"},
 {"id":"Q8","question":"Which jurisdiction, region, residency and cross-border rules apply?",
  "required_evidence":"Contractual and legal evidence reviewed by accountable counsel","topic":"jurisdiction"},
 {"id":"Q9","question":"What is the full cost and exit model?",
  "required_evidence":"Storage, retention, requests, retrieval, egress, minimums, taxes and termination schedule","topic":"cost_model"},
 {"id":"Q10","question":"What evidence gaps remain, and who independently verified each claim?",
  "required_evidence":"Claim-by-claim Repo43 evidence mapping","topic":"evidence_gaps"}
)
QUESTION_BY_ID={q["id"]:q for q in QUESTIONS}
