# 내 혜택 알리미 — 휴대폰에 설치하는 방법 (안드로이드)

이 폴더의 파일을 GitHub Pages에 올리면 내 주소(https://아이디.github.io/hyetaek/)가 생기고,
안드로이드 Chrome에서 "앱 설치"를 하면 일반 앱처럼 쓰고 알림도 받을 수 있어요. 전부 무료예요.

## 1. GitHub에 올리기 (5분)
1. https://github.com 에서 계정을 만들어요.
2. 오른쪽 위 + → New repository → 이름 `hyetaek` → Public → Create repository.
3. "uploading an existing file"을 눌러 이 폴더의 파일을 전부 끌어다 놓고 Commit changes.
   (index.html, logic.js, sw.js, data.json, manifest.webmanifest, icon-192.png, icon-512.png)
4. Settings → Pages → Branch를 `main`, 폴더 `/ (root)`로 고르고 Save.
5. 1~2분 뒤 `https://아이디.github.io/hyetaek/` 주소가 생겨요.

## 2. 휴대폰에 설치하기
1. 안드로이드 Chrome으로 위 주소를 열어요.
2. 메뉴(⋮) → "앱 설치" 또는 "홈 화면에 추가".
3. 홈 화면의 아이콘으로 앱을 열고 생년월일을 넣어요.
4. 오른쪽 위 사람 아이콘 → "알림 켜기·테스트" → 허용.

## 알림은 이렇게 와요
- 북마크한 항목: 신청 시작일, 마감 3일 전·전날·당일
- 아침 일정 요약 (7시 이후), 조건에 맞는 새 장학금·키워드 소식
- 하루 최대 5개, 밤 11시~아침 7시에는 안 보내요
- 앱을 닫아도 Chrome이 하루 몇 번 확인해서 알려줘요. 정확한 시각은 휴대폰 사용량에 따라 달라져요.
  알림이 늦으면 휴대폰 설정 → 배터리 → Chrome(또는 이 앱) "제한 없음"으로 바꿔 주세요.

## 공유로 일정 추가
설치한 뒤 카톡 메시지를 길게 눌러 공유 → "혜택알리미"를 고르면 날짜·시간을 찾아 일정 초안을 만들어요.

## 자료 고치기
`data.json`만 고치면 돼요. 항목마다 조건(cond)을 넣으면 앱이 자동으로 걸러요.
- `ageMin`/`ageMax`: 만 나이, `reg`: 주민등록 시·군, `live`: 생활 지역
- `incomeMax`: 0=기초·차상위만, 8=8구간 이하, `univ`: "local-national"=지방 국립대, `school`: 학교 이름
- `note`: 직접 확인해야 하는 조건
