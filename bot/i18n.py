"""English / Hindi texts for the main screens."""

CREDIT = "⚡ Fast & free temporary email"

S = {
    "en": {
        "welcome": (
            "👋 <b>Welcome to Temp Mail Bot</b>\n\n"
            "Get a disposable email in one tap. Mails (and OTP codes) arrive right here in Telegram.\n\n"
            "📧 <b>New Email</b> - create an address\n"
            "📥 <b>Inbox</b> - read your mails\n"
            "💎 <b>Premium</b> - unlimited addresses, Gmail/Outlook/Hotmail, attachments\n\n"
            "Tip: <code>/new myname</code> for a custom name. /lang to change language."
        ),
        "help": (
            "ℹ️ <b>Help</b>\n\n"
            "/new [name] - create email\n/inbox - current inbox\n/read [n] - read a mail\n"
            "/delete - delete current email\n"
            "/my - all your emails\n/domains - available domains\n/profile - plan &amp; usage\n"
            "/premium - upgrade\n/invite - referral link\n/lang - language\n"
            "/export - export mails (Premium)\n/apikey - API key (Pro/Business)\n"
            "/search - search your mails\n/block - block a sender\n/settings - settings\n/redeem - coupon code\n/mydata - your data\n/faq - questions\n/support - contact support\n\n"
            "🆓 <b>Free</b>: {fda} new addresses/day, {fe} min expiry, {fd} mails/day, OTP detection, "
            "1 custom name per {fc} days.\n"
            "💎 <b>Premium</b>: {pa} addresses, {pe} days expiry, unlimited mails, Gmail/Outlook/Hotmail, "
            "attachments, verify-link buttons, faster refresh, export, API access.\n\n"
            "⚠️ Never use temp mail for banking or important accounts."
        ),
        "ready": (
            "✅ <b>Your temp email is ready</b>\n\n<code>{addr}</code>\n\n"
            "⏳ Expires in {left}\nTap the address to copy. Mails arrive here automatically.{note}"
        ),
        "daily_block": (
            "⛔ <b>Daily limit reached</b>\nFree plan allows {n} new addresses per 24 hours.\n\n"
            "⏳ You can create the next one in <b>{left}</b>.\n"
            "💎 Or get Premium for unlimited addresses."
        ),
        "custom_block": (
            "🔒 <b>Custom name limit</b>\nFree plan allows only 1 custom name every {days} days.\n\n"
            "⏳ Next custom name in <b>{left}</b>.\n"
            "💎 Premium = unlimited custom names. (You can still use 📧 New Email without a name.)"
        ),
        "no_email": "You have no active email. Tap 📧 New Email.",
        "lang_set": "✅ Language set to English.",
    },
    "hi": {
        "welcome": (
            "👋 <b>Temp Mail Bot में आपका स्वागत है</b>\n\n"
            "एक टैप में अस्थायी ईमेल पाएं। मेल और OTP सीधे यहीं Telegram में आएंगे।\n\n"
            "📧 <b>New Email</b> - नया पता बनाएं\n"
            "📥 <b>Inbox</b> - मेल पढ़ें\n"
            "💎 <b>Premium</b> - अनलिमिटेड पते, Gmail/Outlook/Hotmail, अटैचमेंट\n\n"
            "टिप: कस्टम नाम के लिए <code>/new myname</code>। भाषा बदलने के लिए /lang।"
        ),
        "help": (
            "ℹ️ <b>मदद</b>\n\n"
            "/new [नाम] - ईमेल बनाएं\n/inbox - मौजूदा इनबॉक्स\n/read [n] - मेल पढ़ें\n"
            "/delete - मौजूदा ईमेल हटाएं\n"
            "/my - आपके सभी ईमेल\n/domains - उपलब्ध डोमेन\n/profile - प्लान और उपयोग\n"
            "/premium - अपग्रेड\n/invite - रेफरल लिंक\n/lang - भाषा\n"
            "/export - मेल एक्सपोर्ट (Premium)\n/apikey - API key (Pro/Business)\n"
            "/search - मेल खोजें\n/block - सेंडर ब्लॉक\n/settings - सेटिंग्स\n/redeem - कूपन कोड\n/mydata - आपका डेटा\n/faq - सवाल\n/support - सपोर्ट से संपर्क\n\n"
            "🆓 <b>फ्री</b>: रोज़ {fda} नए पते, {fe} मिनट एक्सपायरी, रोज़ {fd} मेल, OTP पहचान, "
            "हर {fc} दिन में 1 कस्टम नाम।\n"
            "💎 <b>Premium</b>: {pa} पते, {pe} दिन एक्सपायरी, अनलिमिटेड मेल, Gmail/Outlook/Hotmail, "
            "अटैचमेंट, वेरिफाई-लिंक बटन, तेज़ रिफ्रेश, एक्सपोर्ट, API।\n\n"
            "⚠️ बैंकिंग या ज़रूरी अकाउंट के लिए टेम्प मेल कभी इस्तेमाल न करें।"
        ),
        "ready": (
            "✅ <b>आपका टेम्प ईमेल तैयार है</b>\n\n<code>{addr}</code>\n\n"
            "⏳ {left} में एक्सपायर होगा\nपता कॉपी करने के लिए उस पर टैप करें। मेल अपने आप यहीं आएंगे।{note}"
        ),
        "daily_block": (
            "⛔ <b>डेली लिमिट पूरी हो गई</b>\nफ्री प्लान में 24 घंटे में {n} नए पते बन सकते हैं।\n\n"
            "⏳ अगला पता <b>{left}</b> बाद बना पाएंगे।\n"
            "💎 या अनलिमिटेड के लिए Premium लें।"
        ),
        "custom_block": (
            "🔒 <b>कस्टम नाम की लिमिट</b>\nफ्री प्लान में हर {days} दिन में सिर्फ 1 कस्टम नाम मिलता है।\n\n"
            "⏳ अगला कस्टम नाम <b>{left}</b> बाद।\n"
            "💎 Premium में अनलिमिटेड कस्टम नाम। (बिना नाम के 📧 New Email अभी भी चलेगा।)"
        ),
        "no_email": "आपका कोई एक्टिव ईमेल नहीं है। 📧 New Email दबाएं।",
        "lang_set": "✅ भाषा हिन्दी कर दी गई।",
    },
}


from .i18n_more import LANG_NAMES, MORE  # noqa: E402

S.update(MORE)


def t(lang: str, key: str, **kw) -> str:
    text = S.get(lang, S["en"]).get(key) or S["en"][key]
    return text.format(**kw) if kw else text
