# 작업 로그

## 2026-12-22

### 요청
- 저장소 루트에 `work-log.md`를 만들고 작업 내용을 정리해 기록한다.

### 작업 전 확인
- Git 작업 트리는 깨끗했다.
- 추적 중인 파일은 `README.md`뿐이며, 내용은 프로젝트 이름과 `deprecated soon` 안내였다.
- 기존 `work-log.md`는 없었다.
- 최근 커밋은 `943871a` (`Initial commit`)이다.

### 수행 내용
- 이 문서를 새로 만들었다.
- 저장소 확인 결과와 이번 요청의 작업 내역을 여기에 기록했다.

### 검증
- 문서 작성 외 코드 변경이 없어 테스트나 빌드는 실행하지 않았다.

### 요청
- RSS 뉴스 수집, AI 요약·분석, Markdown 리포트 출력을 연결하는 Python CLI를 만든다.

### 수행 내용
- 외부 라이브러리 없이 RSS/Atom 피드 파싱, 중복 제거, OpenAI 호환 Chat Completions 호출을 구현했다.
- `newsbrief run` 명령, Markdown 리포트(출처별 ASCII 막대 차트와 기사 링크 포함), 사용법을 추가했다.
- RSS 파싱, 분석 API 요청, 리포트 출력을 검증하는 단위 테스트를 추가했다.

### 검증
- `PYTHONPATH=src python3 -m unittest discover -s tests -v`: 단위 테스트 통과.
- `PYTHONPATH=src python3 -m newsbrief.cli run --help`: CLI 도움말 확인.
- 임시 경로에 패키지를 빌드·설치한 뒤 `newsbrief run --help` 실행 확인.
- `git diff --check`: 통과.

### 요청
- `argparse` 기반 서브커맨드 CLI를 구현하고 `fetch`, `clean`, `summarize`, `analyze`, `report`, `export`를 지원한다.

### 수행 내용
- JSON 기사 파일을 공통 산출물로 사용하는 여섯 서브커맨드와 기존 `run` 단축 명령을 추가했다.
- 카테고리·날짜·개수 필터, 요약/분석 분리, JSON·CSV·Markdown 내보내기를 지원한다.
- RSS/Atom 카테고리 저장, 기존 카테고리 필드 없는 JSON 호환, CLI 사용법 문서를 추가했다.

### 검증
- `PYTHONPATH=src python3 -m unittest discover -s tests -v`: 8개 테스트 통과.
- `PYTHONPATH=src python3 -m newsbrief.cli --help` 및 `export --help`: 서브커맨드와 옵션 확인.
- `git diff --check`: 통과.

### 요청
- 연합뉴스 뉴스·스포츠 RSS를 수집하고 HTTP 타임아웃·오류 처리를 구현한다.
- 수집 원문을 수집 시각, 소스, 수집 방법과 함께 raw 저장소에 보관한다.

### 수행 내용
- 기본 피드를 연합뉴스 뉴스 및 스포츠 RSS로 설정하고, 명령행에서 개별 피드 지정도 유지했다.
- HTTP 응답 원문 바이트를 Base64로 보존하고 UTC 수집 시각, 피드명·URL, HTTP GET 방법을 JSON 레코드로 `raw/`에 저장한다.
- 피드 요청 타임아웃과 수집 실패별 경고·전체 실패 처리를 연결하고 `--raw-dir` 옵션을 추가했다.
- README에 기본 수집 방식과 raw 저장 형식을 기록했다.

### 검증
- `PYTHONPATH=src python3 -m unittest discover -s tests -v`: 11개 테스트 통과.
- `PYTHONPATH=src python3 -m newsbrief.cli fetch --help`: `--raw-dir`, `--timeout` 확인.
- `git diff --check`: 통과.

### 요청
- 필수 필드 검증, 텍스트·날짜 정규화, 결측값 처리, 중복 skip/upsert 정책을 적용하고 정제 결과를 별도 저장한다.

### 수행 내용
- 제목, 파싱 가능한 날짜, 절대 HTTP(S) 원문 URL이 없는 기사를 정제 과정에서 제외한다.
- 텍스트 공백을 정리하고 날짜를 `YYYY-MM-DD`로 통일했으며, 누락된 선택 텍스트 필드는 빈 문자열로 처리한다.
- `clean` 명령에 `--duplicate-policy skip|upsert`를 추가했다. 기본 `skip`은 첫 URL을 유지하고 `upsert`는 마지막 기사를 유지한다.
- 정제 결과 기본 경로를 `clean/news-articles-clean.json`으로 분리하고 후속 명령도 해당 파일을 기본 입력으로 사용하도록 했다.

### 검증
- 정제 규칙, 잘못된 필수값 제외, 중복 정책을 검증하는 단위 테스트를 추가했다.

### 요청
- 뉴스 본문 AI 요약과 대상 선택 옵션(`--all`, `--id`, `--unsummarized`)을 추가한다.
- API 실패 기사는 경고를 남기고 건너뛰며, 이미 요약된 기사는 기본적으로 제외한다.
- API 키를 저장소에 노출하지 않도록 `.env`에서 읽는다.

### 수행 내용
- RSS 본문을 별도 저장하고, AI 요약을 기사 JSON의 `summary` 필드에 기록한다. 구형 JSON에서 RSS 요약으로 쓰이던 `summary`는 본문으로 이관해 처음 요약할 수 있도록 했다.
- 기사 URL에서 안정적인 ID를 생성·저장하고 `summarize`의 `--all`, 반복 가능한 `--id`, `--unsummarized` 선택을 지원한다.
- 기사별 API 호출로 바꾸고 실패는 경고 후 다음 기사로 진행하며, 성공한 결과와 텍스트 요약 파일을 기록한다.
- `.env` 로딩 시 기존 환경 변수를 우선하고 `.env` 파일은 Git에서 제외한다. 사용법 및 회귀 테스트를 추가했다.

### 검증
- `PYTHONPATH=src python3 -m unittest discover -s tests -v`: 20개 테스트 통과.
- `newsbrief summarize --help`: 세 가지 선택 옵션 확인.
- `git diff --check`: 통과.
