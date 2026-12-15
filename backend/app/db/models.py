from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

PKInt = BigInteger().with_variant(Integer, "sqlite")


class Base(DeclarativeBase):
    """Base class for SQLAlchemy ORM models."""


class User(Base):
    __tablename__ = "user"

    user_id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    fname: Mapped[str] = mapped_column(String(50), nullable=False)
    lname: Mapped[str] = mapped_column(String(50), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False)


class Inventory(Base):
    __tablename__ = "inventory"

    inventory_id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(
        PKInt,
        ForeignKey("user.user_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    created_at: Mapped[str] = mapped_column(String(32), nullable=False)


class Category(Base):
    __tablename__ = "category"

    category_id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    inventory_id: Mapped[int] = mapped_column(
        PKInt,
        ForeignKey("inventory.inventory_id", ondelete="CASCADE"),
        nullable=False,
    )
    category_name: Mapped[str] = mapped_column(String(100), nullable=False)
    category_description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False)
    deleted_at: Mapped[str | None] = mapped_column(String(32), nullable=True)

    __table_args__ = (
        UniqueConstraint("category_id", "inventory_id", name="uq_category_id_inventory_id"),
        Index(
            "uq_category_inventory_name_active",
            "inventory_id",
            func.lower(category_name),
            unique=True,
            sqlite_where=text("deleted_at IS NULL"),
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "idx_category_inventory_active",
            "inventory_id",
            sqlite_where=text("deleted_at IS NULL"),
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )


class Item(Base):
    __tablename__ = "item"

    item_id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    inventory_id: Mapped[int] = mapped_column(
        PKInt,
        ForeignKey("inventory.inventory_id", ondelete="CASCADE"),
        nullable=False,
    )
    category_id: Mapped[int] = mapped_column(PKInt, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    unit: Mapped[str] = mapped_column(String(10), nullable=False, default="count")
    comment: Mapped[str | None] = mapped_column(String(500), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False)
    deleted_at: Mapped[str | None] = mapped_column(String(32), nullable=True)

    __table_args__ = (
        CheckConstraint("quantity >= 0", name="ck_item_quantity_non_negative"),
        CheckConstraint("unit IN ('count', 'kg', 'g', 'ml', 'l')", name="ck_item_unit"),
        ForeignKeyConstraint(
            ["category_id", "inventory_id"],
            ["category.category_id", "category.inventory_id"],
            ondelete="CASCADE",
            name="fk_item_category_inventory",
        ),
        Index(
            "idx_item_category_active",
            "category_id",
            sqlite_where=text("deleted_at IS NULL"),
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("idx_item_inventory", "inventory_id"),
    )


class Sharing(Base):
    __tablename__ = "sharing"

    share_id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    inventory_id: Mapped[int] = mapped_column(
        PKInt,
        ForeignKey("inventory.inventory_id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        PKInt,
        ForeignKey("user.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    permission: Mapped[str] = mapped_column(String(10), nullable=False)
    custom_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    shared_at: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False)

    __table_args__ = (
        CheckConstraint("permission IN ('read', 'edit')", name="ck_sharing_permission"),
        UniqueConstraint("inventory_id", "user_id", name="uq_sharing_inventory_user"),
        Index("idx_sharing_user", "user_id"),
    )


class RefreshToken(Base):
    __tablename__ = "refresh_token"

    token_id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        PKInt,
        ForeignKey("user.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[str] = mapped_column(String(32), nullable=False)
    revoked_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False)

    __table_args__ = (Index("idx_refresh_token_user", "user_id"),)
