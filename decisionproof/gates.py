"""Sequential, dual-gated, cooling-off approval model. It never executes actions."""
from datetime import datetime,timezone,timedelta
from .canonical import digest,valid_digest
from .ledger import HashChainLedger
from .errors import GateError,ValidationError
COOLING_OFF_SECONDS=24*60*60
GATE_ORDER=("DAVID_PROVIDER_SELECTION","DAVID_ADAPTER_IMPLEMENTATION",
 "DAVID_PROVIDER_CONNECTION","DAVID_FIRST_ANCHOR")
GATE_LABELS={
 "DAVID_PROVIDER_SELECTION":"David selection approval",
 "DAVID_ADAPTER_IMPLEMENTATION":"Adapter-implementation approval",
 "DAVID_PROVIDER_CONNECTION":"Provider-connection approval",
 "DAVID_FIRST_ANCHOR":"First-anchor submission approval"}
GATE_WORDING={
 "DAVID_PROVIDER_SELECTION":"I, David, approve selecting candidate [CANDIDATE_REFERENCE] for evaluation only, based on decision record [DECISION_RECORD_DIGEST]. This does not authorize adapter implementation, provider connection, account creation, or anchor submission.",
 "DAVID_ADAPTER_IMPLEMENTATION":"I, David, separately approve writing the vendor-specific adapter for [CANDIDATE_REFERENCE] under scope [IMPLEMENTATION_SCOPE_DIGEST]. This does not authorize provider connection, account creation, or anchor submission.",
 "DAVID_PROVIDER_CONNECTION":"I, David, separately approve connecting [CANDIDATE_REFERENCE] account [OPAQUE_ACCOUNT_REFERENCE] with permission scope [PERMISSION_SCOPE_DIGEST]. This does not authorize anchor submission or production use.",
 "DAVID_FIRST_ANCHOR":"I, David, separately approve submitting exactly anchor [ANCHOR_DIGEST] to [OPAQUE_ACCOUNT_REFERENCE] under retention policy [RETENTION_POLICY_DIGEST]. This is a single-anchor canary only and does not authorize further submissions or production."}
def prerequisites(gate_id):
 try:i=GATE_ORDER.index(gate_id)
 except ValueError:raise GateError("UNKNOWN_APPROVAL_GATE")
 return list(GATE_ORDER[:i])
def exact_confirmation_phrase(gate_id,scope_digest):
 return "I CONFIRM "+gate_id+" FOR SCOPE "+scope_digest
