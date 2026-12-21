import asyncio
import glob
import os
import re
import time
from aiohttp import web
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton, BotCommand
from shazamio import Shazam
import yt_dlp

TOKEN = os.getenv("BOT_TOKEN")

bot = Bot(token=TOKEN)
dp = Dispatcher()

user_lang = {}
search_results = {}
shazam_results = {}
SEARCH_CACHE = {}
CACHE_TTL = 600  # 10 daqiqa

# Render 512MB RAM uchun bir vaqtda faqat 1 ta yuklash
download_sem = asyncio.Semaphore(1)

TEXTS = {
    "uz_lat": {
        "welcome": (
            "🎧✨ <b>Assalomu alaykum!</b> ✨🎧\n\n"
            "🎵 Men siz izlagan musiqangizni topib, MP3 qilib beraman!\n\n"
            "🔍 <b>Qanday foydalanaman?</b>\n"
            "• Qo‘shiq nomi yoki ijrochini yozing 👇\n"
            "• Yoki 🎤 <b>ovozli xabar / audio</b> yuboring — Shazam orqali aniqlab beraman!\n\n"
            "👤 <b>Bot egasi:</b> Muhammadamin"
        ),
        "searching": "🔎⏳ «{query}» qidirilmoqda...",
        "choose": "📋🎶 <b>Topilgan natijalar:</b>\n\n{list}\n\n🔢 Kerakli qo‘shiq raqamini tanlang 👇",
        "downloading": "📥⏳ Yuklab olinmoqda, biroz kuting...",
        "recognizing": "🎧🔎 Audio tahlil qilinmoqda (Shazam)...",
        "shazam_found": (
            "✅🎶 <b>Qo‘shiq aniqlandi!</b>\n\n"
            "🎵 <b>Nomi:</b> {title}\n"
            "👤 <b>Ijrochi:</b> {artist}\n\n"
            "📥 Yuklab olish uchun tugmani bosing 👇"
        ),
        "shazam_not_found": "❌😔 Kechirasiz, qo‘shiqni aniqlab bo‘lmadi. Audio aniqroq bo‘lishi kerak.",
        "not_found": "❌😔 Kechirasiz, qo‘shiqni topib bo‘lmadi. Boshqa nom bilan urinib ko‘ring.",
        "error": "⚠️❌ Yuklab olishda xatolik yuz berdi. Boshqa qo‘shiqni tanlab ko‘ring.",
        "timeout": "⏰❌ Vaqt tugadi, qo‘shiq juda sekin yuklanmoqda. Boshqa qo‘shiqni tanlab ko‘ring.",
        "busy": "⏳⏸ Hozir boshqa qo‘shiq yuklanmoqda. Iltimos, biroz kuting...",
        "dl_btn": "📥🎵 Yuklab olish",
        "about": (
            "ℹ️🤖 <b>Bot haqida</b>\n\n"
            "🎵 Bu bot musiqalarni topib, MP3 formatda yuklab beradi.\n"
            "🎤 Ovozli xabar orqali Shazam yordamida qo‘shiqni aniqlaydi.\n"
            "⚡ SoundCloud + YouTube zaxira tizimi bilan ishlaydi.\n\n"
            "👤 <b>Bot egasi:</b> Muhammadamin"
        )
    },
    "uz_cyr": {
        "welcome": (
            "🎧✨ <b>Ассалому алайкум!</b> ✨🎧\n\n"
            "🎵 Мен сиз излаган мусиқангизни топиб, MP3 қилиб бераман!\n\n"
            "🔍 <b>Қандай фойдаланаман?</b>\n"
            "• Қўшиқ номи ёки ижрочини ёзинг 👇\n"
            "• Ёки 🎤 <b>овозли хабар / аудио</b> юборинг — Shazam орқали аниқлаб бераман!\n\n"
            "👤 <b>Бот эгаси:</b> Муҳаммадамин"
        ),
        "searching": "🔎⏳ «{query}» қидирилмоқда...",
        "choose": "📋🎶 <b>Топилган натижалар:</b>\n\n{list}\n\n🔢 Керакли қўшиқ рақамини танланг 👇",
        "downloading": "📥⏳ Юклаб олинмоқда, бироз кутинг...",
        "recognizing": "🎧🔎 Аудио таҳлил қилинмоқда (Shazam)...",
        "shazam_found": (
            "✅🎶 <b>Қўшиқ аниқланди!</b>\n\n"
            "🎵 <b>Номи:</b> {title}\n"
            "👤 <b>Ижрочи:</b> {artist}\n\n"
            "📥 Юклаб олиш учун тугмани босинг 👇"
        ),
        "shazam_not_found": "❌😔 Кечирасиз, қўшиқни аниқлаб бўлмади.",
        "not_found": "❌😔 Кечирасиз, қўшиқни топиб бўлмади. Бошқа ном билан уриниб кўринг.",
        "error": "⚠️❌ Юклаб олишда хатолик юз берди. Бошқа қўшиқни танлаб кўринг.",
        "timeout": "⏰❌ Вақт тугади, қўшиқ жуда секин юкланмоқда.",
        "busy": "⏳⏸ Ҳозир бошқа қўшиқ юкланмоқда. Илтимос, бироз кутинг...",
        "dl_btn": "📥🎵 Юклаб олиш",
        "about": (
            "ℹ️🤖 <b>Бот ҳақида</b>\n\n"
            "🎵 Бу бот мусиқаларни топиб, MP3 форматда юклаб беради.\n"
            "🎤 Овозли хабар орқали Shazam ёрдамида қўшиқни аниқлайди.\n"
            "⚡ SoundCloud + YouTube захира тизими билан ишлайди.\n\n"
            "👤 <b>Бот эгаси:</b> Муҳаммадамин"
        )
    },
    "ru": {
        "welcome": (
            "🎧✨ <b>Здравствуйте!</b> ✨🎧\n\n"
            "🎵 Я помогу найти нужную музыку и скачать в MP3!\n\n"
            "🔍 <b>Как пользоваться?</b>\n"
            "• Отправьте название песни или исполнителя 👇\n"
            "• Или 🎤 <b>голосовое/аудио</b> — определю через Shazam!\n\n"
            "👤 <b>Владелец бота:</b> Muhammadamin"
        ),
        "searching": "🔎⏳ Поиск «{query}»...",
        "choose": "📋🎶 <b>Результаты:</b>\n\n{list}\n\n🔢 Выберите номер нужной песни 👇",
        "downloading": "📥⏳ Скачивание, подождите...",
        "recognizing": "🎧🔎 Распознавание аудио (Shazam)...",
        "shazam_found": (
            "✅🎶 <b>Песня найдена!</b>\n\n"
            "🎵 <b>Название:</b> {title}\n"
            "👤 <b>Исполнитель:</b> {artist}\n\n"
            "📥 Нажмите кнопку для скачивания 👇"
        ),
        "shazam_not_found": "❌😔 Извините, не удалось распознать песню.",
        "not_found": "❌😔 Извините, песня не найдена. Попробуйте другое название.",
        "error": "⚠️❌ Ошибка при скачивании. Попробуйте выбрать другую песню.",
        "timeout": "⏰❌ Время вышло, песня скачивается слишком медленно.",
        "busy": "⏳⏸ Сейчас скачивается другая песня. Пожалуйста, подождите...",
        "dl_btn": "📥🎵 Скачать",
        "about": (
            "ℹ️🤖 <b>О боте</b>\n\n"
            "🎵 Этот бот ищет и скачивает музыку в формате MP3.\n"
            "🎤 Распознаёт песни из голосовых через Shazam.\n"
            "⚡ Работает через SoundCloud + резерв YouTube.\n\n"
            "👤 <b>Владелец бота:</b> Muhammadamin"
        )
    },
    "en": {
        "welcome": (
            "🎧✨ <b>Hello!</b> ✨🎧\n\n"
            "🎵 I will help you find and download music as MP3!\n\n"
            "🔍 <b>How to use?</b>\n"
            "• Send song name or artist 👇\n"
            "• Or send 🎤 <b>voice/audio</b> — I will recognize it via Shazam!\n\n"
            "👤 <b>Bot owner:</b> Muhammadamin"
        ),
        "searching": "🔎⏳ Searching for «{query}»...",
        "choose": "📋🎶 <b>Results:</b>\n\n{list}\n\n🔢 Select the number of the song 👇",
        "downloading": "📥⏳ Downloading, please wait...",
        "recognizing": "🎧🔎 Recognizing audio (Shazam)...",
        "shazam_found": (
            "✅🎶 <b>Song recognized!</b>\n\n"
            "🎵 <b>Title:</b> {title}\n"
            "👤 <b>Artist:</b> {artist}\n\n"
            "📥 Press button to download 👇"
        ),
        "shazam_not_found": "❌😔 Sorry, could not recognize the song.",
        "not_found": "❌😔 Sorry, the song could not be found. Try another name.",
        "error": "⚠️❌ Download error. Try selecting another song.",
        "timeout": "⏰❌ Timeout, song is downloading too slowly.",
        "busy": "⏳⏸ Another song is downloading right now. Please wait...",
        "dl_btn": "📥🎵 Download",
        "about": (
            "ℹ️🤖 <b>About the bot</b>\n\n"
            "🎵 This bot searches and downloads music as MP3.\n"
            "🎤 Recognizes songs from voice via Shazam.\n"
            "⚡ Works via SoundCloud + YouTube fallback.\n\n"
            "👤 <b>Bot owner:</b> Muhammadamin"
        )
    }
}

