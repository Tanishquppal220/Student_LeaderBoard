"""extend_internships_table_for_proof_stages_and_lor

Revision ID: 9d6be4c5f3a2
Revises: 8c5ad3b4e2f1
Create Date: 2026-12-07 09:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9d6be4c5f3a2"
down_revision: Union[str, Sequence[str], None] = "8c5ad3b4e2f1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Extend internships table with entry_type, proof_stage, dates, CTC, summary, and LOR columns."""
    op.add_column(
        "internships",
        sa.Column(
            "entry_type",
            sa.String(length=30),
            nullable=False,
            server_default="internship",
        ),
    )
    op.add_column(
        "internships",
        sa.Column(
            "proof_stage",
            sa.String(length=40),
            nullable=False,
            server_default="offer_letter",
        ),
    )
    op.add_column("internships", sa.Column("start_date", sa.Date(), nullable=True))
    op.add_column("internships", sa.Column("end_date", sa.Date(), nullable=True))
    op.add_column("internships", sa.Column("ctc_annual", sa.Float(), nullable=True))
    op.add_column("internships", sa.Column("work_summary", sa.Text(), nullable=True))
    op.add_column(
        "internships",
        sa.Column("lor_document_path", sa.String(length=1000), nullable=True),
    )
    op.add_column(
        "internships",
        sa.Column("lor_document_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "internships",
        sa.Column("lor_document_mime_type", sa.String(length=100), nullable=True),
    )
    op.create_index(
        "ix_internships_lor_document_hash",
        "internships",
        ["lor_document_hash"],
        unique=False,
    )


def downgrade() -> None:
    """Revert extended internship columns and LOR hash index."""
    op.drop_index("ix_internships_lor_document_hash", table_name="internships")
    op.drop_column("internships", "lor_document_mime_type")
    op.drop_column("internships", "lor_document_hash")
    op.drop_column("internships", "lor_document_path")
    op.drop_column("internships", "work_summary")
    op.drop_column("internships", "ctc_annual")
    op.drop_column("internships", "end_date")
    op.drop_column("internships", "start_date")
    op.drop_column("internships", "proof_stage")
    op.drop_column("internships", "entry_type")
