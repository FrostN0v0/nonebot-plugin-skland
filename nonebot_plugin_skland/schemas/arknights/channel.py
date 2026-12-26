"""Wire models and a static, structured view of the Rhodes Island channel feed."""

from __future__ import annotations

import re
from math import isfinite
from typing import Literal
from collections.abc import Iterator
from dataclasses import replace, dataclass

from nonebot.compat import field_validator
from pydantic import Field, BaseModel, StrictStr, StrictBool

ARK_CHANNEL_PAGE_SIZE = 8


class _ChannelPerson(BaseModel):
    name: str | None = None
    avatar: str | None = None

    @field_validator("avatar", mode="before")
    @classmethod
    def _optional_avatar(cls, value: object) -> str | None:
        return value if isinstance(value, str) else None


class _ChannelAsset(BaseModel):
    type: str | None = None
    url: str | None = None
    coverUrl: str | None = None
    name: str | None = None
    width: float | None = None
    height: float | None = None

    @field_validator("url", "coverUrl", mode="before")
    @classmethod
    def _optional_url(cls, value: object) -> str | None:
        return value if isinstance(value, str) else None

    @field_validator("width", "height", mode="before")
    @classmethod
    def _dimensions(cls, value: object) -> float | None:
        return _positive_number(value)


class _ChannelDisplayParams(BaseModel):
    authorNameColor: str | None = None
    detailAuthorNameColor: str | None = None

    @field_validator("authorNameColor", "detailAuthorNameColor", mode="before")
    @classmethod
    def _optional_color(cls, value: object) -> str | None:
        return _hex_color(value)


class _ChannelTextCoverParams(BaseModel):
    textColor: str | None = None
    fontSize: int | None = None

    @field_validator("textColor", mode="before")
    @classmethod
    def _color(cls, value: object) -> str | None:
        return _hex_color(value)

    @field_validator("fontSize", mode="before")
    @classmethod
    def _size(cls, value: object) -> int | None:
        return value if isinstance(value, int) and 12 <= value <= 96 else None


class _ChannelPost(BaseModel):
    id: StrictStr | None = None
    type: str | None = None
    title: str | None = None
    content: str | None = None
    coverUrl: str | None = None
    coverAspectRatio: float | None = None
    coverParams: _ChannelTextCoverParams | None = None
    assets: list[_ChannelAsset] | None = None
    author: _ChannelPerson | None = None
    displayParams: _ChannelDisplayParams | None = None
    likedBy: list[_ChannelPerson] | None = None
    isFavorited: bool | None = None
    isNew: bool | None = None

    @field_validator("coverUrl", mode="before")
    @classmethod
    def _optional_cover(cls, value: object) -> str | None:
        return value if isinstance(value, str) else None

    @field_validator("coverAspectRatio", mode="before")
    @classmethod
    def _ratio(cls, value: object) -> float | None:
        return _positive_number(value)

    @field_validator("coverParams", mode="before")
    @classmethod
    def _text_cover_params(cls, value: object) -> object:
        return value if isinstance(value, dict) and value.get("type") == "text" else None

    @property
    def illustrations(self) -> tuple[ArkChannelIllustration, ...]:
        return tuple(
            ArkChannelIllustration._from_asset(image, asset)
            for asset in self.assets or ()
            if asset.type == "image" and (image := _image_match(asset.url))
        )


class ArkChannelPage(BaseModel):
    posts: list[_ChannelPost]
    nextCursor: StrictStr | None = None
    hasMore: StrictBool


class ArkChannelEmojis(BaseModel):
    emojis: dict[str, str] = Field(default_factory=dict)

    @field_validator("emojis", mode="before")
    @classmethod
    def _ignore_non_url_values(cls, value: object) -> object:
        if isinstance(value, dict) and any(not isinstance(url, str) for url in value.values()):
            return {code: url for code, url in value.items() if isinstance(url, str)}
        return value


def _positive_number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if isfinite(number) and number > 0 else None


_IMAGE_URL = re.compile(
    r"https://web\.hycdn\.cn(?P<path>(?:/[a-z0-9._~-]+)*/(?P<stem>[a-z0-9._~-]+)\.(?P<ext>png|jpe?g|webp|gif))"
    r"(?:\?[a-z0-9._~!$&*+,;=:@/?%\-]*)?(?:#[a-z0-9._~%-]*)?",
    re.IGNORECASE | re.ASCII,
)
_AUDIO_URL = re.compile(r"https://web\.hycdn\.cn(?:/[a-z0-9._~-]+)*/[a-z0-9._~-]+\.mp3", re.IGNORECASE | re.ASCII)
# The official client recognizes these v1 profiles by path suffix, not deployment prefix.
_V1_PROFILE = re.compile(r"/([^/]+)/v1/[^/]+$", re.IGNORECASE | re.ASCII)
_EXISTING_RENDITION = re.compile(r"-([wh]\d+)$", re.IGNORECASE | re.ASCII)
_POST_IMAGE_PROFILES = {"images", "text-covers", "post-image", "text-cover"}
_POST_IMAGE_VARIANTS = {"w600", "w800", "h1080", "h1440"}
_RENDITION_PROFILES = {
    **dict.fromkeys(_POST_IMAGE_VARIANTS, _POST_IMAGE_PROFILES),
    "w96": {"avatars", "character-avatar"},
    "w128": {"emojis", "emoji"},
}


