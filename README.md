# Dayly / Personal Todo Management

## Project Overview

Dayly는 개인의 할 일을 날짜별로 관리하고, 수행 내역과 달성률을 통해 자신의 활동을 돌아볼 수 있는 **로컬 단일 사용자용 생산성 관리 웹 서비스**입니다.

FastAPI를 학습하면서 실제로 사용할 수 있는 앱을 만드는 것이 개발 배경입니다. React 화면, FastAPI API, SQLite를 연결하고, Router·Schema·Model·Service의 역할을 분리해 요청 처리와 데이터 저장 흐름을 코드로 이해할 수 있도록 구성했습니다.

현재 구현 버전은 **v0.3.2**입니다. 날짜별 Daily Task와 완료 기한을 정하는 Deadline Task를 함께 관리합니다. 사용자 지정 태그로 할 일을 분류하고 Daily Task는 다음 날 또는 원하는 이후 날짜로 미룰 수 있습니다. 날짜 미정 Persistent는 완료일까지 매일 표시하며 Deadline과 하위 작업으로 연결할 수 있습니다. Task Events로 복원한 고정 회고에 태그별 활동·미루기 분석을 제공하며 경험치 기록도 관리합니다. 앱 실행 시 샘플 데이터를 자동으로 넣지 않습니다.

