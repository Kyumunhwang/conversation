# TRD: 로컬 음성 대화 에이전트 기술 상세 설계서 (Technical Requirements Document)

## 1. 시스템 구조 및 데이터 파이프라인 (Architecture & Data Flow)
Windows 11 및 Antigravity 2.0 하네스 내부에서 구동되는 3-스레드 파이프라인 구조입니다.

```
+-----------------------------------------------------------------------------------------+
|                                Antigravity 2.0 Harness                                  |
|                                                                                         |
|  [Thread 1: Input & VAD] ----> (Audio Queue) ----> [Thread 2: Core Orchestrator]        |
|          |                                                    |                         |
|   PyAudio + Silero VAD                                 Ollama API (Gemma 4)             |
|          | (Interrupt Signal)                                 | (Token Stream)          |
|          v                                                    v                         |
|  [Thread 3: TTS Output] <--- (Output Queue) <----- [Sentence Tokenizer / TTS Engine]     |
|   PyAudio Player                                                                        |
+-----------------------------------------------------------------------------------------+
```

## 2. 컴포넌트 상세 명세

### A. 에이전트 스킬 레이어 (Agent Skills Layer)
1. **`AudioCaptureSkill`**
    * `PyAudio`를 사용하여 채널=1, 샘플레이트=16000Hz, 청크사이즈=512로 마이크 입력을 수집합니다.
    * 수집된 청크를 `Silero VAD` ONNX 모델에 공급하여 발화 상태(`is_speech`)를 반환합니다.
2. **`OllamaStreamSkill`**
    * `http://localhost:11434/api/generate` 엔드포인트와 비동기 HTTP 통신을 수행합니다.
    * 응답받은 스트리밍 토큰을 문장 부호(`.` , `?` , `!`) 기준으로 파싱하여 TTS 입력 큐로 즉시 바이패스합니다.

### B. 하네스 엔지니어링 기법 (Harness Engineering)
1. **맥락 엔지니어링 (Context Engineering)**
    * Gemini Pro 오케스트레이터 가이드에 따라 시스템 프롬프트를 주입하고, 대화 상태 전이를 결정론적 상태 머신(FSM)으로 제어합니다.
2. **구조적 제약 (Architectural Constraints)**
    * `threading.Event` 객체인 `interrupt_event`를 공유합니다. `AudioCaptureSkill`에서 AI 출력 도중 사용자 발화가 감지되면 즉시 `interrupt_event.set()`을 호출합니다.
    * TTS 출력 스레드는 각 청크를 재생하기 직전 `interrupt_event` 상태를 체크하여, 트리거 시 재생을 중단하고 큐를 `clear()` 한 뒤 이벤트를 재설정합니다.
3. **엔트로피 관리 (Entropy Management)**
    * Gemma 4 모델의 출력 문자열 엔트로피를 모니터링하여 무한 루프 문장이나 비정상 특수문자 도배 발생 시 상위 하네스 단에서 스트리밍을 강제 차단(Truncate)하고 세션을 보정합니다.

## 3. 인터페이스 명세
* **VAD Configuration:** `sample_rate: 16000`, `frame_size: 512`
* **Ollama Client Option:** `model: "gemma4"`, `stream: true`, `options: {"temperature": 0.4}`
