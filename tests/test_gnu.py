"""크롤러 테스트. 실제 사이트에 접속하지 않는다.

실행 (hyetaek 폴더에서): python -m unittest discover -s tests -v
"""
import unittest
from datetime import date

from crawlers.gnu import BOARDS, CrawlError, crawl, deadline_from_title, parse_list, to_item
from crawlers.merge import dump_data, merge_items

SCH = BOARDS[0]
NOTICE = BOARDS[1]

# 학교 장학 게시판과 같은 모양의 HTML (고정글 1개 + 일반글 2개)
SCH_HTML = """
<table><thead><tr><th>번호</th><th>구분</th><th>제목</th><th>부서</th><th>등록일</th></tr></thead>
<tbody>
  <tr>
    <td class="BD_tm_none"><b class="btn_S btn_default">공지</b></td>
    <td class="BD_tm_none">
      국가장학
    </td>
    <td class="ta_l"><a href="javascript:" data-id="111" class="nttInfoBtn">
      국가장학금 신청 안내 (~12.31.)
    </a></td>
    <td class="BD_tm_none">학생과</td>
    <td>2026.12.08</td>
  </tr>
  <tr>
    <td class="BD_tm_none">947</td>
    <td class="BD_tm_none">국가근로</td>
    <td class="ta_l"><a href="javascript:" data-id="222" class="nttInfoBtn">근로장학 선발 결과 안내</a></td>
    <td class="BD_tm_none">학생과</td>
    <td>2026.12.04</td>
  </tr>
  <tr>
    <td class="BD_tm_none">946</td>
    <td class="BD_tm_none">교외장학</td>
    <td class="ta_l"><a href="javascript:" data-id="333" class="nttInfoBtn">OO재단 장학생 모집 1월 10일까지</a></td>
    <td class="BD_tm_none">학생과</td>
    <td>2026.12.03</td>
  </tr>
</tbody></table>
"""

# 공지사항 게시판은 '구분' 칸이 없다
NOTICE_HTML = """
<table><tbody>
  <tr>
    <td class="BD_tm_none">2705</td>
    <td class="ta_l"><a href="javascript:" data-id="444" class="nttInfoBtn">겨울방학 프로그램 안내
      <i class="xi-new new_cont"></i><span class="sr-only">새로운 글</span></a></td>
    <td class="BD_tm_none">교육혁신처</td>
    <td>2026.12.09</td>
  </tr>
</tbody></table>
"""

# 2페이지: 고정글 111이 다시 나오고, 새 글 555가 있다
SCH_PAGE2 = SCH_HTML.replace('data-id="222"', 'data-id="555"').replace('data-id="333"', 'data-id="666"')


class ParseTest(unittest.TestCase):
    def test_scholarship_rows(self):
        posts = parse_list(SCH_HTML, SCH)
        self.assertEqual([p["ntt_sn"] for p in posts], ["111", "222", "333"])
        first = posts[0]
        self.assertEqual(first["title"], "국가장학금 신청 안내 (~12.31.)")  # 앞뒤 공백·줄바꿈 정리
        self.assertEqual(first["posted"], "2026-12-08")                   # 점 → 하이픈
        self.assertTrue(first["pinned"])
        self.assertEqual(first["kind"], "국가장학")
        self.assertEqual(first["dept"], "학생과")
        self.assertEqual(first["url"], "https://www.gnu.ac.kr/main/na/ntt/selectNttInfo.do?mi=1376&bbsId=1075&nttSn=111")
        self.assertFalse(posts[1]["pinned"])

    def test_notice_has_no_kind_column(self):
        posts = parse_list(NOTICE_HTML, NOTICE)
        self.assertEqual(len(posts), 1)
        self.assertIsNone(posts[0]["kind"])
        self.assertEqual(posts[0]["title"], "겨울방학 프로그램 안내")  # 숨김 글자 "새로운 글" 제거
        self.assertEqual(posts[0]["dept"], "교육혁신처")
        self.assertIn("bbsId=1028&nttSn=444", posts[0]["url"])

    def test_empty_or_changed_page(self):
        self.assertEqual(parse_list("<html><body>점검 중</body></html>", SCH), [])


