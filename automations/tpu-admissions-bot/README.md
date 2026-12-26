**English** · [Русский](README.ru.md)

# 🎓 ISHE TPU Admissions Bot - a Telegram Assistant for Applicants

**Author:** Tamara Vorobyeva · [LinkedIn](https://www.linkedin.com/in/tamara-vorobyeva) · [GitHub](https://github.com/tamara-vorobyeva)

**My role:** product and project manager; I defined the scope, requirements and limits of the first version. Claude Code was used for the implementation.

> **Status (December 2026):** pilot project, test version, not rolled out. UI in Russian. Code is not published.

## 📌 Business Case Overview

- **Problem.** Applicants ask about programmes, entrance exams, passing scores and careers.
- **Solution.** A Telegram bot that answers from one approved knowledge base.
- **Rule.** If the answer is not there, the bot should refer the applicant to the admissions office.

## 🏗 Architecture

<p align="center">
  <img src="docs/architecture.svg" width="100%" alt="How the bot works: the applicant asks a question; the bot adds the approved knowledge base; if the answer is there, the bot answers, otherwise it refers the applicant to the admissions office">
</p>

## 🔄 How It Works

1. The applicant sends a text question of up to 500 characters.
2. The bot adds the knowledge base and the recent dialogue to the request.
3. The model writes the answer and the bot sends it.

## 🚧 Limitations

- Text only; the history is lost on restart.
- No connection to university systems or application status.
- No automated tests; checked with a set of test questions.
- No rate limit yet; the whole knowledge base is sent with every question.

## 🧰 Tools & AI Stack

Python 3.11, aiogram 3, DeepSeek API, Docker, Northflank, Claude Code.

---

**Contact:** [LinkedIn](https://www.linkedin.com/in/tamara-vorobyeva) · License: MIT
