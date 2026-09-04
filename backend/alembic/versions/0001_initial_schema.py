"""initial schema: auth foundation and allocation domain

Revision ID: 0001
Revises:
Create Date: 2026-09-04

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.db.base import GUID, JSONType, TZDateTime

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("email_verified_at", TZDateTime(), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="active"),
        sa.Column("failed_login_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", TZDateTime(), nullable=True),
        sa.Column("is_superuser", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("last_login_at", TZDateTime(), nullable=True),
        sa.Column("created_at", TZDateTime(), nullable=False),
        sa.Column("updated_at", TZDateTime(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "categories",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("user_id", GUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", TZDateTime(), nullable=False),
        sa.Column("updated_at", TZDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("user_id", "name", name="uq_categories_user_name"),
    )
    op.create_index("ix_categories_user_id", "categories", ["user_id"])

    op.create_table(
        "allocation_rules",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("user_id", GUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("effective_from", sa.Date(), nullable=True),
        sa.Column("effective_to", sa.Date(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", TZDateTime(), nullable=False),
        sa.Column("updated_at", TZDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_allocation_rules_user_id", "allocation_rules", ["user_id"])
    # デフォルトルールはユーザーごとに 1 件だけ許可する。
    op.create_index(
        "uq_allocation_rules_user_default",
        "allocation_rules",
        ["user_id"],
        unique=True,
        sqlite_where=sa.text("is_default = 1"),
        postgresql_where=sa.text("is_default"),
    )

    op.create_table(
        "allocation_rule_items",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("rule_id", GUID(), nullable=False),
        sa.Column("category_id", GUID(), nullable=False),
        sa.Column("ratio_percent", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("created_at", TZDateTime(), nullable=False),
        sa.Column("updated_at", TZDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["rule_id"], ["allocation_rules.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("rule_id", "category_id", name="uq_rule_items_rule_category"),
        sa.CheckConstraint(
            "ratio_percent >= 0 AND ratio_percent <= 100", name="ck_rule_items_ratio_range"
        ),
    )
    op.create_index("ix_allocation_rule_items_rule_id", "allocation_rule_items", ["rule_id"])
    op.create_index("ix_allocation_rule_items_category_id", "allocation_rule_items", ["category_id"])

    op.create_table(
        "salary_entries",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("user_id", GUID(), nullable=False),
        sa.Column("target_month", sa.String(length=7), nullable=False),
        sa.Column("net_amount", sa.BigInteger(), nullable=False),
        sa.Column("rule_id", GUID(), nullable=False),
        sa.Column("created_at", TZDateTime(), nullable=False),
        sa.Column("updated_at", TZDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["rule_id"], ["allocation_rules.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("user_id", "target_month", name="uq_salary_entries_user_month"),
        sa.CheckConstraint("net_amount >= 0", name="ck_salary_entries_amount_non_negative"),
    )
    op.create_index("ix_salary_entries_user_id", "salary_entries", ["user_id"])

    op.create_table(
        "allocation_results",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("salary_entry_id", GUID(), nullable=False),
        sa.Column("category_id", GUID(), nullable=False),
        sa.Column("ratio_percent", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("allocated_amount", sa.BigInteger(), nullable=False),
        sa.Column("is_manual_adjusted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", TZDateTime(), nullable=False),
        sa.Column("updated_at", TZDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["salary_entry_id"], ["salary_entries.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("salary_entry_id", "category_id", name="uq_results_entry_category"),
    )
    op.create_index("ix_allocation_results_salary_entry_id", "allocation_results", ["salary_entry_id"])
    op.create_index("ix_allocation_results_category_id", "allocation_results", ["category_id"])

    op.create_table(
        "adjustment_histories",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("salary_entry_id", GUID(), nullable=False),
        sa.Column("mode", sa.String(length=30), nullable=False),
        sa.Column("changed_category_id", GUID(), nullable=False),
        sa.Column("before_amount", sa.BigInteger(), nullable=False),
        sa.Column("after_amount", sa.BigInteger(), nullable=False),
        sa.Column("delta_amount", sa.BigInteger(), nullable=False),
        sa.Column("warning_code", sa.String(length=50), nullable=True),
        sa.Column("created_by", GUID(), nullable=False),
        sa.Column("created_at", TZDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["salary_entry_id"], ["salary_entries.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["changed_category_id"], ["categories.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_adjustment_histories_salary_entry_id", "adjustment_histories", ["salary_entry_id"]
    )
    op.create_index("ix_adjustment_histories_created_by", "adjustment_histories", ["created_by"])

    op.create_table(
        "api_clients",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("user_id", GUID(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="active"),
        sa.Column("created_at", TZDateTime(), nullable=False),
        sa.Column("updated_at", TZDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_api_clients_user_id", "api_clients", ["user_id"])

    op.create_table(
        "api_keys",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("api_client_id", GUID(), nullable=False),
        sa.Column("key_prefix", sa.String(length=16), nullable=False),
        sa.Column("key_hash", sa.String(length=128), nullable=False),
        sa.Column("scopes", JSONType(), nullable=False),
        sa.Column("expires_at", TZDateTime(), nullable=True),
        sa.Column("last_used_at", TZDateTime(), nullable=True),
        sa.Column("revoked_at", TZDateTime(), nullable=True),
        sa.Column("created_at", TZDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["api_client_id"], ["api_clients.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("key_hash", name="uq_api_keys_key_hash"),
    )
    op.create_index("ix_api_keys_api_client_id", "api_keys", ["api_client_id"])
    op.create_index("ix_api_keys_key_prefix", "api_keys", ["key_prefix"])

    op.create_table(
        "auth_sessions",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("user_id", GUID(), nullable=False),
        sa.Column("refresh_token_hash", sa.String(length=128), nullable=False),
        sa.Column("previous_refresh_token_hash", sa.String(length=128), nullable=True),
        sa.Column("device_label", sa.String(length=120), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("expires_at", TZDateTime(), nullable=False),
        sa.Column("revoked_at", TZDateTime(), nullable=True),
        sa.Column("last_used_at", TZDateTime(), nullable=True),
        sa.Column("created_at", TZDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("refresh_token_hash", name="uq_auth_sessions_refresh_token_hash"),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
    op.create_index(
        "ix_auth_sessions_previous_refresh_token_hash",
        "auth_sessions",
        ["previous_refresh_token_hash"],
    )

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("user_id", GUID(), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("expires_at", TZDateTime(), nullable=False),
        sa.Column("used_at", TZDateTime(), nullable=True),
        sa.Column("created_at", TZDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("token_hash", name="uq_password_reset_tokens_token_hash"),
    )
    op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"])


def downgrade() -> None:
    op.drop_table("password_reset_tokens")
    op.drop_table("auth_sessions")
    op.drop_table("api_keys")
    op.drop_table("api_clients")
    op.drop_table("adjustment_histories")
    op.drop_table("allocation_results")
    op.drop_table("salary_entries")
    op.drop_table("allocation_rule_items")
    op.drop_table("allocation_rules")
    op.drop_table("categories")
    op.drop_table("users")
