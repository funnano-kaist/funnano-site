# funnano-site

KAIST 신소재공학과 정연식 교수 연구실(FUNNANO) 홈페이지의 정적 사이트 원본.
WordPress 사이트(`funnano.kaist.ac.kr`)를 옮긴 것이다. 디자인은 옛 화면 그대로(D12), WordPress 흔적(버전 표시·플러그인 경로·스크립트)만 뺐다.

- 계획·결정: `../01_docs/60_renewal/static-site-plan.md`, `../01_docs/00_overview/decisions.md` (D05, D09–D15)
- 데이터 형식: `../01_docs/30_content/content-model.md` §3
- 1단계 이전 검증: `../01_docs/50_verification/reports/2026-12-21_stage1-migration.md`

> 이 폴더는 **공개 저장소**(`funnano-kaist/funnano-site`)에 올라갈 예정이다. 비밀번호·키·개인 연락처 외 정보를 넣지 않는다.

## 어디를 고치나

| 바꿀 것 | 파일 | 비고 |
|---|---|---|
| 논문 추가·수정 | `data/publications/<연도>-<DOI 끝>.yaml` | 1편 = 1파일. 볼드·공동1저자 문구·`[Link]`는 자동. `draft: true`면 안 보임 |
| News | `content/news/*.md` | `title`은 폼 목록용(사이트엔 안 보임). 같은 날짜끼리는 `weight`가 작을수록 위 |
| 재학생·직원 | `data/members.yaml` | 사진은 `static/uploads/people/` |
| 졸업생 | `data/alumni.yaml` | |
| 교수님 | `data/pi.yaml` | |
| 볼드 별칭 | `data/bold_names.yaml` | 논문마다 영문 표기가 다를 때 (예: `YongJoo Kim`) |
| Gallery | `content/gallery/<이름>.md` | 새 글은 `photos`(사진 목록)에 올리면 됨. 목록 사진은 `image`, 없으면 첫 사진 |
| Research | `content/research/<분야>.md` | |
| Home 소개·슬라이드 | `content/_index.md` | 최근 논문·뉴스 5개는 자동 |
| 메뉴 | `hugo.toml`의 `[menus]` | |
| 화면 틀 | `layouts/` | 평소엔 건드리지 않는다 |

### 논문 파일 예

```yaml
title: High-Field-Gradient Nanoplasmonic Platform Enables Small-Molecule Dielectrophoresis and SERS Detection
journal: Advanced Functional Materials
date: '2026-11-25'
authors: Minjoon Kim†, Sejoon Huh†, Minjae Ku, ..., Yeon Sik Jung*
doi: 10.1002/adfm.79687
image: /uploads/publications/2026-adfm-79687.jpg   # 파일 이름 = 이 yaml 이름
image_width: 1640     # 선택. 그림 원본 폭(px) — 칸보다 크면 칸에 맞춰 줄어듦
seq: 100000           # 같은 날짜끼리 순서 (클수록 위)
# 선택 항목
# citation: 2024, 11, 24, 2308075   ← 날짜 대신 권·호·쪽을 보여줄 때
# bold_extra: [이름]                 ← 명단에 없지만 굵게
# bold_skip: [이름]                  ← 명단과 같은 이름이지만 다른 사람
# equal_note: "..."                  ← † 없이 공동기여 문구만 있을 때
# note: "*Selected as a front cover"
# draft: true                        ← 사이트에 안 나옴
```

- **굵게**: 교수님 + `members.yaml` + `alumni.yaml` + `bold_names.yaml`에 있는 이름이 자동으로 굵어진다.
- **공동1저자**: 저자 이름 뒤에 `†`만 붙이면 "A and B contributed to this work equally."가 자동으로 붙는다.
- **정렬**: 날짜 최신순, 같은 날짜면 `seq`가 큰 것이 위.

## 입력 폼 (Pages CMS)

브라우저에서 https://app.pagescms.org → GitHub로 로그인 → `funnano-kaist/funnano-site` 선택.
왼쪽 메뉴: Publications · News · Gallery · People(Members, Alumni, PI, 볼드 별칭) · Home · Research. 폼 정의는 `.pages.yml`.
### 저장 → 미리보기 → 공개하기 (결정 D17)

1. 폼에서 **Save** → 1–2분 뒤 **미리보기 사이트**에만 반영된다: https://funnano-kaist.github.io/funnano-site/preview/ (왼쪽 메뉴 맨 위 **👉 미리보기 열기**. 각 폼 설명에도 링크가 있다)
2. 미리보기 아래쪽 노란 띠에 "공개 전 변경: 논문 1 · News 2"처럼 아직 공개하지 않은 것이 나온다.
3. 괜찮으면 Pages CMS 왼쪽 메뉴의 **공개하기** → 1–2분 뒤 실제 홈페이지에 나온다. 저장한 내용 **전부**가 함께 공개된다 (비공개 초안 논문은 제외).

- 구조: 저장한 내용 = `main` 브랜치, 공개한 내용 = `published` 브랜치. **Pages CMS에서는 항상 `main`에서 고친다.** `published`는 직접 고치지 않는다.
- 미리보기 주소는 메뉴·검색에 안 나오지만 주소를 알면 누구나 볼 수 있다.
- 도메인을 바꾸면 `.pages.yml`과 `scripts/fetch_publications.py`의 미리보기 주소도 바꾼다.

## 자동으로 도는 것 (`.github/workflows/`)

