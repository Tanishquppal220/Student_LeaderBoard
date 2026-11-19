"""add_ai_evaluation_and_upload_fields

Revision ID: 7b4fc2a3d8e1
Revises: 6a3ed1904309
Create Date: 2026-11-19 22:55:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7b4fc2a3d8e1"
down_revision: Union[str, Sequence[str], None] = "6a3ed1904309"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema to add AI evaluation, document proof, and clarification tables."""
    # 1. Add audit columns to all evaluated achievement tables
    evaluated_tables = [
        "certifications",
        "hackathons",
        "projects",
        "publications",
        "internships",
    ]
    for table in evaluated_tables:
        op.add_column(
            table,
            sa.Column(
                "verification_status",
                sa.String(length=30),
                nullable=False,
                server_default="PENDING",
            ),
        )
        op.add_column(table, sa.Column("score_awarded", sa.Float(), nullable=True))
        op.add_column(table, sa.Column("confidence_score", sa.Float(), nullable=True))
        op.add_column(table, sa.Column("ai_evaluation", sa.JSON(), nullable=True))
        op.add_column(
            table, sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True)
        )
        op.add_column(
            table, sa.Column("verified_by", sa.String(length=100), nullable=True)
        )
        op.create_index(
            f"ix_{table}_verification_status", table, ["verification_status"]
        )

    # 2. Add document upload columns to document-verified tables
    doc_tables = ["certifications", "hackathons", "internships"]
    for table in doc_tables:
        op.add_column(
            table, sa.Column("document_path", sa.String(length=1000), nullable=True)
        )
        op.add_column(
            table, sa.Column("document_hash", sa.String(length=64), nullable=True)
        )
        op.add_column(
            table, sa.Column("document_mime_type", sa.String(length=100), nullable=True)
        )
        op.create_index(f"ix_{table}_document_hash", table, ["document_hash"])

    # 3. Create achievement_clarifications table for two-way dialogue
    op.create_table(
        "achievement_clarifications",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("achievement_type", sa.String(length=50), nullable=False),
        sa.Column("achievement_id", sa.UUID(), nullable=False),
        sa.Column("student_id", sa.UUID(), nullable=False),
        sa.Column("sender", sa.String(length=20), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("supporting_document_path", sa.String(length=1000), nullable=True),
        sa.Column("supporting_url", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["student_id"], ["student_profiles.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_achievement_clarifications_id", "achievement_clarifications", ["id"]
    )
    op.create_index(
        "ix_achievement_clarifications_achievement_id",
        "achievement_clarifications",
        ["achievement_id"],
    )
    op.create_index(
        "ix_achievement_clarifications_student_id",
        "achievement_clarifications",
        ["student_id"],
    )
    op.create_index(
        "ix_achievement_clarifications_achievement_type",
        "achievement_clarifications",
        ["achievement_type"],
    )

    # 4. Data backfill: Ensure legacy verified students have their achievements verified
    for table in evaluated_tables:
        score_expr = "COALESCE(t.score, 15.0)" if table == "certifications" else "15.0"
        op.execute(
            f"""
            UPDATE {table} t
            SET verification_status = 'VERIFIED',
                verified_by = 'SYSTEM_INIT',
                score_awarded = {score_expr}
            FROM student_profiles s
            WHERE t.student_id = s.id AND s.is_verified = TRUE;
            """
        )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("achievement_clarifications")

    doc_tables = ["certifications", "hackathons", "internships"]
    for table in doc_tables:
        op.drop_index(f"ix_{table}_document_hash", table_name=table)
        op.drop_column(table, "document_mime_type")
        op.drop_column(table, "document_hash")
        op.drop_column(table, "document_path")

    evaluated_tables = [
        "certifications",
        "hackathons",
        "projects",
        "publications",
        "internships",
    ]
    for table in evaluated_tables:
        op.drop_index(f"ix_{table}_verification_status", table_name=table)
        op.drop_column(table, "verified_by")
        op.drop_column(table, "verified_at")
        op.drop_column(table, "ai_evaluation")
        op.drop_column(table, "confidence_score")
        op.drop_column(table, "score_awarded")
        op.drop_column(table, "verification_status")
