"""경상국립대 게시판 크롤러.

목록 페이지에서 제목, 등록일, 글 주소만 가져온다. 본문과 첨부파일은 가져오지 않는다.
조사 내용은 crawlers/NOTES.md 참고.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from datetime import date, timedelta
from urllib import robotparser

import requests
from bs4 import BeautifulSoup

BASE = "https://www.gnu.ac.kr"
USER_AGENT = "hyetaek-crawler/1.0 (+https://github.com/ij227605-wq/hyetaek)"
DELAY_SECONDS = 2  # 요청 사이에 쉬는 시간 (사이트에 부담 주지 않기)


@dataclass(frozen=True)
class Board:
    key: str      # data.json 안에서 쓰는 짧은 이름
    name: str     # 화면에 보일 출처 이름
    cat: str      # 앱의 분류 표시
    mi: int       # 메뉴 번호
    bbs_id: int   # 게시판 번호

    def list_url(self, page: int = 1) -> str:
        url = f"{BASE}/main/na/ntt/selectNttList.do?mi={self.mi}&bbsId={self.bbs_id}"
        return url if page == 1 else f"{url}&currPage={page}"

    def detail_url(self, ntt_sn: str) -> str:
        return f"{BASE}/main/na/ntt/selectNttInfo.do?mi={self.mi}&bbsId={self.bbs_id}&nttSn={ntt_sn}"


BOARDS = [
    Board(key="sch", name="경상국립대 장학 게시판", cat="장학", mi=1376, bbs_id=1075),
    Board(key="notice", name="경상국립대 공지사항", cat="공지", mi=1126, bbs_id=1028),
]


class CrawlError(Exception):
    """사이트 구조가 바뀌었거나 접속이 안 될 때. 실패 알림(M7)에 쓴다."""


DATE_RE = re.compile(r"(\d{4})\.(\d{2})\.(\d{2})")


def _text(el) -> str:
    """태그 안의 글자를 꺼내고 공백·줄바꿈을 한 칸으로 정리한다."""
    return " ".join(el.get_text(" ").split())


def parse_list(html: str, board: Board) -> list[dict]:
    """목록 페이지 HTML에서 글 목록을 뽑는다. 사이트 요청은 하지 않는다(테스트하기 쉽게)."""
    soup = BeautifulSoup(html, "html.parser")
    posts = []
    for tr in soup.select("tbody tr"):
        link = tr.select_one("a.nttInfoBtn")
        if link is None:
            continue
        ntt_sn = (link.get("data-id") or "").strip()
        for hidden in link.select(".sr-only, .blind"):  # 화면 읽기용 숨김 글자 ("새로운 글" 등)
            hidden.decompose()
        title = _text(link)
        tds = tr.find_all("td")
        posted = None
        for td in reversed(tds):  # 등록일은 보통 마지막 칸
            m = DATE_RE.search(_text(td))
            if m:
                posted = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
                break
        if not ntt_sn.isdigit() or not title or posted is None:
            continue
        small = [_text(td) for td in tds if "BD_tm_none" in (td.get("class") or [])]
        pinned = bool(small) and small[0] == "공지"
        kind = small[1] if len(small) >= 3 else None  # 장학 게시판의 '구분' 칸 (국가장학 등)
        dept = small[-1] if len(small) >= 2 else None
        posts.append({
            "ntt_sn": ntt_sn,
            "title": title,
            "posted": posted,
            "url": board.detail_url(ntt_sn),
            "pinned": pinned,
            "kind": kind,
            "dept": dept,
        })
    return posts


# 제목에서 마감일 찾기: "~12.15", "~ 12/15(월)", "12월 15일까지", "12.7. 23:55까지"
END_PATTERNS = [
    re.compile(r"~\s*(?:(\d{4})[.\-/]\s*)?(\d{1,2})\s*[./]\s*(\d{1,2})"),
    re.compile(r"(?:(\d{4})\s*년\s*)?(\d{1,2})\s*월\s*(\d{1,2})\s*일\s*\(?[월화수목금토일]?\)?\s*까지"),
    re.compile(r"(?:(\d{4})\.\s*)?(\d{1,2})\.\s*(\d{1,2})\.?\s*(?:\(?[월화수목금토일]\)?\s*)?(?:\d{1,2}:\d{2}\s*)?까지"),
]


def deadline_from_title(title: str, posted: str) -> str | None:
    """제목에 마감일이 확실히 적혀 있으면 YYYY-MM-DD로 돌려준다. 애매하면 None."""
    p = date.fromisoformat(posted)
    for pat in END_PATTERNS:
        m = pat.search(title)
        if not m:
            continue
        year = int(m.group(1)) if m.group(1) else p.year
        try:
            d = date(year, int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
        if not m.group(1) and d < p:  # 12월에 올린 글의 "~1.10"은 다음 해
            try:
                d = date(year + 1, d.month, d.day)
            except ValueError:
                return None
        if p <= d <= p + timedelta(days=180):
            return d.isoformat()
        return None
    return None


def to_item(post: dict, board: Board) -> dict:
    """게시판 글 하나를 data.json 항목 모양으로 바꾼다."""
    end = deadline_from_title(post["title"], post["posted"])
    tags = ["학교공지", board.cat]
    if post.get("kind") and post["kind"] not in tags:
        tags.append(post["kind"])
    sum_parts = [f"{board.name}에 {post['posted']}에 올라온 글이에요."]
    if post.get("dept"):
        sum_parts.append(f"담당: {post['dept']}.")
    if end:
        sum_parts.append("마감일은 제목에서 자동으로 읽었어요. 신청 전에 원문을 꼭 확인하세요.")
    else:
        sum_parts.append("신청 기간과 자격은 원문에서 확인하세요.")
    return {
        "id": f"gnu-{board.bbs_id}-{post['ntt_sn']}",
        "k": "news",
        "cat": board.cat,
        "title": post["title"],
        "src": board.name,
        "posted": post["posted"],
        "start": None,
        "end": end,
        "est": False,
        "sum": " ".join(sum_parts),
        "url": post["url"],
        "cond": {"school": "경상국립대"},
        "tags": tags,
        "auto": board.key,
    }


class Fetcher:
    """robots.txt를 지키고, 요청 사이에 쉬면서 페이지를 받아온다."""

    def __init__(self, session: requests.Session | None = None, delay: float = DELAY_SECONDS):
        self.s = session or requests.Session()
        self.s.headers["User-Agent"] = USER_AGENT
        self.delay = delay
        self._last = 0.0
        self._robots: robotparser.RobotFileParser | None = None

    def _wait(self):
        gap = time.monotonic() - self._last
        if gap < self.delay:
            time.sleep(self.delay - gap)
        self._last = time.monotonic()

    def _get(self, url: str) -> str:
        self._wait()
        try:
            r = self.s.get(url, timeout=20)
        except requests.RequestException as e:
            raise CrawlError(f"접속 실패: {url} ({e})") from e
        if r.status_code != 200:
            raise CrawlError(f"응답 코드 {r.status_code}: {url}")
        r.encoding = r.encoding if r.encoding and r.encoding.lower() != "iso-8859-1" else "utf-8"
        return r.text

    def allowed(self, url: str) -> bool:
        if self._robots is None:
            rp = robotparser.RobotFileParser()
            rp.parse(self._get(f"{BASE}/robots.txt").splitlines())
            self._robots = rp
        return self._robots.can_fetch(USER_AGENT, url)

    def page(self, url: str) -> str:
        if not self.allowed(url):
            raise CrawlError(f"robots.txt가 금지한 주소라 가져오지 않음: {url}")
        return self._get(url)


def crawl(board: Board, fetcher: Fetcher, pages: int = 2) -> list[dict]:
    """게시판 앞쪽 몇 페이지를 읽어 data.json 항목 목록을 돌려준다."""
    seen: dict[str, dict] = {}
    for n in range(1, pages + 1):
        posts = parse_list(fetcher.page(board.list_url(n)), board)
        if n == 1 and not posts:
            raise CrawlError(f"{board.name}: 글을 하나도 못 찾음. 사이트 구조가 바뀌었을 수 있음")
        for p in posts:
            seen.setdefault(p["ntt_sn"], p)  # 고정글은 매 페이지 반복되므로 한 번만
    return [to_item(p, board) for p in seen.values()]
