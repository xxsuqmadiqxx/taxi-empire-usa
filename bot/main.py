import asyncio
import os
import logging
import re
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo, MenuButtonWebApp

logging.basicConfig(level=logging.INFO)
TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', '')
WEBAPP_URL = os.environ.get('WEBAPP_URL', '')

async def main():
    if not TOKEN or not WEBAPP_URL.startswith('https://'):
        raise RuntimeError('Set TELEGRAM_BOT_TOKEN and HTTPS WEBAPP_URL in .env')
    bot = Bot(TOKEN)
    dp = Dispatcher()
    await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text='Open Taxi Empire', web_app=WebAppInfo(url=WEBAPP_URL)))

    @dp.message(CommandStart())
    async def start(message: Message):
        parts=(message.text or '').split(maxsplit=1)
        referral=parts[1].strip() if len(parts)>1 else ''
        launch_url=WEBAPP_URL
        if re.fullmatch(r'ref_[A-Za-z0-9_-]{1,32}', referral):
            launch_url += ('&' if '?' in launch_url else '?') + 'ref=' + referral[4:]
        keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='🚕 OPEN TAXI EMPIRE', web_app=WebAppInfo(url=launch_url))]])
        await message.answer(
            '<b>TAXI EMPIRE USA</b>\n\nBuild your own American taxi company. Buy vehicles, hire drivers, open new cities and grow your fleet.\n\nYour first Toyota Prius is waiting.',
            reply_markup=keyboard,
            parse_mode='HTML'
        )

    @dp.message(Command('help'))
    async def help_command(message: Message):
        await message.answer('Open the game using the button below or the bot menu button.')

    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())

if __name__ == '__main__':
    asyncio.run(main())
