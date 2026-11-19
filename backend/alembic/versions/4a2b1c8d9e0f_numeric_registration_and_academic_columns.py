"""numeric_registration_and_academic_columns

Revision ID: 4a2b1c8d9e0f
Revises: 3f9ca8ab870b
Create Date: 2026-11-19 01:40:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "4a2b1c8d9e0f"
down_revision: Union[str, Sequence[str], None] = "3f9ca8ab870b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema: replace roll_number with numeric registration_number and separate academic columns."""
    # 1. Add new columns as nullable initially
    op.add_column(
        "student_profiles",
        sa.Column("registration_number", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "student_profiles",
        sa.Column(
            "program", sa.String(length=50), server_default="BTech", nullable=True
        ),
    )
    op.add_column(
        "student_profiles",
        sa.Column("batch", sa.Integer(), server_default="2028", nullable=True),
    )

    # 2. Backfill existing records with numeric registration numbers, program, and batch
    # Set demo student to 20260001
    op.execute(
        """
        UPDATE student_profiles
        SET registration_number = '20260001',
            program = 'BTech',
            batch = 2026
        WHERE user_id IN (
            SELECT id FROM users WHERE email = 'demo_student@university.edu'
        );
        """
    )

    # For all other students, assign unique sequential numeric registration numbers starting from 20260002
    op.execute(
        """
        UPDATE student_profiles
        SET registration_number = (20260001 + id_seq.seq)::text,
            program = 'BTech',
            batch = COALESCE(2024 + (4 - year), 2028)
        FROM (
            SELECT sp.id, ROW_NUMBER() OVER (ORDER BY sp.created_at ASC) AS seq 
            FROM student_profiles sp
            LEFT JOIN users u ON sp.user_id = u.id
            WHERE u.email IS NULL OR u.email != 'demo_student@university.edu'
        ) AS id_seq
        WHERE student_profiles.id = id_seq.id;
        """
    )

    # 3. Enforce NOT NULL on new columns
    op.alter_column("student_profiles", "registration_number", nullable=False)
    op.alter_column("student_profiles", "program", nullable=False)
    op.alter_column("student_profiles", "batch", nullable=False)

    # 4. Drop legacy indexes
    op.drop_index(
        op.f("ix_student_profiles_roll_number"),
        table_name="student_profiles",
    )
    op.drop_index(
        "idx_students_branch_year",
        table_name="student_profiles",
    )

    # 5. Create new indexes
    op.create_index(
        op.f("ix_student_profiles_registration_number"),
        "student_profiles",
        ["registration_number"],
        unique=True,
    )
    op.create_index(
        op.f("ix_student_profiles_program"),
        "student_profiles",
        ["program"],
        unique=False,
    )
    op.create_index(
        op.f("ix_student_profiles_batch"),
        "student_profiles",
        ["batch"],
        unique=False,
    )
    op.create_index(
        "idx_students_academic",
        "student_profiles",
        ["program", "branch", "batch"],
        unique=False,
    )

    # 6. Add DB-level check constraint enforcing numeric-only characters
    op.create_check_constraint(
        "check_registration_number_numeric",
        "student_profiles",
        "registration_number ~ '^[0-9]+$'",
    )

    # 7. Drop legacy columns
    op.drop_column("student_profiles", "roll_number")
    op.drop_column("student_profiles", "year")


def downgrade() -> None:
    """Downgrade schema back to roll_number and year."""
    op.add_column(
        "student_profiles",
        sa.Column("roll_number", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "student_profiles",
        sa.Column("year", sa.Integer(), server_default="1", nullable=True),
    )

    op.execute(
        """
        UPDATE student_profiles
        SET roll_number = 'ROLL-' || registration_number,
            year = GREATEST(1, LEAST(4, 2028 - batch + 1));
        """
    )

    op.alter_column("student_profiles", "roll_number", nullable=False)
    op.alter_column("student_profiles", "year", nullable=False)

    op.drop_constraint(
        "check_registration_number_numeric",
        "student_profiles",
        type_="check",
    )
    op.drop_index("idx_students_academic", table_name="student_profiles")
    op.drop_index(op.f("ix_student_profiles_batch"), table_name="student_profiles")
    op.drop_index(op.f("ix_student_profiles_program"), table_name="student_profiles")
    op.drop_index(
        op.f("ix_student_profiles_registration_number"),
        table_name="student_profiles",
    )

    op.create_index(
        op.f("ix_student_profiles_roll_number"),
        "student_profiles",
        ["roll_number"],
        unique=True,
    )
    op.create_index(
        "idx_students_branch_year",
        "student_profiles",
        ["branch", "year"],
        unique=False,
    )

    op.drop_column("student_profiles", "batch")
    op.drop_column("student_profiles", "program")
    op.drop_column("student_profiles", "registration_number")