NUMBER_EMOJIS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣"]


def get_lang_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🇺🇿 O'zbekcha", callback_data="lang_uz_lat"),
            InlineKeyboardButton(text="🇺🇿 Ўзбекча", callback_data="lang_uz_cyr"),
        ],
        [
            InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang_ru"),
            InlineKeyboardButton(text="🇬🇧 English", callback_data="lang_en"),
        ]
    ])


def get_banner_path():
    for filename in ["banner.png", "banner.jpg", "banner.jpeg"]:
        if os.path.exists(filename):
            return filename
    return None


def fmt_duration(sec):
    if not sec:
        return ""
    sec = int(sec)
    return f" ⏱ {sec // 60}:{sec % 60:02d}"


def clean_title(title: str) -> str:
    t = re.sub(
        r"[\(\[].*?(free|download|prod|remix|out now|official|audio|video|lyrics|mv).*?[\)\]]",
        "",
        title,
        flags=re.I
    )
    return t.strip()[:100]


def cleanup_downloads():
    os.makedirs("downloads", exist_ok=True)
    for f in glob.glob("downloads/*"):
        try:
            if os.path.isfile(f):
                os.remove(f)
        except OSError:
            pass


def search_songs(query: str, limit: int = 6):
    """SoundCloud'dan qidiruv, topilmasa yoki DRM ko'p bo'lsa YouTube'dan qidiradi"""
    results = []
    sc_opts = {
        'quiet': True,
        'no_warnings': True,
        'noplaylist': True,
        'socket_timeout': 12,
        'nocheckcertificate': True,
        'extract_flat': True,
        'force_ipv4': True,
    }

    try:
        with yt_dlp.YoutubeDL(sc_opts) as ydl:
            info = ydl.extract_info(f"scsearch{limit + 6}:{query}", download=False)
            entries = info.get('entries', []) if info else []
            for entry in entries:
                if not entry:
                    continue
                duration = entry.get('duration')
                if duration and duration > 900:
                    continue
                if entry.get('is_drm') or entry.get('has_drm'):
                    continue
                url = entry.get('url') or entry.get('webpage_url')
                if not url:
                    continue
                results.append({
                    'title': entry.get('title', "Noma'lum"),
                    'url': url,
                    'duration': duration
                })
                if len(results) >= limit:
                    break
    except Exception as e:
        print(f"⚠️ SoundCloud qidiruv xatosi: {e}")

    # SoundCloud natija bermasa — YouTube'dan qidiramiz
    if not results:
        yt_opts = {
            'quiet': True,
            'no_warnings': True,
            'noplaylist': True,
            'socket_timeout': 15,
            'nocheckcertificate': True,
            'extract_flat': True,
            'force_ipv4': True,
            'impersonate': 'chrome',
        }
        if os.path.exists("cookies.txt") and os.path.getsize("cookies.txt") > 100:
            yt_opts['cookiefile'] = "cookies.txt"

        try:
            with yt_dlp.YoutubeDL(yt_opts) as ydl:
                info = ydl.extract_info(f"ytsearch{limit}:{query} audio", download=False)
                entries = info.get('entries', []) if info else []
                for entry in entries:
                    if not entry:
                        continue
                    duration = entry.get('duration')
                    if duration and duration > 900:
                        continue
                    vid = entry.get('id')
                    url = entry.get('url') or (
                        f"https://www.youtube.com/watch?v={vid}" if vid else None
                    )
                    if not url:
                        continue
                    results.append({
                        'title': entry.get('title', "Noma'lum"),
                        'url': url,
                        'duration': duration
                    })
        except Exception as e:
            print(f"⚠️ YouTube qidiruv xatosi: {e}")

    return results[:limit]


