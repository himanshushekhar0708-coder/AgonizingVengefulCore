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
CUSTOM_TEST_COUNTS = (10, 20, 30, 50)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)

database = QuestionDatabase()


def subject_keyboard() -> InlineKeyboardMarkup:
    """Build the main menu with the existing subjects and Custom Test."""
    keyboard = [
        [
            InlineKeyboardButton(subject, callback_data=f"subject:{subject}")
        ]
        for subject in SUBJECTS
    ]
    keyboard.append(
        [InlineKeyboardButton("📝 Custom Test", callback_data="custom:start")]
    )
    return InlineKeyboardMarkup(keyboard)


def custom_subject_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    subject,
                    callback_data=f"custom:subject:{index}",
                )
            ]
            for index, subject in enumerate(SUBJECTS)
        ]
        + [[InlineKeyboardButton("⬅️ Back", callback_data="custom:back:menu")]]
    )


def custom_chapter_keyboard(chapters: list[str]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    chapter,
                    callback_data=f"custom:chapter:{index}",
                )
            ]
            for index, chapter in enumerate(chapters)
        ]
        + [[InlineKeyboardButton("⬅️ Back", callback_data="custom:start")]]
    )


def custom_topic_keyboard(
    topics: list[str],
    selected_indices: set[int],
) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton(
                f"{'☑️' if index in selected_indices else '⬜'} {topic}",
                callback_data=f"custom:topic:{index}",
            )
        ]
        for index, topic in enumerate(topics)
    ]
    keyboard.append(
        [
            InlineKeyboardButton(
                f"✅ Done ({len(selected_indices)} selected)",
                callback_data="custom:topics_done",
            )
        ]
    )
    keyboard.append(
        [InlineKeyboardButton("⬅️ Back", callback_data="custom:back:chapter")]
    )
    return InlineKeyboardMarkup(keyboard)


def custom_count_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    str(count),
                    callback_data=f"custom:count:{count}",
                )
                for count in CUSTOM_TEST_COUNTS
            ],
            [
                InlineKeyboardButton(
                    "⬅️ Back",
                    callback_data="custom:back:topics",
                )
            ],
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


def custom_question_keyboard(
    question: dict,
    question_index: int,
) -> InlineKeyboardMarkup:
    keyboard = [list(row) for row in question_keyboard(question).inline_keyboard]
    keyboard.append(
        [
            InlineKeyboardButton(
                "⏭ Skip Question",
                callback_data=f"custom:skip:{question_index}",
            )
        ]
    )
    return InlineKeyboardMarkup(keyboard)


def custom_action_keyboard(
    is_last_question: bool,
    question_index: int,
) -> InlineKeyboardMarkup:
    label = "📊 View Final Result" if is_last_question else "➡️ Next Question"
    action = "finish" if is_last_question else "next"
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    label,
                    callback_data=f"custom:{action}:{question_index}",
                )
            ]
        ]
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


def custom_test_stats(custom_test: dict) -> tuple[int, int, int]:
    results = custom_test["results"]
    correct = sum(result["status"] == "correct" for result in results)
    incorrect = sum(result["status"] == "incorrect" for result in results)
    unanswered = sum(result["status"] == "unanswered" for result in results)
    return correct, incorrect, unanswered


def format_custom_question(question: dict, custom_test: dict) -> str:
    correct, incorrect, unanswered = custom_test_stats(custom_test)
    question_number = custom_test["current_index"] + 1
    total_questions = len(custom_test["questions"])
    selected_topics = ", ".join(custom_test["topics"])
    return (
        f"📝 Custom Test · Question {question_number} of {total_questions}\n"
        f"Chapter: {custom_test['chapter']}\n"
        f"Topics: {selected_topics}\n\n"
        f"Questions in test: {total_questions} "
        f"(requested: {custom_test['requested_count']})\n\n"
        f"{format_question(question, correct, len(custom_test['results']))}\n\n"
        f"✅ Correct: {correct}  ❌ Incorrect: {incorrect}  "
        f"⏭ Unanswered: {unanswered}"
    )


def format_custom_skip_result(
    question: dict,
    custom_test: dict,
) -> str:
    correct_answer = question["options"][question["correct_option"]]
    correct, incorrect, unanswered = custom_test_stats(custom_test)
    return (
        f"⏭ Question skipped.\n\n"
        f"📚 {question['subject']}\n\n"
        f"<b>{question['question']}</b>\n\n"
        f"Correct answer: {OPTION_LABELS[question['correct_option']]}. "
        f"{correct_answer}\n"
        f"💡 Explanation: {question['explanation']}\n\n"
        f"✅ Correct: {correct}  ❌ Incorrect: {incorrect}  "
        f"⏭ Unanswered: {unanswered}"
    )


