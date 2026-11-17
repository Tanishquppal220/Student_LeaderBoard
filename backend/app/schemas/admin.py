import math
from typing import List

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.auth import StudentProfileBrief


class VerificationUpdate(BaseModel):
    """Schema for updating student verification status."""

    is_verified: bool = Field(description="Set verification status for student")


class PaginatedStudentsResponse(BaseModel):
    """Paginated list of student profiles for admin review."""

    model_config = ConfigDict(from_attributes=True)

    items: List[StudentProfileBrief]
    total: int
    page: int
    size: int
    pages: int

    @classmethod
    def create(
        cls, items: List[StudentProfileBrief], total: int, page: int, size: int
    ) -> "PaginatedStudentsResponse":
        pages = math.ceil(total / size) if size > 0 else 0
        return cls(
            items=items,
            total=total,
            page=page,
            size=size,
            pages=pages,
        )
