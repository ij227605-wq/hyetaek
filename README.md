# 내 혜택 알리미 (hyetaek)

경상국립대 학생이 받을 수 있는 **장학금·국가/지자체 지원금·학교 공지·대외활동·인턴** 소식과 내 일정을 한곳에서 보고, 마감 전에 푸시 알림을 받는 안드로이드용 PWA입니다.

- 배포 주소: https://ij227605-wq.github.io/hyetaek/
- 상태: v1 (개인용) → 여러 사용자가 쓰는 서비스로 확장 중

## 주요 기능

| 기능 | 설명 |
|---|---|
| 맞춤 판정 | 생년월일·주민등록 지역·학자금 지원구간·학교 조건으로 항목마다 "가능 / 확인 필요 / 곧 가능 / 불가"를 보여줌 |
| 알림 | 북마크 항목의 신청 시작·마감 3일 전·전날·당일, 아침 일정 요약, 새 장학금·키워드 소식 (하루 최대 5개, 23시~7시 제외) |
| 캘린더 | 개인 일정 관리, 하단 탭 5개 구성 |
| 공유로 일정 추가 | 카톡 메시지를 공유하면 날짜·시간·장소를 찾아 일정 초안 생성 (Web Share Target) |
| 오프라인 | 서비스워커 캐시로 인터넷 없이도 열림 |

## 구조

```
index.html             화면 전체 (온보딩, 홈, 장학금, 기회, 캘린더, 내 정보)
logic.js               화면과 서비스워커가 같이 쓰는 로직 (조건 판정, 알림 선정, 메시지 파싱, 저장소)
sw.js                  서비스워커 (캐시, periodicsync 백그라운드 확인, push 수신 준비)
data.json              항목 데이터 (손으로 넣은 항목 + 크롤러가 모은 학교 게시판 글)
manifest.webmanifest   앱 설치 정보, 공유 대상 설정
crawlers/              학교 게시판 크롤러 (Python)
  gnu.py               경상국립대 장학·공지사항 게시판 수집
  merge.py             기존 data.json과 합치기
  run.py               실행 진입점
  NOTES.md             사이트 조사 기록 (robots.txt, HTML 구조)
tests/                 크롤러 테스트 (사이트에 접속하지 않음)
```

- 프레임워크 없이 순수 HTML/JS
- 사용자 정보는 기기 안(IndexedDB, localStorage)에만 저장하고 서버로 보내지 않음
- 백그라운드 확인은 Chrome의 Periodic Background Sync(최소 6시간 간격)에 의존

## data.json 형식

```json
{
  "id": "kosaf-27-1",
  "k": "sch",
  "cat": "국가",
  "title": "...",
  "src": "한국장학재단",
  "start": "2026-11-24",
  "end": "2027-01-07",
  "url": "https://...",
  "cond": { "univ": "local-national" },
  "tags": ["장학"]
}
```

조건(`cond`) 키
- `ageMin` / `ageMax`: 만 나이
- `reg`: 주민등록 시·군, `live`: 생활 지역
- `incomeMax`: 0 = 기초·차상위만, 8 = 8구간 이하
- `univ`: `"local-national"` = 지방 국립대, `school`: 학교 이름
- `note`: 직접 확인해야 하는 조건

### 크롤러가 넣는 항목
- `k: "news"`, `auto: "sch" | "notice"`(어느 게시판인지), `posted`: 게시판 등록일
- `end`: 제목에 마감일이 적혀 있을 때만 자동으로 채움 (예: `~12.15`, `12월 15일까지`)
- `auto`가 없는 항목은 크롤러가 건드리지 않음. 크롤러 항목이라도 `cond`, `sum`, `end`, `tags`를 손으로 고치면 다음 수집 때 보존됨
- 게시판마다 최근 60일, 최대 30개만 유지

## 크롤러 실행

```powershell
python -m pip install -r requirements.txt
python -m crawlers.run --dry-run   # 바뀔 내용만 보기
python -m crawlers.run             # data.json 갱신
python -m unittest discover -s tests
```

- robots.txt를 확인하고, 요청 사이에 2초씩 쉬고, 제목·등록일·링크만 가져옴 (본문·첨부파일 X)
- 게시판 하나라도 실패하면 종료 코드 1 (실패한 게시판의 기존 글은 유지)

### 자동 수집 (GitHub Actions)

`.github/workflows/crawl.yml`
- 하루 4번 (한국 시각 7·12·17·22시쯤) 자동 실행, data.json이 바뀌었을 때만 커밋
- 실패하면 `crawler-failure` 라벨 Issue가 열리고(GitHub 알림 메일), 다시 성공하면 자동으로 닫힘
- 직접 실행: 저장소 → Actions → "학교 게시판 자동 수집" → Run workflow
- 실패 알림 시험: Run workflow에서 `simulate_failure`를 켜고 실행

## 로드맵

- [x] **0단계** 코드 점검, 문서화, 이슈 정리
- [ ] **1단계** GitHub Actions 크롤러로 data.json 자동 수집 (하루 4번), 크롤러 실패 알림
- [ ] **2단계** Firebase 로그인 + 사용자별 조건 저장
- [ ] **3단계** 서버에서 사용자별 맞춤 푸시 (FCM)
- [ ] **4단계** 개인정보처리방침, 베타 오픈, 사용 지표 수집
- [ ] **5단계** 학과·학교 확장, AI 요약, 추천

## 휴대폰에 설치하기 (안드로이드)

1. 안드로이드 Chrome으로 배포 주소를 열어요.
2. 메뉴(⋮) → "앱 설치" 또는 "홈 화면에 추가".
3. 홈 화면 아이콘으로 앱을 열고 생년월일을 넣어요.
4. 오른쪽 위 사람 아이콘 → "알림 켜기·테스트" → 허용.

알림이 늦으면 휴대폰 설정 → 배터리 → Chrome(또는 이 앱)을 "제한 없음"으로 바꿔 주세요. 백그라운드 확인 시각은 휴대폰 사용량에 따라 달라져요.
