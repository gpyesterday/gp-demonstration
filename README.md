# gp-demonstration

도서명과 독서 상태(**읽고 있다**, **읽었다**, **읽지 않았다**)를 로컬 `books.json` 파일로 관리하는 도서 관리 프로그램입니다.

- **Python CLI**: 터미널에서 대화형으로 사용하거나 JSON 모드로 스크립트 연동
- **Node.js 웹 서버**: Express로 API를 제공하고, 브라우저 UI를 서빙
- 데이터는 `books.json`에 저장됩니다 (원자적 쓰기 지원)

---

## 주요 기능

| 기능 | 설명 |
|------|------|
| 도서 추가 | 제목 + 상태 등록 |
| 목록 조회 | 전체 / 상태별 필터 |
| 상태 변경 | 읽고 있다 ↔ 읽었다 ↔ 읽지 않았다 |
| 삭제 | ID 기준 삭제 |
| 웹 UI | 검색, 필터, JSON 파일 미리보기 |

---

## 프로젝트 구조

```
gp-demonstration/
├── book_manager.py   # 핵심 로직 (Python CLI + JSON 모드)
├── books.json        # 도서 데이터 저장소
├── server.js         # Express 웹 서버 (Python 스크립트 호출)
├── package.json
├── public/
│   └── index.html    # 프론트엔드 UI
└── metadata.json
```

---

## 요구 사항

- **Node.js** ≥ 22
- **Python 3** (시스템 `python3`)

---

## 설치 및 실행

```bash
# 의존성 설치
npm install

# 웹 서버 실행 (기본 포트 3000)
npm start
# 또는
npm run dev
```

브라우저에서 `http://localhost:3000` 접속

### 빌드 / 린트 체크

```bash
npm run build   # server.js 구문 검사 + book_manager.py 컴파일 검사
npm run lint
```

---

## Python CLI 사용법

### 대화형 모드

```bash
python3 book_manager.py
```

메뉴:
1. 도서 목록 보기  
2. 도서 추가  
3. 도서 상태 변경  
4. 도서 삭제  
5. 상태별 조회  
0. 종료

### JSON 모드 (스크립트/서버 연동용)

```bash
# 목록
python3 book_manager.py --json list
python3 book_manager.py --json list --status="읽고 있다"

# 추가
python3 book_manager.py --json add --title="어린 왕자" --status="읽고 있다"

# 상태 변경
python3 book_manager.py --json update --id=1 --status="읽었다"

# 삭제
python3 book_manager.py --json delete --id=1
```

성공 시 `{"ok": true, ...}`, 실패 시 `{"ok": false, "error": "...", "code": "..."}` 형태로 출력됩니다.

---

## REST API (웹 서버)

| Method | Path | 설명 |
|--------|------|------|
| `GET` | `/api/books` | 목록 조회 (`?status=` 필터 가능) |
| `GET` | `/api/books/raw` | `books.json` 원본 내용 |
| `POST` | `/api/books` | 도서 추가 (`title`, `status`) |
| `PATCH` | `/api/books/:id` | 상태 변경 (`status`) |
| `DELETE` | `/api/books/:id` | 도서 삭제 |

예시:

```bash
# 목록
curl http://localhost:3000/api/books

# 추가
curl -X POST http://localhost:3000/api/books \
  -H "Content-Type: application/json" \
  -d '{"title":"데미안","status":"읽고 있다"}'

# 상태 변경
curl -X PATCH http://localhost:3000/api/books/1 \
  -H "Content-Type: application/json" \
  -d '{"status":"읽었다"}'

# 삭제
curl -X DELETE http://localhost:3000/api/books/1
```

---

## 데이터 형식 (`books.json`)

```json
[
  {
    "id": 1,
    "title": "어린 왕자",
    "status": "읽고 있다",
    "created_at": "2026-12-31T15:00:00+09:00",
    "updated_at": "2026-12-31T15:00:00+09:00"
  }
]
```

허용 상태: `읽고 있다` | `읽었다` | `읽지 않았다`

---

## 기술 스택

- **Backend logic**: Python 3 (`book_manager.py`)
- **Web server**: Node.js + Express
- **Frontend**: Vanilla HTML / CSS / JS (한국어 UI)
- **Storage**: 로컬 JSON 파일 (`books.json`, 원자적 저장)
