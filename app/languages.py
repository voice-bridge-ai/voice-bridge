"""Supported language codes and Edge TTS voice mappings."""

SUPPORTED_LANGUAGES = [
    {"code": "en", "name": "English", "voice": "en-US-JennyNeural"},
    {"code": "ur", "name": "Urdu", "voice": "ur-PK-UzmaNeural"},
    {"code": "zh", "name": "Chinese (Mandarin)", "voice": "zh-CN-XiaoxiaoNeural"},
    {"code": "ar", "name": "Arabic", "voice": "ar-SA-ZariyahNeural"},
    {"code": "es", "name": "Spanish", "voice": "es-ES-ElviraNeural"},
    {"code": "fr", "name": "French", "voice": "fr-FR-DeniseNeural"},
    {"code": "de", "name": "German", "voice": "de-DE-KatjaNeural"},
    {"code": "hi", "name": "Hindi", "voice": "hi-IN-SwaraNeural"},
    {"code": "ja", "name": "Japanese", "voice": "ja-JP-NanamiNeural"},
    {"code": "ko", "name": "Korean", "voice": "ko-KR-SunHiNeural"},
    {"code": "pt", "name": "Portuguese", "voice": "pt-BR-FranciscaNeural"},
    {"code": "ru", "name": "Russian", "voice": "ru-RU-SvetlanaNeural"},
    {"code": "tr", "name": "Turkish", "voice": "tr-TR-EmelNeural"},
    {"code": "id", "name": "Indonesian", "voice": "id-ID-GadisNeural"},
    {"code": "it", "name": "Italian", "voice": "it-IT-ElsaNeural"},
    {"code": "nl", "name": "Dutch", "voice": "nl-NL-ColetteNeural"},
    {"code": "pl", "name": "Polish", "voice": "pl-PL-ZofiaNeural"},
    {"code": "vi", "name": "Vietnamese", "voice": "vi-VN-HoaiMyNeural"},
    {"code": "th", "name": "Thai", "voice": "th-TH-PremwadeeNeural"},
    {"code": "bn", "name": "Bengali", "voice": "bn-BD-NabanitaNeural"},
    {"code": "pa", "name": "Punjabi", "voice": "pa-IN-GurpreetNeural"},
    {"code": "fa", "name": "Persian", "voice": "fa-IR-DilaraNeural"},
    {"code": "ta", "name": "Tamil", "voice": "ta-IN-PallaviNeural"},
    {"code": "te", "name": "Telugu", "voice": "te-IN-ShrutiNeural"},
    {"code": "mr", "name": "Marathi", "voice": "mr-IN-AarohiNeural"},
    {"code": "gu", "name": "Gujarati", "voice": "gu-IN-DhwaniNeural"},
    {"code": "uk", "name": "Ukrainian", "voice": "uk-UA-PolinaNeural"},
    {"code": "ro", "name": "Romanian", "voice": "ro-RO-AlinaNeural"},
    {"code": "sv", "name": "Swedish", "voice": "sv-SE-SofieNeural"},
    {"code": "da", "name": "Danish", "voice": "da-DK-ChristelNeural"},
    {"code": "fi", "name": "Finnish", "voice": "fi-FI-NooraNeural"},
    {"code": "no", "name": "Norwegian", "voice": "nb-NO-PernilleNeural"},
    {"code": "el", "name": "Greek", "voice": "el-GR-AthinaNeural"},
    {"code": "he", "name": "Hebrew", "voice": "he-IL-HilaNeural"},
    {"code": "cs", "name": "Czech", "voice": "cs-CZ-VlastaNeural"},
    {"code": "hu", "name": "Hungarian", "voice": "hu-HU-NoemiNeural"},
    {"code": "ms", "name": "Malay", "voice": "ms-MY-YasminNeural"},
    {"code": "fil", "name": "Filipino", "voice": "fil-PH-BlessicaNeural"},
    {"code": "sw", "name": "Swahili", "voice": "sw-KE-ZuriNeural"},
]

LANGUAGE_CODES = {lang["code"] for lang in SUPPORTED_LANGUAGES}
LANGUAGE_NAMES = {lang["code"]: lang["name"] for lang in SUPPORTED_LANGUAGES}
EDGE_TTS_VOICES = {lang["code"]: lang["voice"] for lang in SUPPORTED_LANGUAGES}

