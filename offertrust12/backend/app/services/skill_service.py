"""Skill service: normalize, upsert, alias resolution."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.skill import Skill, SkillAlias


def normalize(name: str) -> str:
    return name.strip().lower()


def upsert_skill(name: str, db: Session, category: str | None = None) -> Skill:
    """Find or create a Skill by normalized name."""
    norm = normalize(name)
    # Check alias table first
    alias = db.scalar(select(SkillAlias).where(SkillAlias.normalized_alias == norm))
    if alias:
        return db.get(Skill, alias.skill_id)
    skill = db.scalar(select(Skill).where(Skill.normalized_name == norm))
    if skill:
        return skill
    skill = Skill(name=name.strip(), normalized_name=norm, category=category)
    db.add(skill)
    db.flush()
    return skill


def resolve_skill(name: str, db: Session) -> Skill | None:
    norm = normalize(name)
    alias = db.scalar(select(SkillAlias).where(SkillAlias.normalized_alias == norm))
    if alias:
        return db.get(Skill, alias.skill_id)
    return db.scalar(select(Skill).where(Skill.normalized_name == norm))
