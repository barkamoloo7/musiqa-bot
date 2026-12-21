import asyncio
import os
import time
from aiohttp import web
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton, BotCommand
import yt_dlp

TOKEN = os.getenv("BOT_TOKEN")

bot = Bot(token=TOKEN)
dp = Dispatcher()

user_lang = {}
search_results = {}
SEARCH_CACHE = {}
CACHE_TTL = 300  # 5 daqiqa

TEXTS = {
    "uz_lat": {
        "welcome": (
            "Assalomu alaykum!\n\n"
            "Men siz izlagan musiqangizni topishga yordam beraman 🎵\n\n"
            "Qo‘shiq topish uchun menga <b>qo‘shiq nomi</b> yoki <b>ijrochi ismini</b> yozib yuboring.\n\n"
            "👤 <b>Bot egasi:</b> Muhammadamin"
        ),
        "searching": "🔎 «{query}» qidirilmoqda...",
        "choose": "Natijalar:\n\n{list}\nKerakli qo‘shiq raqamini tanlang:",
        "downloading": "⏳ Yuklab olinmoqda...",
        "not_found": "❌ Kechirasiz, qo‘shiqni topib bo‘lmadi. Boshqa nom bilan urinib ko‘ring.",
        "about": "ℹ️ <b>Bot haqida</b>\n\nBu bot musiqalarni topib, MP3 formatda yuklab beradi.\n👤 <b>Bot egasi:</b> Muhammadamin"
    },
    "uz_cyr": {
        "welcome": (
            "Ассалому алайкум!\n\n"
            "Мен сиз излаган мусиқангизни топишга ёрдам бераман 🎵\n\n"
            "Қўшиқ топиш учун менга <b>қўшиқ номи</b> ёки <b>ижрочи исмини</b> ёзиб юборинг.\n\n"
            "👤 <b>Бот эгаси:</b> Муҳаммадамин"
        ),
        "searching": "🔎 «{query}» қидирилмоқда...",
        "choose": "Натижалар:\n\n{list}\nКеракли қўшиқ рақамини танланг:",
        "downloading": "⏳ Юклаб олинмоқда...",
        "not_found": "❌ Кечирасиз, қўшиқни топиб бўлмади. Бошқа ном билан уриниб кўринг.",
        "about": "ℹ️ <b>Бот ҳақида</b>\n\nБу бот мусиқаларни топиб, MP3 форматда юклаб беради.\n👤 <b>Бот эгаси:</b> Муҳаммадамин"
    },
    "ru": {
        "welcome": (
            "Здравствуйте!\n\n"
            "Я помогу вам найти нужную музыку 🎵\n\n"
            "Чтобы найти песню, отправьте мне <b>название песни</b> или <b>имя исполнителя</b>.\n\n"
            "👤 <b>Владелец бота:</b> Muhammadamin"
        ),
        "searching": "🔎 Поиск «{query}»...",
        "choose": "Результаты:\n\n{list}\nВыберите номер нужной песни:",
        "downloading": "⏳ Скачивание...",
        "not_found": "❌ Извините, песня не найдена. Попробуйте другое название.",
        "about": "ℹ️ <b>О боте</b>\n\nЭтот бот ищет и скачивает музыку в формате MP3.\n👤 <b>Владелец бота:</b> Muhammadamin"
    },
    "en": {
        "welcome": (
            "Hello!\n\n"
            "I will help you find the music you are looking for 🎵\n\n"
            "To find a song, send me the <b>song name</b> or <b>artist</b>.\n\n"
            "👤 <b>Bot owner:</b> Muhammadamin"
        ),
        "searching": "🔎 Searching for «{query}»...",
        "choose": "Results:\n\n{list}\nSelect the number of the song:",
        "downloading": "⏳ Downloading...",
        "not_found": "❌ Sorry, the song could not be found. Try another name.",
        "about": "ℹ️ <b>About the bot</b>\n\nThis bot searches and downloads music as MP3.\n👤 <b>Bot owner:</b> Muhammadamin"
    }
}


def get_lang_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🇺🇿 O'zbekcha", callback_data="lang_uz_lat"),
            InlineKeyboardButton(text="🇺🇿 Ўзбекча", callback_data="lang_uz_cyr"),
        ],
        [
            InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang_ru"),
            InlineKeyboardButton(text="🇺🇸 English", callback_data="lang_en"),
        ]
    ])


def get_banner_path():
    for filename in ["banner.png", "banner.jpg", "banner.jpeg"]:
        if os.path.exists(filename):
            return filename
    return None


def search_songs(query: str, limit: int = 5):
    """SoundCloud'dan tez qidiruv (DRM xatolarisiz)"""
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'noplaylist': True,
        'socket_timeout': 10,
        'nocheckcertificate': True,
        'extract_flat': True,  # Eng muhimi: natijalarni ichiga kirmaydi, tez qaytaradi
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(f"scsearch{limit}:{query}", download=False)
        entries = info.get('entries', []) if info else []
        results = []
        for entry in entries:
            if not entry:
                continue
            url = entry.get('url') or entry.get('webpage_url')
            if url:
                results.append({
                    'title': entry.get('title', "Noma'lum"),
                    'url': url,
                    'duration': entry.get('duration')
                })
        return results


