# PLAN: Ollama Gemma 4 기반 음성 대화 에이전트 구축 프로젝트

## 1. 프로젝트 개요
* **목적:** Windows 11 환경에서 Ollama를 통해 구동되는 최신 Gemma 4 최저 사양 모델을 코어로 삼고, PyAudio 및 Silero VAD를 결합하여 지연 시간을 최소화한 '실시간 양방향 로컬 음성 대화 에이전트'를 개발한다.
* **개발 환경:** Windows 11, Antigravity 2.0 CLI / Desktop Command Center & Antigravity IDE (2026년 6월 최신 사양)
* **핵심 아키텍처:**
    * **Agent Skill:** PyAudio 기반 마이크 입력 및 스피커 출력, Silero VAD 기반 음성 활동 감지, Ollama 비동기 스트리밍 API 연동, Edge-TTS/Kokoro 기반 오디오 큐 파이프라인 스킬 모듈화.
    * **Harness Engineering (하네스 엔지니어링):** * *맥락 엔지니어링(Context):* Gemini Pro 백엔드 오케스트레이터 가이드를 통한 대화 상태 파일시스템 영속성 유지 및 주기적 세션 압축.
        * *구조적 제약(Architectural Constraints):* Thread-safe Queue 및 Event 기반 인터럽트 제어로 사용자 발화 시 즉각적인 TTS 출력 중단(Mute & Clear).
        * *엔트로피 관리(Entropy Management):* 로컬 모델의 텍스트 오버플로우 및 오류 패턴 감지 시 결정론적 자가 복구 루프 구동.

## 2. 마일스톤 및 로드맵
* **[Phase 1] 하네스 인프라 및 가상 오디오 샌드박스 구축 (1~2일)**
    * Windows 11 환경 내 PyAudio 및 Silero VAD 연동 환경 검증.
    * 가상 오디오 데이터를 주입하여 음성 인식 루프의 동작성을 검증하는 시뮬레이션 하네스 제작.
* **[Phase 2] Ollama Gemma 4 로컬 인터페이스 인프라 (1~2일)**
    * Gemma 4 경량 모델 구동 확인 및 Ollama 스트리밍 API 래퍼 개발.
* **[Phase 3] 실시간 음성 파이프라인 통합 및 인터럽트 제어 (2~3일)**
    * STT -> Gemma 4 -> TTS 연동 파이프라인 구축.
    * AI 발화 중 사용자 개입 시 즉각 응답을 차단하는 인터럽트 제어 장치 실현.
* **[Phase 4] /grill me 기반 자동 검수 및 프로덕션 배포 (1~2일)**
    * 각 단계별 완성도 자동 체크 및 최종 통합 테스트 통과 후 사용자 최종 승인 완료.

## 3. 리스크 및 완화 전략
* **파이썬 GIL로 인한 오디오 끊김 리스크:** 오디오 입력(VAD), LLM 스트리밍 처리, 오디오 출력(TTS)을 독립된 `threading.Thread`와 `queue.Queue` 구조로 격리하여 I/O 블로킹 최소화.
* **Windows 11 PyAudio 빌드 에러:** 전용 빌드 인프라를 마련하여 가상환경 내부 유효성 자동 린트 수행.
