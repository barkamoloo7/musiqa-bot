import asyncio
import html
import logging
import os
import tempfile

import yt_dlp
from aiohttp import web
from aiogram import Bot, Dispatcher, types, F
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import CommandStart, Command
from aiogram.types import FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton, BotCommand

logging.basicConfig(level=logging.INFO)

# Render.com Environment Variables bo'limidan BOT_TOKEN ni o'qiydi
TOKEN = os.getenv("BOT_TOKEN")

bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()

user_lang = {}
search_results = {}  # (chat_id, message_id) -> qo'shiqlar

TEXTS = {
    "uz_lat": {
        "welcome": "Assalomu alaykum!\n\nMen siz izlagan musiqangizni topishga yordam beraman 🎵\n\n"
                   "<b>Qo‘shiq nomi</b> yoki <b>ijrochi ismini</b> yozib yuboring.\n\n"
                   "👤 <b>Bot egasi:</b> Muhammadamin",
        "searching": "🔎 «{query}» qidirilmoqda...",
        "choose": "Natijalar:\n\n{list}\nKerakli qo‘shiq raqamini tanlang:",
        "downloading": "⏳ Yuklab olinmoqda...",
        "not_found": "❌ Kechirasiz, qo‘shiqni topib bo‘lmadi. Boshqa nom bilan urinib ko‘ring.",
        "expired": "Natija eskirgan, qaytadan qidiring.",
        "about": "ℹ️ <b>Bot haqida</b>\n\nBu bot musiqalarni topib, MP3 formatda yuklab beradi.\n"
                 "👤 <b>Bot egasi:</b> Muhammadamin",
    },
    "uz_cyr": {
        "welcome": "Ассалому алайкум!\n\nМен сиз излаган мусиқангизни топишга ёрдам бераман 🎵\n\n"
                   "<b>Қўшиқ номи</b> ёки <b>ижрочи исмини</b> ёзиб юборинг.\n\n"
                   "👤 <b>Бот эгаси:</b> Муҳаммадамин",
        "searching": "🔎 «{query}» қидирилмоқда...",
        "choose": "Натижалар:\n\n{list}\nКеракли қўшиқ рақамини танланг:",
        "downloading": "⏳ Юклаб олинмоқда...",
        "not_found": "❌ Кечирасиз, қўшиқни топиб бўлмади. Бошқа ном билан уриниб кўринг.",
        "expired": "Натижа эскирган, қайтадан қидиринг.",
        "about": "ℹ️ <b>Бот ҳақида</b>\n\nБу бот мусиқаларни топиб, MP3 форматда юклаб беради.\n"
                 "👤 <b>Бот эгаси:</b> Муҳаммадамин",
    },
    "ru": {
        "welcome": "Здравствуйте!\n\nЯ помогу найти нужную музыку 🎵\n\n"
                   "Напишите <b>название песни</b> или <b>имя исполнителя</b>.\n\n"
                   "👤 <b>Владелец бота:</b> Мухаммадамин",
        "searching": "🔎 Ищу «{query}»...",
        "choose": "Результаты:\n\n{list}\nВыберите номер песни:",
        "downloading": "⏳ Загружаю...",
        "not_found": "❌ Не удалось найти песню. Попробуйте другое название.",
        "expired": "Результаты устарели, повторите поиск.",
        "about": "ℹ️ <b>О боте</b>\n\nБот ищет музыку и отправляет её в MP3.\n"
                 "👤 <b>Владелец:</b> Мухаммадамин",
    },
}


def t(user_id, key, **kwargs):
    return TEXTS[user_lang.get(user_id, "uz_lat")][key].format(**kwargs)


def lang_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="O‘zbekcha", callback_data="l:uz_lat"),
        InlineKeyboardButton(text="Ўзбекча", callback_data="l:uz_cyr"),
        InlineKeyboardButton(text="Русский", callback_data="l:ru"),
    ]])