class DeadlineTest(unittest.TestCase):
    def test_tilde_date(self):
        self.assertEqual(deadline_from_title("신청 안내 (~12.31.)", "2026-12-08"), "2026-12-31")

    def test_dot_date_with_time(self):
        self.assertEqual(deadline_from_title("참가자 모집 공고(12.7. 23:55까지)", "2026-12-04"), "2026-12-07")
        self.assertEqual(deadline_from_title("인권실태조사 참여 안내(~12. 3.)", "2026-11-27"), "2026-12-03")

    def test_next_year(self):
        self.assertEqual(deadline_from_title("모집 1월 10일까지", "2026-12-03"), "2027-01-10")
        self.assertEqual(deadline_from_title("모집 (~1/10)", "2026-12-03"), "2027-01-10")

    def test_no_deadline(self):
        self.assertIsNone(deadline_from_title("선발 결과 안내", "2026-12-04"))
        self.assertIsNone(deadline_from_title("‘26. 2학기 국가장학금 안내", "2026-12-08"))

    def test_too_far_is_ignored(self):
        self.assertIsNone(deadline_from_title("~2027.12.31 접수", "2026-12-08"))


class ToItemTest(unittest.TestCase):
    def test_item_shape(self):
        post = parse_list(SCH_HTML, SCH)[2]
        it = to_item(post, SCH)
        self.assertEqual(it["id"], "gnu-1075-333")
        self.assertEqual(it["k"], "news")
        self.assertEqual(it["end"], "2027-01-10")
        self.assertEqual(it["cond"], {"school": "경상국립대"})
        self.assertIn("교외장학", it["tags"])
        self.assertEqual(it["auto"], "sch")
        for key in ("id", "k", "cat", "title", "src", "url", "sum"):
            self.assertTrue(it[key], key)


class FakeFetcher:
    def __init__(self, pages):
        self.pages = pages

    def page(self, url):
        return self.pages.get(url, "<html></html>")


class CrawlTest(unittest.TestCase):
    def test_pinned_posts_counted_once(self):
        f = FakeFetcher({SCH.list_url(1): SCH_HTML, SCH.list_url(2): SCH_PAGE2})
        ids = [it["id"] for it in crawl(SCH, f, pages=2)]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(sorted(ids), ["gnu-1075-111", "gnu-1075-222", "gnu-1075-333", "gnu-1075-555", "gnu-1075-666"])

    def test_structure_change_raises(self):
        with self.assertRaises(CrawlError):
            crawl(SCH, FakeFetcher({}), pages=1)


def auto(id_, posted, board="sch", **kw):
    it = {"id": id_, "k": "news", "cat": "장학", "title": id_, "src": "s", "posted": posted,
          "url": "u", "auto": board, "cond": {"school": "경상국립대"}, "sum": "자동", "end": None}
    it.update(kw)
    return it


class MergeTest(unittest.TestCase):
    TODAY = date(2026, 12, 10)
    MANUAL = {"id": "kosaf-27-1", "k": "sch", "title": "국가장학금", "cond": {"univ": "local-national"}}

    def test_manual_items_untouched(self):
        out = merge_items([self.MANUAL], [auto("a", "2026-12-09")], self.TODAY)
        self.assertEqual(out[0], self.MANUAL)
        self.assertEqual([i["id"] for i in out], ["kosaf-27-1", "a"])

    def test_human_edits_survive_recrawl(self):
        edited = auto("a", "2026-12-09", cond={"school": "경상국립대", "note": "3학년만"}, end="2026-12-20", sum="직접 씀")
        fresh = auto("a", "2026-12-09", title="제목이 바뀜")
        out = merge_items([edited], [fresh], self.TODAY)
        self.assertEqual(out[0]["title"], "제목이 바뀜")          # 크롤러 칸은 새 값
        self.assertEqual(out[0]["cond"]["note"], "3학년만")        # 사람 칸은 보존
        self.assertEqual(out[0]["end"], "2026-12-20")
        self.assertEqual(out[0]["sum"], "직접 씀")

    def test_old_posts_removed_and_capped(self):
        old = auto("old", "2026-09-01")
        many = [auto(f"n{i:02d}", "2026-12-01") for i in range(40)]
        out = merge_items([old], many, self.TODAY)
        ids = [i["id"] for i in out]
        self.assertNotIn("old", ids)
        self.assertEqual(len(ids), 30)

    def test_posts_kept_when_missing_from_latest_crawl(self):
        # 1페이지에서 밀려난 최근 글도 기간 안이면 남긴다
        out = merge_items([auto("a", "2026-12-01")], [auto("b", "2026-12-09")], self.TODAY)
        self.assertEqual({i["id"] for i in out}, {"a", "b"})

    def test_dump_is_valid_json(self):
        import json
        data = {"updated": "2026-12-10", "items": [self.MANUAL, auto("a", "2026-12-09")], "links": [{"title": "t", "url": "u"}]}
        self.assertEqual(json.loads(dump_data(data)), data)


if __name__ == "__main__":
    unittest.main()