def _extract_mp3_path(ydl, info):
    if info and 'entries' in info and info['entries']:
        info = info['entries'][0]

    filepath = None
    if info:
        req = info.get('requested_downloads')
        if req and isinstance(req, list) and req[0].get('filepath'):
            filepath = req[0]['filepath']
        elif info.get('filepath'):
            filepath = info['filepath']
        elif info.get('_filename'):
            filepath = info['_filename']

    if not filepath:
        filepath = ydl.prepare_filename(info)

    mp3_file = os.path.splitext(filepath)[0] + ".mp3"
    if not os.path.exists(mp3_file) and os.path.exists(filepath):
        mp3_file = filepath
    return mp3_file, (info.get('title') if info else "Musiqa")


def _run_ydl(opts, target):
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(target, download=True)
        return _extract_mp3_path(ydl, info)


def download_song(url: str, title: str = "Musiqa"):
    os.makedirs("downloads", exist_ok=True)

    base_opts = {
        'quiet': True,
        'no_warnings': True,
        'noplaylist': True,
        'socket_timeout': 45,
        'retries': 2,
        'fragment_retries': 2,
        'extractor_retries': 1,
        'nocheckcertificate': True,
        'force_ipv4': True,
        'concurrent_fragment_downloads': 1,
        'format': 'bestaudio/best',
        'outtmpl': 'downloads/%(id)s.%(ext)s',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '128',
        }],
        'http_headers': {
            'Accept-Language': 'en-US,en;q=0.9',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
        },
        # YouTube JS challenge uchun Node.js va EJS
        'js_runtimes': {'node': {}},
        'remote_components': ['ejs:github'],
        # TLS fingerprint ni Chrome qilib ko'rsatish (bot tekshiruvini kamaytiradi)
        'impersonate': 'chrome',
    }

    # 1. SoundCloud urinishi
    if url and "soundcloud.com" in url:
        sc_opts = dict(base_opts)
        sc_opts.update({
            'socket_timeout': 20,
            'retries': 0,
            'fragment_retries': 0,
            'outtmpl': 'downloads/sc_%(id)s.%(ext)s',
        })
        # SoundCloud uchun impersonate shart emas, lekin zarar qilmaydi
        try:
            mp3_file, final_title = _run_ydl(sc_opts, url)
            if os.path.exists(mp3_file):
                return mp3_file, final_title or title
        except Exception as e:
            print(f"⚠️ SoundCloud xatoligi (DRM yoki boshqa): {e}. YouTube zaxiraga o'tamiz...")

    # 2. YouTube zaxira strategiyalari
    search_query = clean_title(title)
    target = f"ytsearch1:{search_query} audio"

    strategies = []
    has_cookies = os.path.exists("cookies.txt") and os.path.getsize("cookies.txt") > 100

    # A: cookie + tv_simply / ios / web_embedded
    if has_cookies:
        opts_a = dict(base_opts)
        opts_a['cookiefile'] = "cookies.txt"
        opts_a['outtmpl'] = 'downloads/yt_%(id)s.%(ext)s'
        opts_a['extractor_args'] = {
            'youtube': {'player_client': ['tv_simply', 'ios', 'web_embedded']}
        }
        strategies.append(opts_a)

    # B: cookie + android_vr / mweb / web_safari
    if has_cookies:
        opts_b = dict(base_opts)
        opts_b['cookiefile'] = "cookies.txt"
        opts_b['outtmpl'] = 'downloads/yt_%(id)s.%(ext)s'
        opts_b['extractor_args'] = {
            'youtube': {'player_client': ['android_vr', 'mweb', 'web_safari']}
        }
        strategies.append(opts_b)

    # C: cookiesiz + tv_simply / ios / web_embedded
    opts_c = dict(base_opts)
    opts_c['outtmpl'] = 'downloads/yt_%(id)s.%(ext)s'
    opts_c['extractor_args'] = {
        'youtube': {'player_client': ['tv_simply', 'ios', 'web_embedded']}
    }
    strategies.append(opts_c)

    # D: cookiesiz + android_vr / mweb
    opts_d = dict(base_opts)
    opts_d['outtmpl'] = 'downloads/yt_%(id)s.%(ext)s'
    opts_d['extractor_args'] = {
        'youtube': {'player_client': ['android_vr', 'mweb']}
    }
    strategies.append(opts_d)

    # E: default (yt-dlp o'zi tanlaydi), cookie bilan
    if has_cookies:
        opts_e = dict(base_opts)
        opts_e['cookiefile'] = "cookies.txt"
        opts_e['outtmpl'] = 'downloads/yt_%(id)s.%(ext)s'
        strategies.append(opts_e)

    last_err = None
    for i, opts in enumerate(strategies, 1):
        try:
            print(f"🔄 YouTube strategiya {i} urinilmoqda...")
            mp3_file, final_title = _run_ydl(opts, target)
            if os.path.exists(mp3_file):
                return mp3_file, final_title or title
        except Exception as e:
            last_err = e
            print(f"⚠️ Strategiya {i} xatosi: {e}")
            continue

    raise RuntimeError(f"Hech qaysi manbadan yuklab bo'lmadi: {last_err}")


