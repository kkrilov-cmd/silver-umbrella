from __future__ import annotations

import asyncio
import logging
from html import escape

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .config import Config, load_config
from .db import Database
from .keyboards import (
    back_to_menu,
    goals_keyboard,
    homework_keyboard,
    main_menu,
    subjects_keyboard,
)
from .states import HomeworkSubmission, Registration, TrialBooking, TutorQuestion


router = Router()
db: Database
config: Config


async def notify_admin(bot: Bot, text: str) -> None:
    if config.admin_chat_id:
        await bot.send_message(config.admin_chat_id, text)


async def show_menu(message: Message, text: str = "Выберите нужный раздел:") -> None:
    await message.answer(text, reply_markup=main_menu())


async def require_registration(message: Message, state: FSMContext) -> bool:
    if db.get_user(message.from_user.id):
        return True
    await state.set_state(Registration.full_name)
    await message.answer(
        "Сначала познакомимся. Напишите имя и фамилию ученика.\n\n"
        "Для отмены используйте /cancel."
    )
    return False


@router.message(Command("cancel"))
async def cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await show_menu(message, "Действие отменено.")


@router.message(CommandStart())
async def start(message: Message, state: FSMContext) -> None:
    await state.clear()
    user = db.get_user(message.from_user.id)
    if user:
        await show_menu(message, f"Здравствуйте, {escape(user['full_name'])}!")
        return
    await state.set_state(Registration.full_name)
    await message.answer(
        "Здравствуйте! Я помощник репетитора по истории и обществознанию.\n\n"
        "Помогу записаться на занятие, получить материалы и отправить домашнюю работу.\n\n"
        "Напишите имя и фамилию ученика."
    )


@router.message(Registration.full_name, F.text)
async def registration_name(message: Message, state: FSMContext) -> None:
    name = message.text.strip()
    if len(name) < 2 or len(name) > 100:
        await message.answer("Введите имя длиной от 2 до 100 символов.")
        return
    await state.update_data(full_name=name)
    await state.set_state(Registration.school_class)
    await message.answer("В каком классе учится ученик? Например: 9 или 11.")


@router.message(Registration.school_class, F.text)
async def registration_class(message: Message, state: FSMContext) -> None:
    school_class = message.text.strip()
    if len(school_class) > 30:
        await message.answer("Укажите класс короче, например: 11.")
        return
    await state.update_data(school_class=school_class)
    await state.set_state(Registration.subject)
    await message.answer("Выберите предмет:", reply_markup=subjects_keyboard())


@router.callback_query(Registration.subject, F.data.startswith("subject:"))
async def registration_subject(callback: CallbackQuery, state: FSMContext) -> None:
    subject = callback.data.split(":", 1)[1]
    await state.update_data(subject=subject)
    await state.set_state(Registration.goal)
    await callback.message.edit_text("Какая цель занятий?", reply_markup=goals_keyboard())
    await callback.answer()


@router.callback_query(Registration.goal, F.data.startswith("goal:"))
async def registration_goal(callback: CallbackQuery, state: FSMContext) -> None:
    goal = callback.data.split(":", 1)[1]
    data = await state.get_data()
    db.upsert_user(
        telegram_id=callback.from_user.id,
        username=callback.from_user.username,
        full_name=data["full_name"],
        school_class=data["school_class"],
        subject=data["subject"],
        goal=goal,
    )
    await state.clear()
    await callback.message.edit_text(
        "Регистрация завершена. Выберите нужный раздел:", reply_markup=main_menu()
    )
    await notify_admin(
        callback.bot,
        "👤 <b>Новый ученик</b>\n"
        f"Имя: {escape(data['full_name'])}\n"
        f"Класс: {escape(data['school_class'])}\n"
        f"Предмет: {escape(data['subject'])}\n"
        f"Цель: {escape(goal)}\n"
        f"Telegram ID: <code>{callback.from_user.id}</code>",
    )
    await callback.answer()


