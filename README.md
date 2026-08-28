# NEET UG MCQ Practice Bot

A simple Telegram bot for practising NEET UG multiple-choice questions in
Physics, Chemistry, and Biology.

## Features

- `/start` shows the three subjects.
- Each subject has sample MCQs stored in a local SQLite database.
- Each question has four inline answer buttons.
- The bot shows the result, correct answer when needed, and an explanation.
- A session score is kept in memory for each Telegram user.
- Custom Test lets users choose a subject, chapter, one or more topics, and a
  test size of 10, 20, 30, or 50 questions.
- Custom Tests include skip tracking, a final percentage, and a question-wise
  review.

## Run locally

1. Create a Telegram bot with BotFather and copy its token.
2. Set the token as an environment variable (do not commit it):

   ```bash
   export TELEGRAM_BOT_TOKEN="your-token"
   ```

3. Start the bot:

   ```bash
   python main.py
   ```

The first run creates `neet_practice.db` and seeds it with 10 sample
questions. The database is intentionally local for this first version.