def build_results_keyboard(count: int):
    buttons = [
        InlineKeyboardButton(
            text=NUMBER_EMOJIS[i] if i < len(NUMBER_EMOJIS) else str(i + 1),
            callback_data=f"dl_{i}"
        )
        for i in range(count)
    ]
    rows = [buttons[i:i + 5] for i in range(0, len(buttons), 5)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def set_bot_commands():
    commands = [
        BotCommand(command="start", description="🚀 Botni ishga tushirish"),
        BotCommand(command="lang", description="🌐 Tilni o'zgartirish"),
        BotCommand(command="about", description="ℹ️ Bot haqida"),
    ]
    await bot.set_my_commands(commands)


@dp.message(CommandStart())
@dp.message(F.text == "/lang")
async def start_handler(message: types.Message):
    caption_text = TEXTS["uz_lat"]["welcome"]
    photo_path = get_banner_path()

    if photo_path:
        await message.answer_photo(
            photo=FSInputFile(photo_path),
            caption=caption_text,
            parse_mode="HTML",
            reply_markup=get_lang_keyboard()
        )
    else:
        await message.answer(
            caption_text,
            parse_mode="HTML",
            reply_markup=get_lang_keyboard()
        )


@dp.message(F.text == "/about")
async def about_handler(message: types.Message):
    lang_code = user_lang.get(message.from_user.id, "uz_lat")
    await message.answer(TEXTS[lang_code]["about"], parse_mode="HTML")


@dp.callback_query(F.data.startswith("lang_"))
async def language_selected(callback: types.CallbackQuery):
    lang_code = callback.data.replace("lang_", "")
    user_lang[callback.from_user.id] = lang_code
    welcome_text = TEXTS[lang_code]["welcome"]
    photo_path = get_banner_path()

    try:
        await callback.message.delete()
    except Exception:
        pass

    if photo_path:
        await callback.message.answer_photo(
            photo=FSInputFile(photo_path),
            caption=welcome_text,
            parse_mode="HTML"
        )
    else:
        await callback.message.answer(welcome_text, parse_mode="HTML")
    await callback.answer("✅ Til tanlandi!")


# 🎤 AUDIO / VOICE ORQALI SHAZAM
@dp.message(F.audio | F.voice)
async def audio_handler(message: types.Message):
    lang_code = user_lang.get(message.from_user.id, "uz_lat")
    status_msg = await message.answer(TEXTS[lang_code]["recognizing"])
    file_path = None

    try:
        media = message.audio or message.voice
        file = await bot.get_file(media.file_id)

        os.makedirs("downloads", exist_ok=True)
        ext = ".ogg" if message.voice else (os.path.splitext(media.file_name or "")[1] or ".mp3")
        file_path = os.path.join("downloads", f"shazam_{file.file_id}{ext}")

        await bot.download_file(file.file_path, file_path)

        shazam = Shazam()
        out = await asyncio.wait_for(shazam.recognize(file_path), timeout=30)

        track = out.get("track") if out else None
        if track:
            song_title = track.get("title", "Noma'lum")
            artist = track.get("subtitle", "Noma'lum")
            full_query = f"{artist} - {song_title}"

            shazam_results[message.from_user.id] = {
                "title": full_query,
                "song": song_title,
                "artist": artist
            }

            kb = InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(
                    text=TEXTS[lang_code]["dl_btn"],
                    callback_data="dl_shazam"
                )
            ]])

            await status_msg.edit_text(
                TEXTS[lang_code]["shazam_found"].format(title=song_title, artist=artist),
                parse_mode="HTML",
                reply_markup=kb
            )
        else:
            await status_msg.edit_text(TEXTS[lang_code]["shazam_not_found"])

    except asyncio.TimeoutError:
        await status_msg.edit_text(TEXTS[lang_code]["timeout"])
    except Exception as e:
        print(f"❌ Shazam xatoligi: {e}")
        await status_msg.edit_text(TEXTS[lang_code]["shazam_not_found"])
    finally:
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass


@dp.message(F.text)
async def search_handler(message: types.Message):
    lang_code = user_lang.get(message.from_user.id, "uz_lat")
    query = message.text.strip()

    if query.startswith("/"):
        return

    status_msg = await message.answer(TEXTS[lang_code]["searching"].format(query=query))

    try:
        cache_key = query.lower().strip()
        now = time.time()
        cached = SEARCH_CACHE.get(cache_key)

        if cached and (now - cached["ts"] < CACHE_TTL):
            results = cached["results"]
        else:
            results = await asyncio.to_thread(search_songs, query, 6)
            SEARCH_CACHE[cache_key] = {"results": results, "ts": now}

        if not results:
            await status_msg.edit_text(TEXTS[lang_code]["not_found"])
            return

        search_results[message.from_user.id] = results

        list_text = ""
        for idx, item in enumerate(results, 1):
            emoji = NUMBER_EMOJIS[idx - 1] if idx - 1 < len(NUMBER_EMOJIS) else f"{idx}."
            title = item['title'][:60]
            dur = fmt_duration(item.get('duration'))
            list_text += f"{emoji} {title}{dur}\n"

        await status_msg.edit_text(
            TEXTS[lang_code]["choose"].format(list=list_text),
            parse_mode="HTML",
            reply_markup=build_results_keyboard(len(results))
        )

    except Exception as e:
        await status_msg.edit_text(TEXTS[lang_code]["not_found"])
        print(f"❌ Qidiruv xatoligi: {e}")