def _image_match(url: str | None) -> re.Match[str] | None:
    if not url or not (image := _IMAGE_URL.fullmatch(url)):
        return None
    path = image["path"]
    return None if "/./" in path or "/../" in path else image


def channel_audio_url(url: str | None) -> str | None:
    if url and _AUDIO_URL.fullmatch(url) and "/./" not in url and "/../" not in url:
        return url
    return None


def _image_variant(image: re.Match[str], rendition: str, *, replace: bool = False) -> str | None:
    # Published renders and URLs with query strings/fragments have no derivable rendition.
    if image.end("path") != image.end() or not (profile := _V1_PROFILE.search(image["path"])):
        return None
    if profile[1].lower() not in _RENDITION_PROFILES[rendition]:
        return None
    end = image.end("stem")
    if existing := _EXISTING_RENDITION.search(image["stem"]):
        if not replace or existing[1].lower() not in _POST_IMAGE_VARIANTS or existing[1].lower() == rendition:
            return None
        end -= len(existing[0])
    extension = "jpg" if image["ext"].lower() in {"jpg", "jpeg"} else "png"
    return f"{image.string[:end]}-{rendition}.{extension}"


def _image_url(url: str | None, rendition: str) -> str | None:
    return (_image_variant(image, rendition) or url) if (image := _image_match(url)) else None


def _preview_rendition(aspect_ratio: float | None) -> str:
    return "w800" if aspect_ratio is not None and aspect_ratio >= 1 else "h1080"


def _image_identity(image: re.Match[str]) -> str:
    path = image["path"]
    if (profile := _V1_PROFILE.search(path)) and profile[1].lower() in _POST_IMAGE_PROFILES:
        stem = _EXISTING_RENDITION.sub("", image["stem"])
        return f"{path[: path.rfind('/') + 1]}{stem}"
    return path


@dataclass(frozen=True, slots=True)
class ArkChannelIllustration:
    source_url: str
    preview_url: str
    aspect_ratio: float | None

    @classmethod
    def _from_asset(cls, image: re.Match[str], asset: _ChannelAsset) -> ArkChannelIllustration:
        ratio = _positive_number(asset.width / asset.height) if asset.width and asset.height else None
        return cls(image[0], _image_variant(image, _preview_rendition(ratio)) or image[0], ratio)


def channel_illustration_candidates(source: str) -> Iterator[str]:
    if image := _image_match(source):
        existing = _EXISTING_RENDITION.search(image["stem"])
        if existing is None or existing[1].lower() == "h1440":
            yield source
        if hd_url := _image_variant(image, "h1440", replace=True):
            yield hd_url


@dataclass(frozen=True, slots=True)
class ArkChannelPart:
    text: str
    emoji_url: str | None = None
    color: str | None = None
    bold: bool = False
    strike: bool = False


@dataclass(frozen=True, slots=True)
class ArkChannelBlock:
    centered: bool
    parts: tuple[ArkChannelPart, ...]


_CENTER_LINE = re.compile(r"\[center\](.*)\[/center\]")
_HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}")
_INLINE = re.compile(
    r"\*\*(?P<bold>.+?)\*\*|~~(?P<strike>.+?)~~|"
    r"\[c=(?P<color>#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}))\](?P<colored>.+?)\[/c\]|"
    r":(?P<emoji>[a-zA-Z0-9_-]{2,32}):"
)


def _hex_color(value: object) -> str | None:
    return value if isinstance(value, str) and _HEX_COLOR.fullmatch(value) else None


def _parts(
    line: str,
    emojis: dict[str, str],
    start: int,
    end: int,
    *,
    color: str | None = None,
    bold: bool = False,
    strike: bool = False,
    depth: int = 0,
) -> Iterator[ArkChannelPart]:
    pos = start
    if depth < 16:
        for token in _INLINE.finditer(line, start, end):
            group = token.lastgroup
            emoji_url = None
            if group == "emoji":
                emoji_url = _image_url(emojis.get(token["emoji"]), "w128")
                if not emoji_url:
                    continue
            if token.start() > pos:
                yield ArkChannelPart(line[pos : token.start()], color=color, bold=bold, strike=strike)
            if emoji_url:
                yield ArkChannelPart(token[0], emoji_url, color, bold, strike)
            elif group is not None:
                yield from _parts(
                    line,
                    emojis,
                    *token.span(group),
                    color=token["color"] or color,
                    bold=bold or group == "bold",
                    strike=strike or group == "strike",
                    depth=depth + 1,
                )
            pos = token.end()
    if pos < end:
        yield ArkChannelPart(line[pos:end], color=color, bold=bold, strike=strike)


