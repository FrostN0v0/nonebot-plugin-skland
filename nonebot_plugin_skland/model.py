from nonebot_plugin_orm import Model
from sqlalchemy.orm import Mapped, relationship, mapped_column
from sqlalchemy import JSON, VARCHAR, Text, Index, BigInteger, ForeignKey, CheckConstraint, UniqueConstraint


class SkUser(Model):
    __tablename__ = "skland_user"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    """Skland account binding ID."""
    owner_id: Mapped[int] = mapped_column(index=True)
    """NoneBot user ID that owns this binding."""
    access_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    """Skland access token."""
    cred: Mapped[str] = mapped_column(Text)
    """Skland login credential."""
    cred_token: Mapped[str] = mapped_column(Text)
    """Skland login credential token."""
    skland_user_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    """Remote Skland user ID."""

    characters: Mapped[list["Character"]] = relationship(
        back_populates="account",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (UniqueConstraint("owner_id", "skland_user_id", name="uq_skland_user_owner_account"),)


class Character(Model):
    __tablename__ = "skland_characters"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    """Game character ID."""
    account_id: Mapped[int] = mapped_column(ForeignKey("skland_user.id", ondelete="CASCADE"), index=True)
    """Owning Skland account binding ID."""
    uid: Mapped[str] = mapped_column(Text)
    """Top-level binding UID."""
    role_id: Mapped[str] = mapped_column(VARCHAR, comment="Game role ID")
    """Concrete game role ID."""
    app_code: Mapped[str] = mapped_column(Text)
    """Game application code."""
    channel_master_id: Mapped[str] = mapped_column(Text)
    """Game server ID."""
    server_name: Mapped[str] = mapped_column(Text)
    """Game server display name."""
    nickname: Mapped[str] = mapped_column(Text)
    """Character nickname."""
    level: Mapped[int | None] = mapped_column(nullable=True)
    """Character level when exposed by the binding API."""
    is_skland_default: Mapped[bool] = mapped_column(default=False, server_default="0")
    """Remote default marker used only for display and initial selection."""

    account: Mapped[SkUser] = relationship(back_populates="characters")
    gacha_records: Mapped[list["GachaRecord"]] = relationship(
        back_populates="character",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    garrison_matches: Mapped[list["GarrisonMatch"]] = relationship(
        back_populates="character",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    default_records: Mapped[list["CharacterDefault"]] = relationship(
        back_populates="character",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (
        UniqueConstraint(
            "account_id",
            "app_code",
            "channel_master_id",
            "role_id",
            name="uq_skland_character_account_game_role_server",
        ),
    )


class CharacterDefault(Model):
    __tablename__ = "skland_character_default"

    owner_id: Mapped[int] = mapped_column(primary_key=True)
    app_code: Mapped[str] = mapped_column(Text, primary_key=True)
    character_id: Mapped[int] = mapped_column(
        ForeignKey("skland_characters.id", ondelete="CASCADE"),
        unique=True,
    )

    character: Mapped[Character] = relationship(back_populates="default_records")


class GachaRecord(Model):
    __tablename__ = "skland_gacha_record"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    """Gacha record ID."""
    character_id: Mapped[int] = mapped_column(
        ForeignKey("skland_characters.id", ondelete="CASCADE"),
        index=True,
    )
    """Owning game character ID."""
    character: Mapped[Character] = relationship(back_populates="gacha_records")
    pool_id: Mapped[str] = mapped_column(Text, index=True)
    """Gacha pool ID."""
    pool_name: Mapped[str] = mapped_column(Text)
    """Gacha pool name."""
    pool_version: Mapped[int | None] = mapped_column(nullable=True)
    """Endfield rerun period; unknown historical periods remain null."""

    item_type: Mapped[str] = mapped_column(Text, default="char", server_default="char")
    """Item type: char or weapon."""
    char_id: Mapped[str] = mapped_column(Text)
    """Item ID."""
    char_name: Mapped[str] = mapped_column(Text)
    """Item name."""
    rarity: Mapped[int]
    """Item rarity."""
    is_new: Mapped[bool]
    """Whether this was the first acquisition."""
    is_free: Mapped[bool] = mapped_column(default=False, server_default="0")
    """Whether this was a free Endfield character-pool pull."""
    gacha_ts: Mapped[int] = mapped_column(BigInteger, comment="Gacha timestamp")
    pos: Mapped[int]
    """Gacha sequence position."""

    __table_args__ = (UniqueConstraint("character_id", "gacha_ts", "pos", name="uq_skland_gacha_character_ts_pos"),)


class GarrisonMatch(Model):
    __tablename__ = "skland_garrison_match"

    character_id: Mapped[int] = mapped_column(ForeignKey("skland_characters.id", ondelete="CASCADE"), primary_key=True)
    activity_id: Mapped[str] = mapped_column(Text, primary_key=True)
    record_id: Mapped[str] = mapped_column(Text, primary_key=True)
    scene_id: Mapped[str | None] = mapped_column(Text)
    version_id: Mapped[str] = mapped_column(Text)
    ended_at: Mapped[int] = mapped_column(BigInteger)
    in_history: Mapped[bool]
    band_id: Mapped[str] = mapped_column(Text)
    complete_state: Mapped[int]
    strategy_master_victor: Mapped[bool | None]
    bond_layers: Mapped[dict[str, int]] = mapped_column(JSON)
    duration_seconds: Mapped[int | None] = mapped_column(BigInteger)
    boss_kills: Mapped[int]
    hidden_boss_kills: Mapped[int]

    character: Mapped[Character] = relationship(back_populates="garrison_matches")

    __table_args__ = (
        Index("ix_skland_garrison_match_scene", "activity_id", "scene_id"),
        Index("ix_skland_garrison_match_history", "character_id", "activity_id", "in_history", "ended_at"),
    )


class ChannelAuthorization(Model):
    """One shared role grant. Keep the feed history when the role is removed."""

    __tablename__ = "skland_channel_authorization"
    __table_args__ = (CheckConstraint("id = 1", name="ck_skland_channel_singleton"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    character_id: Mapped[int | None] = mapped_column(ForeignKey("skland_characters.id", ondelete="SET NULL"))
    generation: Mapped[int]
    last_checked_at: Mapped[int] = mapped_column(BigInteger)
    seen_ids: Mapped[list[str]] = mapped_column(JSON)


class ChannelSubscription(Model):
    """A stable bot/group target and the post IDs still awaiting delivery."""

    __tablename__ = "skland_channel_subscription"

    target: Mapped[str] = mapped_column(Text, primary_key=True)
    pending_ids: Mapped[list[str]] = mapped_column(JSON)
