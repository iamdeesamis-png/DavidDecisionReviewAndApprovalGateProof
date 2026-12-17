"""Per-question state machine with consistency checks; no answers are prefilled."""
import copy,re
from .questions import QUESTIONS,QUESTION_BY_ID
from .errors import ValidationError,ContradictoryAnswer,StateTransitionError
from .canonical import digest
ALLOWED_STANCES={"FACT","UNKNOWN","DEFERRED","NOT_APPLICABLE"}
ORDER=("provider_selection","adapter_implementation","provider_connection","first_anchor")
def blank_questionnaire():
 return {"schema":"DavidDecisionQuestionnaire/1","questions":{
  q["id"]:{"question":q["question"],"required_evidence":q["required_evidence"],
   "state":"UNANSWERED","answer":None,"answer_digest":None,"confirmed_by":None,
   "confirmed_at":None} for q in QUESTIONS}}
def _check_text(value):
 if not isinstance(value,str) or not value.strip() or len(value)>4000:
  raise ValidationError("ANSWER_TEXT_INVALID")
 if any(ord(c)<32 and c not in "\\n\\t" for c in value):
  raise ValidationError("ANSWER_CONTROL_CHARACTER_REJECTED")
 if re.search(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",value,re.I):
  raise ValidationError("SECRET_MATERIAL_REJECTED")
 return value.strip()
def _decision_state(answer,gate):
 claims=answer.get("decision_claims",{})
 return claims.get(gate) if isinstance(claims,dict) else None
def validate_answer(question_id,answer,current=None):
 if question_id not in QUESTION_BY_ID:raise ValidationError("UNKNOWN_QUESTION_ID")
 if not isinstance(answer,dict):raise ValidationError("ANSWER_MUST_BE_OBJECT")
 text=_check_text(answer.get("text"))
 stance=answer.get("stance","FACT")
 if stance not in ALLOWED_STANCES:raise ValidationError("ANSWER_STANCE_INVALID")
 evidence=answer.get("evidence_references",[])
 if not isinstance(evidence,list) or len(evidence)>20 or any(not isinstance(x,str) or len(x)>200 for x in evidence):
  raise ValidationError("ANSWER_EVIDENCE_REFERENCES_INVALID")
 claims=answer.get("decision_claims",{})
 if not isinstance(claims,dict):raise ValidationError("DECISION_CLAIMS_INVALID")
 if set(claims)-set(ORDER):raise ValidationError("UNKNOWN_DECISION_CLAIM")
 if any(v not in ("APPROVED","NOT_APPROVED","DEFERRED") for v in claims.values()):
  raise ValidationError("DECISION_CLAIM_VALUE_INVALID")
 normalized={"text":text,"stance":stance,"evidence_references":list(evidence),
  "decision_claims":dict(claims)}
 if current is not None:
  answers={}
  for qid,item in current["questions"].items():
   if item["state"] in ("ANSWERED","CONFIRMED") and qid!=question_id:
    answers[qid]=item["answer"]
  answers[question_id]=normalized
  claims_by_gate={g:None for g in ORDER}
  for a in answers.values():
   for gate,value in a.get("decision_claims",{}).items():
    if value=="APPROVED":claims_by_gate[gate]="APPROVED"
    elif value=="NOT_APPROVED":claims_by_gate[gate]="NOT_APPROVED"
  for i,gate in enumerate(ORDER):
   if claims_by_gate[gate]=="APPROVED":
    missing=[prior for prior in ORDER[:i] if claims_by_gate[prior]!="APPROVED"]
    if missing:raise ContradictoryAnswer("APPROVAL_SEQUENCE_CONTRADICTION:"+gate+":requires:"+",".join(missing))
  if claims_by_gate["provider_selection"]=="NOT_APPROVED" and any(
   claims_by_gate[g]=="APPROVED" for g in ORDER[1:]):
   raise ContradictoryAnswer("DOWNSTREAM_APPROVAL_WITH_SELECTION_DENIED")
 return normalized
class Questionnaire:
 def __init__(self,ledger=None,state=None):
  from .ledger import HashChainLedger
  self.ledger=ledger or HashChainLedger()
  self.state=copy.deepcopy(state or blank_questionnaire())
 def answer(self,question_id,answer,at=None):
  item=self.state["questions"].get(question_id)
  if item is None:raise ValidationError("UNKNOWN_QUESTION_ID")
  if item["state"]!="UNANSWERED":raise StateTransitionError("ANSWER_ALLOWED_ONLY_FROM_UNANSWERED")
  normalized=validate_answer(question_id,answer,self.state)
  d=digest(normalized)
  self.ledger.append("QUESTION_ANSWERED",{"question_id":question_id,"answer":normalized,"answer_digest":d},at)
  item.update({"state":"ANSWERED","answer":normalized,"answer_digest":d})
  return copy.deepcopy(item)
 def confirm(self,question_id,confirmation_text,actor_reference,at=None):
  item=self.state["questions"].get(question_id)
  if item is None:raise ValidationError("UNKNOWN_QUESTION_ID")
  if item["state"]!="ANSWERED":raise StateTransitionError("CONFIRM_REQUIRES_ANSWERED")
  if confirmation_text!="CONFIRM "+question_id+" "+item["answer_digest"]:
   raise ValidationError("QUESTION_CONFIRMATION_PHRASE_MISMATCH")
  if actor_reference!="OWNER:DAVID":raise ValidationError("QUESTION_CONFIRMATION_ACTOR_MISMATCH")
  when=at or __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()
  self.ledger.append("QUESTION_CONFIRMED",{"question_id":question_id,
   "answer_digest":item["answer_digest"],"actor_reference":actor_reference,
   "confirmation_phrase_digest":digest(confirmation_text)},when)
  item.update({"state":"CONFIRMED","confirmed_by":"OWNER:DAVID",
   "confirmed_at":when})
  return copy.deepcopy(item)
 def confirm_fixture(self,question_id,at=None):
  """Simulation-only state transition; cannot be represented as David confirmation."""
  item=self.state["questions"].get(question_id)
  if item is None:raise ValidationError("UNKNOWN_QUESTION_ID")
  if item["state"]!="ANSWERED":raise StateTransitionError("FIXTURE_CONFIRM_REQUIRES_ANSWERED")
  when=at or __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()
  self.ledger.append("QUESTION_FIXTURE_CONFIRMED",{"question_id":question_id,
   "answer_digest":item["answer_digest"],"actor_reference":"SIMULATION:FIXTURE"},when)
  item.update({"state":"CONFIRMED","confirmed_by":"SIMULATION:FIXTURE",
   "confirmed_at":when})
  return copy.deepcopy(item)
 def export(self):
  return {"questionnaire":copy.deepcopy(self.state),"ledger":self.ledger.export()}
