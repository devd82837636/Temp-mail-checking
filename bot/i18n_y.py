"""Texts for keyboard, Profile, Invite, Settings, FAQ and Privacy in 10 languages (same layout as i18n_x)."""
from .i18n_x import LANG

KEYS = ("k_new k_inbox k_my k_prem k_prof k_inv "
        "p_title p_plan p_free p_till p_act p_new p_24 p_custom p_avail p_used p_mails p_ref p_unl p_up "
        "i_title i_reward i_share "
        "s_title s_silent s_quiet s_auto s_sum s_block s_lang s_tap on off b_silent b_quiet b_auto b_sum b_block b_lang saved "
        "faq privacy").split()

_RAW = {}
_RAW["en"] = r"""📧 New Email
📥 Inbox
📋 My Emails
💎 Premium
👤 Profile
🎁 Invite
Profile
Plan
Free
till {d}
Active addresses
New addresses
last 24h
Custom name
available
used (1 per 30 days)
Mails today
Referrals
unlimited
Upgrade
Invite friends
Every friend who joins gives you +{d} days Premium (max {m} friends).
Share the bot with your friends!
Settings
Silent mail alerts
Quiet hours (11 PM - 7 AM IST)
Auto-delete address after an OTP arrives
Daily summary (11 PM IST)
Blocked senders
Language
Tap a button to change it.
ON
OFF
Silent
Quiet hours
Auto-delete
Summary
Blocked list
Language
Saved
❓ <b>FAQ</b>\n\n<b>The mail did not arrive. What now?</b>\nWait a minute, then tap 🔄 Refresh in 📥 Inbox. Some websites block temp-mail domains: create another address with a different provider.\n\n<b>How long does an address live?</b>\nFree: {fe} minutes (you can extend it). Premium: {pe} days.\n\n<b>Can I send mail from it?</b>\nNo. Temp addresses only receive mail.\n\n<b>Can others read my inbox?</b>\nSome providers use public inboxes. Use a random name and never use temp mail for important accounts.\n\n<b>I want fewer notifications.</b>\n/settings → Silent mode or Quiet hours.\n\n<b>How do I stop spam from one sender?</b>\n/block address@example.com\n\nMore: /help · Support: /support
🔒 <b>Privacy</b>\n\n• We store your Telegram ID, name, your temp addresses and their mails, only to show them to you.\n• Mails of a deleted or expired address are removed within 7 days.\n• We never read or sell your mails. Do not use temp mail for banking or important accounts.\n• /mydata sends you a file with everything stored about you.\n• To delete your data, contact /support."""
_RAW["hi"] = r"""📧 नया ईमेल
📥 इनबॉक्स
📋 मेरे ईमेल
💎 प्रीमियम
👤 प्रोफ़ाइल
🎁 इनवाइट
प्रोफ़ाइल
प्लान
फ़्री
{d} तक
सक्रिय पते
नए पते
पिछले 24 घंटे
कस्टम नाम
उपलब्ध
इस्तेमाल हो चुका (30 दिन में 1)
आज के मेल
रेफ़रल
असीमित
अपग्रेड
दोस्तों को बुलाएँ
हर दोस्त के जुड़ने पर आपको +{d} दिन Premium मिलेगा (अधिकतम {m} दोस्त)।
बॉट अपने दोस्तों के साथ शेयर करें!
सेटिंग्स
साइलेंट मेल अलर्ट
शांत घंटे (रात 11 से सुबह 7 IST)
OTP आने पर पता अपने आप हटाएँ
रोज़ का सारांश (रात 11 IST)
ब्लॉक किए गए भेजने वाले
भाषा
बदलने के लिए बटन दबाएँ।
चालू
बंद
साइलेंट
शांत घंटे
ऑटो-डिलीट
सारांश
ब्लॉक सूची
भाषा
सेव हो गया
❓ <b>अक्सर पूछे सवाल</b>\n\n<b>मेल नहीं आया, अब क्या करें?</b>\nएक मिनट रुककर 📥 इनबॉक्स में 🔄 रिफ्रेश दबाएँ। कुछ वेबसाइट टेम्प-मेल डोमेन रोकती हैं: दूसरी सेवा से नया पता बनाएँ।\n\n<b>पता कितने समय चलता है?</b>\nFree: {fe} मिनट (बढ़ा सकते हैं)। Premium: {pe} दिन।\n\n<b>क्या इससे मेल भेज सकते हैं?</b>\nनहीं। टेम्प पते सिर्फ़ मेल रिसीव करते हैं।\n\n<b>क्या दूसरे मेरा इनबॉक्स पढ़ सकते हैं?</b>\nकुछ सेवाओं के इनबॉक्स सार्वजनिक होते हैं। रैंडम नाम रखें और ज़रूरी खातों के लिए टेम्प मेल न इस्तेमाल करें।\n\n<b>नोटिफ़िकेशन कम चाहिए।</b>\n/settings → साइलेंट या शांत घंटे।\n\n<b>एक भेजने वाले का स्पैम कैसे रोकूँ?</b>\n/block address@example.com\n\nऔर: /help · सपोर्ट: /support
🔒 <b>प्राइवेसी</b>\n\n• हम आपका Telegram ID, नाम, टेम्प पते और उनके मेल सिर्फ़ आपको दिखाने के लिए रखते हैं।\n• हटाए या एक्सपायर हुए पते के मेल 7 दिन में मिट जाते हैं।\n• हम आपके मेल न पढ़ते हैं, न बेचते हैं। बैंकिंग या ज़रूरी खातों के लिए टेम्प मेल न इस्तेमाल करें।\n• /mydata आपके सारे स्टोर डेटा की फ़ाइल भेजता है।\n• डेटा हटवाने के लिए /support से संपर्क करें।"""
_RAW["id"] = r"""📧 Email Baru
📥 Kotak Masuk
📋 Email Saya
💎 Premium
👤 Profil
🎁 Undang
Profil
Paket
Gratis
sampai {d}
Alamat aktif
Alamat baru
24 jam terakhir
Nama kustom
tersedia
terpakai (1 per 30 hari)
Email hari ini
Undangan
tanpa batas
Upgrade
Undang teman
Setiap teman yang bergabung memberi Anda +{d} hari Premium (maks {m} teman).
Bagikan bot ini ke teman Anda!
Pengaturan
Notifikasi email senyap
Jam tenang (23.00 - 07.00 IST)
Hapus alamat otomatis setelah OTP masuk
Ringkasan harian (23.00 IST)
Pengirim diblokir
Bahasa
Ketuk tombol untuk mengubah.
AKTIF
MATI
Senyap
Jam tenang
Hapus otomatis
Ringkasan
Daftar blokir
Bahasa
Tersimpan
❓ <b>FAQ</b>\n\n<b>Email tidak masuk. Bagaimana?</b>\nTunggu semenit, lalu ketuk 🔄 Segarkan di 📥 Kotak Masuk. Beberapa situs memblokir domain email sementara: buat alamat lain dengan layanan berbeda.\n\n<b>Berapa lama alamat aktif?</b>\nGratis: {fe} menit (bisa diperpanjang). Premium: {pe} hari.\n\n<b>Bisa kirim email dari sini?</b>\nTidak. Alamat sementara hanya menerima email.\n\n<b>Apakah orang lain bisa membaca kotak masuk saya?</b>\nBeberapa layanan memakai kotak masuk publik. Pakai nama acak dan jangan gunakan email sementara untuk akun penting.\n\n<b>Saya ingin notifikasi lebih sedikit.</b>\n/settings → Senyap atau Jam tenang.\n\n<b>Cara menghentikan spam dari satu pengirim?</b>\n/block address@example.com\n\nLainnya: /help · Bantuan: /support
🔒 <b>Privasi</b>\n\n• Kami menyimpan ID Telegram, nama, alamat sementara dan emailnya, hanya untuk ditampilkan kepada Anda.\n• Email dari alamat yang dihapus atau kedaluwarsa dihapus dalam 7 hari.\n• Kami tidak pernah membaca atau menjual email Anda. Jangan pakai email sementara untuk bank atau akun penting.\n• /mydata mengirim file berisi semua data Anda.\n• Untuk menghapus data, hubungi /support."""
_RAW["fr"] = r"""📧 Nouvelle adresse
📥 Réception
📋 Mes adresses
💎 Premium
👤 Profil
🎁 Inviter
Profil
Offre
Gratuit
jusqu’au {d}
Adresses actives
Nouvelles adresses
dernières 24 h
Nom personnalisé
disponible
utilisé (1 par 30 jours)
Mails aujourd’hui
Parrainages
illimité
Passer Premium
Inviter des amis
Chaque ami qui rejoint vous offre +{d} jours Premium (max {m} amis).
Partagez le bot avec vos amis !
Réglages
Alertes silencieuses
Heures calmes (23 h - 7 h IST)
Supprimer l’adresse après un code OTP
Résumé quotidien (23 h IST)
Expéditeurs bloqués
Langue
Touchez un bouton pour changer.
OUI
NON
Silencieux
Heures calmes
Suppression auto
Résumé
Liste noire
Langue
Enregistré
❓ <b>FAQ</b>\n\n<b>Le mail n’est pas arrivé. Que faire ?</b>\nAttendez une minute puis touchez 🔄 Actualiser dans 📥 Réception. Certains sites bloquent les domaines temporaires : créez une autre adresse avec un autre service.\n\n<b>Combien de temps vit une adresse ?</b>\nGratuit : {fe} minutes (prolongeable). Premium : {pe} jours.\n\n<b>Puis-je envoyer des mails ?</b>\nNon. Les adresses temporaires ne font que recevoir.\n\n<b>Les autres peuvent-ils lire ma boîte ?</b>\nCertains services ont des boîtes publiques. Utilisez un nom aléatoire et jamais pour des comptes importants.\n\n<b>Je veux moins de notifications.</b>\n/settings → Silencieux ou Heures calmes.\n\n<b>Comment bloquer un expéditeur ?</b>\n/block address@example.com\n\nPlus : /help · Support : /support
🔒 <b>Confidentialité</b>\n\n• Nous gardons votre ID Telegram, votre nom, vos adresses temporaires et leurs mails, uniquement pour vous les montrer.\n• Les mails d’une adresse supprimée ou expirée sont effacés sous 7 jours.\n• Nous ne lisons ni ne vendons vos mails. N’utilisez pas de mail temporaire pour la banque ou des comptes importants.\n• /mydata vous envoie un fichier avec toutes vos données.\n• Pour supprimer vos données, contactez /support."""
_RAW["es"] = r"""📧 Nuevo correo
📥 Bandeja
📋 Mis correos
💎 Premium
👤 Perfil
🎁 Invitar
Perfil
Plan
Gratis
hasta {d}
Direcciones activas
Direcciones nuevas
últimas 24 h
Nombre personalizado
disponible
usado (1 cada 30 días)
Correos hoy
Invitados
ilimitado
Mejorar
Invitar amigos
Cada amigo que se une te da +{d} días de Premium (máx. {m} amigos).
¡Comparte el bot con tus amigos!
Ajustes
Avisos silenciosos
Horas de silencio (23:00 - 07:00 IST)
Borrar dirección tras recibir un OTP
Resumen diario (23:00 IST)
Remitentes bloqueados
Idioma
Pulsa un botón para cambiarlo.
SÍ
NO
Silencio
Horas de silencio
Auto-borrado
Resumen
Lista de bloqueo
Idioma
Guardado
❓ <b>Preguntas frecuentes</b>\n\n<b>El correo no llegó. ¿Qué hago?</b>\nEspera un minuto y pulsa 🔄 Actualizar en 📥 Bandeja. Algunas webs bloquean dominios temporales: crea otra dirección con otro servicio.\n\n<b>¿Cuánto dura una dirección?</b>\nGratis: {fe} minutos (ampliable). Premium: {pe} días.\n\n<b>¿Puedo enviar correos?</b>\nNo. Las direcciones temporales solo reciben.\n\n<b>¿Otros pueden leer mi bandeja?</b>\nAlgunos servicios usan bandejas públicas. Usa un nombre aleatorio y nunca para cuentas importantes.\n\n<b>Quiero menos notificaciones.</b>\n/settings → Silencio u Horas de silencio.\n\n<b>¿Cómo bloqueo a un remitente?</b>\n/block address@example.com\n\nMás: /help · Soporte: /support
🔒 <b>Privacidad</b>\n\n• Guardamos tu ID de Telegram, nombre, direcciones temporales y sus correos, solo para mostrártelos.\n• Los correos de una dirección eliminada o caducada se borran en 7 días.\n• Nunca leemos ni vendemos tus correos. No uses correo temporal para bancos o cuentas importantes.\n• /mydata te envía un archivo con todos tus datos.\n• Para borrar tus datos, contacta con /support."""
_RAW["ar"] = r"""📧 بريد جديد
📥 الوارد
📋 بريدي
💎 بريميوم
👤 الملف الشخصي
🎁 دعوة
الملف الشخصي
الخطة
مجاني
حتى {d}
العناوين النشطة
عناوين جديدة
آخر 24 ساعة
اسم مخصص
متاح
مستخدم (مرة كل 30 يوماً)
رسائل اليوم
الدعوات
غير محدود
ترقية
ادعُ أصدقاءك
كل صديق ينضم يمنحك +{d} أيام Premium (حتى {m} أصدقاء).
شارك البوت مع أصدقائك!
الإعدادات
تنبيهات صامتة
ساعات الهدوء (11 م - 7 ص IST)
حذف العنوان بعد وصول OTP
ملخص يومي (11 م IST)
المرسلون المحظورون
اللغة
اضغط زراً للتغيير.
مفعّل
متوقف
صامت
ساعات الهدوء
حذف تلقائي
الملخص
قائمة الحظر
اللغة
تم الحفظ
❓ <b>الأسئلة الشائعة</b>\n\n<b>لم تصل الرسالة. ماذا أفعل؟</b>\nانتظر دقيقة ثم اضغط 🔄 تحديث في 📥 الوارد. بعض المواقع تحظر النطاقات المؤقتة: أنشئ عنواناً آخر بخدمة مختلفة.\n\n<b>كم يعيش العنوان؟</b>\nمجاني: {fe} دقيقة (قابلة للتمديد). Premium: {pe} يوماً.\n\n<b>هل أستطيع الإرسال منه؟</b>\nلا. العناوين المؤقتة تستقبل فقط.\n\n<b>هل يستطيع الآخرون قراءة بريدي؟</b>\nبعض الخدمات صناديقها عامة. استخدم اسماً عشوائياً ولا تستخدمه لحسابات مهمة.\n\n<b>أريد إشعارات أقل.</b>\n/settings ← صامت أو ساعات الهدوء.\n\n<b>كيف أوقف رسائل مرسل معين؟</b>\n/block address@example.com\n\nالمزيد: /help · الدعم: /support
🔒 <b>الخصوصية</b>\n\n• نحفظ معرّف تيليجرام واسمك وعناوينك المؤقتة ورسائلها فقط لنعرضها لك.\n• رسائل العنوان المحذوف أو المنتهي تُحذف خلال 7 أيام.\n• لا نقرأ رسائلك ولا نبيعها. لا تستخدم البريد المؤقت للبنوك أو الحسابات المهمة.\n• /mydata يرسل لك ملفاً بكل بياناتك.\n• لحذف بياناتك تواصل مع /support."""
_RAW["ru"] = r"""📧 Новый адрес
📥 Входящие
📋 Мои адреса
💎 Premium
👤 Профиль
🎁 Пригласить
Профиль
Тариф
Бесплатный
до {d}
Активные адреса
Новые адреса
за 24 часа
Свой адрес
доступно
использовано (1 раз в 30 дней)
Писем сегодня
Приглашённые
без лимита
Улучшить
Пригласить друзей
За каждого друга +{d} дн. Premium (максимум {m} друзей).
Поделитесь ботом с друзьями!
Настройки
Беззвучные уведомления
Тихие часы (23:00 - 07:00 IST)
Удалять адрес после получения OTP
Ежедневная сводка (23:00 IST)
Заблокированные отправители
Язык
Нажмите кнопку, чтобы изменить.
ВКЛ
ВЫКЛ
Беззвучно
Тихие часы
Автоудаление
Сводка
Чёрный список
Язык
Сохранено
❓ <b>FAQ</b>\n\n<b>Письмо не пришло. Что делать?</b>\nПодождите минуту и нажмите 🔄 Обновить во 📥 Входящих. Некоторые сайты блокируют временные домены: создайте адрес в другом сервисе.\n\n<b>Сколько живёт адрес?</b>\nБесплатно: {fe} мин. (можно продлить). Premium: {pe} дн.\n\n<b>Можно ли отправлять письма?</b>\nНет. Временные адреса только принимают письма.\n\n<b>Могут ли другие читать мои письма?</b>\nУ некоторых сервисов ящики общедоступны. Берите случайное имя и не используйте для важных аккаунтов.\n\n<b>Хочу меньше уведомлений.</b>\n/settings → Беззвучно или Тихие часы.\n\n<b>Как остановить спам от отправителя?</b>\n/block address@example.com\n\nЕщё: /help · Поддержка: /support
🔒 <b>Конфиденциальность</b>\n\n• Мы храним ваш Telegram ID, имя, временные адреса и их письма только чтобы показывать вам.\n• Письма удалённого или истёкшего адреса стираются в течение 7 дней.\n• Мы не читаем и не продаём ваши письма. Не используйте временную почту для банков и важных аккаунтов.\n• /mydata присылает файл со всеми вашими данными.\n• Чтобы удалить данные, напишите в /support."""
_RAW["pt"] = r"""📧 Novo e-mail
📥 Caixa de entrada
📋 Meus e-mails
💎 Premium
👤 Perfil
🎁 Convidar
Perfil
Plano
Grátis
até {d}
Endereços ativos
Novos endereços
últimas 24 h
Nome personalizado
disponível
usado (1 a cada 30 dias)
E-mails hoje
Convites
ilimitado
Fazer upgrade
Convide amigos
Cada amigo que entra dá +{d} dias de Premium (máx. {m} amigos).
Compartilhe o bot com seus amigos!
Configurações
Alertas silenciosos
Horário de silêncio (23h - 7h IST)
Apagar endereço após chegar um OTP
Resumo diário (23h IST)
Remetentes bloqueados
Idioma
Toque num botão para alterar.
LIGADO
DESLIGADO
Silencioso
Horário de silêncio
Apagar auto
Resumo
Lista de bloqueio
Idioma
Salvo
❓ <b>Perguntas frequentes</b>\n\n<b>O e-mail não chegou. E agora?</b>\nEspere um minuto e toque em 🔄 Atualizar na 📥 Caixa de entrada. Alguns sites bloqueiam domínios temporários: crie outro endereço com outro serviço.\n\n<b>Quanto tempo dura um endereço?</b>\nGrátis: {fe} minutos (pode prolongar). Premium: {pe} dias.\n\n<b>Posso enviar e-mails?</b>\nNão. Endereços temporários só recebem.\n\n<b>Outros podem ler minha caixa?</b>\nAlguns serviços têm caixas públicas. Use um nome aleatório e nunca para contas importantes.\n\n<b>Quero menos notificações.</b>\n/settings → Silencioso ou Horário de silêncio.\n\n<b>Como bloquear um remetente?</b>\n/block address@example.com\n\nMais: /help · Suporte: /support
🔒 <b>Privacidade</b>\n\n• Guardamos seu ID do Telegram, nome, endereços temporários e seus e-mails, apenas para mostrá-los a você.\n• E-mails de um endereço apagado ou expirado são removidos em 7 dias.\n• Nunca lemos nem vendemos seus e-mails. Não use e-mail temporário para bancos ou contas importantes.\n• /mydata envia um arquivo com todos os seus dados.\n• Para apagar seus dados, fale com /support."""
_RAW["tr"] = r"""📧 Yeni E-posta
📥 Gelen Kutusu
📋 E-postalarım
💎 Premium
👤 Profil
🎁 Davet
Profil
Plan
Ücretsiz
{d} tarihine kadar
Aktif adresler
Yeni adresler
son 24 saat
Özel ad
kullanılabilir
kullanıldı (30 günde 1)
Bugünkü e-postalar
Davetler
sınırsız
Yükselt
Arkadaşlarını davet et
Katılan her arkadaş +{d} gün Premium kazandırır (en fazla {m} arkadaş).
Botu arkadaşlarınla paylaş!
Ayarlar
Sessiz e-posta bildirimleri
Sessiz saatler (23:00 - 07:00 IST)
OTP gelince adresi otomatik sil
Günlük özet (23:00 IST)
Engellenen göndericiler
Dil
Değiştirmek için bir düğmeye dokunun.
AÇIK
KAPALI
Sessiz
Sessiz saatler
Otomatik sil
Özet
Engel listesi
Dil
Kaydedildi
❓ <b>SSS</b>\n\n<b>E-posta gelmedi. Ne yapmalıyım?</b>\nBir dakika bekleyip 📥 Gelen Kutusu’nda 🔄 Yenile’ye dokunun. Bazı siteler geçici alan adlarını engeller: başka bir servisle yeni adres oluşturun.\n\n<b>Adres ne kadar yaşar?</b>\nÜcretsiz: {fe} dakika (uzatılabilir). Premium: {pe} gün.\n\n<b>Buradan e-posta gönderebilir miyim?</b>\nHayır. Geçici adresler yalnızca alır.\n\n<b>Başkaları gelen kutumu okuyabilir mi?</b>\nBazı servislerde kutular herkese açıktır. Rastgele ad kullanın, önemli hesaplar için kullanmayın.\n\n<b>Daha az bildirim istiyorum.</b>\n/settings → Sessiz veya Sessiz saatler.\n\n<b>Bir göndericiyi nasıl engellerim?</b>\n/block address@example.com\n\nDaha fazla: /help · Destek: /support
🔒 <b>Gizlilik</b>\n\n• Telegram kimliğinizi, adınızı, geçici adreslerinizi ve e-postalarını yalnızca size göstermek için saklarız.\n• Silinen veya süresi dolan adresin e-postaları 7 gün içinde silinir.\n• E-postalarınızı asla okumaz veya satmayız. Banka ya da önemli hesaplar için geçici e-posta kullanmayın.\n• /mydata, sizinle ilgili tüm verileri içeren bir dosya gönderir.\n• Verilerinizi sildirmek için /support ile iletişime geçin."""
_RAW["bn"] = r"""📧 নতুন ইমেইল
📥 ইনবক্স
📋 আমার ইমেইল
💎 প্রিমিয়াম
👤 প্রোফাইল
🎁 ইনভাইট
প্রোফাইল
প্ল্যান
ফ্রি
{d} পর্যন্ত
সক্রিয় ঠিকানা
নতুন ঠিকানা
গত 24 ঘণ্টা
কাস্টম নাম
পাওয়া যাবে
ব্যবহৃত (30 দিনে 1টি)
আজকের মেইল
রেফারেল
সীমাহীন
আপগ্রেড
বন্ধুদের ইনভাইট করুন
প্রতিটি বন্ধু যোগ দিলে +{d} দিন Premium পাবেন (সর্বোচ্চ {m} বন্ধু)।
বটটি বন্ধুদের সঙ্গে শেয়ার করুন!
সেটিংস
নীরব মেইল অ্যালার্ট
শান্ত সময় (রাত 11 - সকাল 7 IST)
OTP এলে ঠিকানা নিজে থেকে মুছুন
দৈনিক সারাংশ (রাত 11 IST)
ব্লক করা প্রেরক
ভাষা
বদলাতে একটি বোতাম চাপুন।
চালু
বন্ধ
নীরব
শান্ত সময়
অটো-ডিলিট
সারাংশ
ব্লক তালিকা
ভাষা
সেভ হয়েছে
❓ <b>সাধারণ প্রশ্ন</b>\n\n<b>মেইল আসেনি। এখন কী করব?</b>\nএক মিনিট অপেক্ষা করে 📥 ইনবক্সে 🔄 রিফ্রেশ চাপুন। কিছু সাইট অস্থায়ী ডোমেইন আটকায়: অন্য পরিষেবায় নতুন ঠিকানা বানান।\n\n<b>ঠিকানা কতক্ষণ থাকে?</b>\nFree: {fe} মিনিট (বাড়ানো যায়)। Premium: {pe} দিন।\n\n<b>এখান থেকে মেইল পাঠানো যায়?</b>\nনা। অস্থায়ী ঠিকানা শুধু মেইল গ্রহণ করে।\n\n<b>অন্যরা কি আমার ইনবক্স পড়তে পারে?</b>\nকিছু পরিষেবার ইনবক্স সবার জন্য খোলা। এলোমেলো নাম দিন, গুরুত্বপূর্ণ অ্যাকাউন্টে ব্যবহার করবেন না।\n\n<b>কম নোটিফিকেশন চাই।</b>\n/settings → নীরব বা শান্ত সময়।\n\n<b>একজন প্রেরকের স্প্যাম কীভাবে থামাব?</b>\n/block address@example.com\n\nআরও: /help · সাপোর্ট: /support
🔒 <b>গোপনীয়তা</b>\n\n• আমরা আপনার Telegram ID, নাম, অস্থায়ী ঠিকানা ও তাদের মেইল শুধু আপনাকে দেখানোর জন্য রাখি।\n• মুছে ফেলা বা মেয়াদ শেষ ঠিকানার মেইল 7 দিনের মধ্যে মুছে যায়।\n• আমরা আপনার মেইল পড়ি না, বিক্রিও করি না। ব্যাংক বা গুরুত্বপূর্ণ অ্যাকাউন্টে অস্থায়ী মেইল ব্যবহার করবেন না।\n• /mydata আপনার সব সংরক্ষিত তথ্যের একটি ফাইল পাঠায়।\n• তথ্য মুছতে /support-এ যোগাযোগ করুন।"""

TEXT = {lang: dict(zip(KEYS, (x.replace("\\n", "\n") for x in raw.split("\n")))) for lang, raw in _RAW.items()}


def ty(key: str, lang: str | None = None, **kw) -> str:
    text = TEXT.get(lang or LANG.get(), TEXT["en"]).get(key) or TEXT["en"][key]
    return text.format(**kw) if kw else text


def labels(key: str) -> set:
    """Every language's version of a keyboard label, so a button works in any language."""
    return {t[key] for t in TEXT.values()}
