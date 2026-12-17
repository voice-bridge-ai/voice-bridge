# voice-bridge Architecture Plan

Real-time bidirectional voice-to-voice translation for calls across desktop and mobile.

## Core Design

Users sign in (signed bearer token), keep a persistent WebSocket (`/ws`, first frame `{"type":"auth","token":...}`),
and call contacts. Each speaker's mic (16 kHz PCM, 50 ms chunks) feeds one translator whose target is the
*listener's* language; translated 24 kHz PCM is sent to the listener.

```
Mic A -> /ws -> translator(target = B.listen_lang) -> B speaker + phrase events to A and B
Mic B -> /ws -> translator(target = A.listen_lang) -> A speaker + phrase events to A and B
```

Providers: `gemini` (Gemini Live Translate, lowest latency) or `free` (adaptive VAD -> Whisper -> LLM/Google -> Edge TTS).

### Phrase events (`app/events.py`)
Every phrase has a unique `utt` id and emits `listening -> transcribing -> translating -> playing -> done`
(or `dropped`). Both participants get the same events (`who` = self/remote), so the UI shows one bubble per
phrase updated in place, plus a status banner stating who is speaking / what is being translated / what is playing.

### Latency design (free provider)
- Audio loop only does VAD; STT/translate/TTS run in per-phrase tasks (overlapping), output kept in speaking order.
- 250 ms pre-roll, adaptive noise floor, 350 ms end-of-phrase silence.
- Per-sentence TTS, playback starts at the first finished sentence.
- Same-language speaker/listener: raw audio relayed live (no STT/TTS).
- Settings changes are applied live without dropping in-flight phrases.

## Phases

### Phase 1: Cross-Platform Web Call App (Current)
FastAPI + WebSockets, vanilla JS PWA with AudioWorklet capture/playback, contacts, call history.

### Phase 2: Desktop Call Bridge (Windows)
Python audio bridge (`sounddevice` + VB-Cable) routing a virtual mic through the translation engine for
Discord/Meet/WhatsApp Desktop. Mobile OSes block call-audio interception, so mobile uses Phase 1.

## Limitations & Operational Notes
- Headphones are required during live calls to prevent speaker output from feeding back into the microphone.
- End-to-end translation introduces roughly 1 to 2 seconds of latency per phrase.
- HTTPS (or `localhost`) is required by browsers to grant microphone access (`navigator.mediaDevices.getUserMedia`).