def _short_question_text(question: str, max_length: int = 72) -> str:
    compact = " ".join(question.split())
    if len(compact) <= max_length:
        return compact
    return f"{compact[: max_length - 1]}…"


def custom_review_text(custom_test: dict) -> str:
    lines = ["📋 Question-wise Review", ""]
    for index, (question, result) in enumerate(
        zip(custom_test["questions"], custom_test["results"]),
        start=1,
    ):
        status_icon = {
            "correct": "✅",
            "incorrect": "❌",
            "unanswered": "⏭",
        }[result["status"]]
        selected_option = result["selected_option"]
        your_answer = (
            "Skipped"
            if selected_option is None
            else f"{OPTION_LABELS[selected_option]}. "
            f"{question['options'][selected_option]}"
        )
        correct_answer = (
            f"{OPTION_LABELS[question['correct_option']]}. "
            f"{question['options'][question['correct_option']]}"
        )
        lines.append(
            f"{index}. {status_icon} {_short_question_text(question['question'])}\n"
            f"   Your answer: {your_answer}\n"
            f"   Correct answer: {correct_answer}"
        )
    return "\n".join(lines)


def split_message(text: str, max_length: int = 3500) -> list[str]:
    chunks: list[str] = []
    current_lines: list[str] = []
    current_length = 0
    for line in text.splitlines():
        line_length = len(line) + 1
        if current_lines and current_length + line_length > max_length:
            chunks.append("\n".join(current_lines))
            current_lines = []
            current_length = 0
        current_lines.append(line)
        current_length += line_length
    if current_lines:
        chunks.append("\n".join(current_lines))
    return chunks


def custom_summary_text(custom_test: dict) -> str:
    correct, incorrect, unanswered = custom_test_stats(custom_test)
    total = len(custom_test["questions"])
    percentage = (correct / total * 100) if total else 0
    return (
        "🎉 Custom Test Complete!\n\n"
        f"Subject: {custom_test['subject']}\n"
        f"Chapter: {custom_test['chapter']}\n"
        f"Topics: {', '.join(custom_test['topics'])}\n\n"
        f"Questions: {total}\n"
        f"✅ Correct: {correct}\n"
        f"❌ Incorrect: {incorrect}\n"
        f"⏭ Unanswered: {unanswered}\n\n"
        f"Score: {correct}/{total}\n"
        f"Percentage: {percentage:.1f}%\n\n"
        "Your question-wise review is below."
    )


