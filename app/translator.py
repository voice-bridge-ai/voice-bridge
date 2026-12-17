"""Gemini Live Translate session wrapper (lowest-latency provider)."""

import asyncio
import logging
import os
import re
import time
from typing import Awaitable, Callable

import httpx
import numpy as np
from google import genai
from google.genai import types

from app import events as ev
from app.ai_limits import AILimiter, ai_limiter, parse_retry_after
from app.languages import DEFAULT_VOICE, LANGUAGE_NAMES, normalize_voice_name

logger = logging.getLogger(__name__)

MODEL_ID = os.getenv("GEMINI_TRANSLATE_MODEL", "gemini-4-live-translate").strip() or "gemini-4-live-translate"

# Continuous translation rarely signals "turn complete", so we cut bubbles ourselves:
TURN_IDLE_SECONDS = float(os.getenv("GEMINI_TURN_IDLE_SECONDS", "1.05"))  # quiet gap that ends a bubble
TURN_MAX_CHARS = int(os.getenv("GEMINI_TURN_MAX_CHARS", "140"))            # force a new bubble in long run-ons
MIN_OUTPUT_AUDIO_RMS = float(os.getenv("GEMINI_MIN_OUTPUT_RMS", "18"))     # Gemini continuously emits rms=0 filler PCM when idle
_SENT_END_RE = re.compile(r"[.!?۔؟。！？]\s*$")


