"""Add per-user assistant conversations without deleting past messages.

Revision ID: 0b7f4d613a52
Revises: 3af4ce9012bc
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0b7f4d613a52"
down_revision: Union[str, Sequence[str], None] = "3af4ce9012bc"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assistant_conversations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_assistant_conversations_user_id", "assistant_conversations", ["user_id"])
    op.create_index("ix_assistant_conversations_updated_at", "assistant_conversations", ["updated_at"])
    op.add_column("assistant_messages", sa.Column("conversation_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_assistant_messages_conversation_id", "assistant_messages",
        "assistant_conversations", ["conversation_id"], ["id"], ondelete="CASCADE",
    )
    op.create_index("ix_assistant_messages_conversation_id", "assistant_messages", ["conversation_id"])
    connection = op.get_bind()
    # Older single chat is kept intact, per user, in one archived conversation.
    connection.execute(sa.text("""
        INSERT INTO assistant_conversations (user_id, title, created_at, updated_at)
        SELECT user_id, 'Bisheriger Verlauf', MIN(created_at), MAX(created_at)
        FROM assistant_messages GROUP BY user_id
    """))
    connection.execute(sa.text("""
        UPDATE assistant_messages AS msg SET conversation_id = convo.id
        FROM assistant_conversations AS convo
        WHERE msg.user_id = convo.user_id AND msg.conversation_id IS NULL
    """))


def downgrade() -> None:
    op.drop_index("ix_assistant_messages_conversation_id", table_name="assistant_messages")
    op.drop_constraint("fk_assistant_messages_conversation_id", "assistant_messages", type_="foreignkey")
    op.drop_column("assistant_messages", "conversation_id")
    op.drop_index("ix_assistant_conversations_updated_at", table_name="assistant_conversations")
    op.drop_index("ix_assistant_conversations_user_id", table_name="assistant_conversations")
    op.drop_table("assistant_conversations")
