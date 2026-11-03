from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Identity, Index, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Group(Base):
    __tablename__ = "groups"
    __table_args__ = (
        CheckConstraint("length(btrim(name)) > 0", name="ck_groups_name"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


Index("uq_groups_lower_name", func.lower(Group.name), unique=True)


class Contact(Base):
    __tablename__ = "contacts"
    __table_args__ = (
        CheckConstraint("length(btrim(name)) > 0", name="ck_contacts_name"),
        CheckConstraint("length(btrim(phone)) > 0", name="ck_contacts_phone"),
        CheckConstraint("phone_digits ~ '^[0-9]{5,20}$'", name="ck_contacts_phone_digits"),
        CheckConstraint("length(btrim(email)) > 0", name="ck_contacts_email"),
        CheckConstraint("length(note) <= 2000", name="ck_contacts_note"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(32))
    phone_digits: Mapped[str] = mapped_column(String(20), index=True)
    email: Mapped[str] = mapped_column(String(254))
    note: Mapped[str | None] = mapped_column(Text)
    # База проверяет связь и при одновременном удалении группы и создании контакта.
    group_id: Mapped[int] = mapped_column(
        ForeignKey("groups.id", name="fk_contacts_group_id", ondelete="RESTRICT"), index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
