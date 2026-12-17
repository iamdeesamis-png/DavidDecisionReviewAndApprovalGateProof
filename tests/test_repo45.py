import json
import subprocess
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from decisionproof.brief import build_decision_brief
from decisionproof.canonical import digest
from decisionproof.errors import (
    ContradictoryAnswer, GateError, StateTransitionError, ValidationError,
)
from decisionproof.gates import (
    ApprovalGateEngine, COOLING_OFF_SECONDS, GATE_ORDER, GATE_WORDING,
    exact_confirmation_phrase,
)
from decisionproof.ledger import HashChainLedger
from decisionproof.questionnaire import Questionnaire, blank_questionnaire, validate_answer
from decisionproof.questions import QUESTIONS
from decisionproof.session import (
    DecisionReviewSession, live_evaluation, run_synthetic_review_simulation,
    verify_sealed_record,
)

BASE = datetime(2026, 1, 1, tzinfo=timezone.utc)
def iso(dt=BASE):
    return dt.isoformat().replace("+00:00", "Z")
def fixture_answer(text="Synthetic test note; no owner decision."):
    return {"text": text, "stance": "DEFERRED", "evidence_references": []}

class QuestionSchemaTests(unittest.TestCase):
    def test_exactly_ten_questions(self):
        self.assertEqual(len(QUESTIONS), 10)
        self.assertEqual([q["id"] for q in QUESTIONS], [f"Q{i}" for i in range(1, 11)])
    def test_question_ids_unique(self):
        self.assertEqual(len({q["id"] for q in QUESTIONS}), 10)
    def test_blank_state_has_no_answers(self):
        q = blank_questionnaire()
        self.assertTrue(all(x["state"] == "UNANSWERED" and x["answer"] is None
                            for x in q["questions"].values()))
    def test_blank_state_has_exact_schema(self):
        self.assertEqual(blank_questionnaire()["schema"], "DavidDecisionQuestionnaire/1")
    def test_answer_validation_requires_object(self):
        with self.assertRaises(ValidationError): validate_answer("Q1", "text")
    def test_unknown_question_rejected(self):
        with self.assertRaises(ValidationError): validate_answer("Q11", fixture_answer())
    def test_empty_answer_rejected(self):
        with self.assertRaises(ValidationError): validate_answer("Q1", {"text": "  "})
    def test_answer_length_limit(self):
        with self.assertRaises(ValidationError): validate_answer("Q1", {"text": "x" * 4001})
    def test_control_character_rejected(self):
        with self.assertRaises(ValidationError): validate_answer("Q1", {"text": "ok\x00bad"})
    def test_private_key_material_rejected(self):
        with self.assertRaises(ValidationError):
            validate_answer("Q1", {"text": "-----BEGIN " + "PRIVATE KEY-----"})
    def test_invalid_stance_rejected(self):
        with self.assertRaises(ValidationError):
            validate_answer("Q1", {"text": "note", "stance": "APPROVED"})
    def test_evidence_reference_type_rejected(self):
        with self.assertRaises(ValidationError):
            validate_answer("Q1", {"text": "note", "evidence_references": "not-list"})
    def test_unknown_decision_claim_rejected(self):
        with self.assertRaises(ValidationError):
            validate_answer("Q1", {"text": "note", "decision_claims": {"provider": "APPROVED"}})
    def test_invalid_decision_claim_value_rejected(self):
        with self.assertRaises(ValidationError):
            validate_answer("Q1", {"text": "note", "decision_claims": {"provider_selection": "YES"}})
    def test_approve_connection_without_selection_rejected(self):
        q = Questionnaire()
        with self.assertRaises(ContradictoryAnswer):
            q.answer("Q3", {"text": "synthetic", "decision_claims": {"provider_connection": "APPROVED"}})
    def test_approve_adapter_without_selection_rejected(self):
        q = Questionnaire()
        with self.assertRaises(ContradictoryAnswer):
            q.answer("Q2", {"text": "synthetic", "decision_claims": {"adapter_implementation": "APPROVED"}})
    def test_approve_anchor_without_prior_gates_rejected(self):
        q = Questionnaire()
        with self.assertRaises(ContradictoryAnswer):
            q.answer("Q10", {"text": "synthetic", "decision_claims": {"first_anchor": "APPROVED"}})
    def test_selection_denial_conflicts_with_downstream_approval(self):
        q = Questionnaire()
        q.answer("Q1", {"text": "synthetic", "decision_claims": {"provider_selection": "NOT_APPROVED"}})
        with self.assertRaises(ContradictoryAnswer):
            q.answer("Q3", {"text": "synthetic", "decision_claims": {"provider_connection": "APPROVED"}})