async def show_custom_summary(
    context: ContextTypes.DEFAULT_TYPE,
    message,
) -> None:
    custom_test = context.user_data["custom_test"]
    custom_test["completed"] = True
    context.user_data["current_question"] = None
    context.user_data["answered_current"] = True
    await message.edit_text(
        custom_summary_text(custom_test),
        reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        "📝 Start Another Custom Test",
                        callback_data="custom:start",
                    )
                ],
                [
                    InlineKeyboardButton(
                        "🏠 Main Menu",
                        callback_data="custom:back:menu",
                    )
                ],
            ]
        ),
    )
    for review_chunk in split_message(custom_review_text(custom_test)):
        await message.reply_text(review_chunk)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Start or restart a practice session."""
    context.user_data.clear()
    context.user_data.update(score=0, answered=0, attempted_questions={})
    await update.message.reply_text(
        "Welcome to NEET UG MCQ Practice!\n\n"
        "Choose a subject to begin:",
        reply_markup=subject_keyboard(),
    )


async def show_custom_question(
    context: ContextTypes.DEFAULT_TYPE,
    message,
) -> None:
    custom_test = context.user_data["custom_test"]
    question = custom_test["questions"][custom_test["current_index"]]
    context.user_data["current_question"] = question
    context.user_data["answered_current"] = False
    await message.edit_text(
        format_custom_question(question, custom_test),
        parse_mode="HTML",
        reply_markup=custom_question_keyboard(
            question,
            custom_test["current_index"],
        ),
    )


async def handle_custom_answer(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    query = update.callback_query
    parts = query.data.split(":")
    if len(parts) != 3:
        await query.answer("Invalid answer.", show_alert=True)
        return

    question_id = int(parts[1])
    selected_option = int(parts[2])
    custom_test = context.user_data.get("custom_test")
    current_question = context.user_data.get("current_question")
    if (
        custom_test is None
        or custom_test.get("completed", False)
        or current_question is None
        or current_question["id"] != question_id
        or context.user_data.get("answered_current", False)
        or not 0 <= selected_option < len(current_question["options"])
    ):
        await query.answer("This question is no longer active.", show_alert=True)
        return

    await query.answer()
    is_correct = selected_option == current_question["correct_option"]
    custom_test["results"].append(
        {
            "question_id": question_id,
            "selected_option": selected_option,
            "status": "correct" if is_correct else "incorrect",
        }
    )
    context.user_data["answered_current"] = True
    correct, _, _ = custom_test_stats(custom_test)
    feedback = format_answer_result(
        current_question,
        selected_option,
        is_correct,
        correct,
        len(custom_test["results"]),
    )
    feedback += (
        f"\n\nCustom Test · Question {custom_test['current_index'] + 1} "
        f"of {len(custom_test['questions'])}"
    )
    is_last_question = (
        custom_test["current_index"] == len(custom_test["questions"]) - 1
    )
    await query.edit_message_text(
        feedback,
        parse_mode="HTML",
        reply_markup=custom_action_keyboard(
            is_last_question,
            custom_test["current_index"],
        ),
    )


async def handle_custom_skip(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    question_index: int,
) -> None:
    query = update.callback_query
    custom_test = context.user_data.get("custom_test")
    current_question = context.user_data.get("current_question")
    if (
        custom_test is None
        or custom_test.get("completed", False)
        or current_question is None
        or custom_test.get("current_index") != question_index
        or context.user_data.get("answered_current", False)
    ):
        await query.answer("This question is no longer active.", show_alert=True)
        return

    await query.answer()
    custom_test["results"].append(
        {
            "question_id": current_question["id"],
            "selected_option": None,
            "status": "unanswered",
        }
    )
    context.user_data["answered_current"] = True
    is_last_question = question_index == len(custom_test["questions"]) - 1
    await query.edit_message_text(
        format_custom_skip_result(current_question, custom_test),
        parse_mode="HTML",
        reply_markup=custom_action_keyboard(
            is_last_question,
            custom_test["current_index"],
        ),
    )


async def handle_custom_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    query = update.callback_query
    parts = query.data.split(":")
    action = parts[1] if len(parts) > 1 else ""

    if action == "start":
        await query.answer()
        context.user_data.pop("custom_test", None)
        context.user_data.pop("current_question", None)
        context.user_data["answered_current"] = False
        context.user_data["custom_setup"] = {}
        await query.edit_message_text(
            "📝 Custom Test\n\nChoose a subject:",
            reply_markup=custom_subject_keyboard(),
        )
        return

    if action == "back":
        destination = parts[2] if len(parts) > 2 else "menu"
        await query.answer()
        setup = context.user_data.get("custom_setup", {})
        if destination == "menu":
            context.user_data.pop("custom_setup", None)
            context.user_data.pop("custom_test", None)
            context.user_data.pop("current_question", None)
            context.user_data["answered_current"] = False
            await query.edit_message_text(
                "Choose an option:",
                reply_markup=subject_keyboard(),
            )
        elif destination == "chapter":
            subject = setup.get("subject")
            chapters = setup.get("chapters", [])
            if not subject or not chapters:
                await query.edit_message_text(
                    "📝 Custom Test\n\nChoose a subject:",
                    reply_markup=custom_subject_keyboard(),
                )
                return
            await query.edit_message_text(
                f"📝 Custom Test · {subject}\n\nChoose a chapter:",
                reply_markup=custom_chapter_keyboard(chapters),
            )
        elif destination == "topics":
            topics = setup.get("topics", [])
            await query.edit_message_text(
                f"📝 Custom Test · {setup.get('chapter', '')}\n\n"
                "Choose one or more topics:",
                reply_markup=custom_topic_keyboard(
                    topics,
                    set(setup.get("selected_topic_indices", [])),
                ),
            )
        return

    if action == "subject":
        try:
            subject_index = int(parts[2])
        except (IndexError, ValueError):
            await query.answer("Invalid subject.", show_alert=True)
            return
        if not 0 <= subject_index < len(SUBJECTS):
            await query.answer("Invalid subject.", show_alert=True)
            return
        subject = SUBJECTS[subject_index]
        chapters = database.get_chapters(subject)
        if not chapters:
            await query.answer("No chapters are available yet.", show_alert=True)
            return
        await query.answer()
        context.user_data["custom_setup"] = {
            "subject": subject,
            "chapters": chapters,
        }
        await query.edit_message_text(
            f"📝 Custom Test · {subject}\n\nChoose a chapter:",
            reply_markup=custom_chapter_keyboard(chapters),
        )
        return

    if action == "chapter":
        setup = context.user_data.get("custom_setup", {})
        chapters = setup.get("chapters", [])
        try:
            chapter_index = int(parts[2])
        except (IndexError, ValueError):
            await query.answer("Invalid chapter.", show_alert=True)
            return
        if not setup.get("subject") or not 0 <= chapter_index < len(chapters):
            await query.answer("Invalid chapter.", show_alert=True)
            return
        chapter = chapters[chapter_index]
        topics = database.get_topics(setup["subject"], chapter)
        if not topics:
            await query.answer("No topics are available yet.", show_alert=True)
            return
        await query.answer()
        setup.update(
            chapter=chapter,
            topics=topics,
            selected_topic_indices=[],
        )
        await query.edit_message_text(
            f"📝 Custom Test · {chapter}\n\n"
            "Choose one or more topics, then tap Done:",
            reply_markup=custom_topic_keyboard(topics, set()),
        )
        return

    if action == "topic":
        setup = context.user_data.get("custom_setup", {})
        topics = setup.get("topics", [])
        try:
            topic_index = int(parts[2])
        except (IndexError, ValueError):
            await query.answer("Invalid topic.", show_alert=True)
            return
        if not 0 <= topic_index < len(topics):
            await query.answer("Invalid topic.", show_alert=True)
            return
        selected_indices = set(setup.get("selected_topic_indices", []))
        if topic_index in selected_indices:
            selected_indices.remove(topic_index)
        else:
            selected_indices.add(topic_index)
        setup["selected_topic_indices"] = sorted(selected_indices)
        await query.answer()
        await query.edit_message_reply_markup(
            reply_markup=custom_topic_keyboard(topics, selected_indices)
        )
        return

    if action == "topics_done":
        setup = context.user_data.get("custom_setup", {})
        selected_indices = setup.get("selected_topic_indices", [])
        if not selected_indices:
            await query.answer("Select at least one topic.", show_alert=True)
            return
        topics = setup.get("topics", [])
        if any(index < 0 or index >= len(topics) for index in selected_indices):
            await query.answer("Please choose the topics again.", show_alert=True)
            return
        setup["selected_topics"] = [
            topics[index] for index in selected_indices
        ]
        await query.answer()
        await query.edit_message_text(
            "📝 Custom Test\n\nHow many questions would you like?",
            reply_markup=custom_count_keyboard(),
        )
        return

    if action == "count":
        setup = context.user_data.get("custom_setup", {})
        try:
            requested_count = int(parts[2])
        except (IndexError, ValueError):
            await query.answer("Invalid question count.", show_alert=True)
            return
        if requested_count not in CUSTOM_TEST_COUNTS:
            await query.answer("Invalid question count.", show_alert=True)
            return
        if not all(
            [
                setup.get("subject"),
                setup.get("chapter"),
                setup.get("selected_topics"),
            ]
        ):
            await query.answer("Please complete the test setup first.", show_alert=True)
            return
        questions = database.get_questions_for_test(
            setup.get("subject", ""),
            setup.get("chapter", ""),
            setup.get("selected_topics", []),
            requested_count,
        )
        if not questions:
            await query.answer("No questions are available for this selection.", show_alert=True)
            return
        await query.answer()
        context.user_data["custom_test"] = {
            "subject": setup["subject"],
            "chapter": setup["chapter"],
            "topics": setup["selected_topics"],
            "requested_count": requested_count,
            "questions": questions,
            "current_index": 0,
            "results": [],
            "completed": False,
        }
        context.user_data.pop("custom_setup", None)
        await show_custom_question(context, query.message)
        return

    if action == "skip":
        try:
            question_index = int(parts[2])
        except (IndexError, ValueError):
            await query.answer("Invalid question.", show_alert=True)
            return
        await handle_custom_skip(update, context, question_index)
        return

    if action == "next":
        custom_test = context.user_data.get("custom_test")
        try:
            question_index = int(parts[2])
        except (IndexError, ValueError):
            await query.answer("This question is no longer active.", show_alert=True)
            return
        if (
            custom_test is None
            or custom_test.get("completed", False)
            or custom_test.get("current_index") != question_index
            or not context.user_data.get("answered_current", False)
            or question_index >= len(custom_test.get("questions", [])) - 1
        ):
            await query.answer("Answer or skip the current question first.", show_alert=True)
            return
        await query.answer()
        custom_test["current_index"] += 1
        await show_custom_question(context, query.message)
        return

    if action == "finish":
        custom_test = context.user_data.get("custom_test")
        try:
            question_index = int(parts[2])
        except (IndexError, ValueError):
            await query.answer("This test result is no longer active.", show_alert=True)
            return
        if (
            custom_test is None
            or custom_test.get("completed", False)
            or custom_test.get("current_index") != question_index
            or len(custom_test["results"]) != len(custom_test["questions"])
        ):
            await query.answer("Complete the test first.", show_alert=True)
            return
        await query.answer()
        await show_custom_summary(context, query.message)
        return

    await query.answer("Unknown Custom Test action.", show_alert=True)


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
    if context.user_data.get("custom_test") is not None:
        await handle_custom_answer(update, context)
        return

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
    application.add_handler(CallbackQueryHandler(handle_custom_callback, pattern=r"^custom:"))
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