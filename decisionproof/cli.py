import argparse,json,sys
from pathlib import Path
from .session import live_evaluation,DecisionReviewSession,run_synthetic_review_simulation
from .brief import build_decision_brief
from .questionnaire import blank_questionnaire
from .gates import ApprovalGateEngine
def main():
 ap=argparse.ArgumentParser(prog="david-decision-review-proof")
 sp=ap.add_subparsers(dest="command",required=True)
 sp.add_parser("live-evaluate");sp.add_parser("simulate");sp.add_parser("blank-session")
 b=sp.add_parser("decision-brief");b.add_argument("--record")
 v=sp.add_parser("verify-record");v.add_argument("--record",required=True)
 a=ap.parse_args()
 if a.command=="live-evaluate":out=live_evaluation()
 elif a.command=="simulate":out=run_synthetic_review_simulation()
 elif a.command=="blank-session":
  s=DecisionReviewSession();out=s.seal()
 elif a.command=="decision-brief":
  if a.record:
   d=json.loads(Path(a.record).read_text());q=d.get("snapshot",{}).get("questionnaire",blank_questionnaire())
   g=d.get("snapshot",{}).get("gate_state",ApprovalGateEngine().evaluate())
   out=build_decision_brief(q,g)
  else:out=build_decision_brief()
 elif a.command=="verify-record":
  from .session import verify_sealed_record
  out=verify_sealed_record(json.loads(Path(a.record).read_text()))
 print(json.dumps(out,indent=2,sort_keys=True))
if __name__=="__main__":main()