def _body(content: str | None, emojis: dict[str, str]) -> Iterator[ArkChannelBlock]:
    if content:
        for line in content.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            center = _CENTER_LINE.fullmatch(line)
            start, end = center.span(1) if center else (0, len(line))
            yield ArkChannelBlock(center is not None, tuple(_parts(line, emojis, start, end)))


def _text(value: str | None) -> str:
    return value if value and value.strip() else ""


def _cover(
    post: _ChannelPost,
    music: _ChannelAsset | None,
    illustrations: tuple[ArkChannelIllustration, ...],
    *,
    detail: bool,
) -> tuple[str | None, float]:
    ratio = post.coverAspectRatio
    cover = _image_match(post.coverUrl)
    if not cover:
        if illustrations and not detail:
            first = illustrations[0]
            return first.preview_url, ratio or first.aspect_ratio or 1.0
        cover = _image_match(music.coverUrl if music else None)
    if not cover:
        return None, ratio or 1.0
    if illustrations and (detail or ratio is None):
        identity = _image_identity(cover)
        for illustration in illustrations:
            if (image := _image_match(illustration.source_url)) and _image_identity(image) == identity:
                if detail:
                    return None, ratio or illustration.aspect_ratio or 1.0
                ratio = illustration.aspect_ratio
                break
    return _image_variant(cover, _preview_rendition(ratio)) or cover[0], ratio or 1.0


@dataclass(frozen=True, slots=True)
class ArkChannelPostView:
    kind: Literal["pic", "text", "music"]
    title: str
    body: tuple[ArkChannelBlock, ...]
    cover_url: str | None
    cover_aspect_ratio: float
    author_name: str
    avatar_url: str | None
    author_color: str | None
    favorite: bool
    is_new: bool
    likes: tuple[str, ...]
    music_title: str
    index: int | None
    illustrations: tuple[ArkChannelIllustration, ...]
    cover_text_color: str | None = None
    cover_font_size: int | None = None
    audio_url: str | None = None

    @classmethod
    def _from_post(
        cls, post: _ChannelPost, emojis: dict[str, str], *, index: int, detail: bool, push: bool
    ) -> ArkChannelPostView:
        kind: Literal["pic", "text", "music"] = "text"
        music = None
        if post.type == "pic":
            kind = "pic"
        elif post.type == "music":
            kind = "music"
            music = next((asset for asset in post.assets or () if asset.type in {"music", "audio"}), None)
        illustrations = post.illustrations
        cover_url, cover_aspect_ratio = _cover(post, music, illustrations, detail=detail)
        author_color = None
        if display := post.displayParams:
            author_color = display.detailAuthorNameColor if detail else None
            author_color = author_color or display.authorNameColor
        text_cover = post.coverParams if post.type == "text" else None
        author = post.author
        return cls(
            kind=kind,
            title=_text(post.title),
            body=tuple(_body(post.content, emojis)),
            cover_url=cover_url,
            cover_aspect_ratio=cover_aspect_ratio,
            author_name=_text(author.name if author else None),
            avatar_url=_image_url(author.avatar if author else None, "w96"),
            author_color=author_color,
            favorite=not push and bool(post.isFavorited),
            is_new=not push and bool(post.isNew),
            likes=() if push else tuple(name for person in post.likedBy or () if (name := _text(person.name))),
            music_title=_text(music.name if music else None),
            index=None if push else index,
            illustrations=illustrations,
            cover_text_color=text_cover.textColor if text_cover else None,
            cover_font_size=text_cover.fontSize if text_cover else None,
            audio_url=channel_audio_url(music.url) if detail and music else None,
        )


@dataclass(frozen=True, slots=True)
class ArkChannelView:
    posts: tuple[ArkChannelPostView, ...]
    page_index: int | None
    has_more: bool
    favored: bool
    detail: bool = False
    push: bool = False

    @classmethod
    def from_page(
        cls,
        page: ArkChannelPage,
        emojis: ArkChannelEmojis,
        *,
        page_index: int | None,
        favored: bool,
        offset: int = 0,
        detail: bool = False,
        push: bool = False,
    ) -> ArkChannelView:
        return cls(
            posts=tuple(
                ArkChannelPostView._from_post(post, emojis.emojis, index=index, detail=detail, push=push)
                for index, post in enumerate(page.posts, start=offset + 1)
            ),
            page_index=page_index,
            has_more=page.hasMore,
            favored=favored,
            detail=detail,
            push=push,
        )

    def full_list_pages(self) -> Iterator[ArkChannelView]:
        count = len(self.posts)
        # Keep the empty-list view when there are no posts.
        for index, start in enumerate(range(0, max(1, count), ARK_CHANNEL_PAGE_SIZE), 1):
            end = start + ARK_CHANNEL_PAGE_SIZE
            yield replace(self, posts=self.posts[start:end], page_index=index, has_more=end < count)
