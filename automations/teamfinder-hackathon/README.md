**English** · [Русский](README.ru.md)

# 🧩 Teamfinder - Team Matching for the Ostrovok Hackathon

**Author:** Tamara Vorobyeva · [LinkedIn](https://www.linkedin.com/in/tamara-vorobyeva) · [GitHub](https://github.com/tamara-vorobyeva)

**My role:** Product and project manager: scope, requirements, alignment, testing and acceptance. AI (Claude) drafted documents and wrote the code under my written working rules.

> **Disclaimer.** An independent project, built on my own initiative. It is not an official Ostrovok product, and I do not work for Ostrovok. The repository holds no participant data; **the tables use mock data**.

> **Status (October 2026):** built and covered by automated tests; 13 real people tested it. Checks on a mobile Google account (as administrator), and on mobile devices and desktop (as participant), are complete.

<p align="center">
  <img src="docs/screenshots/01-team-search-table.png" width="100%" alt="Public Google Sheets board of open team roles with mock data">
</p>

## 🔗 Links

### Solution

This is a demo: do not enter real data in the forms. The forms and the Board are in Russian.

- [Interactive Board: looking for a team / looking for a member](https://docs.google.com/spreadsheets/d/1QEfY1mZuF5XimUPmM3alQqp0zMbUUANW2L6wslbcMG4/edit)
- [Form: I am looking for a team](https://forms.gle/1CAdx52QiQKT7mEr9)
- [Form: we are looking for a member](https://forms.gle/o1VkWidEr4DAQd8T9)
- [Form: update status](https://forms.gle/wirYApdQDiEuQaP76)

### Case

- [Case study](case-study.md): architecture options, decisions, risks, RACI and how the specification was run.

## 📌 Business Case Overview

- **Problem.** Hackathon participants without a team need one, and teams need people for specific roles. They search for each other in a shared Telegram chat, while teams are registered in the organizer's bot.
- **Why not a full app.** There was not enough time to develop it, there was no way to set up a backend, and the organizers needed a tool that takes minimal effort to maintain.
- **Fit with the organizer's process.** The solution was designed to fit into the hackathon's existing process: the final step, team registration, is still done by the captain in the organizer's Telegram bot.
- **Solution.** Low-code: three Google Forms and the interactive Board "Looking for a team / Looking for a member" (a public Google Sheet) with filters by track, role, skills and stack.

## 🎯 Objectives

- Launch a working tool before team formation closes.
- Never publish raw responses.
- Make the whole path work on a phone without VPN, with a fallback if Google is unavailable.

## 🔄 How It Works

```mermaid
flowchart TD
    A([Participants, captains]) -->|fill in the forms| B["3 Google Forms<br/><i>I am looking for a team,<br/>we are looking for a member, update status</i>"]
    B --> C["Administrator sheet (private)"]
    M([Organizer]) -.->|"can monitor responses (optional)"| C
    C -->|script copies allowed fields right away, without moderation| D["Interactive Board<br/><i>Looking for a team / Looking for a member</i>"]
    D -->|participants and captains get in touch| E([Team agreed])
    E -.->|"captain and participants enter their new status in the 'update status' form, the Board refreshes automatically"| B
    E -->|captain registers the team| F[Hackathon organizer's Telegram bot]
```

Responses reach the Board automatically, with no moderation needed. The organizer can monitor the forms but does not have to.

Claude wrote the Google Apps Script; I tested and accepted it. If a form does not open, the participant sends the answers to the administrator in Telegram, who enters them manually.

## 📱 App Mockup

A mockup of a mobile app with team applications was also prepared. It is a concept, not a working or official product; the people on the screens are fictional. Download the [mockup file](index.html) and open it in a browser.

<p align="center">
  <img src="docs/screenshots/02-mockup-profile-form.png" width="30%" alt="App mockup: participant profile form">
  <img src="docs/screenshots/03-mockup-team-list.png" width="30%" alt="App mockup: list of teams with open roles">
  <img src="docs/screenshots/04-mockup-team-card.png" width="30%" alt="App mockup: team card with members and open positions">
</p>

## 🧰 Tools & AI Stack

- **Requirements and spec:** Claude (chat).
- **Implementation:** Claude Code.
- **Platform:** Google Forms, Google Sheets, Google Apps Script.
- **Tests:** built-in Node.js test runner.
- **Version control:** Git, commits only with explicit approval.

## 👩‍💼 What I Did Myself

- **Scope.** Wrote the minimal launch plan and kept the scope within Google Sheets; moved a web catalogue and a Telegram Mini App to the roadmap.
- **Requirements.** Defined the role list and made the product decisions: Telegram handle plus 4-digit code, one team per captain, a separate status form.
- **Quality.** Checked the AI output and required fixes.
- **Acceptance.** Reviewed the specification and the administrator guide, checked the live forms against the specification.
- **Rollout.** Set the order: a test on my account, then a clean launch on the organizer's account.

## 🤖 What I Did With AI

- Drafts of the specification, form questions, validation rules and instructions.
- A script that creates the forms, sheets, settings and triggers in one run.
- Automated tests and a step-by-step administrator guide.

## 📐 Key Decisions & Trade-offs

- **Forms + Sheets instead of a custom backend** - launch within days; cost: no applications or invitations inside the tool.
- **The Administrator sheet is private, the Board holds values only** - raw responses and codes are never published; cost: edits appear with a delay of up to 10 minutes.
- **Apps Script instead of formulas** - the rules are covered by tests; cost: a Google warning for the administrator and a daily trigger limit.
- **No Google sign-in** - a person is identified by handle and code; cost: the forms cannot verify who owns a handle.

## ✅ Results

- 13 real people tested the tool.
- 47 automated tests pass: 42 rule tests, 4 form tests, 1 smoke test.
- The script deploys in about 40 minutes: 3 forms and 2 sheets with auto-refresh and optional moderation.
- Checks from phones without VPN are complete; the last check found no bugs.

## 🔒 Code

The full specification, code and administrator guide are not published in this repository; they are available on request.

## 📁 Repository Structure

- `README.md`, `README.ru.md` - project description.
- `case-study.md`, `case-study.ru.md` - case study.
- `index.html` - app mockup.
- `docs/screenshots/` - screenshots.

---

*This README shows how the tool was conceived, specified and built: requirements work with AI as the implementation partner.*

**Contact:** [LinkedIn](https://www.linkedin.com/in/tamara-vorobyeva) · License: MIT
