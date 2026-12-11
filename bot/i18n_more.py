"""More interface languages. Keys that are missing here fall back to English (see i18n.t)."""

LANG_NAMES = {
    "en": "🇬🇧 English", "hi": "🇮🇳 हिन्दी", "es": "🇪🇸 Español", "ar": "🇸🇦 العربية",
    "id": "🇮🇩 Indonesia", "ru": "🇷🇺 Русский", "pt": "🇧🇷 Português", "tr": "🇹🇷 Türkçe",
    "fr": "🇫🇷 Français", "bn": "🇧🇩 বাংলা",
}


def _lang(welcome, help_, ready, daily, custom, no_email, lang_set):
    return {
        "welcome": welcome, "help": help_, "ready": ready, "daily_block": daily,
        "custom_block": custom, "no_email": no_email, "lang_set": lang_set,
    }


MORE = {
    "es": _lang(
        "👋 <b>Bienvenido a Temp Mail Bot</b>\n\nObtén un correo temporal con un toque. Los correos y códigos OTP llegan aquí, en Telegram.\n\n"
        "📧 <b>New Email</b> - crear una dirección\n📥 <b>Inbox</b> - leer tus correos\n💎 <b>Premium</b> - más direcciones, adjuntos y más\n\n"
        "Consejo: <code>/new minombre</code> para un nombre personalizado. /lang para cambiar el idioma.",
        "ℹ️ <b>Ayuda</b>\n\n/new [nombre] - crear correo\n/inbox - bandeja actual\n/read [n] - leer un correo\n/delete - borrar el correo actual\n"
        "/my - todos tus correos\n/domains - dominios\n/profile - plan y uso\n/premium - mejorar\n/invite - enlace de invitación\n/lang - idioma\n"
        "/search - buscar en tus correos\n/block - bloquear remitente\n/settings - ajustes\n/support - soporte\n\n"
        "🆓 <b>Gratis</b>: {fda} direcciones nuevas al día, {fe} min de duración, {fd} correos al día.\n"
        "💎 <b>Premium</b>: {pa} direcciones, {pe} días de duración, correos ilimitados, adjuntos.\n\n"
        "⚠️ Nunca uses correo temporal para bancos o cuentas importantes.",
        "✅ <b>Tu correo temporal está listo</b>\n\n<code>{addr}</code>\n\n⏳ Caduca en {left}\nToca la dirección para copiarla. Los correos llegan aquí automáticamente.{note}",
        "⛔ <b>Límite diario alcanzado</b>\nEl plan gratis permite {n} direcciones nuevas cada 24 horas.\n\n⏳ Podrás crear otra en <b>{left}</b>.\n💎 O consigue Premium para direcciones ilimitadas.",
        "🔒 <b>Límite de nombre personalizado</b>\nEl plan gratis permite 1 nombre personalizado cada {days} días.\n\n⏳ Próximo nombre en <b>{left}</b>.\n💎 Premium = nombres ilimitados.",
        "No tienes ningún correo activo. Toca 📧 New Email.",
        "✅ Idioma cambiado a español.",
    ),
    "ar": _lang(
        "👋 <b>مرحبًا بك في Temp Mail Bot</b>\n\nاحصل على بريد مؤقت بنقرة واحدة. تصل الرسائل ورموز OTP إلى هنا في تيليجرام.\n\n"
        "📧 <b>New Email</b> - إنشاء عنوان\n📥 <b>Inbox</b> - قراءة رسائلك\n💎 <b>Premium</b> - عناوين أكثر ومرفقات\n\n"
        "نصيحة: <code>/new myname</code> لاسم مخصص. /lang لتغيير اللغة.",
        "ℹ️ <b>مساعدة</b>\n\n/new [الاسم] - إنشاء بريد\n/inbox - صندوق الوارد\n/read [n] - قراءة رسالة\n/delete - حذف البريد الحالي\n"
        "/my - كل بريدك\n/domains - النطاقات\n/profile - الخطة والاستخدام\n/premium - ترقية\n/invite - رابط الدعوة\n/lang - اللغة\n"
        "/search - بحث في رسائلك\n/block - حظر مرسل\n/settings - الإعدادات\n/support - الدعم\n\n"
        "🆓 <b>مجاني</b>: {fda} عناوين جديدة يوميًا، مدة {fe} دقيقة، {fd} رسائل يوميًا.\n"
        "💎 <b>Premium</b>: {pa} عنوانًا، مدة {pe} يومًا، رسائل غير محدودة، مرفقات.\n\n"
        "⚠️ لا تستخدم البريد المؤقت للبنوك أو الحسابات المهمة.",
        "✅ <b>بريدك المؤقت جاهز</b>\n\n<code>{addr}</code>\n\n⏳ ينتهي خلال {left}\nاضغط على العنوان لنسخه. تصل الرسائل هنا تلقائيًا.{note}",
        "⛔ <b>تم بلوغ الحد اليومي</b>\nالخطة المجانية تسمح بـ {n} عناوين جديدة كل 24 ساعة.\n\n⏳ يمكنك إنشاء التالي بعد <b>{left}</b>.\n💎 أو اشترك في Premium لعناوين غير محدودة.",
        "🔒 <b>حد الاسم المخصص</b>\nالخطة المجانية تسمح باسم مخصص واحد كل {days} يومًا.\n\n⏳ الاسم التالي بعد <b>{left}</b>.\n💎 Premium = أسماء غير محدودة.",
        "ليس لديك بريد نشط. اضغط 📧 New Email.",
        "✅ تم ضبط اللغة على العربية.",
    ),
    "id": _lang(
        "👋 <b>Selamat datang di Temp Mail Bot</b>\n\nDapatkan email sementara dengan satu ketukan. Email dan kode OTP masuk langsung ke Telegram.\n\n"
        "📧 <b>New Email</b> - buat alamat\n📥 <b>Inbox</b> - baca email\n💎 <b>Premium</b> - lebih banyak alamat dan lampiran\n\n"
        "Tips: <code>/new namaku</code> untuk nama khusus. /lang untuk ganti bahasa.",
        "ℹ️ <b>Bantuan</b>\n\n/new [nama] - buat email\n/inbox - kotak masuk\n/read [n] - baca email\n/delete - hapus email saat ini\n"
        "/my - semua email\n/domains - domain\n/profile - paket dan penggunaan\n/premium - upgrade\n/invite - tautan undangan\n/lang - bahasa\n"
        "/search - cari email\n/block - blokir pengirim\n/settings - pengaturan\n/support - bantuan\n\n"
        "🆓 <b>Gratis</b>: {fda} alamat baru per hari, masa aktif {fe} menit, {fd} email per hari.\n"
        "💎 <b>Premium</b>: {pa} alamat, masa aktif {pe} hari, email tanpa batas, lampiran.\n\n"
        "⚠️ Jangan pakai email sementara untuk bank atau akun penting.",
        "✅ <b>Email sementara Anda siap</b>\n\n<code>{addr}</code>\n\n⏳ Kedaluwarsa dalam {left}\nKetuk alamat untuk menyalin. Email masuk otomatis ke sini.{note}",
        "⛔ <b>Batas harian tercapai</b>\nPaket gratis hanya boleh {n} alamat baru per 24 jam.\n\n⏳ Anda bisa membuat lagi dalam <b>{left}</b>.\n💎 Atau ambil Premium untuk alamat tanpa batas.",
        "🔒 <b>Batas nama khusus</b>\nPaket gratis hanya boleh 1 nama khusus setiap {days} hari.\n\n⏳ Nama khusus berikutnya dalam <b>{left}</b>.\n💎 Premium = nama khusus tanpa batas.",
        "Anda belum punya email aktif. Ketuk 📧 New Email.",
        "✅ Bahasa diatur ke Indonesia.",
    ),
    "ru": _lang(
        "👋 <b>Добро пожаловать в Temp Mail Bot</b>\n\nПолучите временную почту одним нажатием. Письма и коды OTP приходят прямо в Telegram.\n\n"
        "📧 <b>New Email</b> - создать адрес\n📥 <b>Inbox</b> - читать письма\n💎 <b>Premium</b> - больше адресов и вложения\n\n"
        "Совет: <code>/new имя</code> для своего имени. /lang - сменить язык.",
        "ℹ️ <b>Помощь</b>\n\n/new [имя] - создать почту\n/inbox - входящие\n/read [n] - прочитать письмо\n/delete - удалить текущую почту\n"
        "/my - вся ваша почта\n/domains - домены\n/profile - тариф и использование\n/premium - улучшить\n/invite - реферальная ссылка\n/lang - язык\n"
        "/search - поиск по письмам\n/block - заблокировать отправителя\n/settings - настройки\n/support - поддержка\n\n"
        "🆓 <b>Бесплатно</b>: {fda} новых адресов в день, срок {fe} мин, {fd} писем в день.\n"
        "💎 <b>Premium</b>: {pa} адресов, срок {pe} дн., письма без лимита, вложения.\n\n"
        "⚠️ Не используйте временную почту для банков и важных аккаунтов.",
        "✅ <b>Ваша временная почта готова</b>\n\n<code>{addr}</code>\n\n⏳ Истекает через {left}\nНажмите на адрес, чтобы скопировать. Письма приходят сюда автоматически.{note}",
        "⛔ <b>Дневной лимит исчерпан</b>\nБесплатный тариф: {n} новых адресов за 24 часа.\n\n⏳ Следующий адрес можно создать через <b>{left}</b>.\n💎 Или возьмите Premium для безлимита.",
        "🔒 <b>Лимит своих имён</b>\nБесплатный тариф: 1 своё имя раз в {days} дн.\n\n⏳ Следующее имя через <b>{left}</b>.\n💎 Premium = имена без ограничений.",
        "У вас нет активной почты. Нажмите 📧 New Email.",
        "✅ Язык: русский.",
    ),
    "pt": _lang(
        "👋 <b>Bem-vindo ao Temp Mail Bot</b>\n\nCrie um e-mail temporário com um toque. E-mails e códigos OTP chegam aqui, no Telegram.\n\n"
        "📧 <b>New Email</b> - criar endereço\n📥 <b>Inbox</b> - ler e-mails\n💎 <b>Premium</b> - mais endereços e anexos\n\n"
        "Dica: <code>/new meunome</code> para um nome personalizado. /lang para mudar o idioma.",
        "ℹ️ <b>Ajuda</b>\n\n/new [nome] - criar e-mail\n/inbox - caixa de entrada\n/read [n] - ler um e-mail\n/delete - apagar o e-mail atual\n"
        "/my - todos os seus e-mails\n/domains - domínios\n/profile - plano e uso\n/premium - melhorar\n/invite - link de convite\n/lang - idioma\n"
        "/search - buscar nos e-mails\n/block - bloquear remetente\n/settings - configurações\n/support - suporte\n\n"
        "🆓 <b>Grátis</b>: {fda} endereços novos por dia, validade de {fe} min, {fd} e-mails por dia.\n"
        "💎 <b>Premium</b>: {pa} endereços, validade de {pe} dias, e-mails ilimitados, anexos.\n\n"
        "⚠️ Nunca use e-mail temporário para bancos ou contas importantes.",
        "✅ <b>Seu e-mail temporário está pronto</b>\n\n<code>{addr}</code>\n\n⏳ Expira em {left}\nToque no endereço para copiar. Os e-mails chegam aqui automaticamente.{note}",
        "⛔ <b>Limite diário atingido</b>\nO plano grátis permite {n} endereços novos a cada 24 horas.\n\n⏳ Você poderá criar outro em <b>{left}</b>.\n💎 Ou assine o Premium para endereços ilimitados.",
        "🔒 <b>Limite de nome personalizado</b>\nO plano grátis permite 1 nome personalizado a cada {days} dias.\n\n⏳ Próximo nome em <b>{left}</b>.\n💎 Premium = nomes ilimitados.",
        "Você não tem e-mail ativo. Toque em 📧 New Email.",
        "✅ Idioma definido para português.",
    ),
    "tr": _lang(
        "👋 <b>Temp Mail Bot'a hoş geldiniz</b>\n\nTek dokunuşla geçici e-posta alın. E-postalar ve OTP kodları doğrudan Telegram'a gelir.\n\n"
        "📧 <b>New Email</b> - adres oluştur\n📥 <b>Inbox</b> - e-postaları oku\n💎 <b>Premium</b> - daha fazla adres ve ek\n\n"
        "İpucu: özel ad için <code>/new adim</code>. Dil için /lang.",
        "ℹ️ <b>Yardım</b>\n\n/new [ad] - e-posta oluştur\n/inbox - gelen kutusu\n/read [n] - e-posta oku\n/delete - mevcut e-postayı sil\n"
        "/my - tüm e-postalar\n/domains - alan adları\n/profile - plan ve kullanım\n/premium - yükselt\n/invite - davet bağlantısı\n/lang - dil\n"
        "/search - e-postalarda ara\n/block - göndereni engelle\n/settings - ayarlar\n/support - destek\n\n"
        "🆓 <b>Ücretsiz</b>: günde {fda} yeni adres, {fe} dk süre, günde {fd} e-posta.\n"
        "💎 <b>Premium</b>: {pa} adres, {pe} gün süre, sınırsız e-posta, ekler.\n\n"
        "⚠️ Geçici e-postayı bankalar veya önemli hesaplar için kullanmayın.",
        "✅ <b>Geçici e-postanız hazır</b>\n\n<code>{addr}</code>\n\n⏳ {left} içinde sona erer\nKopyalamak için adrese dokunun. E-postalar buraya otomatik gelir.{note}",
        "⛔ <b>Günlük sınıra ulaşıldı</b>\nÜcretsiz plan 24 saatte {n} yeni adrese izin verir.\n\n⏳ Bir sonrakini <b>{left}</b> sonra oluşturabilirsiniz.\n💎 Ya da sınırsız adres için Premium alın.",
        "🔒 <b>Özel ad sınırı</b>\nÜcretsiz plan {days} günde 1 özel ada izin verir.\n\n⏳ Sonraki özel ad <b>{left}</b> sonra.\n💎 Premium = sınırsız özel ad.",
        "Etkin e-postanız yok. 📧 New Email'e dokunun.",
        "✅ Dil Türkçe olarak ayarlandı.",
    ),
    "fr": _lang(
        "👋 <b>Bienvenue sur Temp Mail Bot</b>\n\nObtenez un e-mail temporaire en un geste. Les e-mails et codes OTP arrivent ici, dans Telegram.\n\n"
        "📧 <b>New Email</b> - créer une adresse\n📥 <b>Inbox</b> - lire vos e-mails\n💎 <b>Premium</b> - plus d'adresses et pièces jointes\n\n"
        "Astuce : <code>/new monnom</code> pour un nom personnalisé. /lang pour changer de langue.",
        "ℹ️ <b>Aide</b>\n\n/new [nom] - créer un e-mail\n/inbox - boîte de réception\n/read [n] - lire un e-mail\n/delete - supprimer l'e-mail actuel\n"
        "/my - tous vos e-mails\n/domains - domaines\n/profile - offre et usage\n/premium - améliorer\n/invite - lien de parrainage\n/lang - langue\n"
        "/search - chercher dans vos e-mails\n/block - bloquer un expéditeur\n/settings - réglages\n/support - assistance\n\n"
        "🆓 <b>Gratuit</b> : {fda} nouvelles adresses par jour, durée {fe} min, {fd} e-mails par jour.\n"
        "💎 <b>Premium</b> : {pa} adresses, durée {pe} jours, e-mails illimités, pièces jointes.\n\n"
        "⚠️ N'utilisez jamais un e-mail temporaire pour une banque ou un compte important.",
        "✅ <b>Votre e-mail temporaire est prêt</b>\n\n<code>{addr}</code>\n\n⏳ Expire dans {left}\nTouchez l'adresse pour la copier. Les e-mails arrivent ici automatiquement.{note}",
        "⛔ <b>Limite quotidienne atteinte</b>\nL'offre gratuite autorise {n} nouvelles adresses par 24 heures.\n\n⏳ Vous pourrez en créer une autre dans <b>{left}</b>.\n💎 Ou passez Premium pour des adresses illimitées.",
        "🔒 <b>Limite de nom personnalisé</b>\nL'offre gratuite autorise 1 nom personnalisé tous les {days} jours.\n\n⏳ Prochain nom dans <b>{left}</b>.\n💎 Premium = noms illimités.",
        "Vous n'avez aucun e-mail actif. Touchez 📧 New Email.",
        "✅ Langue réglée sur le français.",
    ),
    "bn": _lang(
        "👋 <b>Temp Mail Bot-এ স্বাগতম</b>\n\nএক ট্যাপে অস্থায়ী ইমেইল নিন। ইমেইল ও OTP কোড সরাসরি এখানে টেলিগ্রামে আসবে।\n\n"
        "📧 <b>New Email</b> - ঠিকানা তৈরি করুন\n📥 <b>Inbox</b> - ইমেইল পড়ুন\n💎 <b>Premium</b> - আরও ঠিকানা ও অ্যাটাচমেন্ট\n\n"
        "টিপ: নিজের নামের জন্য <code>/new myname</code>। ভাষা বদলাতে /lang।",
        "ℹ️ <b>সাহায্য</b>\n\n/new [নাম] - ইমেইল তৈরি\n/inbox - ইনবক্স\n/read [n] - ইমেইল পড়ুন\n/delete - বর্তমান ইমেইল মুছুন\n"
        "/my - সব ইমেইল\n/domains - ডোমেইন\n/profile - প্ল্যান ও ব্যবহার\n/premium - আপগ্রেড\n/invite - রেফারেল লিংক\n/lang - ভাষা\n"
        "/search - ইমেইলে খুঁজুন\n/block - প্রেরক ব্লক করুন\n/settings - সেটিংস\n/support - সহায়তা\n\n"
        "🆓 <b>ফ্রি</b>: দিনে {fda}টি নতুন ঠিকানা, {fe} মিনিট মেয়াদ, দিনে {fd}টি ইমেইল।\n"
        "💎 <b>Premium</b>: {pa}টি ঠিকানা, {pe} দিন মেয়াদ, সীমাহীন ইমেইল, অ্যাটাচমেন্ট।\n\n"
        "⚠️ ব্যাংক বা গুরুত্বপূর্ণ অ্যাকাউন্টের জন্য অস্থায়ী ইমেইল ব্যবহার করবেন না।",
        "✅ <b>আপনার অস্থায়ী ইমেইল তৈরি</b>\n\n<code>{addr}</code>\n\n⏳ {left} পরে মেয়াদ শেষ\nকপি করতে ঠিকানায় ট্যাপ করুন। ইমেইল এখানে নিজে থেকেই আসবে।{note}",
        "⛔ <b>দৈনিক সীমা শেষ</b>\nফ্রি প্ল্যানে ২৪ ঘণ্টায় {n}টি নতুন ঠিকানা পাওয়া যায়।\n\n⏳ পরের ঠিকানা বানাতে পারবেন <b>{left}</b> পরে।\n💎 অথবা সীমাহীন ঠিকানার জন্য Premium নিন।",
        "🔒 <b>নিজের নামের সীমা</b>\nফ্রি প্ল্যানে প্রতি {days} দিনে ১টি নিজের নাম।\n\n⏳ পরের নাম <b>{left}</b> পরে।\n💎 Premium = সীমাহীন নাম।",
        "আপনার কোনো সক্রিয় ইমেইল নেই। 📧 New Email চাপুন।",
        "✅ ভাষা বাংলা করা হয়েছে।",
    ),
}
