"""群成员名称解析：名片优先、昵称兜底、按群缓存、失败回退。"""

from __future__ import annotations

import pytest

from src import membernames


class FakeBot:
    def __init__(self, rows=None, fail=False):
        self.rows = rows or []
        self.fail = fail
        self.calls = 0

    async def call_api(self, name, **kwargs):
        self.calls += 1
        if self.fail:
            raise RuntimeError("member list unavailable")
        return self.rows


@pytest.fixture(autouse=True)
def _clear_cache():
    membernames._cache.clear()
    membernames._locks.clear()
    yield
    membernames._cache.clear()
    membernames._locks.clear()


async def test_card_first_then_nickname_and_missing():
    bot = FakeBot([
        {"user_id": 1, "card": "小明", "nickname": "xm"},
        {"user_id": 2, "card": "", "nickname": "昵称二"},
        {"user_id": 3, "card": "", "nickname": ""},
    ])
    names = await membernames.member_names(bot, 1, [1, 2, 3, 4])
    assert names[1] == "小明"
    assert names[2] == "昵称二"
    assert names[3] == "" and names[4] == ""


async def test_success_is_cached_and_failure_does_not_cache():
    bot = FakeBot([{"user_id": 1, "card": "小明", "nickname": ""}])
    assert (await membernames.member_names(bot, 1, [1]))[1] == "小明"
    assert bot.calls == 1

    offline = FakeBot(fail=True)
    assert (await membernames.member_names(offline, 1, [1]))[1] == "小明"
    assert offline.calls == 0  # 命中缓存，不再打 NapCat

    assert (await membernames.member_names(offline, 2, [1]))[1] == ""
    assert offline.calls == 1  # 失败不写缓存


def test_display_name_truncates_and_falls_back():
    assert membernames.display_name(1, "小明") == "小明（1）"
    assert membernames.display_name(2, "") == "2"
    assert membernames.display_name(3, "很" * 30).endswith("…（3）")
