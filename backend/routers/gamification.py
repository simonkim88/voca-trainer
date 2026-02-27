"""Gamification API routes - XP, levels, badges, streaks."""

import logging
import math
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

try:
    from ..dependencies import get_db
    from ..models import UserProgress, Badge, Word
except ImportError:
    from dependencies import get_db
    from models import UserProgress, Badge, Word

logger = logging.getLogger(__name__)

router = APIRouter(tags=["gamification"])

# XP rules
XP_RULES = {
    "review": 10,
    "quiz_correct": 15,
    "quiz_perfect": 50,
    "daily_complete": 30,
    "story_read": 20,
}

# Badge definitions
BADGE_DEFS = {
    "first_word": {"name": "첫 단어", "description": "첫 번째 단어를 학습했습니다", "icon": "🌱"},
    "words_50": {"name": "단어 수집가", "description": "50개 단어 학습", "icon": "📗"},
    "words_100": {"name": "단어 사냥꾼", "description": "100개 단어 학습", "icon": "📘"},
    "words_500": {"name": "단어 마스터", "description": "500개 단어 학습", "icon": "📕"},
    "streak_3": {"name": "3일 연속", "description": "3일 연속 학습", "icon": "🔥"},
    "streak_7": {"name": "1주 연속", "description": "7일 연속 학습", "icon": "🔥🔥"},
    "streak_14": {"name": "2주 연속", "description": "14일 연속 학습", "icon": "💪"},
    "streak_30": {"name": "30일 연속", "description": "30일 연속 학습", "icon": "🏆"},
    "quiz_perfect": {"name": "완벽한 퀴즈", "description": "퀴즈 만점 달성", "icon": "💯"},
    "mastery_first": {"name": "첫 마스터", "description": "첫 단어를 마스터 (Lv.5)", "icon": "⭐"},
    "mastery_10": {"name": "마스터 10", "description": "10개 단어 마스터", "icon": "🌟"},
    "mastery_50": {"name": "마스터 50", "description": "50개 단어 마스터", "icon": "✨"},
}


class XPAction(BaseModel):
    action: str  # "review", "quiz_correct", "quiz_perfect", "daily_complete", "story_read"
    word_id: int = None


def _get_or_create_progress(db: Session) -> UserProgress:
    """Get the single UserProgress row, creating it if needed."""
    progress = db.query(UserProgress).first()
    if not progress:
        progress = UserProgress(total_xp=0, level=1, current_streak=0, longest_streak=0)
        db.add(progress)
        db.commit()
        db.refresh(progress)
    return progress


def _calculate_level(total_xp: int) -> int:
    """Level formula: floor(sqrt(total_xp / 100)) + 1"""
    return int(math.floor(math.sqrt(total_xp / 100))) + 1


def _xp_for_level(level: int) -> int:
    """XP needed to reach a given level."""
    return ((level - 1) ** 2) * 100


def _check_and_award_badges(db: Session, progress: UserProgress) -> list:
    """Check badge conditions and award new badges. Returns list of newly earned badge_types."""
    new_badges = []
    existing = {b.badge_type for b in db.query(Badge).all()}

    total_words = db.query(Word).filter(Word.review_count > 0).count()
    mastered_words = db.query(Word).filter(Word.mastery_level >= 5).count()

    checks = [
        ("first_word", total_words >= 1),
        ("words_50", total_words >= 50),
        ("words_100", total_words >= 100),
        ("words_500", total_words >= 500),
        ("streak_3", progress.current_streak >= 3),
        ("streak_7", progress.current_streak >= 7),
        ("streak_14", progress.current_streak >= 14),
        ("streak_30", progress.current_streak >= 30),
        ("mastery_first", mastered_words >= 1),
        ("mastery_10", mastered_words >= 10),
        ("mastery_50", mastered_words >= 50),
    ]

    for badge_type, condition in checks:
        if condition and badge_type not in existing:
            badge = Badge(badge_type=badge_type)
            db.add(badge)
            new_badges.append(badge_type)

    if new_badges:
        db.commit()

    return new_badges


