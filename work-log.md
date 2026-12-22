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
