# 🔬 pixel-lab

**Author:** Tamara Vorobyeva · [LinkedIn](https://www.linkedin.com/in/tamara-vorobyeva) · [GitHub](https://github.com/tamara-vorobyeva)

My portfolio at the intersection of project management, data and AI: hackathon prototypes, workflow automation, a chatbot, a landing page, a game and animations. In my own projects I define the scope and requirements, make the decisions and check the quality; AI tools write the code under my direction.

---

## 🚀 Projects

### 🏆 Hackathon Projects

* ♿ **[AdaptaTech](apps/app-femtech-hackathon)** (Case study) · [Live prototype](https://adaptatech-2.pages.dev/)
  * **What it is:** An accessible web platform for tech career guidance for girls and young women with disabilities. Hackathon prototype, UI in Spanish.
  * **The Brief:** Bring more women into tech and remove the typical barriers; built at the 2nd Femtech Hackathon (Málaga, November 2026) in about 15 hours.
  * **Tech Stack:** React 19, TypeScript, Tailwind CSS 4, Vite, Cloudflare Pages, Claude Code.
  * **My Role & Implementation:** Analyst and UX designer in the six-member team InGENiosas.
    * **Research & UX:** Researched the target group, designed the user flows and the accessibility features.
    * **Agentic Workflow Management:** Directed Claude Code, which wrote the code, and reviewed the results over several iterations.
  * **Highlights:** First prize (team result); tested by more than 200 real users; designed to WCAG 2.2 AA criteria.

* ✨ **[Sozvezdie](apps/app-travel-hackathon)** (Case study)
  * **What it is:** A solo hackathon prototype of explainable hotel search in Berlin, built for Ostrovok Hackathon 2026; Claude Code helped design the architecture and wrote the code under my supervision.
  * **The Brief:** Find a hotel from a plain-language request and show what is confirmed by open data, what is inferred and what is unknown.
  * **Tech Stack:** Python, SQLite, OpenStreetMap, Berlin noise maps, VBB GTFS, DeepSeek API, Docker, Fly.io, Claude Code.
  * **My Role & Implementation:**
    * **Product Governance:** Characteristics registry with source, method, confidence and expiry for every value.
    * **Quality Assurance:** 70 manual labels, quality metrics with documented limits, LLM smoke test.
  * **Highlights:** 94% agreement with manual labels (orientation on 70 labels); deployed on Fly.io as a solo participant.

* 👥 **[Teamfinder](automations/teamfinder-hackathon)** (Case study)
  * **What it is:** An independent low-code tool for team formation at the Ostrovok hackathon. I own the scope, decisions and quality gates; Claude drafts the specification, and Claude Code implements it.
  * **The Brief:** Help solo participants and teams find each other before team formation closes, with no backend or hosting and on a phone without VPN.
  * **Tech Stack:** Google Forms, Google Sheets, Google Apps Script, Node.js tests, Claude, Claude Code.
  * **My Role & Implementation:**
    * **Product Governance:** Versioned specification (v1.0 → v3.26) with a risk register, RACI, acceptance criteria and authorship labels for every decision.
    * **Scope Management:** Chose Forms + Sheets over four alternatives; kept a web catalogue and a Telegram Mini App on the roadmap.
    * **Agentic Workflow Management:** Governance file for the coding agent: "don't invent - stop and ask", no commits without approval.
    * **Quality Assurance:** Documentation review before hand-over: shared glossary, contradictions resolved, live forms checked against the specification.
  * **Highlights:** No Google sign-in; the public table never shows raw responses; deploys in about 40 minutes; 47 automated tests pass.
  * **Additionally:** A mockup for the mobile application was created.

### 🤖 Chatbot

* 🤖 **[ISHE TPU Admissions Bot](automations/tpu-admissions-bot)** (Pilot project, test version)
  * **What it is:** A Telegram bot that answers applicants' questions from one approved knowledge base. UI in Russian.
  * **Tech Stack:** Python, aiogram, DeepSeek API, Docker, Northflank, Claude Code.
  * **My Role:** Product and project manager: defined the scope, requirements and limits of the first version.

### 📱 Landing Page

* 👗 **[Mylook365](https://www.mylook365.de/)** (Live Site) · [About](landings/fashion-app)
  * **What it is:** A non-commercial portfolio project on AI-driven delivery management: I own the scope, decisions and quality gates; Claude drafts specifications, and Claude Code works as the engineering team.
  * **The Brief:** A clickable landing-page prototype for an AI-stylist app that helps women aged 20–35 discover outfits from fashion brands. Built to collect a waitlist and attract partner brands ahead of a stakeholder review (no backend, mocked data).
  * **Tech Stack:** HTML5, CSS3, JavaScript (ES6+), Cloudflare Pages, Claude Code.
  * **My Role & Implementation:**
    * **Product Governance:** Turned an informal brief into a versioned specification (v7.0 → v10.4) with user flows, edge cases, legal requirements and 28 testable acceptance criteria.
    * **Scope Management & Triage:** Guarded against scope creep: triaged engineering reviews, approved critical demo fixes (modal layout, double-submit protection, scroll lock) and cut non-essential features (Blog tab, header CTA).
    * **Agentic Workflow Management:** Wrote a governance framework for the AI coding agent: staged delivery, one commit per stage, no push without manual approval.
    * **Quality Assurance:** Owned all quality gates, rejected builds that missed criteria (e.g. a broken RU/EN switcher) and managed post-build changes (consent forms, layout).
  * **Highlights:** Fully responsive layout, deployed on Cloudflare's global CDN.

### 🎮 Game & Animations

Playable or viewable directly in the browser:

* 🕹️ **[Dog-granny-game](https://dog-granny-game.pages.dev/)** · [About](games/dog-granny-game) 
* 🕹️ **[Dog-cat-animation](https://dog-cat-ypj.pages.dev)** 
* 🕹️ **[Dog-adventure-animation](https://dog-adventure.pages.dev)**

### 📊 Data Analytics

My SQL, Python and BI training projects are in separate repositories on my [GitHub profile](https://github.com/tamara-vorobyeva).

---

## 📁 Repository Structure

* **`/apps`** - case study of Sozvezdie; source code and case study of AdaptaTech.
* **`/automations/teamfinder-hackathon`** - Teamfinder case study and app mockup.
* **`/landings/fashion-app`** - source code and specification of the Mylook365 landing page.
* **`/games`** - source code of the browser game.
* **`/animations`** - [pixel-art looping scenes](animations) drawn in code.

---

## 🛠 Tech Stack

* **Frontend:** HTML5, CSS3, JavaScript (ES6+), React, TypeScript
* **Backend & automation:** Python, SQLite, Google Apps Script
* **AI:** Claude, Claude Code, ChatGPT, DeepSeek API
* **Hosting & tools:** Cloudflare Pages, Fly.io, Northflank, Docker, Git

---

**Contact:** [LinkedIn](https://www.linkedin.com/in/tamara-vorobyeva) · License: MIT
