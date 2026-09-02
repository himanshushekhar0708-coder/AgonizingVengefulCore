"""Telegram entry point for the NEET UG MCQ practice bot."""

from __future__ import annotations

import asyncio
import logging
import os
import time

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
CUSTOM_TEST_COUNTS = (5, 10, 20, 30, 50)
CUSTOM_DIFFICULTIES = ("Easy", "Medium", "Hard", "Mixed")
TEST_MODES = ("FULL_SYLLABUS", "SUBJECT_WISE", "CHAPTER_WISE", "CUSTOM")
NEET_SCORING = {"correct": 4, "incorrect": -1, "unanswered": 0}
DEFAULT_QUESTION_TIMER = 120  # seconds per question for timed mode

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)

database = QuestionDatabase()


def subject_keyboard() -> InlineKeyboardMarkup:
    """Build the main menu with practice subjects, Advanced Test, and Custom Test."""
    keyboard = [
        [InlineKeyboardButton("📚 Practice", callback_data="mode:practice")]
    ]
    keyboard.extend([
        [InlineKeyboardButton(subject, callback_data=f"subject:{subject}")]
        for subject in SUBJECTS
    ])
    keyboard.append([InlineKeyboardButton("🎯 Advanced Test", callback_data="mode:advanced")])
    keyboard.append([InlineKeyboardButton("📝 Custom Test", callback_data="custom:start")])
    return InlineKeyboardMarkup(keyboard)