def _pcm_rms(data: bytes) -> float:
    """Computes int16 mono PCM RMS. Short synthetic frames (<64 B) pass if non-zero."""
    if not data:
        return 0.0
    if len(data) < 64:
        return 100.0 if any(data) else 0.0
    usable = data[: (len(data) // 2) * 2]
    if not usable:
        return 0.0
    samples = np.frombuffer(usable, dtype=np.int16).astype(np.float32)
    return float(np.sqrt(np.mean(samples * samples)))

KEEPALIVE_SECONDS = float(os.getenv("GEMINI_KEEPALIVE_SECONDS", "15"))   # silent frame cadence while nothing is sent (must stay well below 120s)
MAX_QUEUE_CHUNKS = int(os.getenv("GEMINI_MAX_QUEUE_CHUNKS", "160"))      # ~8s of 50 ms chunks; older audio is stale
MAX_RECONNECTS = int(os.getenv("GEMINI_MAX_RECONNECTS", "6"))            # consecutive short-lived sessions before giving up
RECONNECT_BASE_DELAY = float(os.getenv("GEMINI_RECONNECT_BASE_DELAY", "0.4"))
RECONNECT_MAX_DELAY = float(os.getenv("GEMINI_RECONNECT_MAX_DELAY", "4"))
SILENCE_CHUNK = bytes(3200)  # 100 ms of 16 kHz 16-bit mono silence

# Gemini writes what it hears in the script it detects (Devanagari for Hindi, Arabic script for Urdu).
# Show it as Roman letters ("Hinglish") instead, which is how people actually read and type it.
ROMAN_ORIGINAL = os.getenv("ROMAN_ORIGINAL", "1").strip().lower() not in {"0", "false", "no", "off"}
_NON_LATIN = re.compile(r"[\u0900-\u097F\u0600-\u06FF]")
_ROMAN_PROMPT = (
    "Rewrite the user's Hindi/Urdu transcript in Roman letters (Latin script), the way people write "
    "Hinglish / Roman Urdu in chat, for example 'aap ka bohat shukriya'. Keep English words exactly as "
    "they are. Do NOT translate, summarize, add or remove anything. Output only the rewritten text."
)


class TranslationSession:
    """Manages a single unidirectional Gemini Live Translate WebSocket session."""

    def __init__(
        self,
        api_key: str,
        target_language_code: str,
        on_audio: Callable[[bytes], Awaitable[None]],
        on_event: Callable[[dict], Awaitable[None]],
        on_interrupted: Callable[[], Awaitable[None]],
        on_error: Callable[[str], Awaitable[None]],
        username: str = "anonymous",
        limiter: AILimiter | None = None,
        voice_name: str = DEFAULT_VOICE,
        on_status: Callable[[str, str], Awaitable[None]] | None = None,
        on_fatal: Callable[[str], Awaitable[bool]] | None = None,
        source_language_code: str = "auto",
        **_ignored,
    ) -> None:
        self.api_key = api_key
        self.target_language_code = target_language_code
        self.source_language_code = (source_language_code or "auto").strip() or "auto"
        self.voice_name = normalize_voice_name(voice_name)
        self.username = username
        self._limiter = limiter or ai_limiter
        self._on_audio = on_audio
        self._on_event = on_event
        self._on_interrupted = on_interrupted
        self._on_error = on_error
        self._on_status = on_status
        self._on_fatal = on_fatal
        self._status = ""

        self._audio_queue: asyncio.Queue[bytes | None] = asyncio.Queue()
        self._task: asyncio.Task[None] | None = None
        self._running = False
        self._gate_until = 0.0
        self._streamed_bytes = 0
        self._reconnect_requested = False
        self._resumption_handle: str | None = None

        # Current phrase being tracked for the UI.
        self._utt: int | None = None
        self._stage = ev.LISTENING
        self._original = ""
        self._translated = ""
        self._turn_started = 0.0
        self._last_activity = time.monotonic()
        self._last_input_at = 0.0
        self._last_audible_at = 0.0
        self._roman = ""            # Roman-letter version of the current original (when available)
        self._roman_for = 0         # how many characters of self._original it covers
        self._roman_task: asyncio.Task[None] | None = None
        self._http: httpx.AsyncClient | None = None

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._run())

    async def send_audio(self, pcm_bytes: bytes) -> None:
        if not self._running:
            return
        # Real-time audio: when the link stalls, old audio is worthless, so drop the oldest
        # instead of letting latency pile up (like a VoIP jitter buffer overflow).
        q = self._audio_queue
        while q.qsize() >= MAX_QUEUE_CHUNKS:
            try:
                q.get_nowait()
            except asyncio.QueueEmpty:
                break
        q.put_nowait(pcm_bytes)

    def abort_phrase(self) -> None:
        """No-op: Gemini streams continuously; the floor is enforced by silencing held audio."""

    def update_config(
        self,
        target: str | None = None,
        source: str | None = None,
        cleanup: bool | None = None,
        voice: str | None = None,
    ) -> bool:
        """Gemini binds source/target language and voice at connect time: a change needs a restart."""
        if target is not None and target != self.target_language_code:
            return False
        if source is not None and ((source or "auto").strip() or "auto") != self.source_language_code:
            return False
        if voice is not None and normalize_voice_name(voice) != self.voice_name:
            return False
        return True

    def _build_system_instruction(self) -> str:
        tgt_name = LANGUAGE_NAMES.get(self.target_language_code, self.target_language_code)
        parts: list[str] = []
        if self.source_language_code and self.source_language_code != "auto":
            src_name = LANGUAGE_NAMES.get(self.source_language_code, self.source_language_code)
            if self.source_language_code == "ur":
                parts.append(
                    f"The speaker is speaking Urdu (not Hindi). Transcribe the input audio as Urdu and translate naturally into {tgt_name}."
                )
            else:
                parts.append(
                    f"The speaker is speaking {src_name}. Understand accurately and translate naturally into {tgt_name}."
                )
        else:
            parts.append(f"Translate the speaker's speech accurately and naturally into {tgt_name}.")
        if self.target_language_code == "ur":
            parts.append("Translate into natural conversational Pakistani Urdu.")
        return " ".join(parts)

    async def close(self) -> None:
        if not self._running:
            return
        self._running = False
        self._audio_queue.put_nowait(None)
        task = self._task
        self._task = None
        if task and task is not asyncio.current_task():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        if self._http:
            await self._http.aclose()
            self._http = None

    async def _emit(self, stage: str) -> None:
        if self._utt is None:
            return
        self._stage = stage
        extra: dict = {}
        if self.source_language_code and self.source_language_code != "auto":
            extra["source_lang"] = self.source_language_code
        waiting_roman = (
            ROMAN_ORIGINAL
            and not self._roman
            and stage != ev.DONE
            and os.getenv("GROQ_API_KEY", "").strip()
            and self._limiter.circuit.is_available("groq_llm")
            and _NON_LATIN.search(self._original)
            and (time.monotonic() - self._turn_started) < 2.0
        )
        if ROMAN_ORIGINAL and self._roman:
            shown = self._roman
        elif waiting_roman:
            shown = ""   # wait briefly for Roman letters instead of flashing raw script
        else:
            shown = self._original
        if shown:
            extra["original"] = shown
        if self._translated:
            extra["translated"] = self._translated
        if stage == ev.PLAYING:
            extra["latency_ms"] = int((time.monotonic() - self._turn_started) * 1000)
        try:
            await self._on_event(
                {"utt": self._utt, "stage": stage, "target_lang": self.target_language_code, **extra}
            )
        except Exception:
            logger.debug("event delivery failed", exc_info=True)

    async def _notify_limited(self, message: str) -> None:
        if self._running and self._limiter.should_notify(self.username):
            await self._on_error(message)

    async def _begin_turn(self) -> bool:
        if self._utt is not None:
            return True
        if time.monotonic() < self._gate_until:
            return False
        dec = await self._limiter.acquire_turn(self.username)
        if not dec.allowed:
            self._gate_until = time.monotonic() + dec.retry_after
            await self._set_status("limited", "Translation paused briefly")
            await self._notify_limited(dec.reason)
            return False
        await self._set_status("ready")
        self._utt = ev.next_utt_id()
        self._original = ""
        self._translated = ""
        self._roman, self._roman_for = "", 0
        self._turn_started = time.monotonic()
        await self._emit(ev.LISTENING)
        return True

    async def _end_turn(self, stage: str) -> None:
        if self._utt is None:
            return
        if not (self._original or self._translated) and stage == ev.DONE:
            stage = ev.DROPPED
        if stage == ev.DONE and self._roman_for < len(self._original):
            try:
                await asyncio.wait_for(self._roman_once(), 1.5)   # make sure the final text is converted
            except Exception:
                pass
        await self._emit(stage)
        self._utt = None

    async def flush_turn(self, min_idle_seconds: float = 0.5) -> None:
        """Closes an open bubble cleanly when the other speaker takes a turn."""
        if self._utt is None:
            return
        if time.monotonic() - self._last_activity >= min_idle_seconds:
            await self._end_turn(ev.DONE)

    # ---- Roman-letter ("Hinglish") display of the original --------------------------------

    def _schedule_roman(self) -> None:
        if not ROMAN_ORIGINAL or not os.getenv("GROQ_API_KEY", "").strip():
            return
        if self._roman_task is None or self._roman_task.done():
            self._roman_task = asyncio.create_task(self._roman_worker())

    async def _roman_worker(self) -> None:
        while self._running and self._utt is not None and self._roman_for < len(self._original):
            if not await self._roman_once():
                return
            await asyncio.sleep(0.25)

    async def _roman_once(self) -> bool:
        utt, raw = self._utt, self._original
        if not raw or not _NON_LATIN.search(raw):
            self._roman, self._roman_for = raw, len(raw)
            return True
        if not self._limiter.circuit.is_available("groq_llm"):
            return False
        try:
            if self._http is None or self._http.is_closed:
                self._http = httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=3.0))
            r = await self._http.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {os.getenv('GROQ_API_KEY', '').strip()}"},
                json={
                    "model": os.getenv("GROQ_TRANSLATE_MODEL", "qwen/qwen3.8-27b"),
                    "temperature": 0,
                    "reasoning_effort": "none",
                    "messages": [{"role": "system", "content": _ROMAN_PROMPT}, {"role": "user", "content": raw}],
                },
            )
            if r.status_code == 429:
                self._limiter.circuit.mark_rate_limited("groq_llm", parse_retry_after(r.headers.get("retry-after")))
                return False
            r.raise_for_status()
            text = r.json()["choices"][0]["message"]["content"].strip()
        except Exception:
            logger.debug("roman conversion failed", exc_info=True)
            return False
        if text and self._utt == utt:
            self._roman, self._roman_for = text, len(raw)
            await self._emit(self._stage)
        return True

    async def _set_status(self, state: str, detail: str = "") -> None:
        """Tells the owner (and so the user's screen) what the translator is doing."""
        if state == self._status:
            return
        self._status = state
        if self._on_status is not None and self._running:
            try:
                await self._on_status(state, detail)
            except Exception:
                logger.debug("status delivery failed", exc_info=True)

    async def _escalate(self, reason: str) -> bool:
        """Asks the owner to hand this speaker to a backup translator. True when it took over."""
        if self._on_fatal is None or not self._running:
            return False
        try:
            return bool(await self._on_fatal(reason))
        except Exception:
            logger.exception("translator failover handler failed")
            return False

    async def _run(self) -> None:
        """Supervises the upstream Live session. Any end or failure (dropped socket, GoAway,
        idle close, transient error) reconnects with backoff, so a call never silently ends
        up without translation."""
        attempts = 0
        while self._running:
            if not self._limiter.circuit.is_available("gemini"):
                rem = int(self._limiter.circuit.cooldown_remaining("gemini")) + 1
                await self._set_status("limited", f"Busy, retrying in {rem}s")
                if await self._escalate("cooldown"):
                    return
                await self._notify_limited(f"Translator is cooling down after a rate limit. Retrying in {rem}s.")
                await asyncio.sleep(min(float(rem), 5.0))
                continue

            self._reconnect_requested = False
            connected_at = time.monotonic()
            await self._set_status("reconnecting" if attempts else "connecting")
            client = genai.Client(api_key=self.api_key, http_options={"api_version": "v1beta"})
            speech_config = None
            if self.voice_name and self.voice_name.lower() != "auto":
                speech_config = types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=self.voice_name)
                    )
                )
            in_cfg = (
                types.AudioTranscriptionConfig(language_codes=[self.source_language_code])
                if self.source_language_code and self.source_language_code != "auto"
                else types.AudioTranscriptionConfig()
            )
            config = types.LiveConnectConfig(
                response_modalities=[types.Modality.AUDIO],
                translation_config=types.TranslationConfig(
                    target_language_code=self.target_language_code,
                    echo_target_language=True,
                ),
                speech_config=speech_config,
                system_instruction=self._build_system_instruction(),
                input_audio_transcription=in_cfg,
                output_audio_transcription=types.AudioTranscriptionConfig(),
                realtime_input_config=types.RealtimeInputConfig(
                    automatic_activity_detection=types.AutomaticActivityDetection(
                        start_of_speech_sensitivity=types.StartSensitivity.START_SENSITIVITY_HIGH,
                        end_of_speech_sensitivity=types.EndSensitivity.END_SENSITIVITY_HIGH,
                        prefix_padding_ms=80,
                        silence_duration_ms=350,
                    )
                ),
                session_resumption=types.SessionResumptionConfig(handle=self._resumption_handle),
            )

            try:
                async with client.aio.live.connect(model=MODEL_ID, config=config) as session:
                    await self._set_status("ready")
                    # Prime the stream immediately so opening words aren't lost waiting for initial VAD warmup.
                    await session.send_realtime_input(
                        audio=types.Blob(data=SILENCE_CHUNK, mime_type="audio/pcm;rate=16000")
                    )
                    sender = asyncio.create_task(self._send_loop(session))
                    receiver = asyncio.create_task(self._receive_loop(session))
                    idler = asyncio.create_task(self._idle_watch())
                    done, pending = await asyncio.wait({sender, receiver, idler}, return_when=asyncio.FIRST_COMPLETED)
                    for task in pending:
                        task.cancel()
                    for task in done:
                        exc = task.exception()
                        if exc and not isinstance(exc, asyncio.CancelledError):
                            raise exc
                await self._end_turn(ev.DONE)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception("Gemini Live Translate session error")
                if self._resumption_handle and (time.monotonic() - connected_at) < 3.0:
                    self._resumption_handle = None
                await self._end_turn(ev.DONE)
                msg = str(exc)
                low = msg.lower()
                if "429" in msg or "resource_exhausted" in low or "quota" in low:
                    self._limiter.circuit.mark_rate_limited("gemini")
                    await self._set_status("limited", "Translator is busy")
                    if await self._escalate("quota"):
                        return
                    await self._notify_limited("Translator quota reached. Retrying shortly.")
                    continue  # the loop top waits out the cooldown

            if not self._running:
                return
            if self._reconnect_requested or time.monotonic() - connected_at > 10.0:
                attempts = 0
            else:
                attempts += 1
            if attempts > MAX_RECONNECTS:
                await self._set_status("error", "Translation unavailable")
                if await self._escalate("unstable"):
                    return
                if self._running:
                    await self._on_error("Translation keeps disconnecting. Check your connection and try again.")
                return
            if not self._reconnect_requested:
                await asyncio.sleep(min(RECONNECT_MAX_DELAY, RECONNECT_BASE_DELAY * 2 ** max(0, attempts - 1)))
            logger.info("Gemini Live connection ended after %.1fs; reconnecting (attempt %d).",
                        time.monotonic() - connected_at, attempts)

    async def _idle_watch(self) -> None:
        """Closes the current bubble after a quiet gap, so continuous speech becomes readable sentences."""
        while self._running:
            await asyncio.sleep(0.3)
            if self._utt is not None and time.monotonic() - self._last_activity > TURN_IDLE_SECONDS:
                await self._end_turn(ev.DONE)

    async def _send_loop(self, session: genai.live.AsyncSession) -> None:
        while self._running:
            try:
                chunk = await asyncio.wait_for(self._audio_queue.get(), timeout=KEEPALIVE_SECONDS)
            except asyncio.TimeoutError:
                # Muted or quiet for a while: a tiny silent frame stops Gemini from closing the
                # session for client inactivity (it does after 120s), without costing quota.
                await session.send_realtime_input(
                    audio=types.Blob(data=SILENCE_CHUNK, mime_type="audio/pcm;rate=16000")
                )
                continue
            if chunk is None:
                break
            if time.monotonic() < self._gate_until:
                continue
            self._streamed_bytes += len(chunk)
            if self._streamed_bytes >= 160000:  # 5s at 16kHz 16-bit mono
                secs = self._streamed_bytes / 32000.0
                self._streamed_bytes = 0
                dec = await self._limiter.record_streamed_audio(self.username, secs)
                if not dec.allowed:
                    self._gate_until = time.monotonic() + dec.retry_after
                    await self._set_status("limited", "Daily translation time reached")
                    await self._notify_limited(dec.reason)
                    continue
            await session.send_realtime_input(
                audio=types.Blob(data=chunk, mime_type="audio/pcm;rate=16000")
            )

    async def _receive_loop(self, session: genai.live.AsyncSession) -> None:
        # Wrap receive() in while self._running because google-genai stops each iterator on turn completion.
        while self._running:
            got_any = False
            last_content = None
            async for response in session.receive():
                got_any = True
                if not self._running:
                    return
                resum = getattr(response, "session_resumption_update", None)
                if resum and getattr(resum, "resumable", False) and getattr(resum, "new_handle", None):
                    self._resumption_handle = resum.new_handle
                if getattr(response, "go_away", None):
                    logger.info("Gemini Live GoAway received; recycling session.")
                    self._reconnect_requested = True
                    await self._end_turn(ev.DONE)
                    return

                content = response.server_content
                if not content:
                    continue
                last_content = content
                now = time.monotonic()

                if content.input_transcription and content.input_transcription.text:
                    in_text = content.input_transcription.text
                    gap_after_sentence = (
                        self._utt is not None
                        and self._last_input_at > 0
                        and (now - self._last_input_at) >= TURN_IDLE_SECONDS
                        and bool(_SENT_END_RE.search(self._original.rstrip()))
                    )
                    if self._utt is not None and (len(self._original) >= TURN_MAX_CHARS or gap_after_sentence):
                        await self._end_turn(ev.DONE)
                    self._last_activity = now
                    self._last_input_at = now
                    if await self._begin_turn():
                        self._original += in_text
                        self._schedule_roman()
                        await self._emit(self._stage if self._stage == ev.PLAYING else ev.LISTENING)

                if content.model_turn and content.model_turn.parts:
                    for part in content.model_turn.parts:
                        if part.inline_data and part.inline_data.data:
                            chunk_data = part.inline_data.data
                            audible = _pcm_rms(chunk_data) >= MIN_OUTPUT_AUDIO_RMS
                            if audible:
                                self._last_audible_at = now
                                self._last_activity = now
                                if await self._begin_turn():
                                    if self._stage != ev.PLAYING:
                                        await self._emit(ev.PLAYING)
                                await self._on_audio(chunk_data)
                            elif self._utt is not None and (now - self._last_audible_at) <= 0.30:
                                # Keep at most one tiny post-word tail frame so speech doesn't clip hard;
                                # ignore Gemini's continuous rms=0 idle stream so turns close and play cleanly.
                                await self._on_audio(chunk_data)

                if content.output_transcription and content.output_transcription.text:
                    self._last_activity = now
                    if await self._begin_turn():
                        self._translated += content.output_transcription.text
                        await self._emit(self._stage if self._stage == ev.PLAYING else ev.TRANSLATING)

                if content.interrupted is True:
                    await self._on_interrupted()
                    await self._end_turn(ev.DONE)
                elif getattr(content, "turn_complete", False):
                    await self._end_turn(ev.DONE)

            if not got_any:
                return

            if last_content is not None and getattr(last_content, "turn_complete", False):
                await self._end_turn(ev.DONE)
