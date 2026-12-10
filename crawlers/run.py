"""크롤러 실행: 게시판을 읽고 data.json을 갱신한다.

사용법 (hyetaek 폴더에서):
    python -m crawlers.run            # 실제로 data.json 갱신
    python -m crawlers.run --dry-run  # 무엇이 바뀌는지만 보여주기

한 게시판이라도 실패하면 종료 코드 1로 끝난다 (M7 실패 알림에서 사용).
실패한 게시판의 기존 글은 지우지 않고 그대로 둔다.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from crawlers.gnu import BOARDS, CrawlError, Fetcher, crawl
from crawlers.merge import dump_data, merge_items

DATA_PATH = Path(__file__).resolve().parent.parent / "data.json"
KST = timezone(timedelta(hours=9))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="경상국립대 게시판 수집")
    ap.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 결과만 출력")
    ap.add_argument("--pages", type=int, default=2, help="게시판마다 읽을 페이지 수")
    args = ap.parse_args(argv)

    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    today = datetime.now(KST).date()
    fetcher = Fetcher()

    crawled, failed = [], []
    for board in BOARDS:
        try:
            items = crawl(board, fetcher, pages=args.pages)
            print(f"[성공] {board.name}: {len(items)}개")
            crawled.extend(items)
        except CrawlError as e:
            print(f"[실패] {board.name}: {e}", file=sys.stderr)
            failed.append(board.key)

    # 실패한 게시판의 기존 글은 '이번에 다시 수집된 것'처럼 넘겨서 사라지지 않게 한다
    keep = [it for it in data["items"] if it.get("auto") in failed]
    new_items = merge_items(data["items"], crawled + keep, today)

    before = {it["id"] for it in data["items"] if it.get("auto")}
    after = {it["id"] for it in new_items if it.get("auto")}
    added, removed = after - before, before - after
    changed = new_items != data["items"]
    print(f"새 글 {len(added)}개, 정리된 글 {len(removed)}개, 변경 {'있음' if changed else '없음'}")
    for it in new_items:
        if it["id"] in added:
            print(f"  + [{it['posted']}] {it['title']}" + (f"  (마감 {it['end']})" if it.get("end") else ""))

    if changed and not args.dry_run:
        data["items"] = new_items
        data["updated"] = today.isoformat()
        DATA_PATH.write_text(dump_data(data), encoding="utf-8", newline="\n")
        print(f"data.json 저장 완료 (기준일 {data['updated']})")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
