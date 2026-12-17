"""Low-latency free pipeline: adaptive VAD -> Whisper STT -> LLM/Google translate -> Edge TTS.

Design notes (why it is fast and unambiguous):
* The audio loop only does voice detection and never awaits network work, so the mic
  stream is consumed in real time no matter how slow STT/translation/TTS are.
* Each utterance is processed in its own task (STT, translation and TTS of different
  phrases overlap) but audio is *emitted* strictly in speaking order.
* TTS runs per sentence, concurrently; playback starts as soon as the first sentence
  is synthesized.
* If the speaker's language equals the listener's language the raw audio is relayed
  immediately (no STT/TTS round trip at all).
* Every phrase emits stage events (see app.events) so both UIs know who is talking and
  what is happening to each phrase.
"""

import asyncio
import io
import json
import logging
import os
import re
import threading
import time
import wave
from collections import deque
from pathlib import Path
from typing import Awaitable, Callable

import edge_tts
import httpx
import miniaudio
import numpy as np
import websockets
from dotenv import load_dotenv

from app import events as ev
from app.ai_limits import AILimiter, ai_limiter, parse_retry_after
from app.languages import DEFAULT_VOICE, EDGE_TTS_VOICES, LANGUAGE_NAMES, normalize_voice_name, resolve_edge_tts_voice

logger = logging.getLogger(__name__)

# Settings below are read at import time, so .env must be loaded before them.
load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env")

SAMPLE_RATE = 16000

# --- Voice activity detection tuning (all in milliseconds / PCM RMS) ---
# Override any of these in .env (VAD_PREROLL_MS, VAD_SILENCE_MS, ...) to tune for your mic/room.
def _envf(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, "").strip() or default)
    except ValueError:
        return default


PREROLL_MS = _envf("VAD_PREROLL_MS", 300)            # audio kept from before onset so first syllables aren't clipped
SILENCE_END_MS = _envf("VAD_SILENCE_MS", 350)        # pause that ends a phrase (lower = faster, but may split phrases)
MIN_SPEECH_MS = _envf("VAD_MIN_SPEECH_MS", 300)      # voiced audio needed for a phrase to count (rejects clicks/breaths)
MAX_UTTERANCE_MS = _envf("VAD_MAX_UTTERANCE_MS", 10000)  # force a flush during very long monologues
MIN_START_RMS = _envf("VAD_MIN_RMS", 320)            # absolute floor for the speech-start threshold (int16 RMS)
NOISE_START_FACTOR = _envf("VAD_START_FACTOR", 2.8)  # speech starts at noise_floor * factor
NOISE_STOP_FACTOR = _envf("VAD_STOP_FACTOR", 1.7)    # speech continues above noise_floor * factor (hysteresis)
# Voice-level gate: once the speaker's normal loudness is learned, much quieter audio (other people
# talking farther from the mic) is ignored. Set both to 0 to disable.
VOICE_GATE_START = _envf("VAD_VOICE_GATE", 0.40)     # phrase must start >= this fraction of your usual level
VOICE_GATE_KEEP = _envf("VAD_VOICE_GATE_KEEP", 0.25)  # ...and stay above this fraction to keep the phrase going
# Whisper confidence filters (drop garbled / non-speech segments)
MIN_AVG_LOGPROB = _envf("STT_MIN_LOGPROB", -1.5)
MAX_COMPRESSION = _envf("STT_MAX_COMPRESSION", 2.4)
MAX_NO_SPEECH = _envf("STT_MAX_NO_SPEECH", 0.6)

_HALLUCINATIONS = (
    "thanks for watching",
    "thank you for watching",
    "please subscribe",
    "subtitles by",
    "amara.org",
    "[music]",
    "(music)",
    "♪",
)

_whisper_model = None
_whisper_lock = threading.Lock()

_NAME_TO_CODE: dict[str, str] = {}
for _code, _name in LANGUAGE_NAMES.items():
    _NAME_TO_CODE[_name.lower()] = _code
    _NAME_TO_CODE[_name.lower().split(" (")[0]] = _code


def _local_whisper_disabled() -> bool:
    return os.getenv("DISABLE_LOCAL_WHISPER", "").strip().lower() in {"1", "true", "yes", "on"}


def _get_local_whisper():
    global _whisper_model
    if _local_whisper_disabled():
        return None
    with _whisper_lock:
        if _whisper_model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError:
                logger.warning("faster-whisper is not installed; local STT fallback disabled.")
                return None

            model_size = os.getenv("WHISPER_MODEL", "base").strip() or "base"
            logger.info("Loading local faster-whisper model '%s'...", model_size)
            _whisper_model = WhisperModel(model_size, device="cpu", compute_type="int8")
        return _whisper_model


def preload_local_whisper() -> None:
    """Load the local STT model ahead of the first call (no-op when Groq STT or disabled)."""
    if _local_whisper_disabled() or os.getenv("GROQ_API_KEY", "").strip():
        return
    try:
        _get_local_whisper()
    except Exception:
        logger.exception("Could not preload local Whisper model")


def _pcm16_to_wav_bytes(pcm_bytes: bytes, sample_rate: int = SAMPLE_RATE) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