@dp.callback_query(F.data.startswith("dl_"))
async def download_selected(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    lang_code = user_lang.get(user_id, "uz_lat")

    # Shazam natijasidan yuklash
    if callback.data == "dl_shazam":
        info = shazam_results.get(user_id)
        if not info:
            await callback.answer("⚠️ Eski natija. Qaytadan ovoz yuboring.", show_alert=True)
            return
        url = ""
        title = info["title"]
    else:
        idx = int(callback.data.replace("dl_", ""))
        results = search_results.get(user_id)
        if not results or idx >= len(results):
            await callback.answer("⚠️ Eski qidiruv. Qaytadan qidiring.", show_alert=True)
            return
        url = results[idx]['url']
        title = results[idx]['title']

    if download_sem.locked():
        await callback.answer(TEXTS[lang_code]["busy"], show_alert=True)
        return

    await callback.answer("⏳ Yuklab olinmoqda...")

    status_msg = await callback.message.answer(TEXTS[lang_code]["downloading"])
    file_path = None

    async with download_sem:
        try:
            file_path, final_title = await asyncio.wait_for(
                asyncio.to_thread(download_song, url, title),
                timeout=120
            )

            if file_path and os.path.exists(file_path):
                size_mb = os.path.getsize(file_path) / (1024 * 1024)
                if size_mb > 49:
                    await status_msg.edit_text("⚠️ Fayl hajmi 50MB dan katta, Telegram yuborolmaydi 😔")
                    return

                audio = FSInputFile(file_path)
                await callback.message.answer_audio(
                    audio=audio,
                    title=(final_title or title)[:60],
                    performer="🎵 Musiqa Bot",
                    caption="🎵 @uz_musiqa_qidir1_bot\n👤 Egasi: Muhammadamin ✨"
                )
                await status_msg.delete()
            else:
                await status_msg.edit_text(TEXTS[lang_code]["error"])

        except asyncio.TimeoutError:
            await status_msg.edit_text(TEXTS[lang_code]["timeout"])
        except Exception as e:
            await status_msg.edit_text(TEXTS[lang_code]["error"])
            print(f"❌ Yuklab olish xatoligi: {e}")
        finally:
            if file_path and os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except OSError:
                    pass


async def handle(request):
    return web.Response(text="🎵 Bot ishlayapti! Egasi: Muhammadamin ✅")


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


async def main():
    cleanup_downloads()
    try:
        await bot.delete_webhook(drop_pending_updates=True)
    except Exception as e:
        print(f"Webhook tozalash xatosi: {e}")

    await start_web_server()
    await set_bot_commands()
    print("🚀🎵 Bot muvaffaqiyatli ishga tushdi!...")
    await dp.start_polling(bot, polling_timeout=10, handle_signals=False)


if __name__ == "__main__":
    asyncio.run(main())