class QuestionnaireStateTests(unittest.TestCase):
    def setUp(self): self.q = Questionnaire()
    def test_answer_transitions_one_question(self):
        item = self.q.answer("Q1", fixture_answer())
        self.assertEqual(item["state"], "ANSWERED")
        self.assertEqual(self.q.state["questions"]["Q2"]["state"], "UNANSWERED")
    def test_answer_cannot_be_repeated(self):
        self.q.answer("Q1", fixture_answer())
        with self.assertRaises(StateTransitionError): self.q.answer("Q1", fixture_answer("second"))
    def test_confirmation_requires_answer(self):
        with self.assertRaises(StateTransitionError):
            self.q.confirm("Q1", "CONFIRM Q1 " + "a" * 64, "OWNER:DAVID", iso())
    def test_wrong_confirmation_digest_rejected(self):
        self.q.answer("Q1", fixture_answer())
        with self.assertRaises(ValidationError):
            self.q.confirm("Q1", "CONFIRM Q1 " + "0" * 64, "OWNER:DAVID", iso())
    def test_wrong_actor_rejected(self):
        self.q.answer("Q1", fixture_answer())
        d = self.q.state["questions"]["Q1"]["answer_digest"]
        with self.assertRaises(ValidationError):
            self.q.confirm("Q1", "CONFIRM Q1 " + d, "MUSE:CHECKPOINT", iso())
    def test_fixture_confirmation_is_not_david(self):
        self.q.answer("Q1", fixture_answer())
        item = self.q.confirm_fixture("Q1", iso())
        self.assertEqual(item["confirmed_by"], "SIMULATION:FIXTURE")
        self.assertNotEqual(item["confirmed_by"], "OWNER:DAVID")
    def test_fixture_confirmation_has_distinct_ledger_event(self):
        self.q.answer("Q1", fixture_answer())
        self.q.confirm_fixture("Q1", iso())
        kinds = [e["kind"] for e in self.q.ledger.events]
        self.assertIn("QUESTION_FIXTURE_CONFIRMED", kinds)
        self.assertNotIn("QUESTION_CONFIRMED", kinds)

class LedgerTests(unittest.TestCase):
    def test_empty_ledger_verifies(self):
        self.assertTrue(HashChainLedger.verify(HashChainLedger().export())["valid"])
    def test_append_only_chain_verifies(self):
        ledger = HashChainLedger()
        ledger.append("ONE", {"x": 1}, iso())
        ledger.append("TWO", {"y": 2}, iso())
        self.assertTrue(HashChainLedger.verify(ledger.export())["valid"])
    def test_payload_tampering_detected(self):
        ledger = HashChainLedger()
        ledger.append("ANSWER", {"text": "original"}, iso())
        record = ledger.export()
        record["events"][0]["payload"]["text"] = "tampered"
        self.assertFalse(HashChainLedger.verify(record)["valid"])
    def test_event_reordering_detected(self):
        ledger = HashChainLedger()
        ledger.append("ONE", {}, iso()); ledger.append("TWO", {}, iso())
        record = ledger.export(); record["events"].reverse()
        self.assertFalse(HashChainLedger.verify(record)["valid"])
    def test_head_tampering_detected(self):
        ledger = HashChainLedger(); ledger.append("ONE", {}, iso())
        record = ledger.export(); record["head"] = "f" * 64
        self.assertIn("LEDGER_HEAD_MISMATCH", HashChainLedger.verify(record)["errors"])
    def test_malformed_export_rejected(self):
        self.assertFalse(HashChainLedger.verify({"schema": "bad"} )["valid"])