DEBUG_SAVE_AUDIO = os.getenv("DEBUG_SAVE_AUDIO", "").strip().lower() in {"1", "true", "yes", "on"}
DEBUG_DIR = Path(__file__).resolve().parent.parent / "debug_audio"


def _save_debug_phrase(utt: int, pcm: bytes, text: str, lang: str | None) -> None:
    """Opt-in (DEBUG_SAVE_AUDIO=1): keeps each phrase's audio next to what Whisper heard, locally."""
    try:
        DEBUG_DIR.mkdir(exist_ok=True)
        stamp = time.strftime("%H%M%S")
        base = DEBUG_DIR / f"{stamp}_utt{utt}"
        base.with_suffix(".wav").write_bytes(_pcm16_to_wav_bytes(pcm))
        base.with_suffix(".txt").write_text(f"lang={lang}\n{text}\n", encoding="utf-8")
    except OSError:
        logger.debug("could not save debug phrase", exc_info=True)


def _upsample_16k_to_24k(pcm: bytes) -> bytes:
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
    if x.size == 0:
        return b""
    n = int(x.size * 1.5)
    out = np.interp(np.arange(n) / 1.5, np.arange(x.size), x)
    return out.astype(np.int16).tobytes()


def _google_lang_code(code: str) -> str:
    return {"zh": "zh-CN", "he": "iw", "fil": "tl"}.get(code, code)


def _reasoning_params(model: str) -> dict:
    """Turn thinking down/off: for live interpreting, latency matters more than deliberation."""
    m = model.lower()
    if "qwen" in m:
        return {"reasoning_effort": "none"}
    if "gpt-oss" in m:
        return {"reasoning_effort": "low"}
    return {}


def _segment_reject_reason(no_speech_prob: float, avg_logprob: float | None, compression: float | None) -> str | None:
    """Why Whisper's own scores say this segment isn't real, clear speech (None = keep it)."""
    if no_speech_prob >= MAX_NO_SPEECH:
        return f"no_speech_prob {no_speech_prob:.2f}"
    if avg_logprob is not None and avg_logprob < MIN_AVG_LOGPROB:
        return f"low confidence (avg_logprob {avg_logprob:.2f})"
    if compression is not None and compression > MAX_COMPRESSION:
        return f"repetitive (compression {compression:.1f})"
    return None


def _keep_segment(text: str, no_speech_prob: float, avg_logprob: float | None, compression: float | None) -> bool:
    reason = _segment_reject_reason(no_speech_prob, avg_logprob, compression)
    if reason:
        logger.info("STT dropped segment (%s): %r", reason, text[:80])
    return reason is None


def _looks_like_hallucination(text: str) -> bool:
    low = text.strip().lower()
    if not re.search(r"\w", low):
        return True
    return any(h in low for h in _HALLUCINATIONS)


_SENT_RE = re.compile(r"(?<=[.!?…۔؟])\s+|(?<=[。！？])")


def _split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in _SENT_RE.split(text) if p and p.strip()]
    merged: list[str] = []
    buf = ""
    for p in parts:
        buf = f"{buf} {p}".strip()
        if len(buf) >= 18:
            merged.append(buf)
            buf = ""
    if buf:
        if merged and len(buf) < 10:
            merged[-1] = f"{merged[-1]} {buf}"
        else:
            merged.append(buf)
    return merged or [text]


DEEPGRAM_MODEL = os.getenv("DEEPGRAM_MODEL", "nova-3").strip() or "nova-3"
DG_ENDPOINTING_MS = int(_envf("DG_ENDPOINTING_MS", 600))      # pause that ends a sentence
DG_MAX_SEGMENT_CHARS = int(_envf("DG_MAX_SEGMENT_CHARS", 160))  # force a cut in very long run-ons
_SENTENCE_END = "।۔.?!؟"
# Respect explicit Urdu ("ur") selection by default so spoken Urdu isn't forced into Hindi script.
DG_URDU_AS_HINDI = os.getenv("DG_URDU_AS_HINDI", "0").strip().lower() not in {"0", "false", "no", "off"}


def _dg_language(code: str) -> str:
    return "hi" if (code == "ur" and DG_URDU_AS_HINDI) else code