def advanced_test_keyboard() -> InlineKeyboardMarkup:
    """Menu for advanced test modes."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🌐 Full Syllabus", callback_data="advanced:full_syllabus")],
        [InlineKeyboardButton("📚 Subject-wise", callback_data="advanced:subject_wise")],
        [InlineKeyboardButton("📖 Chapter-wise", callback_data="advanced:chapter_wise")],
        [InlineKeyboardButton("⬅️ Back", callback_data="back:main")],
    ])


def advanced_subject_keyboard() -> InlineKeyboardMarkup:
    """Select subject for subject-wise or chapter-wise test."""
    keyboard = [
        [InlineKeyboardButton(f"📚 {subject}", callback_data=f"advanced:subject:{subject}")]
        for subject in SUBJECTS
    ]
    keyboard.append([InlineKeyboardButton("⬅️ Back", callback_data="back:main")])
    return InlineKeyboardMarkup(keyboard)


def advanced_chapter_keyboard(subject: str) -> InlineKeyboardMarkup:
    """Select chapter for chapter-wise test."""
    chapters = database.get_chapters(subject)
    if not chapters:
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("❌ No chapters", callback_data="back:main")],
            [InlineKeyboardButton("⬅️ Back", callback_data="back:main")],
        ])
    
    keyboard = [
        [InlineKeyboardButton(f"📖 {chapter}", callback_data=f"advanced:chapter:{subject}:{chapter}")]
        for chapter in chapters
    ]
    keyboard.append([InlineKeyboardButton("⬅️ Back", callback_data="back:main")])
    return InlineKeyboardMarkup(keyboard)


def custom_subject_keyboard(selected_indices: set[int]) -> InlineKeyboardMarkup:
    """Multi-select subjects for custom test."""
    keyboard = []
    for index, subject in enumerate(SUBJECTS):
        checkbox = "☑️" if index in selected_indices else "⬜"
        keyboard.append([
            InlineKeyboardButton(
                f"{checkbox} {subject}",
                callback_data=f"custom:subject:{index}",
            )
        ])
    keyboard.append([
        InlineKeyboardButton(
            f"✅ Done ({len(selected_indices)} selected)",
            callback_data="custom:subjects_done",
        )
    ])
    keyboard.append([InlineKeyboardButton("⬅️ Back", callback_data="custom:back:menu")])
    return InlineKeyboardMarkup(keyboard)


def custom_chapters_keyboard(
    chapters: list[str],
    selected_indices: set[int],
) -> InlineKeyboardMarkup:
    """Multi-select chapters for custom test."""
    keyboard = []
    for index, chapter in enumerate(chapters):
        checkbox = "☑️" if index in selected_indices else "⬜"
        keyboard.append([
            InlineKeyboardButton(
                f"{checkbox} {chapter}",
                callback_data=f"custom:chapter:{index}",
            )
        ])
    keyboard.append([
        InlineKeyboardButton(
            f"✅ Done ({len(selected_indices)} selected)",
            callback_data="custom:chapters_done",
        )
    ])
    keyboard.append([InlineKeyboardButton("⬅️ Back", callback_data="custom:back:subjects")])
    return InlineKeyboardMarkup(keyboard)


def custom_topic_keyboard(
    topics: list[str],
    selected_indices: set[int],
) -> InlineKeyboardMarkup:
    """Multi-select topics for custom test."""
    keyboard = []
    for index, topic in enumerate(topics):
        checkbox = "☑️" if index in selected_indices else "⬜"
        keyboard.append([
            InlineKeyboardButton(
                f"{checkbox} {topic}",
                callback_data=f"custom:topic:{index}",
            )
        ])
    keyboard.append([
        InlineKeyboardButton(
            f"✅ Done ({len(selected_indices)} selected)",
            callback_data="custom:topics_done",
        )
    ])
    keyboard.append([InlineKeyboardButton("⬅️ Back", callback_data="custom:back:chapters")])
    return InlineKeyboardMarkup(keyboard)


def custom_source_keyboard() -> InlineKeyboardMarkup:
    """Select question source."""
    keyboard = [
        [InlineKeyboardButton("📋 PYQ (Previous Year Questions)", callback_data="custom:source:PYQ")],
        [InlineKeyboardButton("📚 MCQ Practice", callback_data="custom:source:MCQ")],
        [InlineKeyboardButton("📖 NCERT-based", callback_data="custom:source:NCERT")],
        [InlineKeyboardButton("🎲 Mixed", callback_data="custom:source:Mixed")],
        [InlineKeyboardButton("⬅️ Back", callback_data="custom:back:topics")],
    ]
    return InlineKeyboardMarkup(keyboard)


def custom_pyq_years_keyboard(years: list[int]) -> InlineKeyboardMarkup:
    """Select PYQ years."""
    keyboard = []
    for year in years:
        keyboard.append([
            InlineKeyboardButton(
                str(year),
                callback_data=f"custom:pyq_year:{year}",
            )
        ])
    keyboard.append([InlineKeyboardButton("✅ Done", callback_data="custom:pyq_done")])
    keyboard.append([InlineKeyboardButton("⬅️ Back", callback_data="custom:back:source")])
    return InlineKeyboardMarkup(keyboard)


def custom_difficulty_keyboard(selected_indices: set[int]) -> InlineKeyboardMarkup:
    """Multi-select difficulty levels."""
    keyboard = []
    for index, difficulty in enumerate(CUSTOM_DIFFICULTIES):
        checkbox = "☑️" if index in selected_indices else "⬜"
        keyboard.append([
            InlineKeyboardButton(
                f"{checkbox} {difficulty}",
                callback_data=f"custom:difficulty:{index}",
            )
        ])
    keyboard.append([
        InlineKeyboardButton(
            f"✅ Done ({len(selected_indices)} selected)",
            callback_data="custom:difficulties_done",
        )
    ])
    keyboard.append([InlineKeyboardButton("⬅️ Back", callback_data="custom:back:pyq")])
    return InlineKeyboardMarkup(keyboard)


def custom_count_keyboard() -> InlineKeyboardMarkup:
    """Select question count."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    str(count),
                    callback_data=f"custom:count:{count}",
                )
                for count in CUSTOM_TEST_COUNTS[:3]
            ],
            [
                InlineKeyboardButton(
                    str(count),
                    callback_data=f"custom:count:{count}",
                )
                for count in CUSTOM_TEST_COUNTS[3:]
            ],
            [
                InlineKeyboardButton(
                    "🔢 Custom",
                    callback_data="custom:custom_count",
                )
            ],
            [
                InlineKeyboardButton(
                    "⬅️ Back",
                    callback_data="custom:back:difficulty",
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
    total_questions: int,
    can_go_back: bool = True,
) -> InlineKeyboardMarkup:
    keyboard = [list(row) for row in question_keyboard(question).inline_keyboard]
    
    nav_buttons = []
    if can_go_back and question_index > 0:
        nav_buttons.append(InlineKeyboardButton("⬅️ Previous", callback_data=f"custom:prev:{question_index}"))
    nav_buttons.extend([
        InlineKeyboardButton("🧹 Clear", callback_data=f"custom:clear:{question_index}"),
        InlineKeyboardButton("⏭️ Skip", callback_data=f"custom:skip:{question_index}"),
    ])
    keyboard.append(nav_buttons)
    
    bottom_buttons = []
    if question_index > 0:
        bottom_buttons.append(InlineKeyboardButton("⬅️ Back", callback_data="custom:back:menu"))
    if not bottom_buttons:
        keyboard.append([InlineKeyboardButton("⬅️ Back", callback_data="custom:back:menu")])
    else:
        keyboard.append(bottom_buttons)
    
    return InlineKeyboardMarkup(keyboard)


def custom_action_keyboard(
    is_last_question: bool,
    question_index: int,
) -> InlineKeyboardMarkup:
    label = "📊 View Result" if is_last_question else "➡️ Next"
    action = "finish" if is_last_question else "next"
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    label,
                    callback_data=f"custom:{action}:{question_index}",
                )
            ],
            [
                InlineKeyboardButton(
                    "⬅️ Back to Menu",
                    callback_data=f"custom:back:menu",
                ),
            ],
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
    result = "✅ <b>CORRECT!</b>" if is_correct else "❌ <b>WRONG!</b>"
    correct_answer = question["options"][question["correct_option"]]
    selected_answer = question["options"][selected_option]
    answer_line = (
        f"<b>Your answer:</b> {OPTION_LABELS[selected_option]}. {selected_answer}\n"
    )
    if not is_correct:
        answer_line += (
            f"<b>Correct answer:</b> {OPTION_LABELS[question['correct_option']]}. "
            f"{correct_answer}\n"
        )

    return (
        f"{result}\n\n"
        f"📚 {question['subject']}\n\n"
        f"<b>{question['question']}</b>\n\n"
        f"{answer_line}\n"
        f"💡 <b>Explanation:</b> {question['explanation']}\n\n"
        f"Score: {score}/{answered}"
    )


def custom_test_stats(custom_test: dict) -> tuple[int, int, int]:
    results = custom_test["results"]
    correct = sum(result["status"] == "correct" for result in results)
    incorrect = sum(result["status"] == "incorrect" for result in results)
    unanswered = sum(result["status"] == "unanswered" for result in results)
    return correct, incorrect, unanswered


def get_time_remaining(custom_test: dict) -> int:
    """Get remaining time in seconds."""
    if custom_test.get("time_limit") is None:
        return -1
    elapsed = time.time() - custom_test.get("start_time", time.time())
    remaining = custom_test.get("time_limit") - int(elapsed)
    return max(0, remaining)


def format_time(seconds: int) -> str:
    """Format seconds as MM:SS."""
    if seconds < 0:
        return "∞"
    minutes = seconds // 60
    secs = seconds % 60
    return f"{minutes:02d}:{secs:02d}"


