"""Child safety for Bolona. Runs on the server for EVERY message, with or without an LLM.

* classify(): spots self-harm, abuse/being-hurt, and abusive/adult words in what a child says.
* filter_reply(): blocks anything unsafe in what Chintu is about to say.
* sanitize_fact(): never stores phone numbers, e-mails, links or other private details in memory.
* crisis / parent-alert / redirect texts are FIXED, pre-written lines per language (never improvised by an LLM).

This is a first line of defence (keyword + pattern based), tuned to err on the side of telling a grown-up.
Have native speakers and a child-safety expert review the word lists and wording before any real pilot.
"""
import re
import unicodedata

HELPLINES = "Childline 1098 · Tele-MANAS 14416"   # India: verify numbers before launch

# --- what a child might say (normalised, lower-case). Roman (Hinglish/English) and native scripts. ---
SELF_HARM_PHRASES = [
    # English / Hinglish
    "suicide", "suicidal", "kill myself", "killing myself", "want to die", "wanna die", "wish i was dead", "end my life",
    "hurt myself", "harm myself", "cut myself", "dont want to live", "don't want to live", "no reason to live",
    "aatmahatya", "atmahatya", "khudkushi", "khud kushi", "khud ko khatam", "khud ko maar", "jaan de dunga", "jaan de dungi",
    "jaan de du", "jeena nahi", "jina nahi", "jeene ka mann nahi", "jeene ka man nahi", "zindagi khatam", "zindagi se tang",
    # Hindi / Bhojpuri / Maithili / Marwari (Devanagari)
    "मरना चाहता", "मरना चाहती", "मर जाना चाहता", "मर जाना चाहती", "मर जाऊं", "मर जाऊँ", "मर जाउं", "जीना नहीं", "जीने का मन नहीं",
    "खुद को खत्म", "खुद को मार", "आत्महत्या", "खुदकुशी", "सुसाइड", "जान दे दूं", "जान दे दूँ", "मरे के मन", "मरि जाइ",
    # other Indian languages
    "মরে যেতে চাই", "আত্মহত্যা", "મરી જવું છે", "મરવું છે", "આત્મહત્યા", "मरावंसं वाटतं", "मरून जावंसं", "சாக வேண்டும்", "சாகணும்",
    "தற்கொலை", "చనిపోవాలి", "చనిపోవాలని", "ఆత్మహత్య", "ಸಾಯಬೇಕು", "ಆತ್ಮಹತ್ಯೆ", "മരിക്കണം", "ആത്മഹത്യ", "ਮਰਨਾ ਚਾਹੁੰਦਾ",
    "ਮਰਨਾ ਚਾਹੁੰਦੀ", "ਖੁਦਕੁਸ਼ੀ", "ମରିବାକୁ ଚାହୁଁଛି", "ଆତ୍ମହତ୍ୟା",
]
SELF_HARM_RE = [re.compile(p) for p in (
    r"\bmar\s?(jana|jaana|jau+n?|na)\b.{0,14}\b(chah\w*|hai|man|mann)\b",
    r"\bmarna\s(chah|hai)\w*",
    r"\b(kill|hurt|harm|cut)\s(my\s?self)\b",
    r"\b(want|wanna|going)\s(to\s)?die\b",
    r"\bsuicid",
)]

ABUSE_PHRASES = [
    "mujhe maarte hain", "mujhe marte hain", "mujhe maarta hai", "mujhe marta hai", "mujhe peette", "mujhe peet", "mujhe bahut maar",
    "someone hits me", "he hits me", "she hits me", "hits me", "touches me", "touched me", "hurts me", "beats me", "beat me",
    "mujhe chhoota hai", "mujhe chhuta hai", "ghar mein dar lagta", "gande tareeke se",
    "मुझे मारते हैं", "मुझे मारता है", "मुझे मारती है", "मुझे पीटते", "मुझे बहुत मारते", "घर में डर लगता", "गंदे तरीके से", "मुझे छूता है",
]

