"""Deterministic skill-based job matching service."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.job import Job, JobSkill
from app.models.profile import CandidateProfile
from app.models.skill import Skill, UserSkill


@dataclass
class MatchResult:
    job_id: UUID
    candidate_id: UUID
    score: Decimal
    matched_skills: list[str] = field(default_factory=list)
    missing_skills: list[str] = field(default_factory=list)
    details: dict = field(default_factory=dict)


def compute_match(job_id: UUID, candidate_user_id: UUID, db: Session) -> MatchResult:
    """
    Weighted skill overlap score:
        score = (Σ weight_i * matched_i) / (Σ weight_i) × 100
    Required skills missing → significant penalty.
    Score clamped to [0, 100].
    """
    job = db.get(Job, job_id)
    if not job:
        return MatchResult(job_id=job_id, candidate_id=candidate_user_id, score=Decimal(0))

    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == candidate_user_id))
    if not profile:
        return MatchResult(job_id=job_id, candidate_id=candidate_user_id, score=Decimal(0))

    job_skill_rows = db.execute(
        select(JobSkill, Skill)
        .join(Skill, Skill.id == JobSkill.skill_id)
        .where(JobSkill.job_id == job_id)
    ).all()
    job_skills = [job_skill for job_skill, _skill in job_skill_rows]
    if not job_skills:
        return MatchResult(job_id=job_id, candidate_id=candidate_user_id, score=Decimal(100))

    skill_names = {
        job_skill.skill_id: skill.normalized_name
        for job_skill, skill in job_skill_rows
    }
    candidate_skill_ids = {
        us.skill_id
        for us in db.scalars(select(UserSkill).where(UserSkill.profile_id == profile.id)).all()
    }

    total_weight = sum(js.weight for js in job_skills)
    matched_weight = 0.0
    matched_names: list[str] = []
    missing_names: list[str] = []

    for js in job_skills:
        skill_name = skill_names.get(js.skill_id, str(js.skill_id))
        if js.skill_id in candidate_skill_ids:
            matched_weight += js.weight
            matched_names.append(skill_name)
        else:
            missing_names.append(skill_name)

    score = Decimal(str(round((matched_weight / total_weight) * 100, 2))) if total_weight > 0 else Decimal(0)
    score = max(Decimal(0), min(Decimal(100), score))

    return MatchResult(
        job_id=job_id,
        candidate_id=candidate_user_id,
        score=score,
        matched_skills=matched_names,
        missing_skills=missing_names,
        details={"total_weight": total_weight, "matched_weight": matched_weight},
    )
