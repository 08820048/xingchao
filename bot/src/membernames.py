"""群成员名称解析：QQ 号 → 群名片/昵称，带按群缓存。

排行榜、积分面板、兑换单等只需要展示少量 QQ 的名称。一次 `get_group_member_list`
就能拿到整群映射，按群缓存 5 分钟，避免每次查询都打 NapCat。
接口失败时返回空映射，调用方回退显示 QQ 号，不抛异常。
"""

from __future__ import annotations

import asyncio
import time
from typing import Iterable

from nonebot.adapters.onebot.v11 import Bot
from nonebot.log import logger

_TTL = 300.0
_cache: dict[int, tuple[float, dict[int, str]]] = {}
_locks: dict[int, asyncio.Lock] = {}


def _lock(group_id: int) -> asyncio.Lock:
    return _locks.setdefault(group_id, asyncio.Lock())


async def member_names(
    bot: Bot | None, group_id: int, user_ids: Iterable[int] | None = None
) -> dict[int, str]:
    """返回 {QQ: 名称}；user_ids 为空时返回整群映射。

    bot 为空或接口失败时返回空映射（不缓存失败结果），调用方回退 QQ。
    """
    if bot is None:
        return {}
    now = time.monotonic()
    cached = _cache.get(group_id)
    if cached is None or now - cached[0] >= _TTL:
        async with _lock(group_id):
            cached = _cache.get(group_id)
            if cached is None or time.monotonic() - cached[0] >= _TTL:
                try:
                    rows = await bot.call_api("get_group_member_list", group_id=group_id)
                except Exception:
                    logger.debug(f"获取群成员列表失败，名称回退 QQ：group={group_id}", exc_info=True)
                    rows = None
                if rows is not None:
                    mapping: dict[int, str] = {}
                    for member in rows or []:
                        try:
                            uid = int(member.get("user_id"))
                        except (TypeError, ValueError):
                            continue
                        name = str(member.get("card") or member.get("nickname") or "").strip()
                        if name:
                            mapping[uid] = name
                    _cache[group_id] = (time.monotonic(), mapping)
                    cached = _cache[group_id]
    mapping = (cached or (0.0, {}))[1]
    if user_ids is None:
        return dict(mapping)
    return {int(uid): mapping.get(int(uid), "") for uid in user_ids}


def display_name(user_id: int, name: str, limit: int = 18) -> str:
    """聊天里的展示：名称（QQ）；没有名称时只显示 QQ。"""
    name = (name or "").strip()
    if not name:
        return str(user_id)
    if len(name) > limit:
        name = name[:limit] + "…"
    return f"{name}（{user_id}）"
