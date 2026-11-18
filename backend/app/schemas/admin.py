import math
from typing import List, Optional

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
    skip: int = 0
    limit: int = 50

    @classmethod
    def create(
        cls,
        items: List[StudentProfileBrief],
        total: int,
        page: int,
        size: int,
        skip: Optional[int] = None,
        limit: Optional[int] = None,
    ) -> "PaginatedStudentsResponse":
        pages = math.ceil(total / size) if size > 0 else 0
        computed_skip = skip if skip is not None else (page - 1) * size
        computed_limit = limit if limit is not None else size
        return cls(
            items=items,
            total=total,
            page=page,
            size=size,
            pages=pages,
            skip=computed_skip,
            limit=computed_limit,
        )