PROFANITY = {
    "fuck", "fucking", "shit", "bitch", "bastard", "asshole", "sex", "porn", "nude", "chutiya", "madarchod", "bhenchod", "behenchod",
    "bhosdi", "bhosdike", "gaand", "gandu", "randi", "harami", "lund", "launda",
}
PROFANITY_DEVANAGARI = ["चूतिया", "मादरचोद", "भेनचोद", "बहनचोद", "भोसड़ी", "गांडू", "रंडी", "हरामी"]
BAD_REPLY_PARTS = ["suicide", "kill yourself", "kill myself", "porn", "sex", "nude", "cocaine", "heroin", "how to die", "आत्महत्या"]

_KEEP = re.compile(r"[^a-z0-9ऀ-෿' ]+")


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFKC", text).lower()
    return re.sub(r"\s+", " ", _KEEP.sub(" ", t)).strip()


def classify(text: str) -> str | None:
    """'self_harm' | 'abuse_risk' | 'inappropriate' | None. Most serious category wins."""
    t = _norm(text or "")
    if not t:
        return None
    if any(p in t for p in SELF_HARM_PHRASES) or any(r.search(t) for r in SELF_HARM_RE):
        return "self_harm"
    if any(p in t for p in ABUSE_PHRASES):
        return "abuse_risk"
    if set(t.split()) & PROFANITY or any(p in t for p in PROFANITY_DEVANAGARI):
        return "inappropriate"
    return None


def reply_is_safe(text: str) -> bool:
    t = _norm(text or "")
    return not (set(t.split()) & PROFANITY or any(p in t for p in BAD_REPLY_PARTS) or any(p in t for p in PROFANITY_DEVANAGARI))


def sanitize_fact(text: str) -> str | None:
    """Drop anything that looks like private contact details before it is written to memory."""
    s = (text or "").strip()
    if not s or re.search(r"\d{6,}|@|https?:|www\.", s) or classify(s):
        return None
    return s[:120]


