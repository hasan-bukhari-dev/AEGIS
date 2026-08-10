from __future__ import annotations

import re
from sqlalchemy.orm import Session

from aegis_api.models.governance import RiskAssessment, RiskFactor, RiskRule
from aegis_api.repositories.governance import GovernanceRepository
from aegis_api.repositories.versioning import VersioningRepository

DEFAULT_RULES = [
    ("SHALL_TO_SHOULD", "Mandatory wording weakened", "Changes 'shall' to 'should'.", 30),
    ("MUST_TO_MAY", "Mandatory wording weakened", "Changes 'must' to 'may'.", 30),
    ("MANDATORY_REMOVED", "Mandatory language removed", "Removes mandatory words such as shall, must or required.", 20),
    ("NUMERIC_CHANGED", "Numeric threshold changed", "Changes a number, threshold, quantity or limit.", 25),
    ("FREQUENCY_CHANGED", "Time or frequency changed", "Changes timing/frequency language such as daily, monthly or days.", 20),
    ("LARGE_DELETION", "Large deletion", "Removes a substantial block of text.", 15),
    ("REQUIREMENT_REMOVED", "Requirement removed", "Removes an entire requirement paragraph/block.", 30),
    ("MULTI_CLAUSE", "Multiple clauses affected", "Changes span multiple clauses.", 10),
]


def band(score: int) -> str:
    if score >= 80: return "CRITICAL"
    if score >= 60: return "HIGH"
    if score >= 40: return "MODERATE"
    if score >= 20: return "LOW"
    return "INFORMATIONAL"


class RiskService:
    def __init__(self, db: Session): self.db=db; self.repo=GovernanceRepository(db); self.versions=VersioningRepository(db)
    def seed_rules(self):
        existing={r.code for r in self.repo.risk_rules()}
        for i,(code,name,desc,points) in enumerate(DEFAULT_RULES):
            if code not in existing: self.repo.add(RiskRule(code=code,name=name,description=desc,points=points,sort_order=i))
    def assess(self, event_id: str, force: bool=False):
        old=self.repo.assessment(event_id)
        if old and not force: return self.serialize(old)
        if old:
            for f in self.repo.factors(old.assessment_id): self.repo.delete(f)
            self.repo.delete(old)
        self.seed_rules(); rules={r.code:r for r in self.repo.risk_rules()}; fragments=self.versions.fragments(event_id)
        factors=[]; clauses=set()
        for f in fragments:
            removed=(f.removed_text or "").strip(); added=(f.added_text or "").strip(); low_r=removed.lower(); low_a=added.lower()
            if f.clause_number: clauses.add(f.clause_number)
            def hit(code,evidence):
                if not any(x[0]==code for x in factors): factors.append((code,evidence))
            if "shall" in low_r and "should" in low_a: hit("SHALL_TO_SHOULD", f"{removed} → {added}")
            if "must" in low_r and "may" in low_a: hit("MUST_TO_MAY", f"{removed} → {added}")
            if any(w in low_r for w in ("shall","must","required")) and not any(w in low_a for w in ("shall","must","required")): hit("MANDATORY_REMOVED", removed[:280])
            if re.findall(r"\b\d+(?:\.\d+)?\b", removed) != re.findall(r"\b\d+(?:\.\d+)?\b", added) and (re.search(r"\d", removed) or re.search(r"\d", added)): hit("NUMERIC_CHANGED", f"{removed} → {added}"[:280])
            time_words=("daily","weekly","monthly","annually","hour","hours","day","days","week","weeks","month","months","year","years")
            if any(w in low_r or w in low_a for w in time_words) and low_r != low_a: hit("FREQUENCY_CHANGED", f"{removed} → {added}"[:280])
            if f.fragment_type=="REMOVED" and len(removed.split())>=20: hit("LARGE_DELETION", removed[:280])
            if f.fragment_type=="REMOVED" and (f.old_word_start==1 or f.old_word_start is None) and len(removed.split())>=4: hit("REQUIREMENT_REMOVED", removed[:280])
        if len(clauses)>1: factors.append(("MULTI_CLAUSE", f"{len(clauses)} clauses affected"))
        score=min(100,sum(rules[c].points for c,_ in factors if c in rules)); assessment=self.repo.add(RiskAssessment(event_id=event_id,score=score,band=band(score),engine_version="1.0"))
        for code,evidence in factors:
            rule=rules[code]; self.repo.add(RiskFactor(assessment_id=assessment.assessment_id,rule_code=code,label=rule.name,points=rule.points,evidence=evidence))
        return self.serialize(assessment)
    def serialize(self, assessment):
        return {"assessment_id":assessment.assessment_id,"event_id":assessment.event_id,"score":assessment.score,"band":assessment.band,"assessed_at":assessment.assessed_at,"engine_version":assessment.engine_version,"factors":[{"rule_code":f.rule_code,"label":f.label,"points":f.points,"evidence":f.evidence} for f in self.repo.factors(assessment.assessment_id)]}