프로젝트 버전은 `v0.3.2`, 개발 브랜치는 `dev-v0.3.2`처럼 표기합니다. 버전별 변경 내역은 [Release Notes](#release-notes)에서 확인할 수 있습니다.

## Features

### Task Management

- 날짜별 할 일 생성·조회·수정·삭제, 제목·설명·예정 날짜 관리
- 완료 체크 및 해제, 완료 시각 기록, 완료 항목의 시각적 구분
- 제목과 독립된 사용자 지정 태그 생성·검색·다중 지정·해제, 6가지 색상 선택과 기존 태그 재사용
- 미루기 팝오버에서 다음 날 이동 또는 날짜 직접 지정 후 확인. 기존 예정 날짜보다 이후로만 이동하며 완료된 항목은 제한
- 여러 날 이동도 한 요청·한 이벤트로 처리하고 ID·설명·태그·선택된 달력 날짜를 유지하며 목록·달력·달성률 갱신
- 월간 달력 이동, 오늘·선택 날짜 강조, 날짜별 완료/전체 개수 표시
- API 저장 성공 후 목록·달력·통계 갱신, 실패 시 오류 표시와 폼 입력 보존
- 최근 7일 내 날짜 지정 Daily는 현재 상태를 표시해 과거 날짜에서도 완료·수정·삭제·미루기를 반영합니다. 과거 Persistent·Deadline은 읽기 전용 기록이며 회고 Snapshot은 변경하지 않습니다.

### Deadline Management

- **데드라인** 메뉴에서 완료 기한이 있는 할 일을 추가하고 태그·제목·기한을 수정합니다. 진행 중, 기한 초과, 완료 상태별로 관리하며 완료 목록은 펼쳐 볼 수 있습니다.
- **나의 하루**에서 등록일부터 미완료 데드라인을 계속 확인하고, 완료한 항목은 서울 시간 기준 실제 완료일의 완료 목록에서 확인합니다. 날짜가 바뀌어도 같은 Task ID를 사용합니다.
- D-Day는 서울 날짜를 기준으로 계산합니다. 4일 이상 남으면 기본 색, 1~3일은 주황, 당일은 강조, 기한을 넘기면 붉은색으로 표시합니다.
- 과거 날짜의 데드라인은 그날 종료 시점의 이벤트를 복원한 읽기 전용 기록입니다. 기한을 옮기려면 데드라인 수정 화면을 사용합니다.
- 일간·주간 달성률과 달력 배지는 Daily Task 기준입니다. 회고에는 별도의 Deadline 기한 내 달성률을 제공하며, 두 유형의 최초 완료 XP는 같은 기본 지급량과 일일 상한을 공유합니다.

### Hierarchical Planning & Persistent Tasks

- Deadline에 날짜 지정 Daily 또는 날짜 미정 하위 작업 추가
- 기존 Task를 제목·날짜·태그로 검색하여 연결·이동·해제. ID·완료·태그·XP 이력 유지
- 날짜 미정 Persistent는 완료일까지 매일 같은 ID로 표시하고 실제 완료일에만 완료 목록에 표시
- 부모 삭제 시 자식을 유지하고 연결 해제 이력 기록
- 자식 완료 비율로 진행률 계산. 부모와 자식 완료는 독립적이며 부모 완료는 직접 확인
- 부모 기한 초과 시 취소·날짜만 변경·부모 기한 동시 연장 선택
- Persistent는 Daily 달성률·보너스에서 제외하고 최초 완료 XP는 기존 공통 정책 적용

### Progress Tracking

- 오늘 / 최근 7일 달성률 전환, 완료 개수와 Progress Bar
- 선택 날짜의 달성률과 최근 7일의 일별 막대그래프
- 전체 할 일 수를 기준으로 계산하는 주간 달성률

### Retrospectives

- 일간·주간·월간 고정 회고, 이전/다음 기간 이동
- Task Events를 이용한 날짜별 종료 시점 상태 복원
- 당시 태그 정보도 이벤트에서 복원하며, 이후 태그 변경·미루기가 이미 생성된 회고를 바꾸지 않음
- Snapshot에 통계·완료/미완료 Task 사본·기간 XP를 저장하고 고정
- 일별 그래프, 월간 주차별 완료 개수, 가장 많이 완료한 날짜 표시
- 신규 회고의 태그별 전체·완료·미완료 개수와 가중 달성률, 다중 태그·태그 없음 분류
- 전체 및 태그별 미룬 고유 Task 수·미루기 횟수·누적 연기 일수, 기록이 가장 많은 태그 표시
- 활동 기록 없음·부분 기록·복원 불가·미종료 기간 구분

이전 버전에서 이미 저장된 회고에는 새 분석을 소급 추가하지 않습니다. 분석이 없는 기존 회고와 기록 부족 기간은 실제 활동·미루기가 0인 기간과 구분하여 안내합니다.

### Deadline Analytics

- 일간·주간·월간 고정 회고에서 기한 내 달성률, 등록·완료 개수, 신규·미해결 기한 초과를 구분
- 평균 조기 완료일, 기한 연장 횟수·누적 일수 및 당시 완료·기한 초과 목록
- 역사적 태그별 Daily 달성률과 Deadline 기한 내 달성률 비교
- 저장된 통계 기반의 규칙형 인사이트 최대 3개. 외부 LLM 호출 없음
- 집계 대상 없음, 일부 이력 부족, 분석 기능 도입 전 Snapshot을 구분

### Growth System

- Daily·Deadline 최초 완료 XP와 공통 일일 상한. 확정 일일 달성률 보너스는 Daily 전용
- Deadline은 설치 시 저장한 v0.3.1 정책 시작 이후 최초 완료에만 지급. 이전 완료와 취소 후 재완료는 소급 지급하지 않음
- 누적 XP·현재 레벨·다음 레벨 진행률·지급 내역 조회
- 반복 완료·재조회·서버 재시작에 따른 중복 지급 방지

### Workspace

- **나의 하루**, **데드라인**, **나만의 회고**, **나만의 세계** 메뉴
- 달성률 카드에서 일간/주간 회고로 이동
- 모바일 대응과 로딩·오류·재시도 상태
- Forest / Ocean 소개와 Coming Soon 화면. 실제 성장 이미지·애니메이션은 개발 예정입니다.

## Tech Stack

| 영역 | 기술 | 역할 |
|---|---|---|
| Frontend | React 19, TypeScript | 컴포넌트와 화면 상태, API 응답 타입 |
| Frontend | Vite, Tailwind CSS 4, Lucide React | 개발 서버·빌드, 스타일, 아이콘 |
| Backend | Python 3.11+, FastAPI, Uvicorn | REST API, OpenAPI 문서, ASGI 서버 |
| Backend | Pydantic 2, pydantic-settings | 입출력 검증·직렬화, 환경 설정 |
| Database | SQLite, SQLAlchemy 2.x | 로컬 영속 저장과 ORM |
| Database | Alembic | 버전별 스키마 마이그레이션 |
| Testing | pytest, FastAPI TestClient, HTTPX | API·도메인 로직·마이그레이션 검증 |
| Testing | Playwright, TypeScript | 실제 API를 사용하는 브라우저 테스트와 타입 검사 |
| Infrastructure / DevOps | Docker, Docker Compose, Nginx | 실행 환경 구성, 정적 화면 제공, API 프록시 |
| Development Tools | uv, npm | 의존성 및 잠금 파일 관리 |

달력과 통계 차트는 React/CSS로 직접 구현했습니다. PostgreSQL은 향후 전환을 고려한 대상이며 현재 검증된 DB는 SQLite입니다.

## Getting Started

### Prerequisites

- Docker 실행: Docker Desktop 또는 Docker Engine과 Docker Compose v2. 스크립트의 `docker compose … --wait`를 지원해야 합니다.
- Docker 없이 개발: Python 3.11 이상, [uv](https://docs.astral.sh/uv/getting-started/installation/), Node.js 22.12 이상과 npm
- 아래 명령은 별도의 `cd` 표시가 없으면 프로젝트 루트에서 실행합니다.

기본값으로 실행할 때 환경 파일은 필수가 아닙니다. 설정을 바꾸려면 아래 [Environment Variables](#environment-variables)의 예시 파일을 사용하세요.

### Development Server — 8081

Docker를 실행한 뒤 기존 개발 스크립트를 사용합니다.

```bash
sh deploy/dev.sh
```

- 서비스: http://localhost:8081
- Swagger UI: http://localhost:8081/docs

첫 실행은 이미지를 빌드합니다. 백엔드는 `alembic upgrade head` 성공 후 시작하며, 스크립트는 서비스 준비 상태까지 기다립니다. 같은 명령으로 코드 변경 후 재빌드할 수 있습니다.

```bash
sh deploy/dev.sh ps    # 상태 확인
sh deploy/dev.sh logs  # 로그 확인
sh deploy/dev.sh down  # 종료, 개발 데이터 유지
```

개발 DB는 `dayly-dev_dev-data` 볼륨에 저장합니다. 종료·컨테이너 재생성·재빌드 후에도 유지됩니다. 8081 포트를 다른 서버가 사용 중이면 해당 서버를 종료한 뒤 다시 실행하세요.

직접 Compose를 사용할 때는 개발 파일 하나만 선택합니다.

```bash
docker compose -f compose.dev.yaml up -d --build --wait
docker compose -f compose.dev.yaml down
```

`compose.yaml`과 `compose.dev.yaml`은 각각 독립 설정입니다. 두 파일을 함께 병합해 실행하지 않습니다.

### Main / Production Environment — 8080

기본 개인 사용 환경은 `compose.yaml`로 실행합니다. 여기서 Production은 로컬 사용 환경을 뜻하며 공개 인터넷 배포 구성은 포함하지 않습니다.

```bash
docker compose up -d --build --wait
```

- 서비스: http://localhost:8080
- Swagger UI: http://localhost:8080/docs

```bash
docker compose up -d --wait  # 기존 이미지로 다시 실행
docker compose ps          # 상태 확인
docker compose logs -f     # 로그 확인
docker compose down        # 종료, 데이터 유지
docker compose down -v     # 종료, 기록 삭제 (데이터가 삭제되기 때문에 권장하지 않음.)
```

| 설정 | 기본 개인 사용 환경 | 개발 환경 |
|---|---|---|
| Compose 파일 | `compose.yaml` | `compose.dev.yaml` |
| 프로젝트 | `dayly` | `dayly-dev` |
| 호스트 웹 포트 | `127.0.0.1:8080` | `127.0.0.1:8081` |
| DB 볼륨 | `dayly_data` | `dayly-dev_dev-data` |
| 컨테이너 내부 포트 | Nginx 80 / FastAPI 8000 | Nginx 80 / FastAPI 8000 |

두 환경은 컨테이너·네트워크·DB 볼륨이 분리되어 있습니다. 호스트에는 로컬 웹 포트만 열고, Nginx가 정적 React 빌드와 `/api` 요청을 함께 제공합니다. Docker 실행에는 호스트 Python·Node.js 설치가 필요하지 않습니다.

Docker가 실행 중이어야 서비스를 사용할 수 있습니다. `restart: unless-stopped`로 직접 중지하지 않은 컨테이너는 Docker 엔진 재시작 시 다시 시작합니다. Mac 로그인 후 자동 실행이 필요하면 Docker Desktop의 로그인 시 시작 옵션도 설정하세요.

### 코드 변경 후 Docker에 반영

반영할 코드가 있는 브랜치에서 프로젝트 루트로 이동한 뒤, 사용할 환경의 명령을 실행합니다. Docker는 소스 코드를 이미지에 복사하고 React 화면을 빌드하므로 **코드를 수정하거나 새 코드를 받은 후에는 이미지를 다시 빌드해야 합니다.** `docker compose restart`만 실행하면 기존 이미지의 코드로 다시 시작합니다.

**기본 개인 사용 환경 — 8080**

```bash
docker compose up -d --build --wait
docker compose ps
```

**개발 환경 — 8081**

```bash
sh deploy/dev.sh
sh deploy/dev.sh ps
```

개발 스크립트는 아래 Compose 명령을 실행합니다.

```bash
docker compose -f compose.dev.yaml up -d --build --wait
```

`--build`로 이미지를 빌드하고 변경된 이미지나 설정에 맞춰 컨테이너를 재생성하며, `--wait`로 준비 상태까지 기다립니다. 미리 `down`을 실행할 필요는 없습니다. DB 볼륨은 유지되고 백엔드 시작 시 `alembic upgrade head`가 자동 적용됩니다. DB 스키마가 바뀌는 업데이트는 [백업 방법](#마이그레이션과-백업)에 따라 해당 환경의 DB를 먼저 백업하세요.

빌드 캐시를 사용하지 않고 다시 빌드해야 할 때만 다음을 사용합니다.

```bash
# 기본 개인 사용 환경
docker compose build --no-cache
docker compose up -d --wait

# 개발 환경
docker compose -f compose.dev.yaml build --no-cache
docker compose -f compose.dev.yaml up -d --wait
```

각 명령은 해당 환경의 컨테이너와 데이터 볼륨을 사용합니다. 업데이트 과정에서 `down -v`를 실행하면 기존 기록이 삭제되므로 사용하지 않습니다.

### 업데이트 버전과 화면 확인

실행 중인 기본 환경의 API 버전은 다음으로 확인합니다. 현재 버전은 `0.3.2`입니다.

```bash
docker compose exec -T backend python -c "from app.main import app; print(app.version)"
```

개발 환경은 같은 명령에 `-f compose.dev.yaml`을 추가합니다. 브라우저에서 http://localhost:8080/openapi.json 또는 개발 서버의 http://localhost:8081/openapi.json 을 열어 응답의 `info.version`도 확인할 수 있습니다.

업데이트 후 이미 열려 있던 화면은 새로고침하세요. 워크스페이스에서 **나만의 회고**를 열어 신규 Snapshot의 Deadline 분석 영역을 확인할 수 있습니다. 기존 Snapshot에는 분석을 소급 추가하지 않습니다.

**버전이 최신이어도 기존 회고의 분석은 그대로일 수 있습니다.** v0.2.3 이전 Snapshot에는 분석을 추가하거나 재생성하지 않습니다. 신규 Snapshot부터 분석을 저장하며, 태그·미루기 기록이 충분한 기간에만 수치를 제공합니다. Docker 재빌드나 브라우저 새로고침으로 기존 회고에 분석이 생기지는 않습니다. 자세한 기준은 [회고 분석과 기록 범위](#회고-분석과-기록-범위)를 참고하세요.

### Docker 없이 개발

백엔드와 프론트엔드를 각각 별도 터미널에서 실행합니다.

```bash
# 터미널 1 — Backend
cd backend
uv sync --locked
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```bash
# 터미널 2 — Frontend
cd frontend
npm ci
npm run dev
```

화면은 http://127.0.0.1:5173, API 문서는 http://127.0.0.1:8000/docs 입니다. Vite가 `/api` 요청을 백엔드로 전달합니다. 직접 실행한 DB는 실행 위치와 관계없이 `backend/data/todo.db`에 저장되며, Docker 볼륨과는 별개입니다.

### Environment Variables

예시 파일을 해당 위치의 `.env`로 복사하고 필요한 값만 수정합니다. 이미 `.env`가 있다면 기존 설정을 유지하면서 필요한 키를 추가하세요. 환경변수는 백엔드 `.env` 값보다 우선합니다.

| 예시 파일 | 적용 위치와 설정 |
|---|---|
| [루트 .env.example](.env.example) | 기본 Docker 포트 `DAYLY_PORT`, 개발 Docker의 `XP_*` 설정 |
| [backend/.env.example](backend/.env.example) | 직접 실행하는 API의 `DATABASE_URL`, JSON 배열 형식의 `CORS_ORIGINS`, `XP_*` |
| [frontend/.env.example](frontend/.env.example) | 직접 개발/빌드 시 `VITE_API_BASE_URL`. 기본은 빈 값과 Vite 프록시 사용 |

`VITE_API_BASE_URL`에는 `/api`를 붙이지 않습니다. 개발 프록시 대상만 바꿀 때는 `API_PROXY_TARGET`을 사용합니다. Docker에서는 같은 주소의 Nginx를 통해 화면과 API를 제공하므로 별도 API 주소나 CORS 설정이 필요하지 않습니다. `backend/.env`는 Docker 이미지에 포함되지 않으며 컨테이너 설정은 Compose의 `environment`를 사용합니다.

개발 포트 8081은 고정입니다. 기본 개인 사용 환경의 8080이 점유되어 있으면 루트 `.env`의 `DAYLY_PORT`를 변경하거나 다음과 같이 실행할 수 있습니다.

```bash
DAYLY_PORT=8082 docker compose up -d --wait
```

XP 수치는 **임시 정책**입니다. 아래 설정값은 새 지급 건에 적용되고 기존 지급 내역·Snapshot은 재계산하지 않습니다.

| 환경변수 | 기본값 | 의미 |
|---|---|---|
| `XP_TASK_POINTS` | 10 | 최초 추적 완료 XP |
| `XP_DAILY_CAP` | 100 | 완료 XP와 보너스를 합한 하루 상한 |
| `XP_BONUS_HALF` | 10 | 확정 일일 달성률 50% 이상 보너스 |
| `XP_BONUS_FULL` | 20 | 100% 보너스. 50% 보너스와 중복하지 않음 |
| `XP_LEVEL_STEP` | 100 | 다음 레벨 필요량의 증가 단위 |

## Project Structure

```text
backend/
├── app/
│   ├── api/          # Tasks, Tags, Calendar/Stats, Retrospectives, Growth Router와 의존성
│   ├── schemas/      # Pydantic 요청·응답 계약
│   ├── models/       # Task, Tag/연결, Event, Snapshot, XP 원장 등 SQLAlchemy 모델
│   ├── services/     # CRUD·태그·미루기, 과거 복원, 회고·태그별 활동·미루기 집계, XP·레벨, 트랜잭션
│   ├── core/         # 설정, UTC/서울 시계, 회고 기간, 도메인 오류
│   ├── db.py         # Engine, Base, 요청별 Session
│   └── main.py       # 앱 조립, CORS, 예외 응답
├── alembic/          # 스키마 변경 및 기존 데이터 마이그레이션
├── tests/            # pytest와 브라우저 테스트 전용 데이터 준비
├── pyproject.toml
└── uv.lock
frontend/
├── src/
│   ├── components/   # 달력·Task·태그 선택·달성률 카드·회고·세계 화면
│   ├── hooks/        # Dashboard 데이터 조회와 요청 취소
│   ├── lib/          # API 호출과 날짜 처리
│   ├── App.tsx       # Workspace와 해시 기반 화면 이동
│   ├── types.ts      # API 응답 타입
│   └── styles.css
├── e2e/              # 실제 API와 연결한 Playwright 테스트
└── package-lock.json
deploy/               # Backend/Frontend Dockerfile, Nginx, 실행 스크립트
docs/releases/        # 버전별 패치노트
compose.yaml          # 기본 개인 사용 환경
compose.dev.yaml      # 분리된 개발 환경
```

### FastAPI 핵심 개념과 설계 이유

| 계층 | 책임 | 예시 |
|---|---|---|
| Router | 경로·HTTP 상태·쿼리 정의, 검증된 입력을 Service에 전달 | `api/tasks.py`, `api/retrospectives.py` |
| Pydantic Schema | 요청 검증과 응답 직렬화, 공개 필드 정의 | `TaskCreate`, `TaskUpdate`, `TaskRead` |
| SQLAlchemy Model | 테이블·컬럼·인덱스·DB 제약과 객체 매핑 | `Task`, `TaskEvent`, `RetrospectiveSnapshot` |
| Service | 완료 시각, 조회 정책, 이벤트·회고·XP 규칙과 트랜잭션 | `TaskService`, `TaskHistoryService`, `GrowthService` |
| DB / Configuration | 연결과 Session 수명, 환경 설정 | `db.py`, `core/config.py` |

`APIRouter`를 `main.py`의 `include_router()`로 연결하고, `Depends`로 요청별 Session과 날짜·시각을 주입합니다. `response_model`과 `from_attributes=True`는 ORM 객체를 정해진 응답 형식으로 변환합니다. 생성·수정·응답 Schema를 분리해 서버 관리 필드의 임의 변경을 막습니다.

완료 체크는 **입력 검증 → Router → TaskService → Task 변경과 Event 삽입 → 같은 트랜잭션으로 commit → 응답 → 화면 재조회** 순서로 처리합니다. 실패 시 rollback합니다. Service는 HTTP 객체를 사용하지 않고 도메인 오류를 발생시키며, `main.py`가 이를 HTTP 응답으로 바꿉니다.

동기 ORM에 맞춰 동기 Router를 사용하고 Session을 요청 간 공유하지 않습니다. 현재 규모에서는 별도 Repository 계층을 추가하지 않고 Service에서 SQLAlchemy를 사용합니다.

학습 참고: [FastAPI APIRouter](https://fastapi.tiangolo.com/tutorial/bigger-applications/) · [SQLAlchemy Session](https://docs.sqlalchemy.org/en/20/orm/session_basics.html).

## API Overview

개발 Docker의 Swagger UI는 http://localhost:8081/docs 입니다. 기본 환경은 http://localhost:8080/docs, 직접 실행은 http://127.0.0.1:8000/docs 를 사용합니다. 각 서버의 `/openapi.json`에서도 API 정의를 확인할 수 있습니다.

### Task API

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/tasks?date=YYYY-MM-DD` | 해당 날짜의 Daily Task 목록 |
| GET | `/api/tasks/{id}/subtasks` | 부모의 하위 작업 목록 |
| GET | `/api/tasks/candidates` | `q`, `day`, `tag_id`로 기존 Daily 검색. 최대 100개 |
| GET | `/api/tasks/deadlines` | 전체 데드라인 목록. 선택적 `date`로 나의 하루 표시 대상 조회 |
| POST | `/api/tasks` | Daily 또는 Deadline Task 생성, 201 반환 |
| PATCH | `/api/tasks/{id}` | 제목·설명·유형별 날짜·완료 여부·지정 태그 변경 |
| POST | `/api/tasks/{id}/postpone` | 기본은 다음 날, 선택적 `target_date` 지정 시 해당 날짜로 미루기. 완료된 Task는 403 |
| DELETE | `/api/tasks/{id}` | 삭제, 본문 없는 204 반환 |
| GET | `/api/calendar?year=2026&month=11` | 월간 날짜별 완료/전체 현황 |
| GET | `/api/stats/daily?date=YYYY-MM-DD` | 특정 날짜의 실시간 달성률 |
| GET | `/api/stats/weekly` | 오늘을 포함한 최근 7일 실시간 통계 |

제목은 공백 제거 후 1~200자, 설명은 최대 5,000자입니다. PATCH에서 생략한 필드는 유지하고 `description: null`로 설명을 지웁니다. 제목·날짜·완료 상태의 명시적 null, 빈 PATCH, 정의되지 않은 입력 필드는 거절합니다.

태그는 생성·수정 요청의 `tag_ids` 배열로 지정하고 응답의 `tags`에 ID·이름·색상을 포함합니다. 수정 요청에서 `tag_ids`를 생략하면 유지하고 `[]`이면 모두 해제합니다. 존재하지 않는 태그 ID는 404, `null`이나 잘못된 ID 형식은 422입니다.

미루기는 요청 본문을 생략하거나 `{}`를 보내면 기존 예정 날짜에서 하루 이동합니다. 원하는 날짜를 지정하려면 다음 본문을 보냅니다.

```json
{ "target_date": "2026-11-29" }
```

목표 날짜는 기존 예정 날짜보다 이후여야 하며, 같은 날짜·이전 날짜·완료된 Task는 403으로 거부합니다. 잘못된 날짜·알 수 없는 필드·명시적인 `target_date: null`은 422입니다. Task ID·제목·설명·태그·생성 시각은 유지하고 예정 날짜·수정 시각만 갱신합니다. 여러 날 이동도 이벤트 하나를 기록하며 화면에서는 처리 중 중복 클릭을 막습니다. API는 성공 요청마다 날짜를 변경하므로 멱등적이지 않습니다.

데드라인 생성은 `{"task_type":"deadline","title":"보고서 제출","due_date":"2026-12-27"}`처럼 요청합니다. 유형을 생략하면 기존 Daily 생성 방식으로 처리합니다. Daily의 `scheduled_date`는 선택이며 null이면 Persistent입니다. Deadline은 `due_date`가 필수이며 수정 시 Task 유형은 고정합니다. 완료·취소는 공통 PATCH의 `is_completed`를 사용합니다. 미루기 API는 날짜가 지정된 Daily 전용입니다.

### Tag API

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/tags?q=Python` | 전체 태그 조회 또는 이름 부분 검색. `q`는 선택 |
| POST | `/api/tags` | 이름·선택 색상으로 생성. 같은 정규화 이름이면 기존 태그 재사용 |

이름은 앞뒤 공백 제거 후 1~30자이며 대소문자를 구분하지 않고 중복을 판별합니다. 색상은 정해진 6가지 팔레트 중 선택하고 생략하면 기본 초록색을 사용합니다. Task에서 태그를 해제하거나 Task를 삭제해도 태그 자체는 보존합니다. 태그 전체 이름 변경·삭제와 별도 관리 페이지는 아직 제공하지 않습니다. 팔레트와 요청 예시는 [v0.2.2 API 변경 사항](docs/releases/v0.2.2.md#api-changes)을 참고하세요.

### Retrospective API

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/retrospectives` | 최근 종료된 세 종류의 누락 Snapshot 생성 후 저장된 회고 목록 |
| GET | `/api/retrospectives?kind=daily` | 종류별 목록과 최근 종료 기간 회고 |
| GET | `/api/retrospectives?kind=weekly&date=2026-11-02` | 지정 날짜가 속한 기간의 회고·상태 |
| GET | `/api/retrospectives/{id}` | 저장된 Snapshot 상세, 재계산 없음 |

`kind`는 `daily`, `weekly`, `monthly`입니다. `date` 지정 시 `kind`가 필요합니다. 목록 응답은 `items`, `total`, `requested_period`, `status`를 포함하며, 회고 목록 조회는 필요한 종료 기간 Snapshot을 저장할 수 있습니다.

v0.2.3에서 새로 생성한 Snapshot은 `data.analysis`에 태그별 활동과 미루기 분석을 저장합니다. 이전 Snapshot에는 필드가 없을 수 있습니다. 조회 시 현재 Task·Tag로 재계산하지 않으며 분석 가능 여부는 `analysis.coverage.status`로 구분합니다. 상세 응답 구조는 [v0.2.3 API 변경 사항](docs/releases/v0.2.3.md#database--api-changes)을 참고하세요.

### Growth API

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/growth/summary` | 누락 XP 동기화 후 누적 XP·레벨·다음 레벨 진행 상태·정책 |
| GET | `/api/growth/history` | 누락 XP 동기화 후 지급 내역 |

신규 회고에는 `data.deadline_analytics`가 추가됩니다. 기존 회고 API와 응답 필드는 유지하며, 이전 Snapshot에서는 해당 필드가 생략됩니다. 성장 API의 `policy`에는 Deadline XP 적용 시작 시각과 이벤트 ID 경계가 추가됩니다.

회고 목록과 XP 내역은 `limit`(1~100), `offset`(0 이상)을 지원합니다. 잘못된 입력은 422, 없는 항목은 404, 과거 Task 상세 제한은 403, 저장소 오류는 503입니다. 도메인 오류는 `code`와 `detail`, 입력 검증 오류는 FastAPI의 `detail` 배열을 사용합니다. 회고 종류 없이 날짜만 요청하는 경우에는 문자열 `detail`과 422를 반환합니다.

## Database & Data Management

| 데이터 | 역할과 보존 방식 |
|---|---|
| `tasks` | 현재 할 일 상태. 완료 체크 시 UTC 완료 시각을 저장하고 해제하면 null로 초기화 |
| `tags`, `task_tags` | 재사용 태그와 Task–Tag 다대다 연결. 중복 이름·연결을 방지하며 Task 삭제 시 연결만 제거 |
| `task_events` | 생성·수정·완료·해제·삭제·BASELINE의 전체 before/after 사본과 당시 태그 정보. 미루기는 `UPDATED`와 `change_reason=POSTPONED`로 구분하고 Task 삭제 후에도 유지하는 append-only 이력 |
| `retrospective_snapshots` | 종류·기간·고정 통계·Task 사본·기간 XP와 신규 회고의 `data.analysis`·`data.deadline_analytics`. 같은 종류와 기간에는 하나만 저장하며 생성 후 변경하지 않음 |
| `experience_grants` | XP Ledger. 지급 원인·Task/이벤트·귀속 날짜·지급량·고유 키를 보관하고 중복 지급 방지 |
| `growth_policy` | Deadline XP 정책 시작 UTC 시각과 설치 당시 마지막 이벤트 ID. 재시작 후에도 소급 지급 방지 기준 유지 |
| `history_coverage` | 신뢰할 수 있는 이력 추적 시작 시각. 활동 없음과 복원 불가를 구분하는 기준 |

### 날짜와 달성률

예정 날짜는 `YYYY-MM-DD`, 타임스탬프는 UTC로 저장·반환합니다. 오늘과 회고 날짜 경계는 `Asia/Seoul` 기준입니다. SQLite가 잃는 시간대 메타데이터는 `UTCDateTime`이 복원합니다.

실시간 Task 상세와 일일 통계는 오늘−6일부터 미래 날짜까지 제공합니다. 오래된 Task 데이터는 삭제하지 않고 달력 요약으로 보존합니다. 같은 제한은 오래된 Task의 수정·삭제 및 해당 날짜로의 생성·이동에도 적용합니다. **고정 회고 조회에는 이 7일 제한을 적용하지 않습니다.**

달성률은 `완료 / 전체 × 100`이며, 주간·월간 비율도 완료 합계 / 전체 합계를 사용합니다. 일별 비율을 단순 평균하지 않습니다. 할 일이 없으면 비율은 null, 할 일이 있지만 완료가 없으면 0%입니다. API는 소수 둘째 자리까지, UI는 정수 반올림으로 표시합니다.

고정 회고는 일간 하루, 월요일~일요일 한 주, 달력의 한 달을 대상으로 합니다. 각 날짜 종료 시각 직전의 상태를 복원해 합산하고, 기간이 종료된 뒤 누락 Snapshot을 생성합니다. 모든 기간은 **[시작, 종료)**이며 `period_end`는 미포함 종료 날짜입니다. 대시보드의 최근 7일과 주간 고정 회고는 집계 기간이 다릅니다.

| 회고 상태 | 의미 |
|---|---|
| `ready` | 이력이 충분하고 계획이 있었음. 완료 0개는 정상 0% |
| `no_activity` | 이력이 충분하지만 계획이 없었음 |
| `partial` | 추적 이전 시간이 포함되어 일부 기록만 확인 가능 |
| `unavailable` | 전체 기간이 추적 이전이라 정확한 복원 불가 |
| `not_ended` | 아직 종료되지 않아 Snapshot을 생성하지 않음 |

XP는 Task의 최초 추적 완료에 한 번 지급하고 완료 해제·삭제 시 회수하지 않습니다. BASELINE에서 이미 완료된 항목에는 과거 완료 보상을 추정하지 않습니다. 성장 API 조회와 새 Snapshot 생성 시 누락된 지급을 같은 직렬화 트랜잭션 안에서 동기화합니다. Deadline은 `growth_policy`의 시작 시각·이벤트 ID 이후 최초 완료만 대상입니다. 정책 이전 최초 완료는 취소·재완료해도 대상이 되지 않으며, 조기 완료 보너스나 초과 패널티는 없습니다. 기본 누적 레벨 경계는 0 / 100 / 300 / 600 XP이며, 자세한 계산·중복 방지·보너스 귀속 규칙은 [v0.2.1 설계](docs/releases/v0.2.1.md)를 참고하세요.

태그 생성·지정·해제와 미루기 자체에는 XP를 지급하지 않습니다. 예전 이벤트와 Snapshot에 태그 정보가 없어도 조회·복원할 수 있으며 기존 기록을 현재 태그로 보충하거나 다시 계산하지 않습니다.

### 회고 분석과 기록 범위

태그별 활동은 날짜별 종료 상태에 저장된 태그 ID·이름·색상으로 집계합니다. 다중 태그 Task는 각 태그에 포함하므로 태그별 개수 합과 전체 개수는 다를 수 있습니다. 주간·월간 태그 달성률도 완료 합계 / 전체 합계로 계산합니다.

미루기는 예정 날짜가 아닌 **이벤트 발생 시각**을 기준으로 집계하며, 일반 수정으로 날짜를 바꾼 것은 제외합니다.

| 지표 | 기준 |
|---|---|
| 미룬 할 일 | 기간 내 한 번 이상 미룬 고유 Task ID 개수 |
| 전체 미루기 횟수 | 성공한 `POSTPONED` 이벤트 개수. 여러 날 이동도 한 요청이면 1회 |
| 누적 연기 일수 | 각 이벤트의 변경 후 날짜 − 변경 전 날짜 합계 |

같은 Task를 3일 미룬 뒤 2일 미루면 **할 일 1개 · 2회 · 5일**입니다. 태그별 분석은 이벤트 당시 태그를 사용하며 전체 통계는 다중 태그로 중복 집계하지 않습니다. v0.2.2의 하루 단위 이벤트는 각각 1회·1일로 계산하고 임의로 묶지 않습니다.

분석 시작 증거는 이력 추적 시작 이후 이벤트 상태에 `tags` 필드가 처음 기록된 시점입니다. 설치·업데이트 시각을 추정하지 않으므로, 실제로 앱을 사용했어도 첫 기록 이전 기간의 분석은 제공하지 않을 수 있습니다.

| `analysis.coverage.status` | 표시 방식 |
|---|---|
| `complete` | 기간 시작부터 기록 확인 가능. 수치를 제공하고 실제 미루기 없음은 0 |
| `partial` | 기간 도중 기록 시작. 시작 시각을 알리고 전체 기간 분석 수치는 제공하지 않음 |
| `unavailable` | 기록이 부족하여 분석 불가. 미루기 수치는 0이 아닌 null |

이미 저장된 회고는 나중에 기록이 늘어나도 재계산하지 않습니다. 분석 필드가 없는 회고에는 도입 전 기록이라는 안내를 표시합니다. 자세한 보존 정책과 분석 한계는 [v0.2.3 패치노트](docs/releases/v0.2.3.md#분석-가능한-기록의-범위)에 기록했습니다.

### 데드라인 데이터와 이력

`tasks.task_type`으로 Daily와 Deadline을 구분합니다. `scheduled_date`와 `due_date` 중 유형에 해당하는 필드에만 날짜를 저장합니다. 기한 초과는 완료 여부와 서울 날짜로 계산합니다. 이전 이벤트의 유형이 생략되어 있으면 Daily로 해석합니다.

기한 변경은 이벤트의 `change_reason=DEADLINE_CHANGE`와 전후 상태의 `due_date`에 남습니다. Task와 이벤트는 같은 트랜잭션에서 저장합니다. Deadline 분석은 현재 Task 테이블을 조회하지 않고 기간 종료 이전 이벤트에서 기한별 상태를 복원합니다.

기한 내 달성률은 **기한 내 완료한 유효 기한 수 / 기간 내 도래한 유효 기한 수**입니다. 조기 완료도 기한이 도래한 기간의 비율에 반영합니다. 기한 당일까지의 완료는 정상이며, 주간·월간도 전체 도래 건수로 계산합니다. 완료한 작업 개수는 실제 완료 이벤트 시점의 고유 Task ID로 별도 집계합니다.

기한 종료 전 변경은 기존 기한을 대체하고, 종료 후 변경은 과거 결과를 유지한 채 새 기한을 적용합니다. 완료 취소·삭제도 이미 확정된 기한 결과를 바꾸지 않습니다. 과거 날짜로 새 기한을 지정하면 실제 설정일에 반영하고 이전 기간의 초과 이력을 만들지 않습니다.

신규 회고의 `data.deadline_analytics`에는 지표·완료 목록·기한 기록·신규 및 미해결 초과 목록·연장 내역·태그 통계·인사이트를 저장합니다. `FULL`은 충분한 이력, `PARTIAL`은 일부 이력 부족, `UNAVAILABLE`은 추적 전 기간입니다. 불완전한 기간은 수치를 null로 표시합니다. 기존 Snapshot은 수정하지 않습니다. 구체적인 예외 처리와 데이터 범위는 [v0.3.1 설계](docs/releases/v0.3.1.md)를 참고하세요.

### 계층과 지속형 데이터

`parent_task_id`는 Deadline 부모를 참조합니다. Daily 자식은 부모를 하나만 가지며 관계 깊이는 1입니다. 예정일이 NULL인 Daily는 Persistent이며 부모 없이도 유지됩니다. 부모 기한은 참고 정보이고 자식 due_date로 복사하지 않습니다.

진행률은 조회 시 현재 자식의 완료 수 / 전체 수로 계산합니다. 과거 날짜는 당시 이벤트 상태로 계산하며 부모 완료를 자동으로 바꾸지 않습니다. 부모 삭제 시 연결 해제와 이벤트를 하나의 트랜잭션에 저장합니다.

신규 회고의 `persistent_completed_tasks`는 실제 완료 기록을 별도로 보존하며 Daily 달성률에 섞지 않습니다. 기존 Snapshot은 변경하지 않습니다. API 옵션·이벤트 사유·날짜 변경 규칙은 [v0.3.2 패치노트](docs/releases/v0.3.2.md)를 참고하세요.

### 마이그레이션과 백업

Alembic `0001`은 Task, `0002`는 Task Events와 기존 Task의 BASELINE, `0003`은 Snapshot·XP 원장·추적 시작 정보를 구성합니다. `0004`는 태그·연결 테이블과 이벤트 변경 사유를 추가했습니다. `0005`는 Task 유형과 완료 기한을 추가하고 기존 Task를 Daily로 분류합니다. `0006`은 Deadline XP의 영구 정책 시작 정보를 저장하는 `growth_policy` 한 행을 추가합니다. 최신 `0007`은 부모 FK·인덱스와 Persistent 날짜 제약을 추가합니다. 기존 날짜·ID·태그·이력·원장을 보존합니다. Deadline 이력이 있는 DB의 `0006` downgrade는 소급 지급 기준을 잃지 않도록 거부합니다. Task ID, 태그 연결, 완료 기록과 기존 이벤트·회고·XP를 보존합니다. DB 스키마는 Alembic으로 관리합니다. 변경 전에는 대상 DB를 백업하세요. downgrade는 이력 테이블을 제거할 수 있으므로 일반 종료에 사용하지 않습니다. 상세한 보존 정책은 [v0.2.2 마이그레이션](docs/releases/v0.2.2.md#database--migration)에 기록했습니다.

v0.3.0 스키마 검증과 데이터 보존 방식은 [패치노트](docs/releases/v0.3.0.md#database--api-changes)를 참고하세요.

Docker DB 파일은 `/app/data/todo.db`입니다. `down`은 볼륨을 유지하지만 **`down -v`는 데이터까지 삭제**합니다. Docker 기본/개발 볼륨과 직접 실행 DB 사이의 자동 복사·동기화는 없습니다.

실행 중인 개발 DB의 일관된 백업은 SQLite backup 기능을 사용합니다. 기존 `todo-backup.db`가 있다면 다른 이름으로 복사하세요.

```bash
docker compose -f compose.dev.yaml exec -T backend python -c "import sqlite3; source = sqlite3.connect('/app/data/todo.db'); target = sqlite3.connect('/tmp/todo-backup.db'); source.backup(target); target.close(); source.close()"
docker compose -f compose.dev.yaml cp backend:/tmp/todo-backup.db ./todo-backup.db
```

기본 개인 사용 환경은 위 명령에서 `-f compose.dev.yaml`을 빼고 실행합니다. 실제 환경 파일, 개인키·계정 설정, DB·백업·로그는 `.gitignore`로 제외하며 공유용 설정 예시는 유지합니다.

## Testing

### Backend — pytest

```bash
cd backend
uv sync --locked
uv run pytest -q
```

각 테스트는 임시 SQLite 파일에 실제 마이그레이션을 적용합니다. Task CRUD, 데드라인 날짜·완료 경계 및 기존 데이터 마이그레이션, 태그 정규화·연결, 날짜 지정 미루기·날짜 경계, 태그별 가중 달성률·미루기 3개 지표, 기록 가용 범위, 입력 검증, 이벤트·rollback·과거 복원, 회고 불변성, XP 정책·동시 요청 등을 검증하며 개인 DB를 초기화하지 않습니다.

### Frontend / E2E — Playwright

```bash
cd frontend
npm ci
npx playwright install chromium
npm run test:e2e
```

기본 설정은 별도 임시 DB, 백엔드 8001·프론트엔드 5174 포트를 사용합니다. 테스트 전용 과거 데이터를 넣어 Dashboard·데드라인·태그·미루기 팝오버·날짜 지정·회고 분석·성장 화면과 실제 API를 검증합니다. 이 데이터 준비는 앱의 정상 실행에 포함되지 않습니다. 지정된 포트는 비어 있어야 합니다.

`E2E_BASE_URL`을 지정하면 해당 서버를 사용합니다. 테스트가 Task를 생성·삭제하므로 개인 기록이 없는 별도 검증 서버에만 지정하세요. 스크린샷과 실패 trace는 `frontend/test-results/`에 생성되며 Git에서 제외됩니다.

### Build / Migration 검증

```bash
cd frontend
npm run build
```

엄격한 TypeScript 검사 후 Vite가 `frontend/dist/`를 생성합니다. 빌드 결과만 열어서는 API가 제공되지 않으며 위 Docker 또는 개발 서버 방식으로 함께 실행해야 합니다.

```bash
cd backend
uv run alembic upgrade head
uv run alembic check
```

`upgrade head`는 선택한 DB에 마이그레이션을 적용하고, `check`는 적용된 스키마와 모델의 차이를 확인합니다. 실행 대상은 `DATABASE_URL` 또는 기본 개발 DB이므로 대상 데이터를 백업한 뒤 사용하세요. Docker 개발 DB의 일치 검사만 수행하려면 루트에서 다음을 실행합니다.

```bash
docker compose -f compose.dev.yaml exec -T backend alembic check
```

버전별 검증 결과와 상세 시나리오는 [v0.3.2 패치노트](docs/releases/v0.3.2.md#testing)를 참고하세요.

## Release Notes

| 버전 | 핵심 변경 사항 |
|---|---|
| [v0.1.0](docs/releases/v0.1.0.md) | Task CRUD, 달력, 일일·최근 7일 통계와 Docker 실행 |
| [v0.2.0](docs/releases/v0.2.0.md) | Task Events, 과거 복원, BASELINE, 달성률 전환과 개발 환경 분리 |
| [v0.2.1](docs/releases/v0.2.1.md) | 고정 회고 Snapshot, XP·레벨 원장, 회고/세계 워크스페이스 |
| [v0.2.2](docs/releases/v0.2.2.md) | 사용자 지정 태그, 다음 날로 미루기, 태그·예정 날짜 이력과 기존 회고·XP 호환성 |
| [v0.2.3](docs/releases/v0.2.3.md) | 태그별 회고 분석, 미루기 3개 지표, 날짜 지정 팝오버와 API, 기존 Snapshot 호환성 |
| [v0.3.0](docs/releases/v0.3.0.md) | 데드라인과 나의 하루 연동, 서울 기준 D-Day, Task 유형 및 기한 변경 이력 |
| [v0.3.1](docs/releases/v0.3.1.md) | Deadline 회고·기한별 역사 복원·태그 비교·규칙형 인사이트·소급 없는 최초 완료 XP |
| [v0.3.2](docs/releases/v0.3.2.md) | 1단계 Task 계층, Persistent 자동 노출, 부모 진행률, 원자적 기한 연장 |

## Roadmap

| 버전 | 목표 | 상태 |
|---|---|---|
| v0.3.0 | Deadline Management | 구현 |
| v0.3.1 | Deadline Analytics & XP | 구현 |
| v0.3.2 | Daily Task와 Deadline 계층 연결·Persistent | 구현 |
| v0.3.3 | 부모별 회고·진행률 변화 분석 | 예정 |
| v1.0.0 | Forest & Ocean 성장 시각화 | 장기 계획 |

**v1.0.0 — Growth Worlds (개발 예정)**

- Forest: 완료한 할 일에 따라 성장하는 숲
- Ocean: 성장하는 고래와 해양 생태계
- 성장 단계별 시각적 변화와 애니메이션
- 세계관과 고정 회고 시스템 연동
- 연간 성장 기록과 보관함

현재는 두 테마의 소개 화면과 공통 XP·레벨 데이터까지 구현했습니다. 실제 테마별 성장 연출은 포함하지 않습니다.

이력 추적 이전의 정확한 상태 복원, 대규모 장기 이력의 증분 처리와 PostgreSQL 실서버 검증은 남아 있습니다. PostgreSQL 전환 시에는 별도 드라이버·연결 설정·데이터 이관 및 검증이 필요합니다.

이 프로젝트는 인증과 다중 사용자 권한이 없는 로컬 개인용 서비스입니다. 공개 인터넷에 배포하려면 인증·접근 제어가 필요하며 CORS는 이를 대신하지 않습니다. 반복 일정·알림과 공개 배포 구성은 현재 포함하지 않습니다.
