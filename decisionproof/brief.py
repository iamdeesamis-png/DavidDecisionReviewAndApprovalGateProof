"""Plain-language decision brief. All provider and cost fields remain placeholders."""
from .questions import QUESTIONS
from .gates import GATE_ORDER,GATE_LABELS,GATE_WORDING
def build_decision_brief(questionnaire=None,gate_state=None):
 questionnaire=questionnaire or {"questions":{q["id"]:{"state":"UNANSWERED","answer":None} for q in QUESTIONS}}
 gate_state=gate_state or {"gates":[{"gate_id":g,"status":"NOT_REQUESTED"} for g in GATE_ORDER],
  "approved_count":0,"total_gates":4}
 qrows=[]
 for q in QUESTIONS:
  item=questionnaire["questions"].get(q["id"],{})
  qrows.append({"id":q["id"],"question":q["question"],"required_evidence":q["required_evidence"],
   "state":item.get("state","UNANSWERED"),"answer":item.get("answer")})
 return {"schema":"DavidDecisionBrief/1","title":"David's provider decision review",
  "purpose":"Review evidence and record a deliberate decision. This brief does not select or connect a provider.",
  "current_recommendation":"DEFER: no provider selection or connection is authorized by this review package.",
  "options":[
   {"option":"DEFER","meaning":"Keep all gates closed while evidence is collected and independently reviewed.","risk":"No provider-backed WORM capability is available; current production state remains blocked."},
   {"option":"DECLINE","meaning":"Record that the current candidate or proposal is not acceptable.","risk":"A different design or later review may be required."},
   {"option":"CONSIDER_SELECTION_ONLY","meaning":"If evidence is complete, consider a separately scoped selection-for-evaluation decision.","risk":"Selection does not authorize adapter work, connection, account creation, anchor submission or production."}],
  "questions":qrows,
  "gates":[{"gate_id":g,"label":GATE_LABELS[g],"status":next((x["status"] for x in gate_state["gates"] if x["gate_id"]==g),"NOT_REQUESTED"),
   "exact_wording_template":GATE_WORDING[g]} for g in GATE_ORDER],
  "dual_gate_rule":"Every gate requires both a gate-specific Muse checkpoint and David's separate exact-wording confirmation. Neither substitutes for the other.",
  "cooling_off":"A 24-hour cooling-off period starts from the recorded intent timestamp. No gate is active before it expires.",
  "non_transferability":"Each confirmation is bound to one gate, one scope digest and one intent reference. Reuse across gates is rejected.",
  "revocation":"David or Muse may revoke a pending/approved gate; revocation also invalidates downstream gates.",
  "cost_placeholders":{"currency":None,"storage":None,"retention":None,"requests":None,"retrieval_egress":None,"minimum_commitment":None,"taxes":None,"exit_cost":None},
  "risks":["No verified provider identity, contract, jurisdiction, retention guarantees or costs are supplied.",
   "A local confirmation record is not cryptographic proof of David's identity.",
   "A Muse checkpoint in this local model is not proof of a trusted external Muse identity.",
   "Hash chaining detects alteration only when the trusted prior head is retained independently.",
   "No approval can lift Repo44's NO_GO_UNCHANGED or BLOCKED_L0 production state."],
  "explicit_non_authorizations":["No provider selection","No adapter implementation","No provider connection or account creation",
   "No first anchor","No spend","No deployment, execution or release"],
  "live_gate_count":gate_state.get("approved_count",0),"live_gate_total":4,
  "production":"BLOCKED_L0","ceremony":"NO_GO_UNCHANGED"}