def download_by_url(url: str, title: str = "Musiqa"):
    """SoundCloud'dan yuklaydi. Agar DRM bo'lsa, YouTube'dan avtomatik topib beradi."""
    os.makedirs("downloads", exist_ok=True)

    def _download(target, fallback_title=None):
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'noplaylist': True,
            'socket_timeout': 15,
            'nocheckcertificate': True,
            'format': 'bestaudio/best',
            'outtmpl': 'downloads/%(id)s.%(ext)s',
            'retries': 2,
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '128',
            }],
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(target, download=True)
            filename = ydl.prepare_filename(info)
            mp3_file = os.path.splitext(filename)[0] + ".mp3"
            return mp3_file, info.get('title') or fallback_title or "Musiqa"

    try:
        # 1. Avval SoundCloud'dan urinamiz
        return _download(url, title)
    except Exception as e:
        print(f"SoundCloud xatoligi: {e}. YouTube'dan urinib ko'ramiz...")
        # 2. DRM yoki boshqa xato bo'lsa — YouTube'dan qidiramiz
        return _download(f"ytsearch1:{title} audio", title)


def build_results_keyboard(count: int):
    buttons = [
        InlineKeyboardButton(text=str(i + 1), callback_data=f"dl_{i}")
        for i in range(count)
    ]
    rows = [buttons[i:i + 5] for i in range(0, len(buttons), 5)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def set_bot_commands():
    commands = [
        BotCommand(command="start", description="Botni ishga tushirish / Restart"),
        BotCommand(command="lang", description="Tilni o'zgartirish / Change language"),
        BotCommand(command="about", description="Bot egasi / About"),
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

    await callback.message.delete()
    if photo_path:
        await callback.message.answer_photo(
            photo=FSInputFile(photo_path),
            caption=welcome_text,
            parse_mode="HTML"
        )
    else:
        await callback.message.answer(welcome_text, parse_mode="HTML")
    await callback.answer()


@dp.message(F.text)
async def search_handler(message: types.Message):
    lang_code = user_lang.get(message.from_user.id, "uz_lat")
    query = message.text.strip()

    status_msg = await message.answer(TEXTS[lang_code]["searching"].format(query=query))

    try:
        cache_key = query.lower().strip()
        now = time.time()
        cached = SEARCH_CACHE.get(cache_key)

        if cached and (now - cached["ts"] < CACHE_TTL):
            results = cached["results"]
        else:
            results = await asyncio.to_thread(search_songs, query, 5)
            SEARCH_CACHE[cache_key] = {"results": results, "ts": now}

        if not results:
            await status_msg.edit_text(TEXTS[lang_code]["not_found"])
            return

        search_results[message.from_user.id] = results

        list_text = ""
        for idx, item in enumerate(results, 1):
            title = item['title'][:60]
            list_text += f"{idx}. {title}\n"

        await status_msg.edit_text(
            TEXTS[lang_code]["choose"].format(list=list_text),
            reply_markup=build_results_keyboard(len(results))
        )
    except Exception as e:
        await status_msg.edit_text(TEXTS[lang_code]["not_found"])
        print(f"Qidiruv xatoligi: {e}")


@dp.callback_query(F.data.startswith("dl_"))
async def download_selected(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    lang_code = user_lang.get(user_id, "uz_lat")
    idx = int(callback.data.replace("dl_", ""))

    results = search_results.get(user_id)
    if not results or idx >= len(results):
        await callback.answer("Eski qidiruv. Qaytadan qidiring.", show_alert=True)
        return

    await callback.answer()
    status_msg = await callback.message.answer(TEXTS[lang_code]["downloading"])
    file_path = None

    try:
        url = results[idx]['url']
        title = results[idx]['title']
        file_path, title = await asyncio.to_thread(download_by_url, url, title)

        if file_path and os.path.exists(file_path):
            audio = FSInputFile(file_path)
            await callback.message.answer_audio(
                audio=audio,
                title=title,
                caption="🎵 @uz_musiqa_qidir1_bot | Egasi: Muhammadamin"
            )
            await status_msg.delete()
        else:
            await status_msg.edit_text(TEXTS[lang_code]["not_found"])
    except Exception as e:
        await status_msg.edit_text(TEXTS[lang_code]["not_found"])
        print(f"Yuklab olish xatoligi: {e}")
    finally:
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass


async def handle(request):
    return web.Response(text="Bot ishlayapti! Egasi: Muhammadamin")


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


async def main():
    await start_web_server()
    await set_bot_commands()
    print("Bot muvaffaqiyatli ishga tushdi!...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
