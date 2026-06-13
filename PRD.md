# PRD: 로컬 음성 대화 에이전트 제품 요구사항 정의서 (Product Requirements Document)

## 1. 사용자 경험 및 기능 요구사항 (Functional Requirements)
* **FR-1: 고정밀 음성 활동 감지 (Silero VAD)**
    * 사용자가 별도의 키 입력 없이 말을 시작하면, Windows 11 마이크 입력을 통해 딥러닝 기반으로 소음을 차단하고 실제 발화 영역만 감지(Voice Activity Detection)해야 함.
* **FR-2: Gemma 4 지능형 대화 스트리밍**
    * Ollama 내 Gemma 4 경량 모델의 출력을 완결된 문장 단위가 아닌, 토큰 스트리밍 단위로 즉시 받아와야 함.
* **FR-3: 동적 음성 인터럽트 (Interruption Handling)**
    * AI가 음성을 출력하는 도중이라도 사용자의 발화 시작이 VAD에 의해 감지되면, 현재 재생 중인 모든 오디오 출력을 즉각 중단(Mute)하고 오디오 큐를 초기화(Clear)해야 함.
* **FR-4: 세션 맥락 영속성 및 자동 압축 (Context Compaction)**
    * 대화 히스토리를 `session_history.json`에 실시간으로 플러시(Flush)하고, 컨텍스트 제한에 도달 시 하네스가 자동으로 요약본을 생성하여 세션을 압축 관리해야 함.

## 2. 비기능 요구사항 (Non-Functional Requirements)
* **NFR-1: 초저지연 첫 음성 출력 (TTFT < 1.2s)**
    * 사용자 발화가 끝난 시점부터 첫 TTS 오디오 청크가 출력되기 시작하는 시점까지의 지연 시간을 1.2초 이내로 단축해야 함.
* **NFR-2: 결정론적 예외 처리 및 복구**
    * Ollama 인스턴스 미구동, 오디오 장치 단선 등의 예외 발생 시 시스템이 충돌(Crash)하지 않고 정적 에러 안내 오디오를 송출한 후 대기 상태로 복구되어야 함.
* **NFR-3: Antigravity 2.0 및 Gemini Pro 호환성**
    * 모든 에이전트 로그는 Antigravity 2.0 표준 정형 JSON 포맷을 준수하며, 상위 오케스트레이션 검증을 위해 Gemini Pro 프롬프트 어시스턴트 구조와 매핑 가능해야 함.

## 3. 인수 조건 (Acceptance Criteria)
* [ ] Windows 11 환경에서 `pip install pyaudio` 및 `onnxruntime` 기반 Silero VAD가 오류 없이 로드될 것.
* [ ] Ollama API 호출 시 Gemma 4 스트리밍 데이터가 유실 없이 실시간 큐에 인입될 것.
* [ ] AI 스피킹 도중 가상 오디오 트리거를 주입했을 때, 50ms 이내로 스피커 출력이 하드웨어 레벨에서 중단될 것.