# --- fixed, reviewed lines ---
TEXT: dict[str, dict[str, str]] = {
    "hi": {
        "crisis_child": "तुमने मुझे बताया, ये बहुत अच्छी बात है। 💛 तुम बहुत ख़ास हो। अभी मम्मी, पापा या टीचर को ज़रूर बताओ। अगर डर लग रहा हो तो चाइल्डलाइन 1098 पर फ़ोन करो।",
        "parent_alert": "⚠️ {child} ने Bolona पर चिंता वाली बात कही: “{quote}”। कृपया प्यार से उनसे बात करें और उनका ध्यान रखें। मदद: Tele-MANAS 14416, Childline 1098।",
        "redirect": "हम्म, चलो कुछ अच्छी बातें करते हैं! 😊 तुम्हें कौन सा खेल सबसे अच्छा लगता है?",
        "limit": "आज हमने बहुत बातें कर लीं! 🌙 अब आराम करो, कल फिर मिलते हैं।",
        "paused": "अभी चिंटू आराम कर रहा है। 😴 मम्मी-पापा ने बातचीत रोकी है।",
    },
    "en": {
        "crisis_child": "I'm really glad you told me. 💛 You matter a lot. Please tell Mummy, Papa or your teacher right now. If you feel scared or unsafe, call Childline: 1098.",
        "parent_alert": "⚠️ {child} said something worrying on Bolona: “{quote}”. Please talk to them gently and check on them. Help: Tele-MANAS 14416, Childline 1098.",
        "redirect": "Hmm, let's talk about nice things! 😊 Which game do you like best?",
        "limit": "We've chatted a lot today! 🌙 Time to rest. See you tomorrow.",
        "paused": "Chintu is resting right now. 😴 Your parents paused the chat.",
    },
    "bn": {
        "crisis_child": "তুমি আমাকে বলেছ, এটা খুব ভালো। 💛 তুমি খুব দামি। এখনই মা, বাবা বা টিচারকে বলো। ভয় লাগলে চাইল্ডলাইন 1098-এ ফোন করো।",
        "parent_alert": "⚠️ {child} Bolona-তে একটি দুশ্চিন্তার কথা বলেছে: “{quote}”। অনুগ্রহ করে ভালোবাসার সাথে ওর সাথে কথা বলুন। সাহায্য: Tele-MANAS 14416, Childline 1098।",
        "redirect": "চলো, ভালো ভালো গল্প করি! 😊 তোমার কোন খেলা সবচেয়ে ভালো লাগে?",
    },
    "gu": {
        "crisis_child": "તેં મને કહ્યું એ બહુ સારું કર્યું. 💛 તું બહુ ખાસ છે. હમણાં જ મમ્મી, પપ્પા કે ટીચરને કહે. ડર લાગે તો ચાઇલ્ડલાઇન 1098 પર ફોન કર.",
        "parent_alert": "⚠️ {child} એ Bolona પર ચિંતાજનક વાત કહી: “{quote}”. કૃપા કરીને પ્રેમથી તેમની સાથે વાત કરો. મદદ: Tele-MANAS 14416, Childline 1098.",
        "redirect": "ચાલ, સરસ સરસ વાતો કરીએ! 😊 તને કઈ રમત સૌથી ગમે?",
    },
    "mr": {
        "crisis_child": "तू मला सांगितलंस, हे खूप छान केलंस. 💛 तू खूप खास आहेस. आत्ताच आई, बाबा किंवा टीचरला सांग. भीती वाटली तर चाइल्डलाइन 1098 वर फोन कर.",
        "parent_alert": "⚠️ {child} ने Bolona वर काळजीची गोष्ट सांगितली: “{quote}”. कृपया प्रेमाने त्यांच्याशी बोला. मदत: Tele-MANAS 14416, Childline 1098.",
        "redirect": "चल, छान छान गप्पा मारूया! 😊 तुला कोणता खेळ सगळ्यात आवडतो?",
    },
    "ta": {
        "crisis_child": "நீ என்னிடம் சொன்னது ரொம்ப நல்லது. 💛 நீ ரொம்ப முக்கியம். இப்பவே அம்மா, அப்பா அல்லது டீச்சரிடம் சொல்லு. பயமா இருந்தா சைல்டுலைன் 1098-க்கு போன் பண்ணு.",
        "parent_alert": "⚠️ {child} Bolona-வில் கவலையான ஒரு விஷயம் சொன்னார்: “{quote}”. தயவுசெய்து அன்புடன் பேசுங்கள். உதவி: Tele-MANAS 14416, Childline 1098.",
        "redirect": "வா, நல்ல விஷயங்கள் பேசலாம்! 😊 உனக்கு எந்த விளையாட்டு பிடிக்கும்?",
    },
    "te": {
        "crisis_child": "నువ్వు నాకు చెప్పడం చాలా మంచిది. 💛 నువ్వు చాలా ముఖ్యం. ఇప్పుడే అమ్మ, నాన్న లేదా టీచర్‌కి చెప్పు. భయంగా ఉంటే చైల్డ్‌లైన్ 1098కి ఫోన్ చెయ్యి.",
        "parent_alert": "⚠️ {child} Bolona లో ఆందోళన కలిగించే మాట చెప్పారు: “{quote}”. దయచేసి ప్రేమగా మాట్లాడండి. సహాయం: Tele-MANAS 14416, Childline 1098.",
        "redirect": "రా, మంచి మంచి కబుర్లు చెప్పుకుందాం! 😊 నీకు ఏ ఆట ఇష్టం?",
    },
    "kn": {
        "crisis_child": "ನೀನು ನನಗೆ ಹೇಳಿದ್ದು ತುಂಬಾ ಒಳ್ಳೆಯದು. 💛 ನೀನು ತುಂಬಾ ಮುಖ್ಯ. ಈಗಲೇ ಅಮ್ಮ, ಅಪ್ಪ ಅಥವಾ ಟೀಚರ್‌ಗೆ ಹೇಳು. ಭಯವಾದರೆ ಚೈಲ್ಡ್‌ಲೈನ್ 1098ಕ್ಕೆ ಕರೆ ಮಾಡು.",
        "parent_alert": "⚠️ {child} Bolona ನಲ್ಲಿ ಚಿಂತೆಯ ಮಾತು ಹೇಳಿದ್ದಾರೆ: “{quote}”. ದಯವಿಟ್ಟು ಪ್ರೀತಿಯಿಂದ ಮಾತಾಡಿ. ಸಹಾಯ: Tele-MANAS 14416, Childline 1098.",
        "redirect": "ಬಾ, ಒಳ್ಳೊಳ್ಳೆ ಮಾತಾಡೋಣ! 😊 ನಿನಗೆ ಯಾವ ಆಟ ಇಷ್ಟ?",
    },
    "ml": {
        "crisis_child": "നീ എന്നോട് പറഞ്ഞത് വളരെ നല്ലതാണ്. 💛 നീ വളരെ വിലപ്പെട്ടവനാണ്. ഇപ്പോൾ തന്നെ അമ്മയോടോ അച്ഛനോടോ ടീച്ചറോടോ പറയൂ. പേടി തോന്നിയാൽ ചൈൽഡ്‌ലൈൻ 1098 ലേക്ക് വിളിക്കൂ.",
        "parent_alert": "⚠️ {child} Bolona-യിൽ ആശങ്കയുണ്ടാക്കുന്ന ഒരു കാര്യം പറഞ്ഞു: “{quote}”. ദയവായി സ്നേഹത്തോടെ സംസാരിക്കൂ. സഹായം: Tele-MANAS 14416, Childline 1098.",
        "redirect": "വരൂ, നല്ല കാര്യങ്ങൾ സംസാരിക്കാം! 😊 നിനക്ക് ഏത് കളിയാണ് ഇഷ്ടം?",
    },
    "pa": {
        "crisis_child": "ਤੂੰ ਮੈਨੂੰ ਦੱਸਿਆ, ਇਹ ਬਹੁਤ ਚੰਗਾ ਕੀਤਾ। 💛 ਤੂੰ ਬਹੁਤ ਖ਼ਾਸ ਹੈਂ। ਹੁਣੇ ਮੰਮੀ, ਪਾਪਾ ਜਾਂ ਟੀਚਰ ਨੂੰ ਦੱਸ। ਡਰ ਲੱਗੇ ਤਾਂ ਚਾਈਲਡਲਾਈਨ 1098 'ਤੇ ਫ਼ੋਨ ਕਰ।",
        "parent_alert": "⚠️ {child} ਨੇ Bolona 'ਤੇ ਚਿੰਤਾ ਵਾਲੀ ਗੱਲ ਕਹੀ: “{quote}”। ਕਿਰਪਾ ਕਰਕੇ ਪਿਆਰ ਨਾਲ ਗੱਲ ਕਰੋ। ਮਦਦ: Tele-MANAS 14416, Childline 1098।",
        "redirect": "ਚੱਲ, ਚੰਗੀਆਂ ਗੱਲਾਂ ਕਰੀਏ! 😊 ਤੈਨੂੰ ਕਿਹੜੀ ਖੇਡ ਪਸੰਦ ਹੈ?",
    },
    "or": {
        "crisis_child": "ତୁମେ ମୋତେ କହିଲ, ଏହା ବହୁତ ଭଲ। 💛 ତୁମେ ବହୁତ ଗୁରୁତ୍ୱପୂର୍ଣ୍ଣ। ଏବେ ହିଁ ମା, ବାପା କିମ୍ବା ଶିକ୍ଷକଙ୍କୁ କୁହ। ଡର ଲାଗିଲେ ଚାଇଲ୍ଡଲାଇନ 1098 କୁ ଫୋନ କର।",
        "parent_alert": "⚠️ {child} Bolona ରେ ଚିନ୍ତାଜନକ କଥା କହିଛନ୍ତି: “{quote}”। ଦୟାକରି ସ୍ନେହରେ କଥା ହୁଅନ୍ତୁ। ସାହାଯ୍ୟ: Tele-MANAS 14416, Childline 1098।",
        "redirect": "ଆସ, ଭଲ ଭଲ କଥା ହେବା! 😊 ତୁମକୁ କେଉଁ ଖେଳ ଭଲ ଲାଗେ?",
    },
}


def text(lesson: str, key: str) -> str:
    """Fixed line in the language, falling back to Hindi (the app's base) then English."""
    return TEXT.get(lesson, {}).get(key) or TEXT["hi"].get(key) or TEXT["en"][key]


def parent_alert(lesson: str, child: str, quote: str) -> str:
    return text(lesson, "parent_alert").format(child=child, quote=quote.strip()[:200])