def _update_streak(progress: UserProgress):
    """Update streak based on last_study_date."""
    today = date.today()
    if progress.last_study_date is None:
        progress.current_streak = 1
    elif progress.last_study_date == today:
        pass  # Already studied today
    elif progress.last_study_date == today.replace(day=today.day) and (today - progress.last_study_date).days == 1:
        progress.current_streak += 1
    elif (today - progress.last_study_date).days == 1:
        progress.current_streak += 1
    elif (today - progress.last_study_date).days > 1:
        progress.current_streak = 1

    progress.last_study_date = today
    if progress.current_streak > progress.longest_streak:
        progress.longest_streak = progress.current_streak


@router.get("/api/progress")
def get_progress(db: Session = Depends(get_db)):
    """Get user gamification progress."""
    progress = _get_or_create_progress(db)
    next_level = progress.level + 1
    next_level_xp = _xp_for_level(next_level)
    current_level_xp = _xp_for_level(progress.level)

    badges = db.query(Badge).order_by(Badge.earned_at.desc()).all()
    badge_list = []
    for b in badges:
        defn = BADGE_DEFS.get(b.badge_type, {})
        badge_list.append({
            "badge_type": b.badge_type,
            "earned_at": b.earned_at.isoformat() if b.earned_at else None,
            "name": defn.get("name", b.badge_type),
            "description": defn.get("description", ""),
            "icon": defn.get("icon", "🏅"),
        })

    return {
        "xp": progress.total_xp,
        "level": progress.level,
        "current_level_xp": current_level_xp,
        "next_level_xp": next_level_xp,
        "streak": progress.current_streak,
        "longest_streak": progress.longest_streak,
        "last_study_date": progress.last_study_date.isoformat() if progress.last_study_date else None,
        "badges": badge_list,
    }


@router.post("/api/progress/xp")
def add_xp(action_data: XPAction, db: Session = Depends(get_db)):
    """Add XP for an action."""
    xp_amount = XP_RULES.get(action_data.action, 0)
    if xp_amount == 0:
        raise HTTPException(status_code=400, detail=f"Unknown action: {action_data.action}")

    progress = _get_or_create_progress(db)
    old_level = progress.level

    progress.total_xp += xp_amount
    progress.level = _calculate_level(progress.total_xp)
    _update_streak(progress)

    level_up = progress.level > old_level

    # Check badges (including quiz_perfect which is triggered by action name)
    new_badges = []
    if action_data.action == "quiz_perfect":
        existing = {b.badge_type for b in db.query(Badge).all()}
        if "quiz_perfect" not in existing:
            db.add(Badge(badge_type="quiz_perfect"))
            new_badges.append("quiz_perfect")

    new_badges.extend(_check_and_award_badges(db, progress))
    db.commit()

    badge_details = []
    for bt in new_badges:
        defn = BADGE_DEFS.get(bt, {})
        badge_details.append({
            "badge_type": bt,
            "name": defn.get("name", bt),
            "icon": defn.get("icon", "🏅"),
        })

    return {
        "xp_gained": xp_amount,
        "total_xp": progress.total_xp,
        "level": progress.level,
        "level_up": level_up,
        "streak": progress.current_streak,
        "new_badges": badge_details,
    }


@router.get("/api/badges")
def get_all_badges(db: Session = Depends(get_db)):
    """Get all badge definitions with earned status."""
    earned = {b.badge_type: b.earned_at for b in db.query(Badge).all()}
    result = []
    for badge_type, defn in BADGE_DEFS.items():
        result.append({
            "badge_type": badge_type,
            "name": defn["name"],
            "description": defn["description"],
            "icon": defn["icon"],
            "earned": badge_type in earned,
            "earned_at": earned[badge_type].isoformat() if badge_type in earned else None,
        })
    return result
