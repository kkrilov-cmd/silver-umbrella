from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📅 Записаться на пробное", callback_data="trial")],
            [
                InlineKeyboardButton(text="📚 Материалы", callback_data="materials"),
                InlineKeyboardButton(text="📝 Домашнее задание", callback_data="homework"),
            ],
            [
                InlineKeyboardButton(text="👤 Мой профиль", callback_data="profile"),
                InlineKeyboardButton(text="❓ Вопрос преподавателю", callback_data="question"),
            ],
        ]
    )


def subjects_keyboard(prefix: str = "subject") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="История", callback_data=f"{prefix}:История")],
            [
                InlineKeyboardButton(
                    text="Обществознание", callback_data=f"{prefix}:Обществознание"
                )
            ],
            [
                InlineKeyboardButton(
                    text="История и обществознание",
                    callback_data=f"{prefix}:История и обществознание",
                )
            ],
        ]
    )


def goals_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="ЕГЭ", callback_data="goal:ЕГЭ"),
                InlineKeyboardButton(text="ОГЭ", callback_data="goal:ОГЭ"),
            ],
            [InlineKeyboardButton(text="Повысить успеваемость", callback_data="goal:Успеваемость")],
            [InlineKeyboardButton(text="Другая цель", callback_data="goal:Другая цель")],
        ]
    )


def homework_keyboard(items: list) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"{item['id']}. {item['title']}",
                callback_data=f"hw:{item['id']}",
            )
        ]
        for item in items
    ]
    rows.append([InlineKeyboardButton(text="← Главное меню", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def back_to_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="← Главное меню", callback_data="menu")]
        ]
    )

