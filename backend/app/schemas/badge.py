from enum import Enum
from typing import List

from pydantic import BaseModel


class BadgeTier(str, Enum):
    BRONZE = "bronze"
    SILVER = "silver"
    GOLD = "gold"
    PLATINUM = "platinum"


class BadgeCategory(str, Enum):
    ACADEMICS = "academics"
    CODING = "coding"
    INNOVATION = "innovation"
    LEADERSHIP = "leadership"
    HONORS = "honors"


class BadgeDefinition(BaseModel):
    id: str
    name: str
    category: BadgeCategory
    tier: BadgeTier
    description: str
    icon: str
    criteria: str
    is_unlocked: bool = False
    progress_percentage: float = 0.0


class StudentBadgesResponse(BaseModel):
    student_id: str
    student_name: str
    earned_badges: List[BadgeDefinition]
    all_badges: List[BadgeDefinition]
    total_unlocked: int
    total_available: int
