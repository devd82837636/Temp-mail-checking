"""Texts for daily screens in 10 languages. One line per key, in the order of KEYS."""
from contextvars import ContextVar

LANG: ContextVar[str] = ContextVar("lang", default="en")  # set per update by AccessMiddleware

KEYS = ("inbox left empty latest refresh extend delete pin unpin nomail my none delq yes cancel cancelled deleted "
        "open block deladdr busy help ob1 ob2 ob3 skip next create skipped choose "
        "top topnone rank link topbtn ci streak already reward").split()

_RAW = {
"en": r"""Inbox
{t} left
No mails yet. New mails appear here automatically.
Latest {n} mail(s):
Refresh
Extend
Delete
Pin
Unpin
Mail not received?
Your emails
No active emails. Tap 📧 New Email.
Delete this email? It will stop receiving mails.
Yes, delete
Cancel
Cancelled.
Deleted
Open full mail
Block sender
Delete address
This mail service is busy right now. Please try again, or use ⚡ Auto.
1. Wait a minute, then refresh.\n2. Press "Resend code" on the website.\n3. Some sites block temp domains: pick another service below.\n\nAt your address limit? Delete this one first.
<b>Step 1/3: Get an email</b>\n\nTap 📧 New Email and pick ⚡ Auto.
<b>Step 2/3: Receive your code</b>\n\nPaste the address on any website. Mails and OTPs arrive here.
<b>Step 3/3: More tools</b>\n\n/settings /search /checkin /premium
Skip
Next
Create my email
Skipped. Tap 📧 New Email when ready.
Choose a mail service:
Top referrers
No referrals yet. Be the first!
Your rank: #{r} · referrals: {n}
Your link:
Leaderboard
Daily check-in
Streak: {n}/7
You already checked in today. Come back tomorrow.
7 days done! 1 day of Premium added.""",
"hi": r"""इनबॉक्स
{t} बाकी
अभी कोई मेल नहीं। नए मेल यहाँ अपने आप दिखेंगे।
ताज़ा {n} मेल:
रिफ्रेश
समय बढ़ाएँ
हटाएँ
पिन करें
अनपिन
मेल नहीं आया?
आपके ईमेल
कोई एक्टिव ईमेल नहीं। 📧 New Email दबाएँ।
यह ईमेल हटाएँ? इस पर मेल आना बंद हो जाएगा।
हाँ, हटाएँ
रद्द करें
रद्द किया गया।
हटा दिया
पूरा मेल खोलें
भेजने वाले को ब्लॉक करें
पता हटाएँ
यह मेल सेवा अभी व्यस्त है। दोबारा कोशिश करें या ⚡ Auto चुनें।
1. एक मिनट रुककर रिफ्रेश करें।\n2. वेबसाइट पर "Resend code" दबाएँ।\n3. कुछ साइटें टेम्प डोमेन रोकती हैं: नीचे दूसरी सेवा चुनें।\n\nलिमिट पूरी है? पहले यह पता हटाएँ।
<b>स्टेप 1/3: ईमेल लें</b>\n\n📧 New Email दबाकर ⚡ Auto चुनें।
<b>स्टेप 2/3: कोड पाएँ</b>\n\nयह पता किसी भी वेबसाइट पर डालें। मेल और OTP यहीं आएँगे।
<b>स्टेप 3/3: और सुविधाएँ</b>\n\n/settings /search /checkin /premium
छोड़ें
आगे
मेरा ईमेल बनाएँ
छोड़ दिया। जब चाहें 📧 New Email दबाएँ।
मेल सेवा चुनें:
टॉप रेफ़रर
अभी कोई रेफ़रल नहीं। पहले आप बनें!
आपकी रैंक: #{r} · रेफ़रल: {n}
आपका लिंक:
लीडरबोर्ड
डेली चेक-इन
स्ट्रीक: {n}/7
आज का चेक-इन हो चुका है। कल आएँ।
7 दिन पूरे! 1 दिन का Premium मिल गया।""",
"id": r"""Kotak masuk
sisa {t}
Belum ada email. Email baru muncul otomatis di sini.
{n} email terbaru:
Segarkan
Perpanjang
Hapus
Sematkan
Lepas
Email tidak masuk?
Email Anda
Tidak ada email aktif. Ketuk 📧 New Email.
Hapus email ini? Email tidak akan diterima lagi.
Ya, hapus
Batal
Dibatalkan.
Dihapus
Buka email lengkap
Blokir pengirim
Hapus alamat
Layanan email sedang sibuk. Coba lagi atau pakai ⚡ Auto.
1. Tunggu semenit lalu segarkan.\n2. Tekan "Kirim ulang kode" di situs.\n3. Sebagian situs memblokir domain sementara: pilih layanan lain di bawah.\n\nBatas alamat penuh? Hapus yang ini dulu.
<b>Langkah 1/3: Buat email</b>\n\nKetuk 📧 New Email lalu pilih ⚡ Auto.
<b>Langkah 2/3: Terima kode</b>\n\nTempel alamat di situs mana pun. Email dan OTP masuk ke sini.
<b>Langkah 3/3: Fitur lain</b>\n\n/settings /search /checkin /premium
Lewati
Lanjut
Buat email saya
Dilewati. Ketuk 📧 New Email kapan saja.
Pilih layanan email:
Pengundang teratas
Belum ada undangan. Jadilah yang pertama!
Peringkat Anda: #{r} · undangan: {n}
Tautan Anda:
Peringkat
Check-in harian
Beruntun: {n}/7
Anda sudah check-in hari ini. Kembali besok.
7 hari selesai! Premium 1 hari ditambahkan.""",
"fr": r"""Boîte de réception
{t} restant
Aucun mail. Les nouveaux apparaissent ici automatiquement.
{n} derniers mails :
Actualiser
Prolonger
Supprimer
Épingler
Désépingler
Mail non reçu ?
Vos adresses
Aucune adresse active. Touchez 📧 New Email.
Supprimer cette adresse ? Elle ne recevra plus rien.
Oui, supprimer
Annuler
Annulé.
Supprimée
Ouvrir le mail
Bloquer l’expéditeur
Supprimer l’adresse
Ce service est occupé. Réessayez ou utilisez ⚡ Auto.
1. Attendez une minute puis actualisez.\n2. Touchez « Renvoyer le code » sur le site.\n3. Certains sites bloquent les domaines temporaires : choisissez un autre service.\n\nLimite atteinte ? Supprimez d’abord celle-ci.
<b>Étape 1/3 : une adresse</b>\n\nTouchez 📧 New Email puis ⚡ Auto.
<b>Étape 2/3 : votre code</b>\n\nCollez l’adresse sur un site. Mails et codes arrivent ici.
<b>Étape 3/3 : autres outils</b>\n\n/settings /search /checkin /premium
Passer
Suivant
Créer mon adresse
Passé. Touchez 📧 New Email quand vous voulez.
Choisissez un service :
Meilleurs parrains
Aucun parrainage. Soyez le premier !
Votre rang : #{r} · parrainages : {n}
Votre lien :
Classement
Pointage du jour
Série : {n}/7
Déjà pointé aujourd’hui. Revenez demain.
7 jours réussis ! 1 jour Premium ajouté.""",
"es": r"""Bandeja de entrada
quedan {t}
Aún no hay correos. Los nuevos aparecen aquí solos.
Últimos {n} correos:
Actualizar
Ampliar
Eliminar
Fijar
Desfijar
¿No llegó el correo?
Tus correos
No hay correos activos. Pulsa 📧 New Email.
¿Eliminar este correo? Dejará de recibir mensajes.
Sí, eliminar
Cancelar
Cancelado.
Eliminado
Abrir correo
Bloquear remitente
Eliminar dirección
El servicio está ocupado. Inténtalo de nuevo o usa ⚡ Auto.
1. Espera un minuto y actualiza.\n2. Pulsa "Reenviar código" en la web.\n3. Algunas webs bloquean dominios temporales: elige otro servicio.\n\n¿Llegaste al límite? Elimina primero esta.
<b>Paso 1/3: crea un correo</b>\n\nPulsa 📧 New Email y elige ⚡ Auto.
<b>Paso 2/3: recibe tu código</b>\n\nPega la dirección en cualquier web. Correos y códigos llegan aquí.
<b>Paso 3/3: más funciones</b>\n\n/settings /search /checkin /premium
Omitir
Siguiente
Crear mi correo
Omitido. Pulsa 📧 New Email cuando quieras.
Elige un servicio:
Mejores invitadores
Aún no hay invitados. ¡Sé el primero!
Tu puesto: #{r} · invitados: {n}
Tu enlace:
Clasificación
Registro diario
Racha: {n}/7
Ya te registraste hoy. Vuelve mañana.
¡7 días! Se añadió 1 día de Premium.""",
"ar": r"""صندوق الوارد
متبقٍ {t}
لا رسائل بعد. تظهر الرسائل الجديدة هنا تلقائياً.
أحدث الرسائل ({n}):
تحديث
تمديد
حذف
تثبيت
إلغاء التثبيت
لم تصل الرسالة؟
عناوينك
لا توجد عناوين نشطة. اضغط 📧 New Email.
حذف هذا العنوان؟ لن يستقبل رسائل بعدها.
نعم، احذف
إلغاء
تم الإلغاء.
تم الحذف
فتح الرسالة
حظر المرسل
حذف العنوان
الخدمة مشغولة الآن. حاول مجدداً أو استخدم ⚡ Auto.
1. انتظر دقيقة ثم حدّث.\n2. اضغط «إعادة إرسال الرمز» في الموقع.\n3. بعض المواقع تحظر العناوين المؤقتة: اختر خدمة أخرى.\n\nوصلت للحد؟ احذف هذا العنوان أولاً.
<b>الخطوة 1/3: احصل على بريد</b>\n\nاضغط 📧 New Email واختر ⚡ Auto.
<b>الخطوة 2/3: استلم الرمز</b>\n\nالصق العنوان في أي موقع. تصل الرسائل والرموز هنا.
<b>الخطوة 3/3: أدوات أخرى</b>\n\n/settings /search /checkin /premium
تخطّي
التالي
أنشئ بريدي
تم التخطي. اضغط 📧 New Email متى شئت.
اختر خدمة البريد:
أفضل الداعين
لا دعوات بعد. كن الأول!
ترتيبك: #{r} · الدعوات: {n}
رابطك:
المتصدرون
تسجيل يومي
السلسلة: {n}/7
سجّلت اليوم بالفعل. عد غداً.
أكملت 7 أيام! أُضيف يوم Premium.""",
"ru": r"""Входящие
осталось {t}
Писем пока нет. Новые появятся здесь сами.
Последние письма ({n}):
Обновить
Продлить
Удалить
Закрепить
Открепить
Письмо не пришло?
Ваши адреса
Нет активных адресов. Нажмите 📧 New Email.
Удалить этот адрес? Письма на него перестанут приходить.
Да, удалить
Отмена
Отменено.
Удалено
Открыть письмо
Заблокировать отправителя
Удалить адрес
Почтовый сервис занят. Повторите или выберите ⚡ Auto.
1. Подождите минуту и обновите.\n2. Нажмите «Отправить код ещё раз» на сайте.\n3. Некоторые сайты блокируют временные домены: выберите другой сервис.\n\nДостигнут лимит? Сначала удалите этот адрес.
<b>Шаг 1/3: получите адрес</b>\n\nНажмите 📧 New Email и выберите ⚡ Auto.
<b>Шаг 2/3: получите код</b>\n\nВставьте адрес на любом сайте. Письма и коды придут сюда.
<b>Шаг 3/3: другие функции</b>\n\n/settings /search /checkin /premium
Пропустить
Далее
Создать адрес
Пропущено. Нажмите 📧 New Email, когда будете готовы.
Выберите сервис:
Лучшие по приглашениям
Приглашений пока нет. Станьте первым!
Ваше место: #{r} · приглашений: {n}
Ваша ссылка:
Рейтинг
Ежедневная отметка
Серия: {n}/7
Сегодня вы уже отметились. Приходите завтра.
7 дней подряд! Добавлен 1 день Premium.""",
"pt": r"""Caixa de entrada
restam {t}
Nenhum e-mail ainda. Os novos aparecem aqui sozinhos.
Últimos {n} e-mails:
Atualizar
Prolongar
Apagar
Fixar
Desafixar
E-mail não chegou?
Seus e-mails
Nenhum e-mail ativo. Toque em 📧 New Email.
Apagar este e-mail? Ele deixará de receber mensagens.
Sim, apagar
Cancelar
Cancelado.
Apagado
Abrir e-mail
Bloquear remetente
Apagar endereço
O serviço está ocupado. Tente de novo ou use ⚡ Auto.
1. Espere um minuto e atualize.\n2. Toque em "Reenviar código" no site.\n3. Alguns sites bloqueiam domínios temporários: escolha outro serviço.\n\nNo limite? Apague este primeiro.
<b>Passo 1/3: crie um e-mail</b>\n\nToque em 📧 New Email e escolha ⚡ Auto.
<b>Passo 2/3: receba o código</b>\n\nCole o endereço em qualquer site. E-mails e códigos chegam aqui.
<b>Passo 3/3: mais recursos</b>\n\n/settings /search /checkin /premium
Pular
Próximo
Criar meu e-mail
Pulado. Toque em 📧 New Email quando quiser.
Escolha um serviço:
Quem mais convidou
Nenhum convite ainda. Seja o primeiro!
Sua posição: #{r} · convites: {n}
Seu link:
Ranking
Check-in diário
Sequência: {n}/7
Você já fez check-in hoje. Volte amanhã.
7 dias! 1 dia de Premium adicionado.""",
"tr": r"""Gelen kutusu
{t} kaldı
Henüz e-posta yok. Yeniler burada kendiliğinden görünür.
Son {n} e-posta:
Yenile
Uzat
Sil
Sabitle
Sabitlemeyi kaldır
E-posta gelmedi mi?
Adresleriniz
Aktif adres yok. 📧 New Email’e dokunun.
Bu adres silinsin mi? Artık e-posta almayacak.
Evet, sil
İptal
İptal edildi.
Silindi
E-postayı aç
Göndereni engelle
Adresi sil
Servis şu an meşgul. Tekrar deneyin veya ⚡ Auto kullanın.
1. Bir dakika bekleyip yenileyin.\n2. Sitede "Kodu tekrar gönder"e basın.\n3. Bazı siteler geçici alan adlarını engeller: başka servis seçin.\n\nSınıra mı ulaştınız? Önce bunu silin.
<b>Adım 1/3: adres alın</b>\n\n📧 New Email’e dokunup ⚡ Auto seçin.
<b>Adım 2/3: kodu alın</b>\n\nAdresi herhangi bir siteye yapıştırın. E-postalar ve kodlar buraya gelir.
<b>Adım 3/3: diğer araçlar</b>\n\n/settings /search /checkin /premium
Geç
İleri
Adresimi oluştur
Geçildi. İstediğinizde 📧 New Email’e dokunun.
Bir servis seçin:
En çok davet edenler
Henüz davet yok. İlk siz olun!
Sıranız: #{r} · davet: {n}
Bağlantınız:
Sıralama
Günlük giriş
Seri: {n}/7
Bugün zaten giriş yaptınız. Yarın gelin.
7 gün tamam! 1 günlük Premium eklendi.""",
"bn": r"""ইনবক্স
{t} বাকি
এখনও কোনো মেইল নেই। নতুন মেইল এখানে নিজে থেকেই আসবে।
সর্বশেষ {n}টি মেইল:
রিফ্রেশ
সময় বাড়ান
মুছুন
পিন করুন
আনপিন
মেইল আসেনি?
আপনার ইমেইল
কোনো সক্রিয় ইমেইল নেই। 📧 New Email চাপুন।
এই ইমেইল মুছবেন? এতে আর মেইল আসবে না।
হ্যাঁ, মুছুন
বাতিল
বাতিল হয়েছে।
মুছে ফেলা হয়েছে
পুরো মেইল খুলুন
প্রেরককে ব্লক করুন
ঠিকানা মুছুন
মেইল পরিষেবাটি এখন ব্যস্ত। আবার চেষ্টা করুন বা ⚡ Auto ব্যবহার করুন।
1. এক মিনিট পরে রিফ্রেশ করুন।\n2. ওয়েবসাইটে "Resend code" চাপুন।\n3. কিছু সাইট অস্থায়ী ডোমেইন আটকায়: অন্য পরিষেবা বেছে নিন।\n\nসীমা পূর্ণ? আগে এটি মুছুন।
<b>ধাপ 1/3: ইমেইল নিন</b>\n\n📧 New Email চেপে ⚡ Auto বেছে নিন।
<b>ধাপ 2/3: কোড পান</b>\n\nঠিকানাটি যেকোনো সাইটে দিন। মেইল ও OTP এখানেই আসবে।
<b>ধাপ 3/3: আরও সুবিধা</b>\n\n/settings /search /checkin /premium
এড়িয়ে যান
পরবর্তী
আমার ইমেইল বানান
এড়ানো হলো। যখন খুশি 📧 New Email চাপুন।
মেইল পরিষেবা বেছে নিন:
সেরা রেফারকারী
এখনও কোনো রেফারেল নেই। আপনিই প্রথম হন!
আপনার র‍্যাঙ্ক: #{r} · রেফারেল: {n}
আপনার লিংক:
লিডারবোর্ড
দৈনিক চেক-ইন
স্ট্রিক: {n}/7
আজ চেক-ইন হয়ে গেছে। কাল আসুন।
7 দিন পূর্ণ! 1 দিনের Premium যোগ হলো।""",
}

TEXT = {lang: dict(zip(KEYS, (x.replace("\\n", "\n") for x in raw.split("\n")))) for lang, raw in _RAW.items()}


def tr(key: str, lang: str | None = None, **kw) -> str:
    text = TEXT.get(lang or LANG.get(), TEXT["en"]).get(key) or TEXT["en"][key]
    return text.format(**kw) if kw else text
