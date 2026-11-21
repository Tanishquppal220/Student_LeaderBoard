"""add_innovation_score_to_student_profiles

Revision ID: 8c5ad3b4e2f1
Revises: 7b4fc2a3d8e1
Create Date: 2026-11-22 00:15:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "8c5ad3b4e2f1"
down_revision: Union[str, Sequence[str], None] = "7b4fc2a3d8e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add indexed innovation_score column to student_profiles table."""
    op.add_column(
        "student_profiles",
        sa.Column(
            "innovation_score",
            sa.Float(),
            nullable=False,
            server_default="0.0",
        ),
    )
    op.create_index(
        "idx_students_innovation_score",
        "student_profiles",
        ["innovation_score"],
        unique=False,
    )


def downgrade() -> None:
    """Remove innovation_score column and index from student_profiles table."""
    op.drop_index("idx_students_innovation_score", table_name="student_profiles")
    op.drop_column("student_profiles", "innovation_score")