@router.callback_query(F.data == "menu")
async def menu_callback(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("Выберите нужный раздел:", reply_markup=main_menu())
    await callback.answer()


@router.callback_query(F.data == "profile")
async def profile(callback: CallbackQuery, state: FSMContext) -> None:
    user = db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Сначала зарегистрируйтесь через /start", show_alert=True)
        return
    await callback.message.edit_text(
        "👤 <b>Профиль ученика</b>\n\n"
        f"Имя: {escape(user['full_name'])}\n"
        f"Класс: {escape(user['school_class'])}\n"
        f"Предмет: {escape(user['subject'])}\n"
        f"Цель: {escape(user['goal'])}",
        reply_markup=back_to_menu(),
    )
    await callback.answer()


@router.callback_query(F.data == "trial")
async def trial_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not db.get_user(callback.from_user.id):
        await callback.answer("Сначала зарегистрируйтесь через /start", show_alert=True)
        return
    await state.set_state(TrialBooking.preferred_time)
    await callback.message.edit_text(
        "Напишите удобные дни и время для пробного занятия.\n"
        "Например: вторник или четверг после 17:00.\n\n"
        "Для отмены используйте /cancel."
    )
    await callback.answer()


@router.message(TrialBooking.preferred_time, F.text)
async def trial_finish(message: Message, state: FSMContext) -> None:
    preferred_time = message.text.strip()
    request_id = db.create_trial_request(message.from_user.id, preferred_time)
    user = db.get_user(message.from_user.id)
    await state.clear()
    await notify_admin(
        message.bot,
        "📅 <b>Новая заявка на пробное занятие</b>\n"
        f"Заявка: #{request_id}\n"
        f"Ученик: {escape(user['full_name'])}\n"
        f"Предмет: {escape(user['subject'])}\n"
        f"Удобное время: {escape(preferred_time)}\n"
        f"Telegram ID: <code>{message.from_user.id}</code>",
    )
    await show_menu(
        message,
        "Заявка отправлена преподавателю. Он подтвердит точное время в сообщении.",
    )


@router.callback_query(F.data == "materials")
async def materials(callback: CallbackQuery) -> None:
    user = db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Сначала зарегистрируйтесь через /start", show_alert=True)
        return
    items = db.list_materials(user["subject"])
    if not items:
        text = "📚 Материалы пока не добавлены. Преподаватель разместит их здесь."
    else:
        blocks = [
            f"<b>{escape(item['title'])}</b>\n{escape(item['content'])}"
            for item in items[:10]
        ]
        text = "📚 <b>Материалы</b>\n\n" + "\n\n".join(blocks)
    await callback.message.edit_text(text, reply_markup=back_to_menu())
    await callback.answer()


@router.callback_query(F.data == "homework")
async def homework_list(callback: CallbackQuery) -> None:
    user = db.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Сначала зарегистрируйтесь через /start", show_alert=True)
        return
    items = db.list_homework(user["subject"])
    if not items:
        await callback.message.edit_text(
            "📝 Активных домашних заданий пока нет.", reply_markup=back_to_menu()
        )
    else:
        await callback.message.edit_text(
            "📝 Выберите домашнее задание:", reply_markup=homework_keyboard(items)
        )
    await callback.answer()


@router.callback_query(F.data.startswith("hw:"))
async def homework_select(callback: CallbackQuery, state: FSMContext) -> None:
    homework_id = int(callback.data.split(":", 1)[1])
    item = db.get_homework(homework_id)
    if not item or not item["active"]:
        await callback.answer("Задание недоступно", show_alert=True)
        return
    await state.set_state(HomeworkSubmission.answer)
    await state.update_data(homework_id=homework_id)
    await callback.message.edit_text(
        f"📝 <b>{escape(item['title'])}</b>\n\n"
        f"{escape(item['description'])}\n\n"
        "Отправьте ответ текстом, фотографией или документом.\n"
        "Для отмены используйте /cancel."
    )
    await callback.answer()


@router.message(HomeworkSubmission.answer)
async def homework_submit(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    homework_id = int(data["homework_id"])
    item = db.get_homework(homework_id)
    if message.text:
        answer_type = "text"
        answer_value = message.text.strip()
    elif message.photo:
        answer_type = "photo"
        answer_value = message.photo[-1].file_id
    elif message.document:
        answer_type = "document"
        answer_value = message.document.file_id
    else:
        await message.answer("Отправьте ответ текстом, фотографией или документом.")
        return

    submission_id = db.create_submission(
        homework_id=homework_id,
        telegram_id=message.from_user.id,
        answer_type=answer_type,
        answer_value=answer_value,
    )
    user = db.get_user(message.from_user.id)
    await state.clear()
    await notify_admin(
        message.bot,
        "📝 <b>Новая домашняя работа</b>\n"
        f"Работа: #{submission_id}\n"
        f"Ученик: {escape(user['full_name'])}\n"
        f"Задание: {escape(item['title'])}\n"
        f"Тип ответа: {escape(answer_type)}\n"
        f"Telegram ID: <code>{message.from_user.id}</code>",
    )
    if config.admin_chat_id:
        await message.copy_to(config.admin_chat_id)
    await show_menu(message, "Работа отправлена преподавателю на проверку.")


@router.callback_query(F.data == "question")
async def question_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not db.get_user(callback.from_user.id):
        await callback.answer("Сначала зарегистрируйтесь через /start", show_alert=True)
        return
    await state.set_state(TutorQuestion.text)
    await callback.message.edit_text(
        "Напишите вопрос преподавателю одним сообщением.\n\n"
        "Для отмены используйте /cancel."
    )
    await callback.answer()


@router.message(TutorQuestion.text, F.text)
async def question_finish(message: Message, state: FSMContext) -> None:
    question = message.text.strip()
    question_id = db.create_question(message.from_user.id, question)
    user = db.get_user(message.from_user.id)
    await state.clear()
    await notify_admin(
        message.bot,
        "❓ <b>Вопрос преподавателю</b>\n"
        f"Вопрос: #{question_id}\n"
        f"Ученик: {escape(user['full_name'])}\n"
        f"Текст: {escape(question)}\n"
        f"Telegram ID: <code>{message.from_user.id}</code>\n\n"
        "Ответ: <code>/reply TELEGRAM_ID текст ответа</code>",
    )
    await show_menu(message, "Вопрос отправлен. Преподаватель ответит в этом чате.")


def is_admin(message: Message) -> bool:
    return bool(config.admin_chat_id and message.from_user.id == config.admin_chat_id)


@router.message(Command("admin"))
async def admin_panel(message: Message) -> None:
    if not is_admin(message):
        return
    values = db.counts()
    await message.answer(
        "🛠 <b>Панель преподавателя</b>\n\n"
        f"Учеников: {values['users']}\n"
        f"Заявок: {values['trial_requests']}\n"
        f"Домашних заданий: {values['homework']}\n"
        f"Сданных работ: {values['submissions']}\n"
        f"Вопросов: {values['questions']}\n\n"
        "Команды:\n"
        "<code>/students</code> — ученики\n"
        "<code>/requests</code> — заявки\n"
        "<code>/material_add Предмет | Название | Содержание</code>\n"
        "<code>/homework_add Предмет | Название | Задание</code>\n"
        "<code>/reply TELEGRAM_ID текст</code>"
    )


@router.message(Command("students"))
async def admin_students(message: Message) -> None:
    if not is_admin(message):
        return
    users = db.list_users()
    if not users:
        await message.answer("Учеников пока нет.")
        return
    lines = [
        f"• {escape(user['full_name'])}, {escape(user['school_class'])} класс, "
        f"{escape(user['subject'])} — <code>{user['telegram_id']}</code>"
        for user in users
    ]
    await message.answer("👥 <b>Ученики</b>\n\n" + "\n".join(lines))


@router.message(Command("requests"))
async def admin_requests(message: Message) -> None:
    if not is_admin(message):
        return
    requests = db.list_trial_requests()
    if not requests:
        await message.answer("Заявок пока нет.")
        return
    lines = [
        f"#{item['id']} — {escape(item['full_name'])}, {escape(item['subject'])}; "
        f"{escape(item['preferred_time'])}; ID <code>{item['telegram_id']}</code>"
        for item in requests
    ]
    await message.answer("📅 <b>Заявки</b>\n\n" + "\n".join(lines))


def parse_admin_fields(message: Message, count: int = 3) -> list[str] | None:
    raw = message.text.split(maxsplit=1)
    if len(raw) != 2:
        return None
    fields = [part.strip() for part in raw[1].split("|", count - 1)]
    if len(fields) != count or any(not field for field in fields):
        return None
    return fields


@router.message(Command("material_add"))
async def admin_add_material(message: Message) -> None:
    if not is_admin(message):
        return
    fields = parse_admin_fields(message)
    if not fields:
        await message.answer(
            "Формат: <code>/material_add Предмет | Название | Содержание</code>"
        )
        return
    material_id = db.add_material(*fields)
    await message.answer(f"Материал #{material_id} добавлен.")


@router.message(Command("homework_add"))
async def admin_add_homework(message: Message) -> None:
    if not is_admin(message):
        return
    fields = parse_admin_fields(message)
    if not fields:
        await message.answer(
            "Формат: <code>/homework_add Предмет | Название | Задание</code>"
        )
        return
    homework_id = db.add_homework(*fields)
    await message.answer(f"Домашнее задание #{homework_id} добавлено.")


@router.message(Command("reply"))
async def admin_reply(message: Message) -> None:
    if not is_admin(message):
        return
    parts = message.text.split(maxsplit=2)
    if len(parts) != 3:
        await message.answer("Формат: <code>/reply TELEGRAM_ID текст ответа</code>")
        return
    try:
        telegram_id = int(parts[1])
    except ValueError:
        await message.answer("TELEGRAM_ID должен быть числом.")
        return
    await message.bot.send_message(
        telegram_id,
        "💬 <b>Ответ преподавателя</b>\n\n" + escape(parts[2]),
        reply_markup=main_menu(),
    )
    await message.answer("Ответ отправлен.")


@router.message()
async def fallback(message: Message) -> None:
    await show_menu(message, "Я не распознал команду. Выберите действие в меню:")


async def main() -> None:
    global db, config
    config = load_config()
    db = Database(config.database_path)
    db.initialize()

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dispatcher = Dispatcher()
    dispatcher.include_router(router)
    await dispatcher.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())