class ApprovalGateEngine:
 def __init__(self,ledger=None,cooling_seconds=COOLING_OFF_SECONDS):
  self.ledger=ledger or HashChainLedger();self.cooling_seconds=cooling_seconds
  self.intents={};self.muse_checkpoints={};self.david_confirmations={};self.revoked=set()
 def _time(self,at):
  if at is None:return datetime.now(timezone.utc)
  if isinstance(at,str):
   d=datetime.fromisoformat(at.replace("Z","+00:00"))
  elif isinstance(at,datetime):d=at
  else:raise ValidationError("TIMESTAMP_INVALID")
  if d.tzinfo is None:raise ValidationError("TIMESTAMP_MUST_BE_TIMEZONE_AWARE")
  return d.astimezone(timezone.utc)
 def _iso(self,at):return self._time(at).isoformat().replace("+00:00","Z")
 def status(self):
  return self.evaluate()
 def status_for(self,gate_id):
  x=next((x for x in self.status()["gates"] if x["gate_id"]==gate_id),None)
  return x["status"] if x else "UNKNOWN"
 def request(self,gate_id,scope_digest,wording_template,at=None):
  prerequisites(gate_id)
  if gate_id in self.intents:raise GateError("GATE_INTENT_ALREADY_EXISTS")
  if not valid_digest(scope_digest):raise ValidationError("SCOPE_DIGEST_INVALID")
  if wording_template!=GATE_WORDING[gate_id]:raise ValidationError("EXACT_APPROVAL_WORDING_MISMATCH")
  for prior in prerequisites(gate_id):
   if self.status_for(prior)!="APPROVED":raise GateError("PRIOR_GATE_NOT_APPROVED:"+prior)
  timestamp=self._iso(at)
  body={"gate_id":gate_id,"scope_digest":scope_digest,"wording_template":wording_template,
   "requested_at":timestamp}
  ref="INTENT:"+digest(body)[:32]
  record={**body,"intent_reference":ref,"wording_digest":digest(wording_template)}
  self.ledger.append("APPROVAL_INTENT_REQUESTED",record,timestamp)
  self.intents[gate_id]=record
  return dict(record)
 def checkpoint_muse(self,gate_id,intent_reference,confirmation_text,at=None):
  intent=self.intents.get(gate_id)
  if not intent or intent["intent_reference"]!=intent_reference:raise GateError("MUSE_CHECKPOINT_INTENT_MISMATCH")
  if gate_id in self.revoked:raise GateError("GATE_REVOKED")
  expected="MUSE CHECKPOINT "+gate_id+" "+intent["scope_digest"]
  if confirmation_text!=expected:raise ValidationError("MUSE_CHECKPOINT_PHRASE_MISMATCH")
  if gate_id in self.muse_checkpoints:raise GateError("MUSE_CHECKPOINT_ALREADY_USED")
  timestamp=self._iso(at)
  record={"gate_id":gate_id,"intent_reference":intent_reference,
   "scope_digest":intent["scope_digest"],"actor_reference":"MUSE:CHECKPOINT",
   "confirmation_digest":digest(confirmation_text),"checkpointed_at":timestamp}
  self.ledger.append("MUSE_CHECKPOINT_RECORDED",record,timestamp)
  self.muse_checkpoints[gate_id]=record
  return dict(record)
 def confirm_david(self,gate_id,intent_reference,wording_template,confirmation_text,actor_reference,at=None):
  intent=self.intents.get(gate_id)
  if not intent or intent["intent_reference"]!=intent_reference:raise GateError("DAVID_CONFIRMATION_INTENT_MISMATCH")
  if gate_id in self.revoked:raise GateError("GATE_REVOKED")
  if actor_reference!="OWNER:DAVID":raise ValidationError("DAVID_ACTOR_REFERENCE_REQUIRED")
  if wording_template!=GATE_WORDING[gate_id] or digest(wording_template)!=intent["wording_digest"]:
   raise ValidationError("EXACT_APPROVAL_WORDING_MISMATCH")
  if confirmation_text!=exact_confirmation_phrase(gate_id,intent["scope_digest"]):
   raise ValidationError("DAVID_EXACT_CONFIRMATION_PHRASE_MISMATCH")
  if gate_id in self.david_confirmations:raise GateError("DAVID_CONFIRMATION_ALREADY_USED")
  timestamp=self._iso(at)
  record={"gate_id":gate_id,"intent_reference":intent_reference,
   "scope_digest":intent["scope_digest"],"actor_reference":actor_reference,
   "wording_digest":intent["wording_digest"],"confirmation_digest":digest(confirmation_text),
   "confirmed_at":timestamp}
  self.ledger.append("DAVID_CONFIRMATION_RECORDED",record,timestamp)
  self.david_confirmations[gate_id]=record
  return dict(record)
 def evaluate(self,now=None):
  current=self._time(now);rows=[]
  for gate in GATE_ORDER:
   intent=self.intents.get(gate);revoked=gate in self.revoked
   prior=prerequisites(gate)
   prior_ok=all(self._is_approved_at(p,current) for p in prior)
   muse_record=self.muse_checkpoints.get(gate);david_record=self.david_confirmations.get(gate)
   muse=bool(intent and muse_record and muse_record.get("intent_reference")==intent["intent_reference"]
    and muse_record.get("scope_digest")==intent["scope_digest"]
    and self._time(muse_record["checkpointed_at"])>=self._time(intent["requested_at"]))
   david=bool(intent and david_record and david_record.get("intent_reference")==intent["intent_reference"]
    and david_record.get("scope_digest")==intent["scope_digest"]
    and self._time(david_record["confirmed_at"])>=self._time(intent["requested_at"]))
   elapsed=bool(intent and (current-self._time(intent["requested_at"])).total_seconds()>=self.cooling_seconds)
   ok=bool(intent and muse and david and prior_ok and elapsed and not revoked)
   rows.append({"gate_id":gate,"label":GATE_LABELS[gate],
    "status":"REVOKED" if revoked else "APPROVED" if ok else "PENDING" if intent else "NOT_REQUESTED",
    "intent_reference":intent["intent_reference"] if intent else None,
    "muse_checkpoint":"PRESENT" if muse else "MISSING",
    "david_confirmation":"PRESENT" if david else "MISSING",
    "cooling_off_complete":elapsed,"prerequisites":prior})
  return {"schema":"DavidApprovalGateState/1","gates":rows,
   "approved_count":sum(x["status"]=="APPROVED" for x in rows),"total_gates":4,
   "all_approved":all(x["status"]=="APPROVED" for x in rows),
   "authentication":"NOT_VERIFIED_IN_THIS_LOCAL_MODEL","execution_enabled":False}
 def _is_approved_at(self,gate_id,now):
  intent=self.intents.get(gate_id)
  if not intent or gate_id in self.revoked:return False
  muse=self.muse_checkpoints.get(gate_id);david=self.david_confirmations.get(gate_id)
  if not muse or not david:return False
  if muse.get("intent_reference")!=intent["intent_reference"] or david.get("intent_reference")!=intent["intent_reference"]:return False
  if muse.get("scope_digest")!=intent["scope_digest"] or david.get("scope_digest")!=intent["scope_digest"]:return False
  if self._time(muse["checkpointed_at"])<self._time(intent["requested_at"]):return False
  if self._time(david["confirmed_at"])<self._time(intent["requested_at"]):return False
  return (now-self._time(intent["requested_at"])).total_seconds()>=self.cooling_seconds
 def revoke(self,gate_id,actor_reference,reason_code,at=None):
  if gate_id not in GATE_ORDER:raise GateError("UNKNOWN_APPROVAL_GATE")
  if actor_reference not in ("OWNER:DAVID","MUSE:CHECKPOINT"):raise ValidationError("REVOCATION_ACTOR_INVALID")
  if not isinstance(reason_code,str) or not reason_code or len(reason_code)>80:raise ValidationError("REVOCATION_REASON_CODE_INVALID")
  if gate_id not in self.intents:raise GateError("GATE_HAS_NO_INTENT")
  timestamp=self._iso(at)
  idx=GATE_ORDER.index(gate_id);affected=GATE_ORDER[idx:]
  for g in affected:self.revoked.add(g)
  self.ledger.append("APPROVAL_GATE_REVOKED",{"gate_id":gate_id,
   "affected_gates":list(affected),"actor_reference":actor_reference,
   "reason_code":reason_code},timestamp)
  return {"revoked":list(affected),"status":self.evaluate(timestamp)}
 def export(self):
  return {"schema":"DavidApprovalGateEngine/1",
   "intents":{k:dict(v) for k,v in self.intents.items()},
   "muse_checkpoints":{k:dict(v) for k,v in self.muse_checkpoints.items()},
   "david_confirmations":{k:dict(v) for k,v in self.david_confirmations.items()},
   "revoked":sorted(self.revoked),"cooling_off_seconds":self.cooling_seconds}