class ApprovalGateTests(unittest.TestCase):
    def setUp(self): self.gates = ApprovalGateEngine()
    def test_exact_four_gate_order(self):
        self.assertEqual(GATE_ORDER, (
            "DAVID_PROVIDER_SELECTION", "DAVID_ADAPTER_IMPLEMENTATION",
            "DAVID_PROVIDER_CONNECTION", "DAVID_FIRST_ANCHOR"))
    def test_initial_gates_all_unrequested(self):
        state = self.gates.evaluate(iso())
        self.assertEqual(state["approved_count"], 0)
        self.assertTrue(all(g["status"] == "NOT_REQUESTED" for g in state["gates"]))
    def test_adapter_cannot_skip_selection(self):
        gate = GATE_ORDER[1]
        with self.assertRaises(GateError):
            self.gates.request(gate, "a" * 64, GATE_WORDING[gate], iso())
    def test_connection_cannot_skip_prior_gates(self):
        gate = GATE_ORDER[2]
        with self.assertRaises(GateError):
            self.gates.request(gate, "a" * 64, GATE_WORDING[gate], iso())
    def test_first_anchor_cannot_skip_prior_gates(self):
        gate = GATE_ORDER[3]
        with self.assertRaises(GateError):
            self.gates.request(gate, "a" * 64, GATE_WORDING[gate], iso())
    def test_invalid_scope_digest_rejected(self):
        with self.assertRaises(ValidationError):
            self.gates.request(GATE_ORDER[0], "not-digest", GATE_WORDING[GATE_ORDER[0]], iso())
    def test_wrong_exact_wording_rejected(self):
        with self.assertRaises(ValidationError):
            self.gates.request(GATE_ORDER[0], "a" * 64, "approve all", iso())
    def test_muse_checkpoint_requires_matching_intent(self):
        gate = GATE_ORDER[0]
        intent = self.gates.request(gate, "a" * 64, GATE_WORDING[gate], iso())
        with self.assertRaises(GateError):
            self.gates.checkpoint_muse(gate, "INTENT:wrong", "MUSE CHECKPOINT " + gate + " " + "a" * 64, iso())
    def test_forged_muse_phrase_rejected(self):
        gate = GATE_ORDER[0]
        intent = self.gates.request(gate, "a" * 64, GATE_WORDING[gate], iso())
        with self.assertRaises(ValidationError):
            self.gates.checkpoint_muse(gate, intent["intent_reference"], "Muse approves", iso())
    def test_david_confirmation_wrong_actor_rejected(self):
        gate = GATE_ORDER[0]
        intent = self.gates.request(gate, "a" * 64, GATE_WORDING[gate], iso())
        with self.assertRaises(ValidationError):
            self.gates.confirm_david(gate, intent["intent_reference"], GATE_WORDING[gate],
                exact_confirmation_phrase(gate, "a" * 64), "MUSE:CHECKPOINT", iso())
    def test_david_confirmation_wrong_phrase_rejected(self):
        gate = GATE_ORDER[0]
        intent = self.gates.request(gate, "a" * 64, GATE_WORDING[gate], iso())
        with self.assertRaises(ValidationError):
            self.gates.confirm_david(gate, intent["intent_reference"], GATE_WORDING[gate],
                "I APPROVE ALL", "OWNER:DAVID", iso())
    def test_muse_only_does_not_approve(self):
        gate = GATE_ORDER[0]
        intent = self.gates.request(gate, "a" * 64, GATE_WORDING[gate], iso())
        self.gates.checkpoint_muse(gate, intent["intent_reference"],
            "MUSE CHECKPOINT " + gate + " " + "a" * 64, iso())
        self.assertEqual(self.gates.evaluate(iso(BASE + timedelta(days=2)))["approved_count"], 0)
    def test_local_model_does_not_claim_authentication(self):
        self.assertEqual(self.gates.evaluate(iso())["authentication"], "NOT_VERIFIED_IN_THIS_LOCAL_MODEL")
    def test_execution_always_disabled(self):
        self.assertFalse(self.gates.evaluate(iso())["execution_enabled"])
    def test_naive_timestamp_rejected(self):
        with self.assertRaises(ValidationError):
            self.gates.request(GATE_ORDER[0], "a" * 64, GATE_WORDING[GATE_ORDER[0]], "2026-01-01T00:00:00")
    def test_duplicate_intent_rejected(self):
        gate = GATE_ORDER[0]
        self.gates.request(gate, "a" * 64, GATE_WORDING[gate], iso())
        with self.assertRaises(GateError):
            self.gates.request(gate, "a" * 64, GATE_WORDING[gate], iso())

class SessionAndCLITests(unittest.TestCase):
    def test_live_baseline_exact(self):
        live = live_evaluation()
        self.assertEqual((live["questions_answered"], live["questions_total"]), (0, 10))
        self.assertEqual((live["approval_count"], live["approval_total"]), (0, 4))
        self.assertEqual(live["muse_checkpoint"], "MISSING")
        self.assertEqual(live["ceremony"], "NO_GO_UNCHANGED")
        self.assertEqual(live["production"], "BLOCKED_L0")
        self.assertFalse(live["execution_enabled"])
    def test_synthetic_simulation_passes_only_decision_record(self):
        result = run_synthetic_review_simulation()
        self.assertEqual(result["decision"], "PASS_DECISION_RECORD_ONLY")
        self.assertEqual(result["question_counts"]["questions_answered"], 10)
        self.assertEqual(result["question_counts"]["questions_confirmed"], 10)
        self.assertEqual(result["approval_count"], 0)
        self.assertEqual(result["muse_checkpoint"], "MISSING")
        self.assertFalse(result["david_answers_created"])
        self.assertFalse(result["david_approvals_created"])
        self.assertFalse(result["muse_checkpoint_created"])
        self.assertFalse(result["provider_selected"])
        self.assertFalse(result["provider_connected"])
        self.assertEqual(result["side_effects"], "NONE")
    def test_sealed_record_verifies(self):
        session = DecisionReviewSession()
        session.answer("Q1", fixture_answer())
        self.assertTrue(verify_sealed_record(session.seal())["valid"])
    def test_sealed_answer_tampering_detected(self):
        session = DecisionReviewSession(); session.answer("Q1", fixture_answer())
        record = session.seal()
        record["snapshot"]["questionnaire"]["questions"]["Q1"]["answer"]["text"] = "tampered"
        self.assertFalse(verify_sealed_record(record)["valid"])
    def test_sealed_ledger_tampering_detected(self):
        session = DecisionReviewSession(); session.answer("Q1", fixture_answer())
        record = session.seal()
        record["ledger"]["events"][0]["payload"]["questions_total"] = 999
        self.assertFalse(verify_sealed_record(record)["valid"])
    def test_record_digest_tampering_detected(self):
        record = DecisionReviewSession().seal(); record["record_digest"] = "f" * 64
        self.assertFalse(verify_sealed_record(record)["valid"])
    def test_brief_contains_options_gates_cost_placeholders(self):
        brief = build_decision_brief()
        self.assertEqual(len(brief["options"]), 3)
        self.assertEqual(len(brief["gates"]), 4)
        self.assertIsNone(brief["cost_placeholders"]["currency"])
        self.assertIn("No provider selection", brief["explicit_non_authorizations"])
    def test_cli_live_evaluate(self):
        result = subprocess.run([sys.executable, "-m", "decisionproof", "live-evaluate"],
            cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["approval_count"], 0)
    def test_cli_simulate(self):
        result = subprocess.run([sys.executable, "-m", "decisionproof", "simulate"],
            cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["decision"], "PASS_DECISION_RECORD_ONLY")

