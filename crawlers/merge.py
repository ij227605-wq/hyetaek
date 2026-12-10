"""크롤러 결과를 기존 data.json과 합친다.

규칙
- 손으로 넣은 항목(`auto`가 없는 항목)은 절대 건드리지 않는다.
- 크롤러가 관리하는 칸(제목, 주소, 등록일 등)만 새 값으로 바꾼다.
- 사람이 고쳐 넣은 칸(cond, sum, end, tags 등)은 기존 값을 지킨다.
- 오래된 게시판 글은 정리한다 (게시판마다 최근 MAX_AGE_DAYS일, 최대 MAX_PER_BOARD개).
"""
from __future__ import annotations

from datetime import date, timedelta

MAX_AGE_DAYS = 60
MAX_PER_BOARD = 30

# 크롤러가 매번 새로 덮어쓰는 칸. 나머지 칸은 사람이 고쳤으면 그 값을 지킨다.
CRAWLER_OWNED = ("k", "cat", "title", "src", "posted", "url", "auto")


def merge_items(existing: list[dict], crawled: list[dict], today: date) -> list[dict]:
    manual = [it for it in existing if not it.get("auto")]
    old_auto = {it["id"]: it for it in existing if it.get("auto")}

    merged_auto: dict[str, dict] = dict(old_auto)
    for new in crawled:
        old = old_auto.get(new["id"])
        if old is None:
            merged_auto[new["id"]] = new
            continue
        item = dict(new)
        for key, value in old.items():
            if key not in CRAWLER_OWNED:
                item[key] = value  # 사람이 손본 값 보존
        merged_auto[new["id"]] = item

    cutoff = (today - timedelta(days=MAX_AGE_DAYS)).isoformat()
    by_board: dict[str, list[dict]] = {}
    for it in merged_auto.values():
        if (it.get("posted") or "") >= cutoff:
            by_board.setdefault(it["auto"], []).append(it)

    kept: list[dict] = []
    for board in sorted(by_board):
        posts = sorted(by_board[board], key=lambda i: (i["posted"], i["id"]), reverse=True)
        kept.extend(posts[:MAX_PER_BOARD])
    return manual + kept


def dump_data(data: dict) -> str:
    """data.json을 항목 하나당 한 줄로 쓴다. Git에서 바뀐 줄만 보이게 하려는 것."""
    import json

    def one(x):
        return json.dumps(x, ensure_ascii=False, separators=(",", ":"))

    lines = ["{", f'  "updated": {one(data.get("updated"))},', '  "items": [']
    items = data.get("items", [])
    lines += [f"    {one(it)}{',' if i < len(items) - 1 else ''}" for i, it in enumerate(items)]
    lines.append("  ],")
    links = data.get("links", [])
    lines.append('  "links": [')
    lines += [f"    {one(l)}{',' if i < len(links) - 1 else ''}" for i, l in enumerate(links)]
    lines.append("  ]")
    lines.append("}")
    return "\n".join(lines) + "\n"