| 파일 | 언제 | 하는 일 |
|---|---|---|
| `build.yml` | main에 저장될 때마다 | `scripts/check_site.py` 검사 → `scripts/build_site.sh`가 공개 사이트(`published`)와 미리보기(`/preview/`, `main`)를 함께 만들어 올린다. 검사에 걸리면 두 사이트 모두 이전 상태 그대로 (Actions 탭에 고칠 것 목록) |
| `publish.yml` | "공개하기"를 누를 때 | 검사 → `published`를 지금의 `main`으로 옮김 → `build.yml` 실행 |
| `fetch.yml` | 매주 월요일 09:00 (Actions 탭에서 수동 실행도 가능) | `scripts/fetch_publications.py` — OpenAlex(교수님 저자 ID)로 새 논문을 찾아 **비공개 초안**으로 추가하고 "새 논문 N편 확인 필요" 이슈를 연다. 마지막 확인일은 `data/fetch_state.yaml` |

알림: 이슈는 `fetch.yml` 맨 위 `NOTIFY_USER`에 적힌 GitHub 아이디에게 배정되고, 그 사람 폰의 GitHub 앱에 푸시가 간다 (앱 Settings → Notifications에서 "배정(Assignments)" 켜기). **담당자가 바뀌면 `NOTIFY_USER`를 고친다.** 확인 안 한 초안을 다시 알리려면 Actions → 주간 논문 수집 → Run workflow에서 "초안 다시 알림"을 켜고 실행.

비공개 초안 논문은 미리보기 사이트의 `/preview/draft-preview/`에서만 볼 수 있다 (`content/draft-preview.md`, `layouts/draft-preview.html`).

새 논문 처리: 이슈 알림 → 1저자에게 공동1저자·대표 그림 받기(D11) → Pages CMS에서 † 추가·그림 올리기 → "비공개 (초안)" 끄고 저장 → 미리보기 확인 → 공개하기.

## 내 PC에서 미리 보기

Hugo extended(0.172 이상)가 필요하다. 설치: `winget install Hugo.Hugo.Extended`

```powershell
hugo server --port 1313
```

브라우저에서 `http://localhost:1313` → 파일을 저장하면 화면이 바로 바뀐다.
빌드만 하려면 `hugo --gc` (결과는 `public/`, 저장소에 넣지 않음).

## 옛 주소

옛 WordPress 주소(`/index.php/members/`, `/index.php/2016/04/27/apr-2016/` 등)는 각 글의 `aliases`로 새 주소로 넘어간다.

## 사진 파일 이름

사진은 모두 `static/uploads/<용도 폴더>/`에 둔다. 이름은 영문·숫자·`-`·`_`만 쓴다 (한글·띄어쓰기·카톡 번호 금지). **올리기 전에 PC에서 이름을 바꾼다** — Pages CMS는 올린 이름을 그대로 쓴다. 규칙과 다르면 저장 시 검사가 경고를 낸다 (배포는 됨).

| 폴더 | 용도 | 이름 | 예 |
|---|---|---|---|
| `people/` | Members·PI 증명사진 | 명단의 영문 이름, 띄어쓰기는 `_` | `Sihyun_Joo.jpg` |
| `publications/` | 논문 대표 그림 | 논문 데이터 파일과 같은 이름 | `2026-adfm-79687.jpg` |
| `gallery/` | Gallery 사진 | `날짜_행사-번호` (목록에만 쓰는 사진은 `-thumb`) | `2026-09-16_homecoming-event-with-alumni-01.jpg` |
| `research/` | Research 그림 | `페이지이름-번호` (목록 사진은 `-thumb`) | `nanotechnology-01.jpg` |
| `slides/` | Home 슬라이드 | `순서_설명` | `01_nt.jpg` |
| `site/` | 로고 등 사이트 공통 | 내용 그대로 | `funnano-logo.png` |

사람이 바뀌어 사진을 교체할 때는 같은 이름으로 덮어쓰면 데이터는 고칠 필요가 없다. 확장자는 소문자 (`.jpeg` 대신 `.jpg`).

## 이전 스크립트 (`scripts/migrate/`)

1단계(2026-12-21)에 한 번 쓴 도구. 다시 돌리면 `data/publications/`, `content/`, `static/uploads/`를 **지우고 새로 만든다** (사진도 옛 이름으로 돌아감) → 사이트에서 직접 고친 뒤에는 돌리지 않는다.

| 파일 | 하는 일 |
|---|---|
| `fetch_wp.py` | 공개 페이지·REST·이미지를 `../02_data/wp-export-2026-12-21/`로 내려받기 (서버 변경 없음) |
| `parse_pubs.py` | 논문 페이지 4개 → `parsed/pubs.json` |
| `check_dois.py` | Crossref로 DOI 확인·보충 → `parsed/crossref_check.json` |
| `migrate_content.py` | 데이터·글·이미지 변환 → `migration_report.json` |
| `build_theme.py` | 옛 CSS·JS·머리말·꼬리말 → `static/`, `layouts/_partials/` |
| `compare_pubs.py` | 옛 화면과 새 화면의 논문 수·순서·볼드·그림 대조 |
| `rename_images.py` | (2026-12-22) 사진 270장을 위 "사진 파일 이름" 규칙으로 바꾸고 경로 수정. 대응표 `image_renames.csv` (옛 이름 → 새 이름) |

```powershell
python -I scripts/migrate/migrate_content.py ..\02_data\wp-export-2026-12-21 .
python -I scripts/migrate/build_theme.py ..\02_data\wp-export-2026-12-21 .
```

## 라이선스 참고

`static/css/site.css`, `static/js/neve-frontend.js`, `scroll-to-top.js`는 Neve 테마(GPL), `swiper-bundle.min.js`는 Swiper(MIT), 아이콘 글꼴은 Font Awesome 4(SIL OFL)에서 왔다.