def search_songs(query):
    opts = {"quiet": True, "noplaylist": True, "ignoreerrors": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"scsearch20:{query}", download=False)
    # 60 soniyagacha parchalar va 15 daqiqadan uzun mikslar chiqarib tashlanadi
    songs = [e for e in (info or {}).get("entries", [])
             if e and 60 < (e.get("duration") or 0) <= 900]
    return [{"title": e.get("title") or "Audio",
             "artist": e.get("uploader") or "",
             "duration": int(e["duration"]),
             "url": e["webpage_url"]} for e in songs[:10]]


def download_song(url, folder):
    opts = {
        "quiet": True,
        "noplaylist": True,
        "format": "bestaudio[format_id!*=preview]",
        "outtmpl": os.path.join(folder, "%(id)s.%(ext)s"),
        "postprocessors": [{"key": "FFmpegExtractAudio",
                            "preferredcodec": "mp3",
                            "preferredquality": "192"}],
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
    return os.path.join(folder, f"{info['id']}.mp3")


@dp.message(CommandStart())
async def start(message: types.Message):
    text = t(message.from_user.id, "welcome")
    if os.path.exists("banner.png"):
        await message.answer_photo(FSInputFile("banner.png"), caption=text,
                                   reply_markup=lang_keyboard())
    else:
        await message.answer(text, reply_markup=lang_keyboard())


@dp.message(Command("lang"))
async def choose_lang(message: types.Message):
    await message.answer("Til / Тил / Язык:", reply_markup=lang_keyboard())


@dp.message(Command("about"))
async def about(message: types.Message):
    await message.answer(t(message.from_user.id, "about"))


@dp.callback_query(F.data.startswith("l:"))
async def set_lang(call: types.CallbackQuery):
    user_lang[call.from_user.id] = call.data[2:]
    await call.answer("✅")
    await call.message.answer(t(call.from_user.id, "welcome"))


@dp.message(F.text & ~F.text.startswith("/"))
async def search(message: types.Message):
    uid = message.from_user.id
    query = message.text.strip()[:100]
    status = await message.answer(t(uid, "searching", query=html.escape(query)))
    try:
        songs = await asyncio.to_thread(search_songs, query)
    except Exception:
        logging.exception("Qidiruvda xato")
        songs = []
    if not songs:
        await status.edit_text(t(uid, "not_found"))
        return

    lines = ""
    for i, s in enumerate(songs, 1):
        m, sec = divmod(s["duration"], 60)
        name = html.escape(f"{s['artist']} - {s['title']}"[:80])
        lines += f"{i}. {name} ({m}:{sec:02d})\n"

    buttons = [InlineKeyboardButton(text=str(i + 1), callback_data=f"s:{i}")
               for i in range(len(songs))]
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[buttons[i:i + 5] for i in range(0, len(buttons), 5)])

    search_results[(status.chat.id, status.message_id)] = songs
    if len(search_results) > 500:  # xotira to'lib ketmasligi uchun
        search_results.pop(next(iter(search_results)))

    await status.edit_text(t(uid, "choose", list=lines), reply_markup=keyboard)


@dp.callback_query(F.data.startswith("s:"))
async def send_song(call: types.CallbackQuery):
    uid = call.from_user.id
    songs = search_results.get((call.message.chat.id, call.message.message_id))
    if not songs:
        await call.answer(t(uid, "expired"), show_alert=True)
        return
    await call.answer()
    song = songs[int(call.data[2:])]
    status = await call.message.answer(t(uid, "downloading"))
    try:
        with tempfile.TemporaryDirectory() as folder:
            path = await asyncio.to_thread(download_song, song["url"], folder)
            await call.message.answer_audio(
                FSInputFile(path), title=song["title"],
                performer=song["artist"], duration=song["duration"])
        await status.delete()
    except Exception:
        logging.exception("Yuklashda xato")
        await status.edit_text(t(uid, "not_found"))


async def health(request):
    return web.Response(text="Bot ishlayapti")


async def main():
    # Render Web Service port ochilishini kutadi
    app = web.Application()
    app.router.add_get("/", health)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", 10000))).start()

    await bot.set_my_commands([
        BotCommand(command="start", description="Boshlash"),
        BotCommand(command="lang", description="Tilni tanlash"),
        BotCommand(command="about", description="Bot haqida"),
    ])
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
