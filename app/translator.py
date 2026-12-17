"""Gemini Live Translate session wrapper (lowest-latency provider)."""

import asyncio
import logging
import os
import re
import time
from typing import Awaitable, Callable

import httpx
from google import genai
from google.genai import types

from app import events as ev
from app.ai_limits import AILimiter, ai_limiter, parse_retry_after
from app.languages import DEFAULT_VOICE, normalize_voice_name

logger = logging.getLogger(__name__)

MODEL_ID = os.getenv("GEMINI_TRANSLATE_MODEL", "gemini-4-live-translate").strip() or "gemini-4-live-translate"

# Continuous translation rarely signals "turn complete", so we cut bubbles ourselves:
TURN_IDLE_SECONDS = float(os.getenv("GEMINI_TURN_IDLE_SECONDS", "1.4"))   # quiet gap that ends a bubble
TURN_MAX_CHARS = int(os.getenv("GEMINI_TURN_MAX_CHARS", "150"))            # force a new bubble in long run-ons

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
        **_ignored,
    ) -> None:
        self.api_key = api_key
        self.target_language_code = target_language_code
        self.voice_name = normalize_voice_name(voice_name)
        self.username = username
        self._limiter = limiter or ai_limiter
        self._on_audio = on_audio
        self._on_event = on_event
        self._on_interrupted = on_interrupted
        self._on_error = on_error

        self._audio_queue: asyncio.Queue[bytes | None] = asyncio.Queue()
        self._task: asyncio.Task[None] | None = None
        self._running = False
        self._gate_until = 0.0
        self._streamed_bytes = 0
        self._reconnect_requested = False

        # Current phrase being tracked for the UI.
        self._utt: int | None = None
        self._stage = ev.LISTENING
        self._original = ""
        self._translated = ""
        self._turn_started = 0.0
        self._last_activity = time.monotonic()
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
        if self._running:
            self._audio_queue.put_nowait(pcm_bytes)

    def abort_phrase(self) -> None:
        """No-op: Gemini streams continuously; the floor is enforced by silencing held audio."""

    def update_config(
        self,
        target: str | None = None,
        source: str | None = None,
        cleanup: bool | None = None,
        voice: str | None = None,
    ) -> bool:
        """Gemini binds the target language and voice at connect time: a change needs a restart."""
        if target is not None and target != self.target_language_code:
            return False
        if voice is not None and normalize_voice_name(voice) != self.voice_name:
            return False
        return True

    async def close(self) -> None:
        if not self._running:
            return
        self._running = False
        self._audio_queue.put_nowait(None)
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        if self._http:
            await self._http.aclose()
            self._http = None

    async def _emit(self, stage: str) -> None:
        if self._utt is None:
            return
        self._stage = stage
        extra: dict = {}
        if ROMAN_ORIGINAL and self._roman:
            shown = self._roman
        elif ROMAN_ORIGINAL and os.getenv("GROQ_API_KEY", "").strip() and _NON_LATIN.search(self._original):
            shown = ""   # wait for the Roman-letter version instead of flashing Hindi/Urdu script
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
            await self._notify_limited(dec.reason)
            return False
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

    async def _run(self) -> None:
        consecutive_short_failures = 0
        while self._running:
            if not self._limiter.circuit.is_available("gemini"):
                rem = int(self._limiter.circuit.cooldown_remaining("gemini")) + 1
                await self._notify_limited(f"Gemini Live is cooling down after rate limit. Wait {rem}s.")
                return

            self._reconnect_requested = False
            connected_at = time.monotonic()
            client = genai.Client(api_key=self.api_key, http_options={"api_version": "v1beta"})
            speech_config = None
            if self.voice_name and self.voice_name.lower() != "auto":
                speech_config = types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=self.voice_name)
                    )
                )
            config = types.LiveConnectConfig(
                response_modalities=[types.Modality.AUDIO],
                translation_config=types.TranslationConfig(
                    target_language_code=self.target_language_code,
                    echo_target_language=True,
                ),
                speech_config=speech_config,
                input_audio_transcription=types.AudioTranscriptionConfig(),
                output_audio_transcription=types.AudioTranscriptionConfig(),
            )

            try:
                async with client.aio.live.connect(model=MODEL_ID, config=config) as session:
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
                if not self._running:
                    return
                if self._reconnect_requested or (time.monotonic() - connected_at > 10.0):
                    consecutive_short_failures = 0
                    await asyncio.sleep(0.25)
                    continue
                return
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception("Gemini Live Translate session error")
                msg = str(exc)
                low = msg.lower()
                if "429" in msg or "resource_exhausted" in low or "quota" in low:
                    self._limiter.circuit.mark_rate_limited("gemini")
                    if self._running:
                        await self._on_error(f"Gemini rate limit / quota exceeded: {exc}")
                    return

                elapsed = time.monotonic() - connected_at
                is_inactivity = "1008" in msg or "aborted" in low or "inactivity" in low or "1001" in msg or "1006" in msg
                if self._running and elapsed > 15.0 and is_inactivity and consecutive_short_failures < 3:
                    consecutive_short_failures += 1
                    await self._end_turn(ev.DONE)
                    logger.info("Gemini Live connection closed after %.1fs; reconnecting cleanly.", elapsed)
                    await asyncio.sleep(0.5)
                    continue

                if self._running:
                    await self._on_error(f"Translation session error: {exc}")
                return

    async def _idle_watch(self) -> None:
        """Closes the current bubble after a quiet gap, so continuous speech becomes readable sentences."""
        while self._running:
            await asyncio.sleep(0.3)
            if self._utt is not None and time.monotonic() - self._last_activity > TURN_IDLE_SECONDS:
                await self._end_turn(ev.DONE)

    async def _send_loop(self, session: genai.live.AsyncSession) -> None:
        while self._running:
            chunk = await self._audio_queue.get()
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
                    await self._notify_limited(dec.reason)
                    continue
            await session.send_realtime_input(
                audio=types.Blob(data=chunk, mime_type="audio/pcm;rate=16000")
            )

    async def _receive_loop(self, session: genai.live.AsyncSession) -> None:
        # Wrap receive() in while self._running because google-genai stops each iterator on turn completion.
        while self._running:
            got_any = False
            async for response in session.receive():
                got_any = True
                if not self._running:
                    return
                if getattr(response, "go_away", None):
                    logger.info("Gemini Live GoAway received; recycling session.")
                    self._reconnect_requested = True
                    await self._end_turn(ev.DONE)
                    return

                content = response.server_content
                if not content:
                    continue
                self._last_activity = time.monotonic()

                if content.input_transcription and content.input_transcription.text:
                    if self._utt is not None and len(self._original) >= TURN_MAX_CHARS:
                        await self._end_turn(ev.DONE)
                    if await self._begin_turn():
                        self._original += content.input_transcription.text
                        self._schedule_roman()
                        await self._emit(self._stage if self._stage == ev.PLAYING else ev.LISTENING)

                if content.model_turn and content.model_turn.parts:
                    for part in content.model_turn.parts:
                        if part.inline_data and part.inline_data.data:
                            if await self._begin_turn():
                                if self._stage != ev.PLAYING:
                                    await self._emit(ev.PLAYING)
                                await self._on_audio(part.inline_data.data)

                if content.output_transcription and content.output_transcription.text:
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

            if getattr(content, "turn_complete", False):
                await self._end_turn(ev.DONE)
