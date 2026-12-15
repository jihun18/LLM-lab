# PrivAI — 문서에서 답과 원본을 함께 찾는 로컬 AI

> **프로젝트 상태: 현재 범위에서 개발을 마무리했습니다 (2026-12-15).**
>
> 저장소는 단일 PC용 문서 검색·질의응답 실험의 기록으로 남깁니다. 회사 전체 문서를 대상으로 한 범용 답변 서비스나 다중 사용자 배포로는 확장하지 않습니다.

PrivAI는 시험성적서, 제품 사양서, 업무 안내서 같은 문서를 내 PC에서 검색하고, **답변과 함께 근거가 된 파일명과 PDF 페이지 또는 문서 내 제목**을 보여주는 도구입니다. Windows에서 Ollama로 모델을 실행하므로 등록한 문서와 질문을 외부 AI API로 보내지 않습니다.

> 예: “시험성적서에서 배터리 사용 시간은 실측값이야, 아니면 목표값이야? 근거 페이지를 보여줘.”

[빠른 시작](#빠른-시작) · [첫 질문 해보기](#첫-테스트) · [폴더 일괄 등록](#폴더-일괄-등록) · [프로젝트 상태](docs/PROJECT-STATUS.md)

## 여기서 마무리한 이유

- **정확한 출처와 정확한 답변은 별개입니다.** 처음 보는 문서로 시험했을 때, 맞는 문서를 검색하고도 구판을 인용하거나 다른 모델의 사양을 끌어오는 문제가 있었습니다. 일부 복합 질문은 확인된 항목까지 통째로 보류되거나 시간이 초과됐습니다.
- **원문 검색으로 범위를 좁혀도 확인 작업은 남았습니다.** 모델 생성 없이 파일·페이지 후보와 발췌를 보여주는 방식을 로컬에서 시험했습니다. 브로셔 2종의 고정 질문 10개에서 맞는 파일과 페이지가 상위 3개에 들어온 경우는 일반 전체 키워드 검색 6개에서 원문 검색 10개로 늘었지만, 바로 보이는 발췌에 필요한 단서가 모두 담긴 경우는 6개였습니다. PDF 표와 줄바꿈이 깨지거나 문서 버전·언어를 구분하기 어려운 경우도 있었습니다.
- **실제 업무에서의 시간 절약은 입증하지 못했습니다.** 위 수치는 소규모 내부 실험 결과이며, 다른 문서에도 같은 성능을 보이거나 탐색기보다 원문을 빨리 찾는다는 뜻이 아닙니다. 이 한계를 고려해 현재 범위에서 개발을 마무리합니다.

## 이 저장소에서 실행할 수 있는 기능

- **문서 검색:** PDF·TXT·Markdown을 개별 또는 폴더 단위로 등록하고, 전체 등록 문서와 Wiki 또는 선택한 문서 하나에서 검색합니다.
- **근거와 원본:** 답변의 참고 근거에서 출처를 확인하고, 원본까지 보관된 문서는 다운로드할 수 있습니다.
- **조건 보존:** 날짜·금액·단위 등 일부 항목을 원문과 대조합니다. 지원하는 질문에서는 배터리 목표와 보장 여부를 구분하고 제품별 기능을 원문 그대로 보여줍니다. 확인하지 못한 항목은 나눠 표시하지만, 모든 답변의 정확성을 보장하지는 않습니다.

**현재 범위: 단일 PC에서 사용하는 문서 검색 MVP.** 공유폴더 자동 동기화, 직원별 접근 권한, 스캔 PDF OCR은 아직 지원하지 않습니다.

로컬에서 추가로 시험한 **원문 찾기 버튼**, **하위 폴더 일괄 등록**, **Windows 더블클릭 실행**은 이 브랜치의 배포 기능에 포함되지 않습니다.

## 빠른 시작

### 1. Ollama 모델 준비

Ollama를 설치하고 실행한 뒤, 저장소 폴더에서 기본 모델을 내려받습니다.

```powershell
& "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" pull qwen3:1.7b
```

### 2. Python 3.12 환경 준비

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. FastAPI 실행

```powershell
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

- 채팅 화면: http://127.0.0.1:8000
- REST API 문서: http://127.0.0.1:8000/docs
- Ollama API: http://127.0.0.1:11434

서버는 기본적으로 자기 PC에서만 접근 가능한 `127.0.0.1`에 바인딩합니다.

## 첫 테스트

화면에서 [예제 문서](samples/sample-policy.txt)를 추가하고 **대상 문서**로 선택한 뒤 질문합니다.

> 샘플 청년 AI 개발 지원금은 얼마이고 신청 마감일은 언제야?

예제 문서의 **월 10만 원**, **2026년 9월 30일**과 참고 근거가 표시되는지 확인하세요.

## 폴더 일괄 등록

PDF는 파일당 최대 100 MiB·100페이지(추출 텍스트 200만 자), TXT/Markdown은
최대 5 MiB입니다. 새로 등록한 문서는 답변의 참고 근거에서 원본을 다운로드할 수
있습니다. 이전에 추출문만 등록한 파일은 원본을 다시 등록해야 합니다.

지정한 폴더의 문서를 묶어 등록하려면 명령줄에서 후보를 먼저 확인한 뒤
`--apply`를 붙이세요.

```powershell
.\.venv\Scripts\python.exe import_documents.py "D:\시험성적서"
.\.venv\Scripts\python.exe import_documents.py "D:\시험성적서" --apply
```

이 브랜치에서는 지정한 폴더 바로 아래 있는 지원 파일만 등록합니다.
등록은 복사본을 만드는 일회성 작업으로,
수정·삭제를 자동 반영하지 않으며 수정본을 재등록하면 두 버전이 검색될 수 있습니다.
서버가 켜져 있으면 재색인 후 새로고침합니다. 원본은 로컬 `.privai-originals/`에
보관됩니다. 사용자별 파일 권한이 없으므로 서버를 외부에 노출하지 마세요.

## 프레임워크 비교 실행

아래 명령을 실행하기 전 가상 환경을 활성화하세요.

```powershell
.\.venv\Scripts\Activate.ps1

# Flask — http://127.0.0.1:5000
python flask_app.py

# Streamlit — http://127.0.0.1:8501
streamlit run streamlit_app.py
```

세 앱은 같은 Wiki 검색·출처·검증 코어를 사용합니다. FastAPI는 제품 백엔드,
Streamlit은 빠른 실험 UI, Flask는 웹 프레임워크 비교군으로 사용합니다.

Flask와 Streamlit에서도 `Wiki 근거 사용`을 켜고 위의 지원금 질문을 입력하면
FastAPI와 동일한 로컬 문서를 근거로 답합니다. 서버를 실행하기 전에 Ollama가
실행 중인지 확인해야 합니다.

## 테스트와 벤치마크

```powershell
python -m pytest -q

# 두 모델에서 첫 문항만 빠르게 실행
python benchmark.py --max-cases 1

# 두 모델·5문항 전체 평가
python benchmark.py

# 1.7B·4B·양자화 7B 전체 비교
python benchmark.py --models qwen3:1.7b qwen3:4b-instruct qwen2.5:7b-instruct

# LLM 호출 없이 BM25 검색 정확도만 빠르게 평가
python rag_evaluation.py --retrieval-only

# 1.7B의 전체 RAG 답변 평가
python rag_evaluation.py --models qwen3:1.7b

# 실패 문항만 빠르게 재평가
python rag_evaluation.py --models qwen3:1.7b --case-ids verification_states upload_flow
```

벤치마크 결과는 로컬 `benchmark-results/`에 JSON·CSV·Markdown으로 생성되며 Git에는 포함되지 않습니다.

[부분 답변 화면](docs/PARTIAL-ANSWER-UI-20261022.md)은 확인한 원문과 근거 부족·충돌 항목을 나누고 ‘질문 전체 미해결’을 명시합니다. 출처·검사 범위·전체 응답은 펼쳐볼 수 있으며, 일반 생성이나 수치 검사를 전체 의미 검증으로 표시하지 않습니다.

[실제 전체 흐름 검증](docs/LIVE-FLOW-VERIFICATION-20261022.md)에서 사용자가 실행한 FastAPI·USB 1.7B·브라우저를 연결해 부분 답변, 일반 생성, TXT 업로드 후 질문·출처 표시를 확인했습니다. 테스트 문서는 검색 대상에서 정리하고 기존 색인 상태를 복원했습니다.

[4B·7B 블라인드 선택 비교](docs/BLIND-MODEL-CHOICE-20261016.md)는 새 12문항의 같은 입력으로 모델 답변을 직접 생성하고 A/B 검토표와 모델·시간 공개 파일을 분리합니다. 사람 품질 판정 전에는 자동으로 모델을 추천하거나 삭제하지 않습니다.

[새 질문 품질 평가 12문항](docs/FRESH-QUALITY-20261016.md)을 실행 전 고정하고 오프라인 첫 평가 및 보류 3문항의 실제 1.7B 생성을 완료했습니다. Wiki 검색과 통제 근거는 별도 집계하며, 자동 통과 6개·불일치 6개는 의미 정확도 점수가 아닙니다. 확인된 역할까지 누락하는 부분 답변 문제와 의역 검사 한계를 기록했고 운영 코드·Wiki는 변경하지 않았습니다.

이후 [부분 답변 개선](docs/PARTIAL-ANSWER-FOLLOWUP-20261016.md)으로 q03/q04/q09/q10에서 확인된 역할은 출처와 함께 보존하고 부족한 항목만 보류하도록 제한 문법을 보완했습니다. 네 문항은 모델 호출 없이 부분 답변을 반환하며, 최초 평가와 구분한 개발 회귀입니다. Wiki·기존 평가 기준은 변경하지 않았습니다.

역할 표현·대상 수와 독립적인 메모리 보호와 수치 검사 상태 구분은 [공통 메모리 보호](docs/COMMON-MEMORY-GUARD.md)를 참고하세요.
역할의 표·일반 목록 대조와 메모리 도구명 열·KiB 처리는 [역할 충돌·메모리 표 형식 개선](docs/ROLE-CONFLICT-MEMORY-COLUMNS.md)을 참고하세요.
RSS·RAM 및 ‘역할 및 메모리’, ‘맡는 일’ 질문의 부분 답변 연결과 최신 회귀 결과는 [추가 경계 평가](docs/ROLE-MEMORY-FOLLOWUP-20261007.md)를 참고하세요.
최대·평균·최소 메모리의 요구·출처 구분과 일반 측정값 대체 금지는 [메모리 측정 조건 개선](docs/MEMORY-STATISTICS-20261007.md)을 참고하세요.
웹 서버·Ollama 서비스·모델 실행 프로세스를 분리할 실측 기준은 [메모리 측정 프로토콜](docs/MEMORY-MEASUREMENT-PROTOCOL.md)을 참고하세요. [1.7B 첫 실측 기록](docs/MEMORY-MEASUREMENT-20261008.md)은 5회 완료 결과와 표본 지연 한계를 담고 있습니다.
해당 기준의 [분리 수집 도구 사용법과 제한](docs/MEMORY-COLLECTOR.md): 기본 사전 확인은 생성하지 않으며, 실제 측정은 명시적인 실행 옵션이 필요합니다. 절대 목표 시각 스케줄러 구현·가상 검증·실제 1.7B 재측정을 완료했습니다. 이번 실행에서 평균 표본 간격은 161.22ms에서 101.69ms로 줄었지만 목표 누락 4회가 있어 100ms 보장은 아닙니다.
모델 선택은 `--model qwen3:4b-instruct` 또는 `--model qwen2.5:7b-instruct`로 지원합니다. [4B 기록](docs/MEMORY-MEASUREMENT-4B-20261008.md)과 [7B·세 모델 요약](docs/MEMORY-MEASUREMENT-7B-20261008.md)을 완료했습니다. 7B는 목표 누락 222회·최대 간격 약 1.07초가 있어 정밀 순간 피크 비교를 보류합니다. 다른 활성 모델을 자동 종료하거나 모델을 다운로드하지 않습니다.
[수집 지연 진단](docs/MEMORY-SAMPLING-DIAGNOSIS-20261008.md): 가장 긴 7B 공백의 87.43%가 스냅샷 내부 경과 시간입니다. 반복 프로세스 조회는 확인했지만 개별 함수 비용과 CPU 경쟁 원인은 아직 분리 계측하지 않았습니다.
[선택적 단계별 계측](docs/MEMORY-PROFILING.md)을 `--profile-timings`로 지원합니다. 기본 OFF이며 [실제 OFF/ON 분석](docs/MEMORY-PROFILING-RESULT-20261008.md)을 완료했습니다. ON에서 스냅샷 경과의 98.85%가 범위 검사에 집중됐지만, 특정 대기 원인과 순수 계측 비용은 아직 미확정입니다. 기존 안전 검사는 유지합니다.

[범위 검사 중복 조회 개선](docs/MEMORY-PARENT-SNAPSHOT.md)은 Windows의 새 부모 PID 표를 매 검사 한 번만 읽어 세 범위에 공유합니다. 안전 검사 빈도는 유지하며, [실제 7B 전후 결과](docs/MEMORY-PARENT-SNAPSHOT-RESULT-20261008.md)는 평균 간격 194.65→122.63ms·누락 목표 305→110회입니다. 모든 회차의 지연 경고는 남아 정밀 피크 보장은 보류합니다.

[개선 후 ON 계측](docs/MEMORY-PARENT-PROFILING-RESULT-20261008.md)도 5회 완료했습니다. 범위 검사 평균 54.57ms·스냅샷 경과의 90.33%이며 추가 대기 지연도 남습니다. 출력 길이·외부 부하 차이로 순수 계측 비용은 확정하지 않습니다.

이후 [v2 내부 단계 계측](docs/MEMORY-PROFILING.md)을 추가했습니다. ON일 때만 부모 표 취득·트리 구성·PID 재확인·호스트 검증 등을 별도 기록하며 전체 membership 시간과 중복 합산하지 않습니다. [실제 v2 결과](docs/MEMORY-MEMBERSHIP-PROFILING-RESULT-20261008.md)는 부모 표 취득이 membership 경과의 88.15%였으며, 평균 간격 305.91ms·목표 누락 470회로 정밀 피크 보장은 계속 보류합니다.

v3는 부모 표 취득 안의 준비·생성·열거·종료를 ON에서만 분리합니다. [실제 v3 결과 및 분석 종료](docs/MEMORY-NATIVE-PROFILING-RESULT-20261008.md): 부모 표 취득 경과의 생성 45.20%·열거 52.63%가 주된 위치였으나 안전한 후속 수정 근거는 부족합니다. 합의한 기준에 따라 추가 계측 없이 이번 분석을 마쳤으며, 100ms와 정밀 순간 피크 보장은 계속 보류합니다.

[업무·메모리 요구 개선](docs/ROLE-MEMORY-GUARDS.md): 일반 역할 목록을 제한적으로 읽고 대상별 메모리 측정 행을 추적한다. 전체 RAM이나 모델 파일 크기로 메모리 사용량을 대신하지 않는다.

[복합 질문 별도 첫 평가](docs/COMPOUND-HOLDOUT.md): Wiki 6문항과 통제 근거 6문항을 분리해 확인했다. 모델 없는 11문항은 항목 검사를 통과했고, 의역 질문 1개는 실제 생성 후 차단되어 답변 요구가 미충족이었다.

[항목별 추가 검색과 부분 답변](docs/REQUIREMENT-RETRIEVAL.md): 제한된 역할·속도·이유 질문에서 필요한 근거를 추가 검색하고, 확인한 원문과 미확인 항목을 분리한다.

[복합 질문 근거 확인](docs/COMPOUND-QUESTION-GUARDS.md): 도구 역할 비교의 요청 항목을 제한적으로 확인하고, 알려진 검증 실패 답변은 JSON·스트리밍 본문에서 안전한 안내로 바꾼다.

[출처 선택 개선](docs/CITATION-SELECTION.md): 모델은 답변과 근거 번호를 구조화해서 반환하고 서버가 정확한 출처로 연결한다. 문장 의미의 정확도와는 별개다.

[제한적 원문 추출](docs/SOURCE-TEXT-EXTRACTION.md): 명확한 역할·상태 문구 목록을 모델 호출 없이 원문에서 복사한다.

[역할 비교표 추출](docs/ROLE-COMPARISON-EXTRACTION.md): 범위가 명확한 역할·차이 질문은 검색된 비교표의 역할·API 문서 셀을 직접 복사한다. 일반적인 성능·기능 한계나 선택 이유는 이 경로로 답하지 않는다.

[역할·필수 문구 검증 보강](docs/TEXT-CONTRACT-VALIDATION.md): 기존 축약 실험 답변의 역할 교환과 문구 누락을 재검사했다. 제한 규칙이며 전체 문장 의미 검증은 아니다.

## 실험 결과 요약

초기 실험 환경은 Windows 11 Pro, Intel Core i3-7100, RAM 16GB(초기 8GB),
Intel HD Graphics 630, Python 3.12.10의 CPU 중심 Ollama 구성이었습니다.
기본 모델은 1.7B이며, 4B·양자화 7B 선택 모드도 비교했습니다.

- 검색: [BM25·의미·하이브리드 비교](docs/SEARCH-EXPERIMENT.md), [실패 분석](docs/SEARCH-FAILURE-ANALYSIS.md), [답변 원문 대조](docs/AI-ANSWER-REVIEW.md)
- 모델: [1.7B·4B·양자화 7B 비교](docs/THREE-MODEL-COMPARISON.md), [근거 길이 실험](docs/CONTEXT-LENGTH-EXPERIMENT.md)
- 문서 답변: [대상 문서 선택](docs/DOCUMENT-SCOPE-20261022.md), [선택 문서 검색 회복](docs/SUBMISSION-RETRIEVAL-RECOVERY-20261022.md), [제출 안내 처리](docs/SUBMISSION-COMPLETENESS-20261022.md), [PDF 추출·수치 검증](docs/PDF-GROUNDING-FOLLOWUP-20261022.md), [프로젝트 문서 질문 점검](docs/PROJECT-FACTS-FOLLOWUP-20261022.md)

13문항 BM25 최초 기준선은 Top-1 53.8%, Top-3 76.9%였으며 검색 개선 후
Top-1 100%, Top-3 100%를 기록했다. 검색 방식 변경은 이 고정 문항에서 정확도와
지연시간이 함께 개선될 때 채택한다.

1.7B 전체 RAG 평균 답변 점수는 최초 89.4점에서 최종 **99.4점**으로 개선됐고,
평균 응답시간은 20.293초다. 4B 전체 평가는 평균 답변 점수 97.4점, 평균 응답시간
48.627초였다. 답변 간결화·고유 표기 보존·출처 정규화 개선 후 실패 문항 2건은
모두 100점을 기록했다.

| 모델 | 평균 시간 | 평균 생성속도 | 현재 역할 |
|---|---:|---:|---|
| qwen3:1.7b | 7.959초 | 13.99 token/s | 현재 기본 데모·빠른 RAG |
| qwen3:4b-instruct | 16.034초 | 6.80 token/s | 균형 모드 후보 |
| qwen2.5:7b-instruct Q4_K_M | 28.539초 | 3.80 token/s | 정밀 모드 후보 |

16GB 환경의 5문항 자동점수는 각각 80.0, 83.3, 90.0이었습니다. 자동점수는
형식과 핵심어 점수이며 사실성 점수가 아닙니다. 7B는 16GB에서 안정적으로 실행됐지만
4B보다 느리고 사람 검토 사실성이 뚜렷하게 우수하지 않아 기본 모델로 채택하지 않았습니다.

주의: 현재 Ollama의 `qwen3:4b` 태그는 `qwen3:4b-thinking`과 같은 모델을
가리키므로 짧은 일반 답변 벤치마크에는 `qwen3:4b-instruct`를 사용한다.

초기 8GB 한계 시험에서는 7B 첫 문항이 117.257초였지만, 16GB 증설 후 전체
5문항을 평균 28.539초로 완료했습니다. 콜드 런은 43.984초, 웜 런은 19.415초로
모델 적재 상태가 전체 대기시간에 큰 영향을 줍니다.

## 프로젝트 구조

```text
local-llm-web-lab/
├─ app.py                       # FastAPI 주력 서버
├─ privAI.html                  # 로컬 채팅 UI
├─ flask_app.py                 # Flask 비교 구현
├─ streamlit_app.py             # Streamlit 비교 구현
├─ benchmark.py                 # 모델 평가 실행기
├─ evaluation.py                # 자동 평가 규칙
├─ evaluation_cases.json        # 공통 평가 문항
├─ core/
│  ├─ ollama_client.py          # Ollama REST 클라이언트
│  ├─ knowledge_base.py         # Markdown BM25 색인
│  ├─ grounding.py              # 표·주장 검증 하니스
│  ├─ rag_service.py            # 세 프레임워크 공통 RAG 흐름
│  ├─ document_ingest.py        # MD·TXT·PDF 변환
│  ├─ schemas.py                # API 입력 스키마
│  └─ config.py                 # 저사양 기본 설정
├─ docs/                        # GitHub용 공식 문서
├─ wiki/                        # Obsidian 연구일지
├─ samples/                     # 공개 가능한 가상 문서
├─ presentations/               # 세미나 발표자료
└─ tests/                       # 자동 테스트
```

## 문서 안내

| 문서 | 내용 |
|---|---|
| [프로젝트 개요](docs/PROJECT-OVERVIEW.md) | 목표, 범위, 현재 상태 |
| [프로젝트 상태](docs/PROJECT-STATUS.md) | 완료 기능, 기술 부채, 공개 준비 상태 |
| [아키텍처](docs/ARCHITECTURE.md) | 구성요소와 데이터 흐름 |
| [Windows 설치](docs/SETUP-WINDOWS.md) | Windows 설치·실행 절차 |
| [REST API](docs/API.md) | REST API 명세와 예제 |
| [실험 결과](docs/EXPERIMENT-RESULTS.md) | 모델·프레임워크 실험 결과 |
| [보안과 개인정보](docs/SECURITY-AND-PRIVACY.md) | 개인정보 보호와 공개 점검표 |
| [문제 해결](docs/TROUBLESHOOTING.md) | 자주 발생하는 오류 해결 |
| [기술 의사결정](docs/DECISIONS.md) | 주요 기술 선택과 이유 |
| [문서 유지 규칙](docs/DOCUMENTATION-MAINTENANCE.md) | 살아 있는 문서 갱신 규칙 |
| [로드맵](ROADMAP.md) | 다음 버전 계획 |
| [변경 이력](CHANGELOG.md) | 버전별 변경 이력 |

## 개인정보 보호

- 업로드 파일은 외부 LLM API로 보내지 않습니다.
- 변환된 문서는 `wiki/Uploads/`에, 새로 보관하는 원본은 `.privai-originals/`에 저장됩니다.
- 업로드 문서와 원본, `.env`, 가상환경, 벤치마크 원본은 Git에서 제외됩니다.
- GitHub에는 `samples/`의 가상 데이터만 올리는 것을 원칙으로 합니다.
- 스캔 PDF OCR, 악성 PDF 격리와 다중 사용자 권한 제어는 아직 구현되지 않았습니다.

자세한 공개 전 점검사항은 `docs/SECURITY-AND-PRIVACY.md`를 확인하세요.

## 현재 한계

- BM25는 단어가 전혀 다른 동의어 검색에 약합니다.
- 일반 서술문의 의미적 사실성은 완전 자동 검증하지 못합니다.
- 스캔 이미지 PDF는 OCR 없이는 처리할 수 없습니다.
- CPU 환경에서는 1.7B 모델도 긴 답변이 느릴 수 있습니다.
- 인증·다중 사용자·외부 배포 기능은 범위 밖입니다.

## 라이선스

라이선스는 아직 선택하지 않았습니다. GitHub 공개 전에 사용·수정·배포 조건을 결정해 `LICENSE` 파일을 추가해야 합니다.