def format_custom_question(question: dict, custom_test: dict) -> str:
    correct, incorrect, unanswered = custom_test_stats(custom_test)
    question_number = custom_test["current_index"] + 1
    total_questions = len(custom_test["questions"])
    selected_topics = ", ".join(custom_test["topics"])
    
    time_remaining = get_time_remaining(custom_test)
    timer_str = f"⏱ {format_time(time_remaining)}" if time_remaining >= 0 else ""
    
    return (
        f"📝 Q{question_number}/{total_questions} {timer_str}\n"
        f"Chapters: {', '.join(custom_test['chapters'])}\n"
        f"Topics: {selected_topics}\n\n"
        f"{format_question(question, correct, len(custom_test['results']))}\n\n"
        f"✅ {correct}  ❌ {incorrect}  ⏭ {unanswered}"
    )


def format_custom_skip_result(
    question: dict,
    custom_test: dict,
) -> str:
    correct_answer = question["options"][question["correct_option"]]
    correct, incorrect, unanswered = custom_test_stats(custom_test)
    
    time_remaining = get_time_remaining(custom_test)
    timer_str = f"\n⏱ Time remaining: {format_time(time_remaining)}" if time_remaining >= 0 else ""
    
    return (
        f"⏭ <b>Question Skipped</b>{timer_str}\n\n"
        f"📚 {question['subject']}\n\n"
        f"<b>{question['question']}</b>\n\n"
        f"<b>Correct answer:</b> {OPTION_LABELS[question['correct_option']]}. "
        f"{correct_answer}\n"
        f"💡 <b>Explanation:</b> {question['explanation']}\n\n"
        f"✅ {correct}  ❌ {incorrect}  ⏭ {unanswered}"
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
        source_info = f" [{question.get('source', 'N/A')}" + (f" {question.get('year')}" if question.get('year') else "") + "]"
        lines.append(
            f"{index}. {status_icon} {_short_question_text(question['question'])}{source_info}\n"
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
    
    # Calculate time information
    time_used = int(time.time() - custom_test.get("start_time", time.time()))
    time_remaining = custom_test.get("time_limit", 0) - time_used if custom_test.get("time_limit") else 0
    time_used = max(0, time_used)
    time_remaining = max(0, time_remaining)
    
    time_info = ""
    if custom_test.get("time_limit"):
        time_info = f"\nTime used: {format_time(time_used)}\nTime remaining: {format_time(time_remaining)}"
    
    source_info = ""
    if custom_test.get("source"):
        if custom_test["source"] == "PYQ" and custom_test.get("pyq_years"):
            source_info = f"\nSource: {custom_test['source']} ({', '.join(map(str, custom_test['pyq_years']))})"
        else:
            source_info = f"\nSource: {custom_test['source']}"
    
    difficulty_info = ""
    if custom_test.get("difficulties"):
        difficulty_info = f"\nDifficulty: {', '.join(custom_test['difficulties'])}"
    
    return (
        "🎉 Custom Test Complete!\n\n"
        f"Subject(s): {', '.join(custom_test['subjects'])}\n"
        f"Chapter(s): {', '.join(custom_test['chapters'])}\n"
        f"Topics: {', '.join(custom_test['topics'])}"
        f"{source_info}{difficulty_info}\n\n"
        f"Questions: {total}\n"
        f"✅ Correct: {correct}\n"
        f"❌ Incorrect: {incorrect}\n"
        f"⏭ Unanswered: {unanswered}\n\n"
        f"Score: {correct}/{total}\n"
        f"Percentage: {percentage:.1f}%{time_info}\n\n"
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


async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Start or restart a practice session."""
    context.user_data.clear()

    context.user_data.update({
        "score": 0,
        "answered": 0,
        "attempted_questions": {}
    })

    welcome_text = (
        "🧬 <b>NEET UG MCQ PRACTICE</b>\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        "🎯 Practice smart. Improve daily.\n\n"
        "<b>Choose your mode:</b>\n"
        "📚 Practice - Subject-wise questions\n"
        "🎯 Advanced - Full tests by subject/chapter\n"
        "📝 Custom - Build your own test\n\n"
        "💡 Answer questions, track your progress "
        "and strengthen your NEET preparation.\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "🚀 <b>Let's begin your NEET journey!</b>"
    )

    await update.message.reply_text(
        welcome_text,
        parse_mode="HTML",
        reply_markup=subject_keyboard(),
    )

async def show_custom_question(
    context: ContextTypes.DEFAULT_TYPE,
    message,
) -> None:
    custom_test = context.user_data["custom_test"]
    
    # Check if time expired
    time_remaining = get_time_remaining(custom_test)
    if time_remaining == 0 and custom_test.get("time_limit") is not None:
        # Auto-submit the test
        await show_custom_summary(context, message)
        return
    
    question = custom_test["questions"][custom_test["current_index"]]
    context.user_data["current_question"] = question
    context.user_data["answered_current"] = False
    
    text = format_custom_question(question, custom_test)
    markup = custom_question_keyboard(
        question,
        custom_test["current_index"],
        len(custom_test["questions"]),
    )
    
    try:
        await message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=markup,
        )
    except Exception as e:
        if "not modified" not in str(e).lower():
            raise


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
    
    time_remaining = get_time_remaining(custom_test)
    if time_remaining >= 0:
        feedback += f"\n\n⏱ Time remaining: {format_time(time_remaining)}"
    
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
        context.user_data["custom_setup"] = {
            "selected_subject_indices": set(),
            "selected_chapter_indices": set(),
            "selected_topic_indices": set(),
            "selected_difficulty_indices": set(),
            "selected_pyq_years": set(),
        }
        await query.edit_message_text(
            "� Select Subjects\n\nChoose one or more:",
            reply_markup=custom_subject_keyboard(set()),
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
        elif destination == "subjects":
            await query.edit_message_text(
                "� Select Subjects\n\nChoose one or more:",
                reply_markup=custom_subject_keyboard(
                    set(setup.get("selected_subject_indices", []))
                ),
            )
        elif destination == "chapters":
            subjects = setup.get("subjects", [])
            selected_subject_indices = setup.get("selected_subject_indices", [])
            subject_names = [SUBJECTS[i] for i in selected_subject_indices]
            await query.edit_message_text(
                f"📖 Select Chapters\n\n{', '.join(subject_names)}",
                reply_markup=custom_chapters_keyboard(
                    setup.get("chapters", []),
                    set(setup.get("selected_chapter_indices", [])),
                ),
            )
        elif destination == "topics":
            chapters = setup.get("chapters", [])
            selected_chapter_indices = setup.get("selected_chapter_indices", [])
            chapter_names = [chapters[i] for i in selected_chapter_indices]
            await query.edit_message_text(
                f"📚 Select Topics\n\n{', '.join(chapter_names)}",
                reply_markup=custom_topic_keyboard(
                    setup.get("topics", []),
                    set(setup.get("selected_topic_indices", [])),
                ),
            )
        elif destination == "source":
            await query.edit_message_text(
                "🎯 Question Source\n\nChoose one:",
                reply_markup=custom_source_keyboard(),
            )
        elif destination == "pyq":
            # Only show pyq years if we actually showed it before
            if setup.get("showed_pyq_step", False):
                await query.edit_message_text(
                    "📅 PYQ Years\n\nSelect years (optional - leave empty for all):",
                    reply_markup=custom_pyq_years_keyboard(setup.get("pyq_years", [])),
                )
            else:
                # If we didn't show pyq, go back to source instead
                await query.edit_message_text(
                    "🎯 Question Source\n\nChoose question source:",
                    reply_markup=custom_source_keyboard(),
                )
        elif destination == "difficulty":
            await query.edit_message_text(
                "⚙️ Difficulty Level\n\nChoose one or more:",
                reply_markup=custom_difficulty_keyboard(
                    set(setup.get("selected_difficulty_indices", []))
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
        
        setup = context.user_data.get("custom_setup", {})
        selected_indices = set(setup.get("selected_subject_indices", []))
        if subject_index in selected_indices:
            selected_indices.remove(subject_index)
        else:
            selected_indices.add(subject_index)
        setup["selected_subject_indices"] = sorted(selected_indices)
        await query.answer()
        await query.edit_message_reply_markup(
            reply_markup=custom_subject_keyboard(selected_indices)
        )
        return

    if action == "subjects_done":
        setup = context.user_data.get("custom_setup", {})
        selected_indices = setup.get("selected_subject_indices", [])
        if not selected_indices:
            await query.answer("Select at least one subject.", show_alert=True)
            return
        
        # Fetch all chapters for selected subjects
        all_chapters = set()
        for subject_index in selected_indices:
            subject = SUBJECTS[subject_index]
            chapters = database.get_chapters(subject)
            all_chapters.update(chapters)
        
        all_chapters = sorted(all_chapters)
        if not all_chapters:
            await query.answer("No chapters available for selected subjects.", show_alert=True)
            return
        
        setup["subjects"] = [SUBJECTS[i] for i in selected_indices]
        setup["chapters"] = all_chapters
        setup["selected_chapter_indices"] = []
        
        await query.answer()
        subject_names = ", ".join(setup["subjects"])
        await query.edit_message_text(
            f"� Select Chapters\n\n{subject_names}",
            reply_markup=custom_chapters_keyboard(all_chapters, set()),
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
        if not 0 <= chapter_index < len(chapters):
            await query.answer("Invalid chapter.", show_alert=True)
            return
        
        selected_indices = set(setup.get("selected_chapter_indices", []))
        if chapter_index in selected_indices:
            selected_indices.remove(chapter_index)
        else:
            selected_indices.add(chapter_index)
        setup["selected_chapter_indices"] = sorted(selected_indices)
        
        await query.answer()
        await query.edit_message_reply_markup(
            reply_markup=custom_chapters_keyboard(chapters, selected_indices)
        )
        return

    if action == "chapters_done":
        setup = context.user_data.get("custom_setup", {})
        selected_chapter_indices = setup.get("selected_chapter_indices", [])
        if not selected_chapter_indices:
            await query.answer("Select at least one chapter.", show_alert=True)
            return
        
        chapters = setup.get("chapters", [])
        selected_chapters = [chapters[i] for i in selected_chapter_indices]
        
        # Fetch all topics for selected chapters and subjects
        all_topics = set()
        for subject in setup.get("subjects", []):
            for chapter in selected_chapters:
                topics = database.get_topics(subject, chapter)
                all_topics.update(topics)
        
        all_topics = sorted(all_topics)
        if not all_topics:
            await query.answer("No topics available for selected chapters.", show_alert=True)
            return
        
        setup["selected_chapters"] = selected_chapters
        setup["topics"] = all_topics
        setup["selected_topic_indices"] = []
        
        await query.answer()
        chapter_names = ", ".join(selected_chapters)
        await query.edit_message_text(
            f"� Select Topics\n\n{chapter_names}",
            reply_markup=custom_topic_keyboard(all_topics, set()),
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
        selected_topic_indices = setup.get("selected_topic_indices", [])
        if not selected_topic_indices:
            await query.answer("Select at least one topic.", show_alert=True)
            return
        
        topics = setup.get("topics", [])
        selected_topics = [topics[i] for i in selected_topic_indices]
        setup["selected_topics"] = selected_topics
        
        await query.answer()
        await query.edit_message_text(
            "🎯 Question Source\n\nChoose one:",
            reply_markup=custom_source_keyboard(),
        )
        return

    if action == "source":
        source = parts[2] if len(parts) > 2 else None
        if source not in ["PYQ", "MCQ", "NCERT", "Mixed"]:
            await query.answer("Invalid source.", show_alert=True)
            return
        
        setup = context.user_data.get("custom_setup", {})
        setup["source"] = source
        
        await query.answer()
        if source == "PYQ":
            pyq_years = database.get_pyq_years()
            if pyq_years:
                setup["pyq_years"] = pyq_years
                setup["selected_pyq_years"] = set()
                setup["showed_pyq_step"] = True
                await query.edit_message_text(
                    "📅 PYQ Years\n\nSelect years (optional - leave empty for all):",
                    reply_markup=custom_pyq_years_keyboard(pyq_years),
                )
            else:
                setup["selected_pyq_years"] = set()
                setup["showed_pyq_step"] = False
                await query.edit_message_text(
                    "⚙️ Difficulty Level\n\nChoose difficulty level(s):",
                    reply_markup=custom_difficulty_keyboard(set()),
                )
        else:
            setup["showed_pyq_step"] = False
            await query.edit_message_text(
                "⚙️ Difficulty Level\n\nChoose difficulty level(s):",
                reply_markup=custom_difficulty_keyboard(set()),
            )
        return

    if action == "pyq_year":
        year = int(parts[2])
        setup = context.user_data.get("custom_setup", {})
        selected_years = set(setup.get("selected_pyq_years", []))
        if year in selected_years:
            selected_years.remove(year)
        else:
            selected_years.add(year)
        setup["selected_pyq_years"] = sorted(selected_years)
        
        await query.answer()
        await query.edit_message_reply_markup(
            reply_markup=custom_pyq_years_keyboard(setup.get("pyq_years", []))
        )
        return

    if action == "pyq_done":
        setup = context.user_data.get("custom_setup", {})
        await query.answer()
        await query.edit_message_text(
            "⚙️ Difficulty Level\n\nChoose difficulty level(s):",
            reply_markup=custom_difficulty_keyboard(set()),
        )
        return

    if action == "difficulty":
        try:
            difficulty_index = int(parts[2])
        except (IndexError, ValueError):
            await query.answer("Invalid difficulty.", show_alert=True)
            return
        if not 0 <= difficulty_index < len(CUSTOM_DIFFICULTIES):
            await query.answer("Invalid difficulty.", show_alert=True)
            return
        
        setup = context.user_data.get("custom_setup", {})
        selected_indices = set(setup.get("selected_difficulty_indices", []))
        if difficulty_index in selected_indices:
            selected_indices.remove(difficulty_index)
        else:
            selected_indices.add(difficulty_index)
        setup["selected_difficulty_indices"] = sorted(selected_indices)
        
        await query.answer()
        await query.edit_message_reply_markup(
            reply_markup=custom_difficulty_keyboard(selected_indices)
        )
        return

    if action == "difficulties_done":
        setup = context.user_data.get("custom_setup", {})
        selected_difficulty_indices = setup.get("selected_difficulty_indices", [])
        
        difficulties = [
            CUSTOM_DIFFICULTIES[i] for i in selected_difficulty_indices
        ] if selected_difficulty_indices else None
        setup["selected_difficulties"] = difficulties
        
        await query.answer()
        await query.edit_message_text(
            "� Question Count\n\nHow many questions?",
            reply_markup=custom_count_keyboard(),
        )
        return

    if action == "count":
        try:
            requested_count = int(parts[2])
        except (IndexError, ValueError):
            await query.answer("Invalid question count.", show_alert=True)
            return
        if requested_count not in CUSTOM_TEST_COUNTS:
            await query.answer("Invalid question count.", show_alert=True)
            return
        
        setup = context.user_data.get("custom_setup", {})
        if not all([
            setup.get("subjects"),
            setup.get("selected_chapters"),
            setup.get("selected_topics"),
        ]):
            await query.answer("Please complete the test setup first.", show_alert=True)
            return
        
        # Build filter parameters
        subjects = setup.get("subjects", [])
        chapters = setup.get("selected_chapters", [])
        topics = setup.get("selected_topics", [])
        source = setup.get("source")
        
        # Build sources list based on selection
        sources_filter = None
        if source == "Mixed":
            sources_filter = None  # No filter, get all
        elif source:
            sources_filter = [source]
        
        # Build years list
        years_filter = None
        if source == "PYQ":
            selected_years = setup.get("selected_pyq_years", [])
            if selected_years:
                years_filter = list(selected_years)
            # else: get all PYQ
        
        # Build difficulties list
        difficulties_filter = setup.get("selected_difficulties")
        
        questions = database.get_questions_for_test(
            subjects=subjects,
            chapters=chapters,
            topics=topics,
            limit=requested_count,
            sources=sources_filter,
            years=years_filter,
            difficulties=difficulties_filter,
        )
        
        if not questions:
            await query.answer("No questions available for this selection.", show_alert=True)
            return
        
        await query.answer()
        
        # Create the custom test
        context.user_data["custom_test"] = {
            "subjects": subjects,
            "chapters": chapters,
            "topics": topics,
            "source": source,
            "pyq_years": list(setup.get("selected_pyq_years", [])) if source == "PYQ" else [],
            "difficulties": setup.get("selected_difficulties"),
            "requested_count": requested_count,
            "questions": questions,
            "current_index": 0,
            "results": [],
            "completed": False,
            "start_time": time.time(),
            "time_limit": None,  # No time limit by default
        }
        context.user_data.pop("custom_setup", None)
        await show_custom_question(context, query.message)
        return

    if action == "custom_count":
        await query.answer("Custom count feature coming soon. Please select from available options.")
        return

    if action == "skip":
        try:
            question_index = int(parts[2])
        except (IndexError, ValueError):
            await query.answer("Invalid question.", show_alert=True)
            return
        await handle_custom_skip(update, context, question_index)
        return

    if action == "clear":
        try:
            question_index = int(parts[2])
        except (IndexError, ValueError):
            await query.answer("Invalid question.", show_alert=True)
            return
        
        custom_test = context.user_data.get("custom_test")
        current_question = context.user_data.get("current_question")
        
        if (
            custom_test is None
            or custom_test.get("completed", False)
            or current_question is None
            or custom_test.get("current_index") != question_index
            or not context.user_data.get("answered_current", False)
        ):
            await query.answer("No answer to clear.", show_alert=True)
            return
        
        await query.answer("Answer cleared!")
        context.user_data["answered_current"] = False
        await show_custom_question(context, query.message)
        return

    if action == "prev":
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
            or question_index == 0
        ):
            await query.answer("Cannot go to previous question.", show_alert=True)
            return
        await query.answer()
        custom_test["current_index"] -= 1
        context.user_data["answered_current"] = False
        await show_custom_question(context, query.message)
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


async def handle_mode_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Handle mode selection (Practice, Advanced, Custom)."""
    query = update.callback_query
    parts = query.data.split(":")
    mode = parts[1] if len(parts) > 1 else ""
    
    if mode == "practice":
        await query.answer()
        await query.edit_message_text(
            "📚 <b>Practice Mode</b>\n\nSelect a subject to practice:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(f"⚛️ {subject}", callback_data=f"subject:{subject}")]
                for subject in SUBJECTS
            ] + [[InlineKeyboardButton("⬅️ Back", callback_data="back:main")]]),
        )
    elif mode == "advanced":
        await query.answer()
        await query.edit_message_text(
            "🎯 <b>Advanced Test</b>\n\nChoose a test type:",
            parse_mode="HTML",
            reply_markup=advanced_test_keyboard(),
        )


async def handle_advanced_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Handle all advanced test mode callbacks."""
    query = update.callback_query
    parts = query.data.split(":")
    action = parts[1] if len(parts) > 1 else ""
    
    # Mode selection actions
    if action == "full_syllabus":
        await query.answer()
        context.user_data["advanced_test"] = {
            "mode": "full_syllabus",
            "subjects": list(SUBJECTS),
            "chapters": [],
            "topics": [],
            "questions": [],
            "current_index": 0,
            "results": [],
            "completed": False,
            "start_time": time.time(),
        }
        
        # Fetch all questions for all subjects and chapters
        all_questions = []
        for subject in SUBJECTS:
            chapters = database.get_chapters(subject)
            for chapter in chapters:
                topics = database.get_topics(subject, chapter)
                questions = database.get_questions_for_test(
                    subjects=[subject],
                    chapters=[chapter],
                    topics=topics,
                    limit=1000,  # Large number to get all
                )
                all_questions.extend(questions)
        
        if not all_questions:
            await query.answer("No questions available.", show_alert=True)
            return
        
        # Limit to first 50 for practical testing
        context.user_data["advanced_test"]["questions"] = all_questions[:50]
        await show_advanced_question(context, query.message)
    
    elif action == "subject_wise":
        await query.answer()
        await query.edit_message_text(
            "📚 <b>Subject-wise Test</b>\n\nSelect a subject:",
            parse_mode="HTML",
            reply_markup=advanced_subject_keyboard(),
        )
    
    elif action == "chapter_wise":
        await query.answer()
        await query.edit_message_text(
            "📖 <b>Chapter-wise Test</b>\n\nSelect a subject:",
            parse_mode="HTML",
            reply_markup=advanced_subject_keyboard(),
        )
    
    elif action == "subject":
        # For subject-wise test
        subject = parts[2] if len(parts) > 2 else ""
        if subject not in SUBJECTS:
            await query.answer("Invalid subject.", show_alert=True)
            return
        
        await query.answer()
        context.user_data["advanced_test"] = {
            "mode": "subject_wise",
            "subjects": [subject],
            "chapters": [],
            "topics": [],
            "questions": [],
            "current_index": 0,
            "results": [],
            "completed": False,
            "start_time": time.time(),
        }
        
        # Fetch all questions for this subject
        chapters = database.get_chapters(subject)
        all_questions = []
        for chapter in chapters:
            topics = database.get_topics(subject, chapter)
            questions = database.get_questions_for_test(
                subjects=[subject],
                chapters=[chapter],
                topics=topics,
                limit=1000,
            )
            all_questions.extend(questions)
        
        if not all_questions:
            await query.answer("No questions available for this subject.", show_alert=True)
            return
        
        # Limit to first 50
        context.user_data["advanced_test"]["questions"] = all_questions[:50]
        await show_advanced_question(context, query.message)
    
    elif action == "chapter":
        # For chapter-wise test
        subject = parts[2] if len(parts) > 2 else ""
        chapter = parts[3] if len(parts) > 3 else ""
        
        if subject not in SUBJECTS:
            await query.answer("Invalid subject.", show_alert=True)
            return
        
        await query.answer()
        context.user_data["advanced_test"] = {
            "mode": "chapter_wise",
            "subjects": [subject],
            "chapters": [chapter],
            "topics": [],
            "questions": [],
            "current_index": 0,
            "results": [],
            "completed": False,
            "start_time": time.time(),
        }
        
        # Fetch all questions for this chapter
        topics = database.get_topics(subject, chapter)
        questions = database.get_questions_for_test(
            subjects=[subject],
            chapters=[chapter],
            topics=topics,
            limit=1000,
        )
        
        if not questions:
            await query.answer("No questions available for this chapter.", show_alert=True)
            return
        
        # Limit to first 50
        context.user_data["advanced_test"]["questions"] = questions[:50]
        await show_advanced_question(context, query.message)
    
    # Answer and navigation actions in advanced test
    elif action == "answer":
        question_id = int(parts[2])
        selected_option = int(parts[3])
        advanced_test = context.user_data.get("advanced_test")
        current_question = context.user_data.get("current_question")
        
        if (
            advanced_test is None
            or advanced_test.get("completed", False)
            or current_question is None
            or current_question["id"] != question_id
            or context.user_data.get("answered_current", False)
        ):
            await query.answer("This question is no longer active.", show_alert=True)
            return
        
        await query.answer()
        is_correct = selected_option == current_question["correct_option"]
        
        result = {
            "question_id": question_id,
            "selected_option": selected_option,
            "status": "correct" if is_correct else "incorrect",
        }
        advanced_test["results"].append(result)
        context.user_data["answered_current"] = True
        
        # Show result
        text = (
            f"Q{advanced_test['current_index'] + 1}/{len(advanced_test['questions'])}\n\n"
            f"{'✅ <b>CORRECT!</b>' if is_correct else '❌ <b>WRONG!</b>'}\n\n"
            f"Your answer: {OPTION_LABELS[selected_option]}\n"
            f"Correct: {OPTION_LABELS[current_question['correct_option']]}\n\n"
            f"<b>Explanation:</b>\n{current_question.get('explanation', 'N/A')}"
        )
        
        keyboard = []
        if advanced_test["current_index"] < len(advanced_test["questions"]) - 1:
            keyboard.append([InlineKeyboardButton("➡️ Next", callback_data=f"advanced:next:{advanced_test['current_index']}")])
        else:
            keyboard.append([InlineKeyboardButton("📊 Finish", callback_data=f"advanced:finish:{advanced_test['current_index']}")])
        keyboard.append([InlineKeyboardButton("🏠 Menu", callback_data="back:main")])
        
        await query.edit_message_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard))
    
    elif action == "skip":
        question_index = int(parts[2])
        advanced_test = context.user_data.get("advanced_test")
        
        if advanced_test is None or advanced_test.get("current_index") != question_index:
            await query.answer("This question is no longer active.", show_alert=True)
            return
        
        await query.answer()
        
        result = {
            "question_id": advanced_test["questions"][question_index]["id"],
            "selected_option": None,
            "status": "unanswered",
        }
        advanced_test["results"].append(result)
        advanced_test["current_index"] += 1
        context.user_data["answered_current"] = False
        
        if advanced_test["current_index"] >= len(advanced_test["questions"]):
            await show_advanced_summary(context, query.message)
        else:
            await show_advanced_question(context, query.message)
    
    elif action == "clear":
        question_index = int(parts[2])
        advanced_test = context.user_data.get("advanced_test")
        
        if (
            advanced_test is None
            or advanced_test.get("current_index") != question_index
            or not context.user_data.get("answered_current", False)
        ):
            await query.answer("No answer to clear.", show_alert=True)
            return
        
        await query.answer("Answer cleared!")
        context.user_data["answered_current"] = False
        await show_advanced_question(context, query.message)
    
    elif action == "prev":
        question_index = int(parts[2])
        advanced_test = context.user_data.get("advanced_test")
        
        if (
            advanced_test is None
            or advanced_test.get("current_index") != question_index
            or question_index == 0
        ):
            await query.answer("Cannot go to previous question.", show_alert=True)
            return
        
        await query.answer()
        advanced_test["current_index"] -= 1
        context.user_data["answered_current"] = False
        await show_advanced_question(context, query.message)
    
    elif action == "next":
        question_index = int(parts[2])
        advanced_test = context.user_data.get("advanced_test")
        
        if (
            advanced_test is None
            or advanced_test.get("current_index") != question_index
            or not context.user_data.get("answered_current", False)
        ):
            await query.answer("Answer the current question first.", show_alert=True)
            return
        
        await query.answer()
        advanced_test["current_index"] += 1
        context.user_data["answered_current"] = False
        
        if advanced_test["current_index"] >= len(advanced_test["questions"]):
            await show_advanced_summary(context, query.message)
        else:
            await show_advanced_question(context, query.message)
    
    elif action == "finish":
        advanced_test = context.user_data.get("advanced_test")
        if advanced_test is None:
            await query.answer("Test is no longer active.", show_alert=True)
            return
        
        await query.answer()
        await show_advanced_summary(context, query.message)
    
    elif action == "review":
        await query.answer()
        context.user_data["review_index"] = 0
        await show_advanced_review(context, query.message, 0)
    
    elif action == "review_next":
        review_index = context.user_data.get("review_index", 0) + 1
        await query.answer()
        await show_advanced_review(context, query.message, review_index)
    
    elif action == "review_prev":
        review_index = max(0, context.user_data.get("review_index", 0) - 1)
        await query.answer()
        await show_advanced_review(context, query.message, review_index)
    
    else:
        await query.answer("Unknown advanced test action.", show_alert=True)


async def show_advanced_question(
    context: ContextTypes.DEFAULT_TYPE,
    message,
) -> None:
    """Display the current advanced test question."""
    advanced_test = context.user_data.get("advanced_test")
    if not advanced_test:
        return
    
    if advanced_test.get("current_index") >= len(advanced_test.get("questions", [])):
        await show_advanced_summary(context, message)
        return
    
    question = advanced_test["questions"][advanced_test["current_index"]]
    context.user_data["current_question"] = question
    context.user_data["answered_current"] = False
    
    question_number = advanced_test["current_index"] + 1
    total_questions = len(advanced_test["questions"])
    
    text = (
        f"📝 Q{question_number}/{total_questions}\n"
        f"Mode: {advanced_test['mode'].replace('_', ' ').title()}\n\n"
        f"<b>{question['question']}</b>\n\n"
        + "\n".join(
            f"{OPTION_LABELS[i]}. {option}"
            for i, option in enumerate(question["options"])
        )
    )
    
    keyboard = [
        [InlineKeyboardButton(
            f"{OPTION_LABELS[i]}. {option}",
            callback_data=f"advanced:answer:{question['id']}:{i}",
        )]
        for i, option in enumerate(question["options"])
    ]
    
    nav_buttons = []
    if advanced_test["current_index"] > 0:
        nav_buttons.append(InlineKeyboardButton(
            "⬅️ Previous",
            callback_data=f"advanced:prev:{advanced_test['current_index']}"
        ))
    nav_buttons.extend([
        InlineKeyboardButton("⏭️ Skip", callback_data=f"advanced:skip:{advanced_test['current_index']}"),
        InlineKeyboardButton("🧹 Clear", callback_data=f"advanced:clear:{advanced_test['current_index']}"),
    ])
    keyboard.append(nav_buttons)
    
    keyboard.append([InlineKeyboardButton("🏠 Menu", callback_data="back:main")])
    
    try:
        await message.edit_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard))
    except Exception as e:
        if "not modified" not in str(e).lower():
            raise


async def show_advanced_summary(
    context: ContextTypes.DEFAULT_TYPE,
    message,
) -> None:
    """Display test results for advanced test."""
    advanced_test = context.user_data.get("advanced_test")
    if not advanced_test:
        return
    
    results = advanced_test.get("results", [])
    questions = advanced_test.get("questions", [])
    
    correct = sum(1 for r in results if r.get("status") == "correct")
    incorrect = sum(1 for r in results if r.get("status") == "incorrect")
    unanswered = sum(1 for r in results if r.get("status") == "unanswered")
    total_attempted = correct + incorrect
    
    # NEET-style scoring
    score = correct * NEET_SCORING["correct"] + incorrect * NEET_SCORING["incorrect"]
    max_score = len(questions) * NEET_SCORING["correct"]
    percentage = (score / max_score * 100) if max_score > 0 else 0
    
    end_time = time.time()
    duration = int(end_time - advanced_test.get("start_time", end_time))
    
    text = (
        f"📊 <b>Test Complete!</b>\n\n"
        f"Mode: {advanced_test['mode'].replace('_', ' ').title()}\n\n"
        f"<b>Results:</b>\n"
        f"✅ Correct: {correct}\n"
        f"❌ Incorrect: {incorrect}\n"
        f"⏭️ Unanswered: {unanswered}\n"
        f"📝 Attempted: {total_attempted}\n"
        f"🎯 Total: {len(questions)}\n\n"
        f"<b>Score:</b>\n"
        f"Points: {score}/{max_score}\n"
        f"Percentage: {percentage:.1f}%\n"
        f"Time: {duration//60}:{duration%60:02d}\n"
    )
    
    keyboard = [
        [InlineKeyboardButton("🔍 Review", callback_data="advanced:review")],
        [InlineKeyboardButton("🏠 Main Menu", callback_data="back:main")],
    ]
    
    await message.edit_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard))


async def show_advanced_review(
    context: ContextTypes.DEFAULT_TYPE,
    message,
    question_index: int = 0,
) -> None:
    """Display review mode for advanced test."""
    advanced_test = context.user_data.get("advanced_test")
    if not advanced_test:
        return
    
    if question_index >= len(advanced_test.get("questions", [])):
        question_index = 0
    
    question = advanced_test["questions"][question_index]
    result = advanced_test.get("results", [{}])[question_index] if question_index < len(advanced_test.get("results", [])) else {}
    
    selected_option = result.get("selected_option")
    status = result.get("status", "unanswered")
    
    text = (
        f"🔍 <b>Review - Q{question_index + 1}/{len(advanced_test['questions'])}</b>\n\n"
        f"<b>Question:</b>\n{question['question']}\n\n"
        f"<b>Your Answer:</b> {OPTION_LABELS[selected_option] if selected_option is not None else 'Unanswered'}\n"
        f"<b>Correct Answer:</b> {OPTION_LABELS[question['correct_option']]}\n"
        f"<b>Status:</b> {status.upper()}\n\n"
    )
    
    if question.get("explanation"):
        text += f"<b>Explanation:</b>\n{question['explanation']}\n\n"
    
    if question.get("source") or question.get("year"):
        text += "<b>Info:</b>\n"
        if question.get("source"):
            text += f"Source: {question['source']}\n"
        if question.get("year"):
            text += f"Year: {question['year']}\n"
    
    keyboard = []
    if question_index > 0:
        keyboard.append([InlineKeyboardButton("⬅️ Previous", callback_data=f"advanced:review_prev")])
    if question_index < len(advanced_test["questions"]) - 1:
        keyboard.append([InlineKeyboardButton("➡️ Next", callback_data=f"advanced:review_next")])
    keyboard.append([InlineKeyboardButton("📊 Back to Results", callback_data="back:main")])
    
    try:
        await message.edit_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard))
    except Exception as e:
        if "not modified" not in str(e).lower():
            raise
    
    context.user_data["review_index"] = question_index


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


async def handle_back(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Handle back navigation."""
    query = update.callback_query
    parts = query.data.split(":")
    destination = parts[1] if len(parts) > 1 else "main"
    
    await query.answer()
    
    # Clear all test states
    context.user_data.pop("custom_test", None)
    context.user_data.pop("advanced_test", None)
    context.user_data.pop("current_question", None)
    context.user_data.pop("answered_current", None)
    context.user_data.pop("review_index", None)
    
    if destination == "main":
        await query.edit_message_text(
            "🧬 <b>NEET UG MCQ PRACTICE</b>\n━━━━━━━━━━━━━━━━━━\n\n"
            "🎯 Practice smart. Improve daily.\n\n"
            "Choose your mode:",
            parse_mode="HTML",
            reply_markup=subject_keyboard(),
        )


async def handle_next(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    subject = query.data.split(":", 1)[1]
    await show_question(context, subject, query.message)


def build_application(token: str) -> Application:
    application = Application.builder().token(token).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(handle_back, pattern=r"^back:"))
    application.add_handler(CallbackQueryHandler(handle_mode_callback, pattern=r"^mode:"))
    application.add_handler(CallbackQueryHandler(handle_custom_callback, pattern=r"^custom:"))
    application.add_handler(CallbackQueryHandler(handle_advanced_callback, pattern=r"^advanced:"))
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
