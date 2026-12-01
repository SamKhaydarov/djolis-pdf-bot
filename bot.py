import os
import asyncio
import logging
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, FSInputFile
from aiogram.filters import CommandStart

from pdf_editor import edit_invoice_pdf

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN muhit o'zgaruvchisi topilmadi!")

TMP_DIR = "tmp_files"
os.makedirs(TMP_DIR, exist_ok=True)

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


@dp.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "Salom! Djolis Consignment Form PDF faylini yuboring — "
        "men uni avtomatik <b>INVOICE</b> ga o'zgartirib, sanani bugungi kunga yangilab qaytaraman.",
        parse_mode="HTML",
    )


@dp.message(F.document)
async def handle_pdf(message: Message):
    doc = message.document
    orig_name = doc.file_name or "document.pdf"

    if doc.mime_type != "application/pdf" and not orig_name.lower().endswith(".pdf"):
        await message.answer("Iltimos, faqat <b>.pdf</b> formatdagi fayl yuboring.", parse_mode="HTML")
        return

    status_msg = await message.answer("Fayl qayta ishlanmoqda...")

    uid = f"{message.from_user.id}_{doc.file_unique_id}"
    input_path = os.path.join(TMP_DIR, f"in_{uid}.pdf")
    output_filename = f"INVOICE_{orig_name}" if not orig_name.lower().startswith("invoice_") else orig_name
    output_path = os.path.join(TMP_DIR, f"out_{uid}_{output_filename}")

    try:
        tg_file = await bot.get_file(doc.file_id)
        await bot.download_file(tg_file.file_path, destination=input_path)

        changes = await asyncio.to_thread(edit_invoice_pdf, input_path, output_path)

        if changes == 0:
            await status_msg.edit_text(
                "PDF ichida <b>CONSIGNMENT FORM</b> yoki sana topilmadi (fayl rasm/skaner bo'lishi mumkin).",
                parse_mode="HTML",
            )
            return

        await message.answer_document(
            document=FSInputFile(output_path, filename=output_filename),
            caption=f"Tayyor! <b>INVOICE</b> ko'rinishiga o'tkazildi ({changes} ta o'zgarish).",
            parse_mode="HTML",
        )
        await status_msg.delete()

    except Exception as e:
        logging.exception("PDF tahrirlashda xatolik")
        await status_msg.edit_text(f"Xatolik yuz berdi: <code>{e}</code>", parse_mode="HTML")
    finally:
        for path in (input_path, output_path):
            if os.path.exists(path):
                os.remove(path)


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())