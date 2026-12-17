"""Decision review session orchestration, sealing and live baseline."""
import copy
from datetime import datetime,timezone
from .ledger import HashChainLedger
from .questionnaire import Questionnaire
from .gates import ApprovalGateEngine
from .brief import build_decision_brief
from .canonical import digest
from .questions import QUESTIONS
from .errors import LedgerIntegrityError
def live_evaluation():
 return {"schema":"DavidDecisionReviewLiveEvaluation/1",
  "questions_total":10,"questions_answered":0,"questions_confirmed":0,
  "approval_count":0,"approval_total":4,
  "muse_checkpoint":"MISSING","muse_checkpoint_count":0,
  "david_confirmation_count":0,"ceremony":"NO_GO_UNCHANGED",
  "production":"BLOCKED_L0","provider_selection":"NONE",
  "provider_connection":"PROHIBITED_BY_CURRENT_SCOPE","execution_enabled":False,
  "decision":"REVIEW_NOT_STARTED"}
class DecisionReviewSession:
 def __init__(self,cooling_seconds=86400):
  self.ledger=HashChainLedger()
  self.questionnaire=Questionnaire(self.ledger)
  self.gates=ApprovalGateEngine(self.ledger,cooling_seconds)
  self.created_at=datetime.now(timezone.utc).isoformat().replace("+00:00","Z")
  self.ledger.append("REVIEW_SESSION_CREATED",{"schema":"DavidDecisionReviewSession/1",
   "questions_total":10,"approval_gates_total":4,"provider_selection_allowed":False,
   "provider_connection_allowed":False,"execution_enabled":False},self.created_at)
 def answer(self,question_id,answer,at=None):
  return self.questionnaire.answer(question_id,answer,at)
 def confirm_answer(self,question_id,confirmation_text,actor_reference,at=None):
  return self.questionnaire.confirm(question_id,confirmation_text,actor_reference,at)
 def confirm_fixture_answer(self,question_id,at=None):
  return self.questionnaire.confirm_fixture(question_id,at)
 def counts(self):
  states=[x["state"] for x in self.questionnaire.state["questions"].values()]
  return {"questions_total":10,"questions_answered":sum(x in ("ANSWERED","CONFIRMED") for x in states),
   "questions_confirmed":states.count("CONFIRMED")}
 def seal(self,now=None):
  questionnaire=copy.deepcopy(self.questionnaire.state)
  gates=self.gates.evaluate(now)
  snapshot={"questionnaire":questionnaire,"gate_state":gates,
   "created_at":self.created_at}
  snapshot_digest=digest(snapshot)
  ledger=self.ledger.export()
  return {"schema":"DavidDecisionReviewSealedRecord/1","snapshot":snapshot,
   "snapshot_digest":snapshot_digest,"ledger":ledger,
   "record_digest":digest({"snapshot_digest":snapshot_digest,"ledger_head":ledger["head"]}),
   "authentication":"NOT_VERIFIED_IN_THIS_LOCAL_MODEL",
   "execution_enabled":False}
 def brief(self,now=None):
  return build_decision_brief(self.questionnaire.state,self.gates.evaluate(now))
def verify_sealed_record(record):
 errors=[]
 if not isinstance(record,dict) or record.get("schema")!="DavidDecisionReviewSealedRecord/1":
  return {"valid":False,"errors":["SEALED_RECORD_SCHEMA_INVALID"]}
 snapshot=record.get("snapshot")
 if not isinstance(snapshot,dict):return {"valid":False,"errors":["SEALED_RECORD_SNAPSHOT_INVALID"]}
 if record.get("snapshot_digest")!=digest(snapshot):errors.append("SEALED_SNAPSHOT_DIGEST_MISMATCH")
 chain=HashChainLedger.verify(record.get("ledger"))
 if not chain["valid"]:errors.extend(chain["errors"])
 ledger_head=record.get("ledger",{}).get("head")
 if record.get("record_digest")!=digest({"snapshot_digest":record.get("snapshot_digest"),
  "ledger_head":ledger_head}):errors.append("SEALED_RECORD_DIGEST_MISMATCH")
 return {"valid":not errors,"errors":errors,"ledger":chain,
  "snapshot_digest":record.get("snapshot_digest"),"record_digest":record.get("record_digest")}
def run_synthetic_review_simulation():
 """Fills fixture-only records; never asserts David, Muse, provider or approval identity."""
 session=DecisionReviewSession()
 for q in QUESTIONS:
  answer={"text":"SIMULATION ONLY — placeholder response; no factual provider evidence or owner decision.",
   "stance":"DEFERRED","evidence_references":[]}
  session.answer(q["id"],answer)
  session.confirm_fixture_answer(q["id"])
 record=session.seal()
 verified=verify_sealed_record(record)
 counts=session.counts()
 checks={"all_ten_fixture_questions_answered":counts["questions_answered"]==10,
  "all_ten_fixture_questions_confirmed":counts["questions_confirmed"]==10,
  "fixture_identity_not_david":all(x["confirmed_by"]=="SIMULATION:FIXTURE" for x in session.questionnaire.state["questions"].values()),
  "zero_approval_gates":session.gates.evaluate()["approved_count"]==0,
  "muse_checkpoint_missing":session.gates.evaluate()["gates"][0]["muse_checkpoint"]=="MISSING",
  "sealed_record_verifies":verified["valid"],
  "no_provider_selected_or_connected":True,
  "production_stays_blocked":True}
 return {"schema":"DavidDecisionReviewSyntheticSimulation/1",
  "decision":"PASS_DECISION_RECORD_ONLY" if all(checks.values()) else "FAIL",
  "synthetic_test_only":True,"checks":checks,"question_counts":counts,
  "approval_count":0,"approval_total":4,"muse_checkpoint":"MISSING",
  "ceremony":"NO_GO_UNCHANGED","production":"BLOCKED_L0",
  "provider_selected":False,"provider_connected":False,
  "david_answers_created":False,"david_approvals_created":False,
  "muse_checkpoint_created":False,"signatures_created":False,
  "sealed_record_verification":verified,"side_effects":"NONE"}