class _SessionRecorder:
    """DEBUG_SAVE_AUDIO=1: keeps the raw mic stream (16 kHz mono PCM) and every Deepgram result,
    so a real-world problem can be replayed offline against any speech engine."""

    def __init__(self) -> None:
        DEBUG_DIR.mkdir(exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        self.pcm_path = DEBUG_DIR / f"session_{stamp}.pcm"
        self.log_path = DEBUG_DIR / f"session_{stamp}.jsonl"
        self._pcm = open(self.pcm_path, "ab")
        self._log = open(self.log_path, "a", encoding="utf-8")
        self._samples = 0

    def audio(self, chunk: bytes) -> None:
        self._pcm.write(chunk)
        self._samples += len(chunk) // 2
        if self._samples % 16000 < len(chunk) // 2:
            self._pcm.flush()

    def event(self, kind: str, **data) -> None:
        rec = {"audio_s": round(self._samples / SAMPLE_RATE, 2), "kind": kind, **data}
        self._log.write(json.dumps(rec, ensure_ascii=False) + "\n")
        self._log.flush()

    def close(self) -> None:
        for f in (self._pcm, self._log):
            try:
                f.close()
            except Exception:
                pass


class _DGConn:
    """Continuous Deepgram live stream for the whole call (no phrase cutting on our side).

    Every audio chunk is queued immediately (never blocks the mic loop). Deepgram returns
    interim words as they are spoken and "final" segments as it finishes them. We commit a
    sentence for translation when Deepgram signals end of speech, a sentence ends, or the
    text gets long - while capture keeps running without pause.
    """

    def __init__(
        self,
        api_key: str,
        language: str,
        on_text: Callable[[str], Awaitable[None]],
        on_commit: Callable[[str], Awaitable[None]],
        recorder: "_SessionRecorder | None" = None,
    ) -> None:
        self._rec = recorder
        self.language = language
        self._key = api_key
        self._on_text = on_text
        self._on_commit = on_commit
        self._q: asyncio.Queue = asyncio.Queue()
        self._finals: list[str] = []
        self._interim = ""
        self.failed = False
        self._ws = None
        self._recv: asyncio.Task[None] | None = None
        self._sender = asyncio.create_task(self._send_loop())

    def feed(self, chunk: bytes) -> None:
        if self._rec:
            self._rec.audio(chunk)
        self._q.put_nowait(chunk)

    def clear_segment(self) -> None:
        self._finals, self._interim = [], ""

    async def close(self) -> None:
        self.failed = True
        if self._rec:
            self._rec.close()
        for t in (self._sender, self._recv):
            if t and not t.done():
                t.cancel()
        if self._ws is not None:
            try:
                await self._ws.close()
            except Exception:
                pass

    async def _send_loop(self) -> None:
        url = (
            "wss://api.deepgram.com/v1/listen"
            f"?model={DEEPGRAM_MODEL}&language={_dg_language(self.language)}&encoding=linear16&sample_rate={SAMPLE_RATE}"
            f"&channels=1&interim_results=true&punctuate=true&smart_format=true&endpointing={DG_ENDPOINTING_MS}"
        )
        try:
            self._ws = await websockets.connect(
                url, additional_headers={"Authorization": f"Token {self._key}"}, open_timeout=15, max_size=None, ping_interval=None
            )
            logger.info("Deepgram connected (%s, speaking=%s, model language=%s)", DEEPGRAM_MODEL, self.language, _dg_language(self.language))
            self._recv = asyncio.create_task(self._recv_loop())
            while True:
                try:
                    chunk = await asyncio.wait_for(self._q.get(), timeout=4.0)
                except asyncio.TimeoutError:
                    await self._ws.send(json.dumps({"type": "KeepAlive"}))
                    continue
                await self._ws.send(chunk)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Deepgram connection failed (%s); using Whisper instead", exc)
            self.failed = True

    async def _recv_loop(self) -> None:
        try:
            async for raw in self._ws:
                msg = json.loads(raw)
                if msg.get("type") != "Results":
                    if self._rec:
                        self._rec.event(str(msg.get("type")))
                    continue
                alts = msg.get("channel", {}).get("alternatives") or [{}]
                text = (alts[0].get("transcript") or "").strip()
                if self._rec:
                    self._rec.event("result", text=text, is_final=msg.get("is_final"), speech_final=msg.get("speech_final"),
                                    confidence=alts[0].get("confidence"))
                if text:
                    if msg.get("is_final"):
                        self._finals.append(text)
                        self._interim = ""
                    else:
                        self._interim = text
                    await self._on_text(" ".join(self._finals + ([self._interim] if self._interim else [])))
                if not self._finals:
                    continue
                joined = " ".join(self._finals)
                sentence_end = msg.get("is_final") and joined.rstrip()[-1:] in _SENTENCE_END
                if msg.get("speech_final") or sentence_end or len(joined) >= DG_MAX_SEGMENT_CHARS:
                    self._finals, self._interim = [], ""
                    await self._on_commit(joined)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Deepgram receive error: %s", exc)
        finally:
            self.failed = True


class FreeTranslationSession:
    """Translates one speaker's mic stream into the listener's language."""

    def __init__(
        self,
        target_language_code: str,
        on_audio: Callable[[bytes], Awaitable[None]],
        on_event: Callable[[dict], Awaitable[None]],
        on_interrupted: Callable[[], Awaitable[None]],
        on_error: Callable[[str], Awaitable[None]],
        source_language_code: str = "auto",
        smart_cleanup: bool = True,
        username: str = "anonymous",
        limiter: AILimiter | None = None,
        voice_name: str = DEFAULT_VOICE,
        on_status: Callable[[str, str], Awaitable[None]] | None = None,
        **_ignored,
    ) -> None:
        self.source_language_code = source_language_code
        self.target_language_code = target_language_code
        self.smart_cleanup = smart_cleanup
        self.voice_name = normalize_voice_name(voice_name)
        self.username = username
        self._limiter = limiter or ai_limiter
        self._on_audio = on_audio
        self._on_event = on_event
        self._on_interrupted = on_interrupted
        self._on_error = on_error
        self._on_status = on_status

        self._audio_queue: asyncio.Queue[bytes | None] = asyncio.Queue()
        self._task: asyncio.Task[None] | None = None
        self._tasks: set[asyncio.Task[None]] = set()
        self._tail: asyncio.Future[None] | None = None  # completion of the previous utterance's playback
        self._http: httpx.AsyncClient | None = None
        self._running = False
        self._abort = False

        # STT accuracy helpers
        self._lang_hist: deque[str] = deque(maxlen=2)   # last free (unhinted) detections
        self._sticky_lang: str | None = None            # language we trust after 2 consistent detections
        self._auto_runs = 0
        self._last_text = ""                            # previous phrase, fed to Whisper as context
        self._last_lang: str | None = None
        self._dg: _DGConn | None = None
        self._dg_block_until = 0.0
        self._cur_utt: int | None = None   # sentence being spoken right now (continuous mode)
        self._dg_bytes_acc = 0
        self._dg_blocked_audio = False

    # ---- lifecycle -------------------------------------------------------------------

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._run())
        self._ensure_dg()
        if self._on_status is not None:
            asyncio.create_task(self._notify_status("ready", ""))

    async def _notify_status(self, state: str, detail: str = "") -> None:
        if self._on_status is not None and self._running:
            try:
                await self._on_status(state, detail)
            except Exception:
                logger.debug("status delivery failed", exc_info=True)

    async def send_audio(self, pcm_bytes: bytes) -> None:
        if not self._running:
            return
        q = self._audio_queue
        while q.qsize() >= 160:
            try:
                q.get_nowait()
            except asyncio.QueueEmpty:
                break
        q.put_nowait(pcm_bytes)

    def abort_phrase(self) -> None:
        """Discards the phrase currently being captured (used when someone else holds the floor)."""
        self._abort = True

    def update_config(
        self,
        target: str | None = None,
        source: str | None = None,
        cleanup: bool | None = None,
        voice: str | None = None,
    ) -> bool:
        """Applies settings live without dropping in-flight phrases. Always succeeds."""
        if target is not None:
            self.target_language_code = target
        if source is not None:
            self.source_language_code = source
            self._ensure_dg()
        if cleanup is not None:
            self.smart_cleanup = cleanup
        if voice is not None:
            self.voice_name = normalize_voice_name(voice)
        return True

    async def close(self) -> None:
        if not self._running:
            return
        self._running = False
        self._audio_queue.put_nowait(None)
        tasks = [t for t in (self._task, *self._tasks) if t]
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._task = None
        self._tasks.clear()
        if self._dg:
            await self._dg.close()
            self._dg = None
        if self._http:
            await self._http.aclose()
            self._http = None

    def _get_http(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=4.0))
        return self._http

    async def _emit(self, utt: int, stage: str, **extra) -> None:
        try:
            await self._on_event(
                {"utt": utt, "stage": stage, "target_lang": self.target_language_code, **extra}
            )
        except Exception:
            logger.debug("event delivery failed", exc_info=True)

    # ---- real-time audio loop (never blocks on network) -------------------------------

    @property
    def _passthrough(self) -> bool:
        # Raw relay skips STT, so it can't clean up speech: only use it when cleanup is off.
        return (
            not self.smart_cleanup
            and self.source_language_code != "auto"
            and self.source_language_code == self.target_language_code
        )

    async def _run(self) -> None:
        preroll: deque[tuple[bytes, float]] = deque()
        preroll_ms = 0.0
        speech: list[bytes] = []
        speech_ms = 0.0
        voiced_ms = 0.0
        silence_ms = 0.0
        noise = 250.0
        voice_level = 0.0   # learned typical loudness of this speaker (mean RMS of voiced audio)
        voiced_sum = 0.0
        voiced_n = 0
        utt = 0
        peak = 0.0
        in_speech = False
        relay = False  # this phrase is relayed as raw audio (same language)

        async def finish() -> None:
            nonlocal speech, speech_ms, voiced_ms, silence_ms, in_speech, relay, peak
            nonlocal voice_level, voiced_sum, voiced_n
            keep = voiced_ms >= MIN_SPEECH_MS
            if keep and voiced_n:
                phrase_level = voiced_sum / voiced_n
                voice_level = phrase_level if voice_level == 0 else 0.7 * voice_level + 0.3 * phrase_level
            voiced_sum, voiced_n = 0.0, 0
            logger.info(
                "vad utt %s: %s | total %.0fms voiced %.0fms | peak rms %.0f, your level %.0f, noise floor %.0f",
                utt, "kept" if keep else "dropped(too short)", speech_ms, voiced_ms, peak, voice_level, noise,
            )
            peak = 0.0
            if relay:
                await self._emit(utt, ev.DONE if keep else ev.DROPPED, passthrough=True)
            elif keep:
                self._dispatch(utt, b"".join(speech))
            else:
                await self._emit(utt, ev.DROPPED)
            speech, speech_ms, voiced_ms, silence_ms = [], 0.0, 0.0, 0.0
            in_speech = False
            relay = False

        hb_t, hb_n, hb_sq, hb_dg = time.monotonic(), 0, 0.0, 0
        try:
            while self._running:
                chunk = await self._audio_queue.get()
                if chunk is None:
                    break
                chunk = chunk[: len(chunk) // 2 * 2]
                if not chunk:
                    continue
                _a = np.frombuffer(chunk, dtype=np.int16).astype(np.float32)
                hb_n += 1
                hb_sq += float(np.mean(_a * _a))
                if time.monotonic() - hb_t >= 5.0:
                    logger.info(
                        "audio heartbeat: %d chunks/5s, rms %.0f, src=%s, deepgram=%s, fed-to-deepgram=%d",
                        hb_n, (hb_sq / max(hb_n, 1)) ** 0.5, self.source_language_code,
                        "up" if (self._dg and not self._dg.failed) else "down", hb_dg,
                    )
                    hb_t, hb_n, hb_sq, hb_dg = time.monotonic(), 0, 0.0, 0

                if self._abort:
                    self._abort = False
                    await self._drop_current()
                    if in_speech:
                        await self._emit(utt, ev.DROPPED)
                        speech, speech_ms, voiced_ms, silence_ms = [], 0.0, 0.0, 0.0
                        voiced_sum, voiced_n = 0.0, 0
                        in_speech = False
                        relay = False

                if not in_speech:
                    conn = self._ensure_dg()
                    if conn is not None and not self._dg_blocked_audio:
                        conn.feed(chunk)   # continuous streaming: every chunk goes straight to Deepgram
                        hb_dg += 1
                        self._dg_bytes_acc += len(chunk)
                        if self._dg_bytes_acc >= SAMPLE_RATE * 2 * 5:  # every 5s of streamed audio
                            secs = self._dg_bytes_acc / (SAMPLE_RATE * 2)
                            self._dg_bytes_acc = 0
                            audio_dec = await self._limiter.record_streamed_audio(self.username, secs)
                            if not audio_dec.allowed:
                                self._dg_blocked_audio = True
                                await self._notify_limited(audio_dec.reason)
                                await self._drop_current()
                        continue

                samples = np.frombuffer(chunk, dtype=np.int16)
                dur = samples.size / SAMPLE_RATE * 1000.0
                rms = float(np.sqrt(np.mean(samples.astype(np.float32) ** 2)))

                if in_speech:
                    thr = max(MIN_START_RMS * 0.6, noise * NOISE_STOP_FACTOR, voice_level * VOICE_GATE_KEEP)
                else:
                    thr = max(MIN_START_RMS, noise * NOISE_START_FACTOR, voice_level * VOICE_GATE_START)
                loud = rms >= thr

                if not in_speech:
                    if not loud:
                        noise = min(650.0, 0.95 * noise + 0.05 * rms)
                        preroll.append((chunk, dur))
                        preroll_ms += dur
                        while preroll_ms > PREROLL_MS and preroll:
                            _, d = preroll.popleft()
                            preroll_ms -= d
                        continue

                    in_speech = True
                    utt = ev.next_utt_id()
                    relay = self._passthrough
                    speech = [c for c, _ in preroll] + [chunk]
                    speech_ms = preroll_ms + dur
                    voiced_ms = dur
                    voiced_sum, voiced_n = rms, 1
                    peak = rms
                    silence_ms = 0.0
                    preroll.clear()
                    preroll_ms = 0.0
                    await self._emit(utt, ev.LISTENING, passthrough=relay)
                    if relay:
                        await self._on_audio(_upsample_16k_to_24k(b"".join(speech)))
                    continue

                # already in speech
                speech.append(chunk)
                speech_ms += dur
                peak = max(peak, rms)
                if loud:
                    silence_ms = 0.0
                    voiced_ms += dur
                    voiced_sum += rms
                    voiced_n += 1
                else:
                    silence_ms += dur
                if relay:
                    await self._on_audio(_upsample_16k_to_24k(chunk))

                if silence_ms >= SILENCE_END_MS or speech_ms >= MAX_UTTERANCE_MS:
                    await finish()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("Free translation session error")
            if self._running:
                await self._on_error(f"Translation error: {exc}")

    # ---- per-phrase pipeline (concurrent, ordered output) -------------------------------

    def _ensure_dg(self) -> "_DGConn | None":
        """The call-long Deepgram stream for the current speaking language (None if unavailable)."""
        key = os.getenv("DEEPGRAM_API_KEY", "").strip()
        lang = self.source_language_code
        if (
            not key
            or lang == "auto"
            or not self._running
            or self._passthrough
            or self._dg_blocked_audio
            or not self._limiter.circuit.is_available("deepgram")
        ):
            return None  # live streaming needs a known language
        if self._dg and (self._dg.language != lang or self._dg.failed):
            old, self._dg = self._dg, None
            asyncio.create_task(old.close())
            if old.language == lang:
                self._limiter.circuit.mark_rate_limited("deepgram")
                self._dg_block_until = time.monotonic() + 5.0  # failed: use Whisper for a few seconds
            self._cur_utt = None
        if time.monotonic() < self._dg_block_until:
            return None
        if self._dg is None:
            rec = _SessionRecorder() if DEBUG_SAVE_AUDIO else None
            self._dg = _DGConn(key, lang, self._dg_text, self._dg_commit, rec)
        return self._dg

    async def _dg_text(self, text: str) -> None:
        """Live words (interim) for the sentence currently being spoken."""
        if self._cur_utt is None:
            self._cur_utt = ev.next_utt_id()
            await self._emit(self._cur_utt, ev.LISTENING)
        await self._emit(self._cur_utt, ev.PARTIAL, original=text)

    async def _dg_commit(self, text: str) -> None:
        """A sentence is complete: translate it while capture keeps running."""
        utt = self._cur_utt if self._cur_utt is not None else ev.next_utt_id()
        self._cur_utt = None
        if self._abort:
            self._abort = False
            await self._emit(utt, ev.DROPPED)
            return
        if not text.strip() or _looks_like_hallucination(text):
            await self._emit(utt, ev.DROPPED)
            return
        self._dispatch(utt, b"", text)

    async def _drop_current(self) -> None:
        if self._cur_utt is not None:
            await self._emit(self._cur_utt, ev.DROPPED)
            self._cur_utt = None
        if self._dg:
            self._dg.clear_segment()

    def _dispatch(self, utt: int, pcm: bytes, text: str | None = None) -> None:
        prev = self._tail
        done: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self._tail = done
        task = asyncio.create_task(self._process(utt, pcm, prev, done, text))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _notify_limited(self, message: str) -> None:
        if self._running and self._limiter.should_notify(self.username):
            await self._on_error(message)

    async def _process(
        self,
        utt: int,
        pcm: bytes,
        prev: "asyncio.Future[None] | None",
        done: "asyncio.Future[None]",
        preset_text: str | None = None,
    ) -> None:
        t_start = time.monotonic()
        speech_wait_ms = max(0.0, len(pcm) / 2 / SAMPLE_RATE * 1000 - SILENCE_END_MS)  # phrase length (informational)
        target = self.target_language_code
        source_hint = self.source_language_code
        tts_tasks: list[asyncio.Task[bytes]] = []
        try:
            pcm_secs = (len(pcm) / 2 / SAMPLE_RATE) if pcm else 0.0
            limit_dec = await self._limiter.acquire_turn(self.username, audio_seconds=pcm_secs)
            if not limit_dec.allowed:
                logger.info("AI rate limit blocked utt %s for %s (%s)", utt, self.username, limit_dec.scope)
                await self._emit(utt, ev.DROPPED)
                await self._notify_limited(limit_dec.reason)
                return

            if preset_text is not None:   # continuous mode: text already streamed in live
                text, detected = preset_text, (None if source_hint == "auto" else source_hint)
            else:
                await self._emit(utt, ev.TRANSCRIBING)
                text, detected = await self._transcribe(pcm, source_hint)
            if DEBUG_SAVE_AUDIO and pcm:
                _save_debug_phrase(utt, pcm, text, detected)
            if not text or _looks_like_hallucination(text):
                await self._emit(utt, ev.DROPPED)
                return
            source_lang = detected or (None if source_hint == "auto" else source_hint)
            t_stt = time.monotonic()

            await self._emit(utt, ev.TRANSLATING, original=text, source_lang=source_lang)
            if source_lang == target and not self.smart_cleanup:
                translated: str | None = text
            else:
                translated = await self._translate(text, target)
            if translated is None:
                raise RuntimeError("all translation providers failed")
            if not translated.strip():
                await self._emit(utt, ev.DROPPED)
                return
            t_tr = time.monotonic()

            tts_tasks = [asyncio.create_task(self._synthesize(s, target, self.voice_name)) for s in _split_sentences(translated)]

            if prev is not None:
                await asyncio.shield(prev)  # keep speaking order

            first = await tts_tasks[0]
            latency_ms = int((time.monotonic() - t_start) * 1000)
            await self._emit(
                utt,
                ev.PLAYING,
                original=text,
                translated=translated,
                source_lang=source_lang,
                latency_ms=latency_ms,
                timings={
                    "wait_ms": int(speech_wait_ms),
                    "stt_ms": int((t_stt - t_start) * 1000),
                    "translate_ms": int((t_tr - t_stt) * 1000),
                    "tts_ms": int((time.monotonic() - t_tr) * 1000),
                },
            )
            logger.info(
                "utt %s: stt %.2fs, translate %.2fs, total-to-audio %.2fs",
                utt, t_stt - t_start, t_tr - t_stt, time.monotonic() - t_start,
            )
            for i, task in enumerate(tts_tasks):
                audio = first if i == 0 else await task
                for offset in range(0, len(audio), 4800):
                    if not self._running:
                        return
                    await self._on_audio(audio[offset : offset + 4800])
            await self._emit(utt, ev.DONE, original=text, translated=translated, source_lang=source_lang)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("Utterance %s failed", utt)
            await self._emit(utt, ev.DROPPED)
            if self._running:
                await self._on_error(f"Translation failed: {exc}")
        finally:
            for t in tts_tasks:
                if not t.done():
                    t.cancel()
            if not done.done():
                done.set_result(None)

    # ---- speech to text ------------------------------------------------------------------

    async def _transcribe(self, pcm_bytes: bytes, source_hint: str) -> tuple[str, str | None]:
        """Speech to text. Language: explicit setting > remembered language > auto-detect.
        Short clips are easy to misdetect, so once two detections agree we reuse that language
        (re-checking every 4th phrase so a real language switch is still noticed)."""
        groq_key = os.getenv("GROQ_API_KEY", "").strip()
        explicit = None if source_hint == "auto" else source_hint
        use_lang = explicit
        free_detect = False
        if use_lang is None:
            self._auto_runs += 1
            if self._sticky_lang and self._auto_runs % 4 != 0:
                use_lang = self._sticky_lang
            else:
                free_detect = True

        # Whisper "prompt": the previous phrase helps names, vocabulary and punctuation.
        context = self._last_text if (use_lang and use_lang == self._last_lang) else ""

        text, detected = "", None
        done = False
        if groq_key and self._limiter.circuit.is_available("groq_stt"):
            try:
                result = await self._transcribe_groq(pcm_bytes, groq_key, use_lang, context)
                if result is not None:
                    text, detected = result
                    done = True
            except httpx.HTTPError as exc:
                logger.warning("Groq STT failed (%s); using local faster-whisper.", exc)

        if not done:
            def _run_local() -> tuple[str, str | None]:
                model = _get_local_whisper()
                if model is None:
                    return "", None
                audio = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
                segments, info = model.transcribe(
                    audio,
                    language=use_lang,
                    initial_prompt=context or None,
                    beam_size=5,
                    condition_on_previous_text=False,
                    vad_filter=True,
                )
                texts = [
                    s.text.strip()
                    for s in segments
                    if _keep_segment(
                        s.text,
                        getattr(s, "no_speech_prob", 0.0),
                        getattr(s, "avg_logprob", None),
                        getattr(s, "compression_ratio", None),
                    )
                ]
                code = getattr(info, "language", None)
                return " ".join(t for t in texts if t).strip(), (code if code in LANGUAGE_NAMES else None)

            text, detected = await asyncio.to_thread(_run_local)
            if not text and _whisper_model is None and (_local_whisper_disabled() or not groq_key):
                rem = int(round(self._limiter.circuit.cooldown_remaining("groq_stt")))
                msg = (
                    f"Speech recognition temporarily rate-limited; retry in ~{rem}s."
                    if rem > 0
                    else "Speech recognition unavailable: configure GROQ_API_KEY."
                )
                await self._notify_limited(msg)

        detected = detected or use_lang
        if text and not _looks_like_hallucination(text):
            self._last_text = text[-200:]
            self._last_lang = detected
        if free_detect and detected:
            self._lang_hist.append(detected)
            if len(self._lang_hist) == 2 and self._lang_hist[0] == self._lang_hist[1]:
                self._sticky_lang = detected
            else:
                self._sticky_lang = None
        logger.info("STT (%s%s): %r", detected or "?", "" if explicit else (" sticky" if use_lang else " auto"), text[:100])
        return text, detected

    async def _transcribe_groq(
        self, pcm_bytes: bytes, groq_key: str, lang_arg: str | None, context: str = ""
    ) -> tuple[str, str | None] | None:
        # With the language known, the larger model is the most accurate (and just as fast);
        # for unknown language it misdetects more often than turbo, so use turbo there.
        if lang_arg:
            model = os.getenv("GROQ_STT_MODEL_HINTED", "whisper-large-v3").strip()
        else:
            model = os.getenv("GROQ_STT_MODEL", "whisper-large-v3-turbo").strip()
        data = {"model": model, "response_format": "verbose_json", "temperature": "0"}
        if lang_arg:
            data["language"] = lang_arg
        if context:
            data["prompt"] = context
        resp = await self._get_http().post(
            "https://api.groq.com/openai/v1/audio/transcriptions",
            headers={"Authorization": f"Bearer {groq_key}"},
            files={"file": ("audio.wav", _pcm16_to_wav_bytes(pcm_bytes), "audio/wav")},
            data=data,
        )
        if resp.status_code == 429:
            wait = self._limiter.circuit.mark_rate_limited("groq_stt", parse_retry_after(resp.headers.get("retry-after")))
            logger.warning("Groq Whisper rate-limited (429); cooldown %.0fs, falling back to local faster-whisper.", wait)
            return None
        if resp.status_code in (400, 404):
            logger.warning("Groq STT model '%s' rejected (HTTP %s): %s", model, resp.status_code, resp.text[:160])
            return None
        resp.raise_for_status()
        payload = resp.json()
        detected = lang_arg or _NAME_TO_CODE.get(str(payload.get("language", "")).lower())
        segments = payload.get("segments") or []
        if segments:
            texts = [
                s.get("text", "").strip()
                for s in segments
                if _keep_segment(
                    s.get("text", ""), s.get("no_speech_prob", 0.0), s.get("avg_logprob"), s.get("compression_ratio")
                )
            ]
            return " ".join(t for t in texts if t).strip(), detected
        return payload.get("text", "").strip(), detected

    # ---- translation (provider chain; None = unavailable, "" = nothing to say) ------------

    async def _translate(self, text: str, target_code: str) -> str | None:
        target_name = LANGUAGE_NAMES.get(target_code, target_code)
        chain: list[Callable[[], Awaitable[str | None]]] = []

        if os.getenv("OPENROUTER_API_KEY", "").strip() and self._limiter.circuit.is_available("openrouter"):
            chain.append(lambda: self._tr_openrouter(text, target_name))
        if os.getenv("GROQ_API_KEY", "").strip() and self._limiter.circuit.is_available("groq_llm"):
            chain.append(lambda: self._tr_groq(text, target_name))
        chain.append(lambda: self._tr_gtx(text, target_code))
        chain.append(lambda: self._tr_mymemory(text, target_code))

        for attempt in chain:
            try:
                out = await attempt()
            except Exception as exc:
                logger.warning("Translation provider failed (%s); trying next.", exc)
                continue
            if out is not None:
                return out
        return None

    async def _tr_openrouter(self, text: str, target_name: str) -> str | None:
        return await self._chat_translate(
            "https://openrouter.ai/api/v1/chat/completions",
            os.getenv("OPENROUTER_API_KEY", "").strip(),
            os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free").strip(),
            text,
            target_name,
        )

    async def _tr_groq(self, text: str, target_name: str) -> str | None:
        return await self._chat_translate(
            "https://api.groq.com/openai/v1/chat/completions",
            os.getenv("GROQ_API_KEY", "").strip(),
            os.getenv("GROQ_TRANSLATE_MODEL", "qwen/qwen3.8-27b").strip(),
            text,
            target_name,
        )

    async def _tr_gtx(self, text: str, target_code: str) -> str | None:
        resp = await self._get_http().get(
            "https://translate.googleapis.com/translate_a/single",
            params={"client": "gtx", "sl": "auto", "tl": _google_lang_code(target_code), "dt": "t", "q": text},
        )
        if resp.status_code != 200:
            return None
        parts = [seg[0] for seg in resp.json()[0] if seg and seg[0]]
        return "".join(parts).strip() or None

    async def _tr_mymemory(self, text: str, target_code: str) -> str | None:
        resp = await self._get_http().get(
            "https://api.mymemory.translated.net/get",
            params={"q": text, "langpair": f"autodetect|{_google_lang_code(target_code)}"},
        )
        resp.raise_for_status()
        return resp.json()["responseData"]["translatedText"].strip() or None

    async def _chat_translate(self, url: str, api_key: str, model: str, text: str, target_name: str) -> str | None:
        if self.smart_cleanup:
            system_prompt = (
                f"You are a live call interpreter. Convert the speaker's raw speech transcript into clean, natural {target_name}.\n"
                "Work sentence by sentence. Keep the speaker's sentences separate, in the same order; do not merge, summarize or add anything.\n"
                "For each sentence:\n"
                "- Delete filler words and sounds (um, uh, er, like, you know, I mean, matlab, yani, acha...), stutters and repeated words.\n"
                "- If the speaker restarts or corrects themselves, keep only the final intended version.\n"
                "- Fix obvious speech-to-text mistakes only when the correct word is clear from context. Keep names, numbers and technical terms exactly.\n"
                "Drop anything that is not the speaker talking to the listener: sound tags like [Music] or (laughs), subtitle phrases like 'Thanks for watching', "
                "and fragments of other people's side conversations or background TV/radio (broken, off-topic or addressed to someone else).\n"
                "Examples (output shown in English):\n"
                "'so um I was like wait no I mean the meeting is at three' -> 'The meeting is at three.'\n"
                "'can can you send me the the file' -> 'Can you send me the file?'\n"
                "'thanks for watching' -> [NO_SPEECH]\n"
                "If nothing meaningful remains, output exactly: [NO_SPEECH]\n"
                f"Output ONLY the final {target_name} text. No quotes, notes or explanations."
            )
        else:
            system_prompt = (
                f"Translate the following spoken text into {target_name}. "
                "Return only the translated text with no quotes or explanation."
            )

        resp = await self._get_http().post(
            url,
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": text},
                ],
                "temperature": 0.1,
                "max_tokens": 400,
                **_reasoning_params(model),
            },
        )
        if resp.status_code == 429:
            prov = "openrouter" if "openrouter" in url else "groq_llm"
            wait = self._limiter.circuit.mark_rate_limited(prov, parse_retry_after(resp.headers.get("retry-after")))
            logger.warning("Translation provider '%s' rate-limited (429); cooldown %.0fs.", prov, wait)
            return None
        if resp.status_code in (400, 404):
            logger.warning(
                "Translation model '%s' rejected by %s (HTTP %s): %s. "
                "Set GROQ_TRANSLATE_MODEL / OPENROUTER_MODEL to an available model. Using fallback.",
                model, url.split("/")[2], resp.status_code, resp.text[:160],
            )
            return None
        resp.raise_for_status()
        out = resp.json()["choices"][0]["message"]["content"].strip()
        return "" if out == "[NO_SPEECH]" else out

    # ---- text to speech -------------------------------------------------------------------

    @staticmethod
    async def _synthesize(text: str, target_code: str, voice_name: str = DEFAULT_VOICE) -> bytes:
        voice = resolve_edge_tts_voice(target_code, voice_name)
        rate = os.getenv("TTS_RATE", "+8%").strip() or "+0%"

        mp3_bytes = b""
        for attempt in range(2):
            communicate = edge_tts.Communicate(text, voice, rate=rate)
            chunks: list[bytes] = []
            try:
                async for item in communicate.stream():
                    if item["type"] == "audio":
                        chunks.append(item["data"])
            except Exception:
                if attempt == 1:
                    raise
                continue
            mp3_bytes = b"".join(chunks)
            if mp3_bytes:
                break
        if not mp3_bytes:
            return b""

        def _decode() -> bytes:
            decoded = miniaudio.decode(
                mp3_bytes,
                output_format=miniaudio.SampleFormat.SIGNED16,
                nchannels=1,
                sample_rate=24000,
            )
            return decoded.samples.tobytes()

        return await asyncio.to_thread(_decode)