if __name__ == "__main__":
    unittest.main(verbosity=2)

class DeterministicFuzzTests(unittest.TestCase):
    def test_fuzz_malformed_question_payloads_fail_closed(self):
        import random
        rng = random.Random(4501)
        bad_values = [None, 0, [], {}, {"text": ""}, {"text": "x" * 5000},
                      {"text": "x", "stance": "ALLOW"}, {"text": "x", "evidence_references": "bad"}]
        for _ in range(120):
            value = rng.choice(bad_values)
            with self.subTest(value=repr(value)[:40]):
                with self.assertRaises(ValidationError):
                    validate_answer("Q1", value)
    def test_fuzz_unknown_gate_names_never_create_intents(self):
        import random, string
        rng = random.Random(4502)
        engine = ApprovalGateEngine()
        for _ in range(80):
            gate = "G_" + "".join(rng.choice(string.ascii_letters) for _ in range(12))
            with self.subTest(gate=gate), self.assertRaises(GateError):
                engine.request(gate, "a" * 64, "bad wording", iso())
        self.assertEqual(engine.evaluate(iso())["approved_count"], 0)
    def test_fuzz_ledger_payload_mutations_are_detected(self):
        import random
        rng = random.Random(4503)
        for index in range(60):
            ledger = HashChainLedger()
            ledger.append("FUZZ", {"index": index, "value": rng.randrange(1 << 30)}, iso())
            exported = ledger.export()
            exported["events"][0]["payload"]["index"] = index + 1
            self.assertFalse(HashChainLedger.verify(exported)["valid"])
    def test_fuzz_sealed_record_field_mutations_are_detected(self):
        import random
        rng = random.Random(4504)
        for _ in range(40):
            session = DecisionReviewSession()
            session.answer("Q1", fixture_answer())
            record = session.seal()
            field = rng.choice(["created_at", "questionnaire", "gate_state"])
            if field == "created_at":
                record["snapshot"][field] = "tampered"
            else:
                record["snapshot"][field]["tampered"] = True
            self.assertFalse(verify_sealed_record(record)["valid"])

class ApprovalTimestampFuzzTests(unittest.TestCase):
    def test_backdated_muse_checkpoint_cannot_satisfy_gate(self):
        gate = GATE_ORDER[0]
        engine = ApprovalGateEngine()
        intent = engine.request(gate, "b" * 64, GATE_WORDING[gate], iso(BASE))
        engine.checkpoint_muse(gate, intent["intent_reference"],
            "MUSE CHECKPOINT " + gate + " " + "b" * 64, iso(BASE - timedelta(seconds=1)))
        self.assertEqual(engine.evaluate(iso(BASE + timedelta(days=2)))["approved_count"], 0)
    def test_backdated_david_confirmation_cannot_satisfy_gate(self):
        gate = GATE_ORDER[0]
        engine = ApprovalGateEngine()
        intent = engine.request(gate, "c" * 64, GATE_WORDING[gate], iso(BASE))
        engine.confirm_david(gate, intent["intent_reference"], GATE_WORDING[gate],
            exact_confirmation_phrase(gate, "c" * 64), "OWNER:DAVID", iso(BASE - timedelta(seconds=1)))
        self.assertEqual(engine.evaluate(iso(BASE + timedelta(days=2)))["approved_count"], 0)
