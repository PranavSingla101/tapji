"""Short spoken lines, kept as templates so every step stays short and checkable.

Hindi, Punjabi and English are written by hand. Sarvam Translate makes the others
from the English line.
"""

LINES = {
    "hi-IN": {
        "scroll_to": "थोड़ा ऊपर खिसकाइए, {label} मिलेगा।",
        "scroll_up_to": "थोड़ा नीचे खिसकाइए, {label} मिलेगा।",
        "back_first": "पहले यहाँ से पीछे जाइए।",
        "back_dead": "यहाँ नहीं है। पीछे जाइए।",
        "home_first": "पहले होम बटन दबाइए।",
        "here_more": "यहाँ दबाइए, जब तक ठीक न लगे।",
        "great": "बहुत बढ़िया! और कुछ हो तो बटन दबाकर बताइए।",
        "point": "{label} दबाइए।",
        "here": "यहाँ दबाइए।",
        "back": "कोई बात नहीं। पीछे जाइए।",
        "scroll": "स्क्रीन को थोड़ा ऊपर खिसकाइए।",
        "scroll_up": "स्क्रीन को थोड़ा नीचे खिसकाइए।",
        "done": "हो गया।",
        "repeat": "फिर से बोलिए।",
        "lost": "मुझे सही बटन नहीं मिल रहा।",
        "stop": "ठीक है।",
        "money": "पैसे {label} से भेजते हैं।",
        "no_money_app": "मुझे यहाँ पैसे भेजने वाला ऐप नहीं दिख रहा। घरवालों से पूछिए।",
    },
    "pa-IN": {
        "scroll_to": "ਥੋੜ੍ਹਾ ਉੱਪਰ ਖਿਸਕਾਓ, {label} ਮਿਲੇਗਾ।",
        "scroll_up_to": "ਥੋੜ੍ਹਾ ਹੇਠਾਂ ਖਿਸਕਾਓ, {label} ਮਿਲੇਗਾ।",
        "back_first": "ਪਹਿਲਾਂ ਇੱਥੋਂ ਪਿੱਛੇ ਜਾਓ।",
        "back_dead": "ਇੱਥੇ ਨਹੀਂ ਹੈ। ਪਿੱਛੇ ਜਾਓ।",
        "home_first": "ਪਹਿਲਾਂ ਹੋਮ ਬਟਨ ਦਬਾਓ।",
        "here_more": "ਇੱਥੇ ਦਬਾਓ, ਜਦੋਂ ਤੱਕ ਠੀਕ ਨਾ ਲੱਗੇ।",
        "great": "ਬਹੁਤ ਵਧੀਆ! ਹੋਰ ਕੁਝ ਹੋਵੇ ਤਾਂ ਬਟਨ ਦਬਾ ਕੇ ਦੱਸੋ।",
        "point": "{label} ਦਬਾਓ।",
        "here": "ਇੱਥੇ ਦਬਾਓ।",
        "back": "ਕੋਈ ਗੱਲ ਨਹੀਂ। ਪਿੱਛੇ ਜਾਓ।",
        "scroll": "ਸਕ੍ਰੀਨ ਨੂੰ ਥੋੜ੍ਹਾ ਉੱਪਰ ਖਿਸਕਾਓ।",
        "scroll_up": "ਸਕ੍ਰੀਨ ਨੂੰ ਥੋੜ੍ਹਾ ਹੇਠਾਂ ਖਿਸਕਾਓ।",
        "done": "ਹੋ ਗਿਆ।",
        "repeat": "ਫਿਰ ਤੋਂ ਬੋਲੋ।",
        "lost": "ਮੈਨੂੰ ਸਹੀ ਬਟਨ ਨਹੀਂ ਮਿਲ ਰਿਹਾ।",
        "stop": "ਠੀਕ ਹੈ।",
        "money": "ਪੈਸੇ {label} ਨਾਲ ਭੇਜਦੇ ਹਨ।",
        "no_money_app": "ਮੈਨੂੰ ਇੱਥੇ ਪੈਸੇ ਭੇਜਣ ਵਾਲਾ ਐਪ ਨਹੀਂ ਦਿਖ ਰਿਹਾ। ਘਰਦਿਆਂ ਤੋਂ ਪੁੱਛੋ।",
    },
    "en-IN": {
        "scroll_to": "Slide up a little. You'll see {label}.",
        "scroll_up_to": "Slide down a little. You'll see {label}.",
        "back_first": "First, go back from here.",
        "back_dead": "It's not here. Go back.",
        "home_first": "First, press the home button.",
        "here_more": "Press here until it looks right.",
        "great": "Great! If you need anything else, press the button and tell me.",
        "point": "Press {label}.",
        "here": "Press here.",
        "back": "No problem. Go back.",
        "scroll": "Slide the screen up a little.",
        "scroll_up": "Slide the screen down a little.",
        "done": "Done.",
        "repeat": "Please say that again.",
        "lost": "I can't find the right button.",
        "stop": "Okay.",
        "money": "{label} is the app for sending money.",
        "no_money_app": "I can't see an app for sending money here. Ask your family.",
    },
}

LANGUAGES = {
    "hi-IN": "Hindi", "pa-IN": "Punjabi", "en-IN": "English", "bn-IN": "Bengali",
    "gu-IN": "Gujarati", "kn-IN": "Kannada", "ml-IN": "Malayalam", "mr-IN": "Marathi",
    "od-IN": "Odia", "ta-IN": "Tamil", "te-IN": "Telugu",
}

VOICES = {
    "hi-IN": "ritu_hi_customer", "pa-IN": "anand_pa_customer", "en-IN": "simran_en_customer",
    "bn-IN": "roopa_bn_conversational", "gu-IN": "pooja_gu_customer",
    "kn-IN": "chaitra_kn_conversation", "ml-IN": "sreejith_ml_customer",
    "mr-IN": "ishita_mr_conversational", "od-IN": "ipsita_or_customer",
    "ta-IN": "gokul_ta_narration", "te-IN": "kavitha_te_conversation",
}


def line(language: str, key: str, label: str = "") -> str | None:
    """The written line, or None if this language doesn't have one yet."""
    text = LINES.get(language, {}).get(key)
    return text.replace("{label}", label) if text else None
