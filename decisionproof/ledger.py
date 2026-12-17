"""Append-only, locally hash-chained decision review event ledger."""
from datetime import datetime,timezone
from .canonical import canonical_bytes,digest
from .errors import LedgerIntegrityError,ValidationError
class HashChainLedger:
 def __init__(self,events=None):
  self.events=[];self.head="0"*64
  if events is not None:
   for event in events:self.append(event["kind"],event["payload"],event.get("at"))
 def append(self,kind,payload,at=None):
  if not isinstance(kind,str) or not kind or not isinstance(payload,dict):
   raise ValidationError("LEDGER_EVENT_INVALID")
  timestamp=at or datetime.now(timezone.utc).isoformat()
  body={"sequence":len(self.events)+1,"previous_hash":self.head,
   "kind":kind,"at":timestamp,"payload":payload}
  event={**body,"event_hash":digest(body)}
  self.events.append(event);self.head=event["event_hash"]
  return dict(event)
 def export(self):
  return {"schema":"DecisionReviewHashChain/1","events":[dict(e) for e in self.events],
   "head":self.head,"count":len(self.events)}
 @staticmethod
 def verify(exported):
  if not isinstance(exported,dict) or exported.get("schema")!="DecisionReviewHashChain/1":
   return {"valid":False,"verified_count":0,"errors":["LEDGER_SCHEMA_INVALID"]}
  events=exported.get("events")
  if not isinstance(events,list):return {"valid":False,"verified_count":0,"errors":["LEDGER_EVENTS_INVALID"]}
  prev="0"*64;errors=[]
  for i,e in enumerate(events,1):
   if not isinstance(e,dict):errors.append(f"EVENT_{i}_MALFORMED");break
   body={k:e.get(k) for k in ("sequence","previous_hash","kind","at","payload")}
   if e.get("sequence")!=i:errors.append(f"EVENT_{i}_SEQUENCE_INVALID")
   if e.get("previous_hash")!=prev:errors.append(f"EVENT_{i}_PREVIOUS_HASH_MISMATCH")
   if e.get("event_hash")!=digest(body):errors.append(f"EVENT_{i}_HASH_MISMATCH")
   if errors:break
   prev=e["event_hash"]
  if exported.get("head")!=prev:errors.append("LEDGER_HEAD_MISMATCH")
  if exported.get("count")!=len(events):errors.append("LEDGER_COUNT_MISMATCH")
  return {"valid":not errors,"verified_count":len(events) if not errors else max(0,i-1),
   "head":prev,"errors":errors}
