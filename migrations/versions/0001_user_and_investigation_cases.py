"""Create initial authentication and investigation case schema."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0001_user_cases"
down_revision = None
branch_labels = None
depends_on = None


json_document = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=100), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=24), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "role IN ('admin', 'investigator', 'analyst', 'viewer')",
            name="ck_users_role",
        ),
        sa.CheckConstraint("token_version >= 0", name="ck_users_token_version"),
        sa.CheckConstraint("token_version >= 0", name="ck_users_token_version"),
        sa.UniqueConstraint("username", name="uq_users_username"),
    )
    op.create_index("ix_users_active_role", "users", ["is_active", "role"])

    op.create_table(
        "investigation_cases",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("case_number", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_by_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("assigned_to_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "status IN ('open', 'in_progress', 'under_review', 'closed', 'archived')",
            name="ck_cases_status",
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'normal', 'high', 'critical')",
            name="ck_cases_priority",
        ),
        sa.CheckConstraint("version >= 1", name="ck_cases_version"),
        sa.CheckConstraint("version >= 1", name="ck_cases_version"),
        sa.UniqueConstraint("case_number", name="uq_investigation_cases_case_number"),
    )
    op.create_index(
        "ix_cases_status_priority_updated",
        "investigation_cases",
        ["status", "priority", "updated_at"],
    )
    op.create_index(
        "ix_cases_created_by_updated",
        "investigation_cases",
        ["created_by_id", "updated_at"],
    )
    op.create_index(
        "ix_cases_assigned_to_updated",
        "investigation_cases",
        ["assigned_to_id", "updated_at"],
    )

    op.create_table(
        "case_notes",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("case_id", sa.String(length=36), sa.ForeignKey("investigation_cases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_case_notes_case_created", "case_notes", ["case_id", "created_at"])

    op.create_table(
        "case_analyses",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("case_id", sa.String(length=36), sa.ForeignKey("investigation_cases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("analysis_type", sa.String(length=24), nullable=False),
        sa.CheckConstraint(
            "analysis_type IN ('simulation', 'outage', 'recovery', 'comparison')",
            name="ck_case_analyses_type",
        ),
        sa.CheckConstraint(
            "analysis_type IN ('simulation', 'outage', 'recovery', 'comparison')",
            name="ck_case_analyses_type",
        ),
        sa.Column("baseline_scenario", json_document, nullable=False),
        sa.Column("candidate_scenario", json_document, nullable=True),
        sa.Column("report", json_document, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_case_analyses_case_created", "case_analyses", ["case_id", "created_at"])

    op.create_table(
        "audit_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("actor_user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("case_id", sa.String(length=36), sa.ForeignKey("investigation_cases.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("object_type", sa.String(length=32), nullable=False),
        sa.Column("object_id", sa.String(length=36), nullable=True),
        sa.Column("details", json_document, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_audit_case_created", "audit_events", ["case_id", "created_at"])
    op.create_index("ix_audit_actor_created", "audit_events", ["actor_user_id", "created_at"])

    op.create_table(
        "login_throttles",
        sa.Column("key_hash", sa.String(length=64), primary_key=True),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.CheckConstraint("attempts >= 0", name="ck_login_throttles_attempts"),
    )
    op.create_index("ix_login_throttles_window", "login_throttles", ["window_started_at"])

    op.execute(
        """
        CREATE FUNCTION cuson_reject_history_mutation() RETURNS trigger AS $
        BEGIN
            RAISE EXCEPTION 'CUSON history records are append-only';
        END;
        $ LANGUAGE plpgsql;
        CREATE TRIGGER trg_audit_events_append_only
            BEFORE UPDATE OR DELETE ON audit_events
            FOR EACH ROW EXECUTE FUNCTION cuson_reject_history_mutation();
        CREATE TRIGGER trg_case_notes_append_only
            BEFORE UPDATE OR DELETE ON case_notes
            FOR EACH ROW EXECUTE FUNCTION cuson_reject_history_mutation();
        CREATE TRIGGER trg_case_analyses_append_only
            BEFORE UPDATE OR DELETE ON case_analyses
            FOR EACH ROW EXECUTE FUNCTION cuson_reject_history_mutation();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_case_analyses_append_only ON case_analyses")
    op.execute("DROP TRIGGER IF EXISTS trg_case_notes_append_only ON case_notes")
    op.execute("DROP TRIGGER IF EXISTS trg_audit_events_append_only ON audit_events")
    op.execute("DROP FUNCTION IF EXISTS cuson_reject_history_mutation()")
    op.drop_index("ix_login_throttles_window", table_name="login_throttles")
    op.drop_table("login_throttles")
    op.drop_index("ix_audit_actor_created", table_name="audit_events")
    op.drop_index("ix_audit_case_created", table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_index("ix_case_analyses_case_created", table_name="case_analyses")
    op.drop_table("case_analyses")
    op.drop_index("ix_case_notes_case_created", table_name="case_notes")
    op.drop_table("case_notes")
    op.drop_index("ix_cases_assigned_to_updated", table_name="investigation_cases")
    op.drop_index("ix_cases_created_by_updated", table_name="investigation_cases")
    op.drop_index("ix_cases_status_priority_updated", table_name="investigation_cases")
    op.drop_table("investigation_cases")
    op.drop_index("ix_users_active_role", table_name="users")
    op.drop_table("users")
