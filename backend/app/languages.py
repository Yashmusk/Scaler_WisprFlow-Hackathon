"""Languages Bolona can talk in.

level "full"    : lesson words + Chintu's lines are written for this language.
level "dialect" : a Hindi-belt boli. Lessons use Hindi textbook words, and the child's home word is the dialect.
level "ai"      : lines come from the LLM (needs a Gemini/Groq key); lesson words fall back to Hindi/English.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Lang:
    code: str
    name: str
    native: str
    tts: str                 # BCP-47 tag for browser text-to-speech
    lesson: str              # language whose words/lines are used (itself, or "hi" for dialects)
    level: str               # full | dialect | ai
    dialect: str | None = None   # key inside curriculum "dialects" (Hindi-belt boli)
    whisper: str | None = None   # ISO code Groq Whisper accepts (None = auto-detect)


_L = Lang
LANGUAGES: list[Lang] = [
    _L("hi", "Hindi", "हिन्दी", "hi-IN", "hi", "full", whisper="hi"),
    _L("bho", "Bhojpuri", "भोजपुरी", "hi-IN", "hi", "dialect", "bhojpuri", "hi"),
    _L("mai", "Maithili", "मैथिली", "hi-IN", "hi", "dialect", "maithili", "hi"),
    _L("mwr", "Marwari / Rajasthani", "मारवाड़ी", "hi-IN", "hi", "dialect", "marwari", "hi"),
    _L("hry", "Haryanvi", "हरियाणवी", "hi-IN", "hi", "dialect", None, "hi"),
    _L("awa", "Awadhi", "अवधी", "hi-IN", "hi", "dialect", None, "hi"),
    _L("bn", "Bengali", "বাংলা", "bn-IN", "bn", "full", whisper="bn"),
    _L("gu", "Gujarati", "ગુજરાતી", "gu-IN", "gu", "full", whisper="gu"),
    _L("mr", "Marathi", "मराठी", "mr-IN", "mr", "full", whisper="mr"),
    _L("ta", "Tamil", "தமிழ்", "ta-IN", "ta", "full", whisper="ta"),
    _L("te", "Telugu", "తెలుగు", "te-IN", "te", "full", whisper="te"),
    _L("kn", "Kannada", "ಕನ್ನಡ", "kn-IN", "kn", "full", whisper="kn"),
    _L("ml", "Malayalam", "മലയാളം", "ml-IN", "ml", "full", whisper="ml"),
    _L("pa", "Punjabi", "ਪੰਜਾਬੀ", "pa-IN", "pa", "full", whisper="pa"),
    _L("or", "Odia", "ଓଡ଼ିଆ", "or-IN", "or", "full"),
    _L("en", "English", "English", "en-IN", "en", "full", whisper="en"),
    _L("as", "Assamese", "অসমীয়া", "as-IN", "hi", "ai", whisper="as"),
    _L("ur", "Urdu", "اردو", "ur-IN", "hi", "ai", whisper="ur"),
    _L("ne", "Nepali", "नेपाली", "ne-NP", "hi", "ai", whisper="ne"),
    _L("kok", "Konkani", "कोंकणी", "hi-IN", "hi", "ai"),
    _L("sa", "Sanskrit", "संस्कृतम्", "hi-IN", "hi", "ai", whisper="sa"),
    _L("sd", "Sindhi", "سنڌي", "hi-IN", "hi", "ai", whisper="sd"),
    _L("sat", "Santali", "ᱥᱟᱱᱛᱟᱲᱤ", "hi-IN", "hi", "ai"),
    _L("doi", "Dogri", "डोगरी", "hi-IN", "hi", "ai"),
]
BY_CODE = {l.code: l for l in LANGUAGES}


def get(code: str | None) -> Lang:
    return BY_CODE.get(code or "", BY_CODE["hi"])


def pair(home_code: str | None, class_code: str | None = None) -> tuple[Lang, Lang]:
    """(home language/boli, language taught in class). Chintu speaks the class language and understands the home boli.
    When no class language is set it follows the home language (a Bhojpuri child is taught in Hindi)."""
    home = get(home_code)
    cls = get(class_code) if class_code else get(home.lesson)
    if cls.level != "full":   # content only exists for the "full" languages
        cls = get(cls.lesson)
    return home, cls
