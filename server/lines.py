"""Short spoken lines, kept as templates so every step stays short and checkable.

Hindi, Punjabi and English are written by hand. Sarvam Translate makes the others
from the English line.
"""

LINES = {
    "hi-IN": {
        "scroll_to": "थोड़ा ऊपर खिसकाइए, {label} मिलेगा।",
        "scroll_up_to": "थोड़ा नीचे खिसकाइए, {label} मिलेगा।",
        "home": "होम बटन दबाइए।",
        "point": "{label} दबाइए।",
        "here": "यहाँ दबाइए।",
        "back": "पीछे जाइए।",
        "type": "यहाँ दबाकर लिखिए।",
        "slider": "इसे धीरे-धीरे खिसकाइए, जब तक ठीक न लगे।",
        "money_page": "यह पैसों वाला पेज है। यहाँ मैं मदद नहीं करता।",
        "scroll": "स्क्रीन को थोड़ा ऊपर खिसकाइए।",
        "scroll_up": "स्क्रीन को थोड़ा नीचे खिसकाइए।",
        "done": "हो गया।",
        "repeat": "फिर से बोलिए।",
        "lost": "यह मुझसे नहीं हो पाया। किसी घर वाले से पूछ लीजिए, या मुझे दूसरे शब्दों में बताइए।",
        "restart": "चलिए, दूसरे तरीके से करते हैं। होम बटन दबाइए।",
        "trouble": "मैं अभी जवाब नहीं दे पा रहा। थोड़ी देर में फिर बोलिए।",
        "check": "यह बदल गया। अब ठीक है?",
        "finished": "क्या आपका काम हो गया?",
        "stop": "ठीक है।",
        "money": "पैसे {label} से भेजते हैं।",
        "really": "क्या आप सच में {label} दबाना चाहते हैं?",
        "scam": "यह धोखा लगता है।",
        "scam_do": "जवाब मत दीजिए, फ़ोन मत कीजिए, और कोई लिंक मत दबाइए।",
        "unsure": "इस मैसेज का मुझे पक्का पता नहीं। कुछ भी करने से पहले घर में किसी को दिखा लीजिए।",
        "no_signs": "मुझे इसमें धोखे की कोई निशानी नहीं दिखी। फिर भी कोड या PIN किसी को मत बताइए।",
    },
    "pa-IN": {
        "scroll_to": "ਥੋੜ੍ਹਾ ਉੱਪਰ ਖਿਸਕਾਓ, {label} ਮਿਲੇਗਾ।",
        "scroll_up_to": "ਥੋੜ੍ਹਾ ਹੇਠਾਂ ਖਿਸਕਾਓ, {label} ਮਿਲੇਗਾ।",
        "home": "ਹੋਮ ਬਟਨ ਦਬਾਓ।",
        "point": "{label} ਦਬਾਓ।",
        "here": "ਇੱਥੇ ਦਬਾਓ।",
        "back": "ਪਿੱਛੇ ਜਾਓ।",
        "type": "ਇੱਥੇ ਦਬਾ ਕੇ ਲਿਖੋ।",
        "slider": "ਇਸਨੂੰ ਹੌਲੀ-ਹੌਲੀ ਖਿਸਕਾਓ, ਜਦੋਂ ਤੱਕ ਠੀਕ ਨਾ ਲੱਗੇ।",
        "money_page": "ਇਹ ਪੈਸਿਆਂ ਵਾਲਾ ਪੇਜ ਹੈ। ਇੱਥੇ ਮੈਂ ਮਦਦ ਨਹੀਂ ਕਰਦਾ।",
        "scroll": "ਸਕ੍ਰੀਨ ਨੂੰ ਥੋੜ੍ਹਾ ਉੱਪਰ ਖਿਸਕਾਓ।",
        "scroll_up": "ਸਕ੍ਰੀਨ ਨੂੰ ਥੋੜ੍ਹਾ ਹੇਠਾਂ ਖਿਸਕਾਓ।",
        "done": "ਹੋ ਗਿਆ।",
        "repeat": "ਫਿਰ ਤੋਂ ਬੋਲੋ।",
        "lost": "ਇਹ ਮੇਰੇ ਤੋਂ ਨਹੀਂ ਹੋ ਸਕਿਆ। ਘਰ ਵਿੱਚ ਕਿਸੇ ਤੋਂ ਪੁੱਛ ਲਓ, ਜਾਂ ਮੈਨੂੰ ਹੋਰ ਸ਼ਬਦਾਂ ਵਿੱਚ ਦੱਸੋ।",
        "restart": "ਚਲੋ, ਹੋਰ ਤਰੀਕੇ ਨਾਲ ਕਰਦੇ ਹਾਂ। ਹੋਮ ਬਟਨ ਦਬਾਓ।",
        "trouble": "ਮੈਂ ਹੁਣੇ ਜਵਾਬ ਨਹੀਂ ਦੇ ਪਾ ਰਿਹਾ। ਥੋੜ੍ਹੀ ਦੇਰ ਬਾਅਦ ਫਿਰ ਬੋਲੋ।",
        "check": "ਇਹ ਬਦਲ ਗਿਆ। ਹੁਣ ਠੀਕ ਹੈ?",
        "finished": "ਕੀ ਤੁਹਾਡਾ ਕੰਮ ਹੋ ਗਿਆ?",
        "stop": "ਠੀਕ ਹੈ।",
        "money": "ਪੈਸੇ {label} ਨਾਲ ਭੇਜਦੇ ਹਨ।",
        "really": "ਕੀ ਤੁਸੀਂ ਸੱਚਮੁੱਚ {label} ਦਬਾਉਣਾ ਚਾਹੁੰਦੇ ਹੋ?",
        "scam": "ਇਹ ਧੋਖਾ ਲੱਗਦਾ ਹੈ।",
        "scam_do": "ਜਵਾਬ ਨਾ ਦਿਓ, ਫ਼ੋਨ ਨਾ ਕਰੋ, ਅਤੇ ਕੋਈ ਲਿੰਕ ਨਾ ਦਬਾਓ।",
        "unsure": "ਇਸ ਮੈਸੇਜ ਦਾ ਮੈਨੂੰ ਪੱਕਾ ਪਤਾ ਨਹੀਂ। ਕੁਝ ਵੀ ਕਰਨ ਤੋਂ ਪਹਿਲਾਂ ਘਰ ਵਿੱਚ ਕਿਸੇ ਨੂੰ ਦਿਖਾ ਲਓ।",
        "no_signs": "ਮੈਨੂੰ ਇਸ ਵਿੱਚ ਧੋਖੇ ਦੀ ਕੋਈ ਨਿਸ਼ਾਨੀ ਨਹੀਂ ਦਿਸੀ। ਫਿਰ ਵੀ ਕੋਡ ਜਾਂ PIN ਕਿਸੇ ਨੂੰ ਨਾ ਦੱਸੋ।",
    },
    "en-IN": {
        "scroll_to": "Slide up a little. You'll see {label}.",
        "scroll_up_to": "Slide down a little. You'll see {label}.",
        "home": "Press the home button.",
        "point": "Press {label}.",
        "here": "Press here.",
        "back": "Go back.",
        "type": "Press here and write.",
        "slider": "Slide this slowly until it looks right.",
        "money_page": "This page is about money. I don't help here.",
        "scroll": "Slide the screen up a little.",
        "scroll_up": "Slide the screen down a little.",
        "done": "Done.",
        "repeat": "Please say that again.",
        "lost": "I couldn't do this one. Ask someone at home, or tell me in different words.",
        "restart": "Let's try another way. Press the home button.",
        "trouble": "I can't answer right now. Please ask again in a little while.",
        "check": "That's changed. Is it okay now?",
        "finished": "Is it sorted now?",
        "stop": "Okay.",
        "money": "{label} is the app for sending money.",
        "really": "Do you really want to press {label}?",
        "scam": "This looks like a scam.",
        "scam_do": "Don't reply, don't call, and don't press any link.",
        "unsure": "I'm not sure about this message. Show it to someone at home before you do anything.",
        "no_signs": "I can't see any warning signs. Still, never tell anyone a code or PIN.",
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
