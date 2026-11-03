import sqlalchemy as sa
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


# вход: нет
# выход: нет
# назначение: создать схему справочника и заполнить её стартовыми группами
def upgrade() -> None:
    groups = op.create_table(
        "groups",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("length(btrim(name)) > 0", name="ck_groups_name"),
    )
    op.create_index("uq_groups_lower_name", "groups", [sa.text("lower(name)")], unique=True)
    op.create_table(
        "contacts",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("phone", sa.String(32), nullable=False),
        sa.Column("phone_digits", sa.String(20), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("note", sa.Text()),
        sa.Column("group_id", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["group_id"], ["groups.id"], name="fk_contacts_group_id", ondelete="RESTRICT",
        ),
        sa.CheckConstraint("length(btrim(name)) > 0", name="ck_contacts_name"),
        sa.CheckConstraint("length(btrim(phone)) > 0", name="ck_contacts_phone"),
        sa.CheckConstraint("phone_digits ~ '^[0-9]{5,20}$'", name="ck_contacts_phone_digits"),
        sa.CheckConstraint("length(btrim(email)) > 0", name="ck_contacts_email"),
        sa.CheckConstraint("length(note) <= 2000", name="ck_contacts_note"),
    )
    op.create_index("ix_contacts_group_id", "contacts", ["group_id"])
    op.create_index("ix_contacts_phone_digits", "contacts", ["phone_digits"])
    # Alembic выполнит эти вставки только при применении первой ревизии.
    op.bulk_insert(groups, [{"name": name} for name in ("Семья", "Работа", "Друзья")])


# вход: нет
# выход: нет
# назначение: удалить таблицы начальной ревизии в порядке зависимостей
def downgrade() -> None:
    op.drop_table("contacts")
    op.drop_table("groups")