EDGE_TTS_MALE_VOICES = {
    "en": "en-US-AndrewNeural",
    "ur": "ur-PK-AsadNeural",
    "zh": "zh-CN-YunxiNeural",
    "ar": "ar-SA-HamedNeural",
    "es": "es-ES-AlvaroNeural",
    "fr": "fr-FR-HenriNeural",
    "de": "de-DE-ConradNeural",
    "hi": "hi-IN-MadhurNeural",
    "ja": "ja-JP-KeitaNeural",
    "ko": "ko-KR-InJoonNeural",
    "pt": "pt-BR-AntonioNeural",
    "ru": "ru-RU-DmitryNeural",
    "tr": "tr-TR-AhmetNeural",
    "id": "id-ID-ArdiNeural",
    "it": "it-IT-DiegoNeural",
    "nl": "nl-NL-MaartenNeural",
    "pl": "pl-PL-MarekNeural",
    "vi": "vi-VN-NamMinhNeural",
    "th": "th-TH-NiwatNeural",
    "bn": "bn-BD-PradeepNeural",
    "pa": "hi-IN-MadhurNeural",
    "fa": "fa-IR-FaridNeural",
    "ta": "ta-IN-ValluvarNeural",
    "te": "te-IN-MohanNeural",
    "mr": "mr-IN-ManoharNeural",
    "gu": "gu-IN-NiranjanNeural",
    "uk": "uk-UA-OstapNeural",
    "ro": "ro-RO-EmilNeural",
    "sv": "sv-SE-MattiasNeural",
    "da": "da-DK-JeppeNeural",
    "fi": "fi-FI-HarriNeural",
    "no": "nb-NO-FinnNeural",
    "el": "el-GR-NestorasNeural",
    "he": "he-IL-AvriNeural",
    "cs": "cs-CZ-AntoninNeural",
    "hu": "hu-HU-TamasNeural",
    "ms": "ms-MY-OsmanNeural",
    "fil": "fil-PH-AngeloNeural",
    "sw": "sw-KE-RafikiNeural",
}

DEFAULT_VOICE = "Kore"

VOICE_PRESETS = [
    {"id": "Kore", "name": "Kore", "gender": "female", "tone": "Clear & firm"},
    {"id": "Aoede", "name": "Aoede", "gender": "female", "tone": "Warm & relaxed"},
    {"id": "Sulafat", "name": "Sulafat", "gender": "female", "tone": "Soft & welcoming"},
    {"id": "Leda", "name": "Leda", "gender": "female", "tone": "Youthful & bright"},
    {"id": "Zephyr", "name": "Zephyr", "gender": "female", "tone": "Crisp & upbeat"},
    {"id": "Puck", "name": "Puck", "gender": "male", "tone": "Friendly & lively"},
    {"id": "Charon", "name": "Charon", "gender": "male", "tone": "Steady & deep"},
    {"id": "Achird", "name": "Achird", "gender": "male", "tone": "Warm & casual"},
    {"id": "Iapetus", "name": "Iapetus", "gender": "male", "tone": "Clear & articulate"},
    {"id": "Orus", "name": "Orus", "gender": "male", "tone": "Serious & firm"},
    {"id": "auto", "name": "Match my voice", "gender": "auto", "tone": "Adaptive (varies by speaker)"},
]

_VOICE_LOOKUP = {v["id"].lower(): v for v in VOICE_PRESETS}
VOICE_IDS = {v["id"] for v in VOICE_PRESETS}


def normalize_voice_name(raw: str | None) -> str:
    """Returns a valid curated voice preset ID, defaulting to a consistent studio voice."""
    key = (raw or "").strip().lower()
    if key in _VOICE_LOOKUP:
        return _VOICE_LOOKUP[key]["id"]
    return DEFAULT_VOICE


def voice_gender(voice_name: str | None) -> str:
    v = _VOICE_LOOKUP.get((voice_name or "").strip().lower())
    return v["gender"] if v else "female"


def resolve_edge_tts_voice(lang_code: str, voice_name: str | None = None) -> str:
    """Selects an Edge TTS neural voice matching the language and preferred voice gender."""
    if voice_gender(voice_name) == "male" and lang_code in EDGE_TTS_MALE_VOICES:
        return EDGE_TTS_MALE_VOICES[lang_code]
    return EDGE_TTS_VOICES.get(lang_code, "en-US-AndrewNeural" if voice_gender(voice_name) == "male" else "en-US-JennyNeural")
