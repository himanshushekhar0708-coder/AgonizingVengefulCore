"""Telegram entry point for the NEET UG MCQ practice bot."""

from __future__ import annotations

import logging
import os

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)

from database import QuestionDatabase


TOKEN_ENV_VAR = "TELEGRAM_BOT_TOKEN"
SUBJECTS = ("Physics", "Chemistry", "Biology")
OPTION_LABELS = ("A", "B", "C", "D")

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)

database = QuestionDatabase()


def subject_keyboard() -> InlineKeyboardMarkup:
    """Build the subject selection buttons shown by /start."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    subject,
                    callback_data=f"subject:{subject}",
                )
            ]
            for subject in SUBJECTS
        ]
    )


def question_keyboard(question: dict) -> InlineKeyboardMarkup:
    """Build four answer buttons for a question."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    f"{OPTION_LABELS[index]}. {option}",
                    callback_data=f"answer:{question['id']}:{index}",
                )
            ]
            for index, option in enumerate(question["options"])
        ]
    )


def next_question_keyboard(subject: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("➡️ Next Question", callback_data=f"next:{subject}")]]
    )


def format_question(question: dict, score: int, answered: int) -> str:
    options = "\n".join(
        f"{OPTION_LABELS[index]}. {option}"
        for index, option in enumerate(question["options"])
    )
    return (
        f"📚 {question['subject']}\n\n"
        f"<b>{question['question']}</b>\n\n"
        f"{options}\n\n"
        f"Score: {score}/{answered}"
    )


def format_answer_result(
    question: dict,
    selected_option: int,
    is_correct: bool,
    score: int,
    answered: int,
) -> str:
    result = "✅ Correct!" if is_correct else "❌ Wrong!"
    correct_answer = question["options"][question["correct_option"]]
    selected_answer = question["options"][selected_option]
    answer_line = (
        f"You chose: {OPTION_LABELS[selected_option]}. {selected_answer}\n"
    )
    if not is_correct:
        answer_line += (
            f"Correct answer: {OPTION_LABELS[question['correct_option']]}. "
            f"{correct_answer}\n"
        )

    return (
        f"{result}\n\n"
        f"📚 {question['subject']}\n\n"
        f"<b>{question['question']}</b>\n\n"
        f"{answer_line}\n"
        f"💡 Explanation: {question['explanation']}\n\n"
        f"Score: {score}/{answered}"
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Start or restart a practice session."""
    context.user_data.clear()
    context.user_data.update(score=0, answered=0, attempted_questions={})
    await update.message.reply_text(
        "Welcome to NEET UG MCQ Practice!\n\n"
        "Choose a subject to begin:",
        reply_markup=subject_keyboard(),
    )


async def show_question(
    context: ContextTypes.DEFAULT_TYPE,
    subject: str,
    message,
) -> None:
    """Fetch and display one question, replacing the previous menu when possible."""
    attempted_questions = context.user_data.setdefault("attempted_questions", {})
    attempted_ids = set(attempted_questions.get(subject, []))
    question = database.get_random_question(subject, attempted_ids)
    started_new_round = False

    if question is None and attempted_ids:
        attempted_ids.clear()
        attempted_questions[subject] = []
        question = database.get_random_question(subject)
        started_new_round = True

    if question is None:
        await message.edit_text(
            f"No questions are available for {subject} yet.",
            reply_markup=subject_keyboard(),
        )
        return

    context.user_data["subject"] = subject
    context.user_data["current_question"] = question
    context.user_data["answered_current"] = False

    question_text = format_question(
        question,
        context.user_data.get("score", 0),
        context.user_data.get("answered", 0),
    )
    if started_new_round:
        question_text = (
            f"🔄 You completed all available {subject} questions. "
            "Starting a new round!\n\n"
            f"{question_text}"
        )

    await message.edit_text(
        question_text,
        parse_mode="HTML",
        reply_markup=question_keyboard(question),
    )


async def handle_subject(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    subject = query.data.split(":", 1)[1]
    await show_question(context, subject, query.message)


async def handle_answer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    parts = query.data.split(":")
    question_id = int(parts[1])
    selected_option = int(parts[2])
    current_question = context.user_data.get("current_question")

    if (
        current_question is None
        or current_question["id"] != question_id
        or context.user_data.get("answered_current", False)
    ):
        await query.answer("This question has already been answered.", show_alert=True)
        return

    await query.answer()
    is_correct = selected_option == current_question["correct_option"]
    score = context.user_data.get("score", 0) + int(is_correct)
    answered = context.user_data.get("answered", 0) + 1
    attempted_questions = context.user_data.setdefault("attempted_questions", {})
    subject_attempted_ids = set(
        attempted_questions.get(current_question["subject"], [])
    )
    subject_attempted_ids.add(current_question["id"])
    attempted_questions[current_question["subject"]] = sorted(subject_attempted_ids)
    context.user_data.update(
        score=score,
        answered=answered,
        answered_current=True,
    )

    await query.edit_message_text(
        format_answer_result(
            current_question,
            selected_option,
            is_correct,
            score,
            answered,
        ),
        parse_mode="HTML",
        reply_markup=next_question_keyboard(current_question["subject"]),
    )


async def handle_next(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    subject = query.data.split(":", 1)[1]
    await show_question(context, subject, query.message)


def build_application(token: str) -> Application:
    application = Application.builder().token(token).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(handle_subject, pattern=r"^subject:"))
    application.add_handler(CallbackQueryHandler(handle_answer, pattern=r"^answer:"))
    application.add_handler(CallbackQueryHandler(handle_next, pattern=r"^next:"))
    return application


def main() -> None:
    token = os.getenv(TOKEN_ENV_VAR)
    if not token:
        raise RuntimeError(
            f"{TOKEN_ENV_VAR} is not set. Add your bot token as a Replit Secret "
            "before starting the bot."
        )

    database.initialize()
    logger.info("Starting NEET UG MCQ practice bot")
    build_application(token).run_polling()


if __name__ == "__main__":
    main()