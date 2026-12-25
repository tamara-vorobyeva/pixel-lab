**English** · [Español](README.es.md) · [Русский](README.ru.md)

# ♿ AdaptaTech - Accessible Tech Career Guidance for Women with Disabilities

**Author:** Tamara Vorobyeva · [LinkedIn](https://www.linkedin.com/in/tamara-vorobyeva) · [GitHub](https://github.com/tamara-vorobyeva)

**My role:** Analyst and UX designer in the six-member team InGENiosas; I did the research, the user flows and the accessibility design. Claude Code wrote the code in several iterations under my direction.

> Built at the 2nd Femtech Hackathon (IIº Hackathona Yes We Tech), 6-7 November 2026, Málaga, supported by the Google Safety Engineering Center (GSEC). Independent hackathon project, not an official product of the organizers. Mentor, company and job data are fictional and course data is sample data; the pioneers shown for each profession are real public figures, while the "Women who inspire" stories are fictional.

> **Status (December 2026):** hackathon prototype, not a launched product. First prize (team result). The platform runs in the browser; messaging, videos, mentor and company profiles are simulated.

<p align="center">
  <img src="docs/screenshots/01-home-dashboard.png" alt="Home screen with career path progress and recommended professions" width="24%">
  <img src="docs/screenshots/02-courses-filters.png" alt="Course list with search and filters" width="24%">
  <img src="docs/screenshots/03-job-offer.png" alt="Jobs and internships with the adaptations each employer offers" width="24%">
  <img src="docs/screenshots/04-accessibility-settings.png" alt="Accessibility settings: text size, easy reading, high contrast, spacing and reduced motion" width="24%">
</p>

## 🔗 Links

### Solution

- [Live prototype](https://adaptatech-2.pages.dev/) (UI in Spanish)
- [Demo video](https://drive.google.com/file/d/1cUrzlI9eWybZhSsjCt3ADgApfZlXUh3R/view)

### Case

- [Project sheet](https://drive.google.com/file/d/1hGpVcDF13a8eHikDzW1sRLLZg8gsVQbx/view?usp=drive_link) (in Spanish)
- [Lean Canvas](https://drive.google.com/drive/folders/1fUNQKG6vorvhpfPjzPgEMgUmqhbm8yaX) (in Spanish)

---

## 📌 Business Case Overview

- **Problem.** The hackathon challenge was how to bring more women into tech and remove the typical barriers. Girls and young women with disabilities face additional barriers on top of those.
- **Solution.** A web platform for vocational guidance: an interest test, real female role models, courses, a six-step career path, mentors, scholarships and inclusive job offers.
- **Value.** A B2B portal helps companies with 50+ employees meet the 2% reserved-quota for people with disabilities (Spanish General Disability Law) by reaching this talent. It is the planned main revenue source.

## 🎯 Objectives

- Guide girls and young women with disabilities toward tech careers, step by step.
- Make accessibility the core of the product: every user adapts text, contrast, voice and navigation.
- Show a realistic revenue model through the company portal.

## ✨ Key Features

- **Vocational test.** 7 questions and personalized results across 9 tech professions, each with real pioneering women (public profiles, Wikipedia links).
- **Learning.** Courses with search and filters by type, format, level, price and accessibility, plus a six-step career path with automatic progress.
- **Community.** Mentors, scholarships and resources, jobs and internships with adaptations (sample data).
- **For companies.** Quota calculator, inclusive services, anonymous candidate search where the candidate decides to share contact, plans from free to custom.
- **Accessibility.** Text size, high contrast, easy reading, large buttons, simple navigation, voice navigation, read-aloud and subtitled stories.

## 🧰 Tools & AI Stack

- **Implementation:** React 19, TypeScript, Tailwind CSS 4, Vite, lucide-react; fonts Atkinson Hyperlegible and Lexend.
- **Browser APIs:** Web Speech API (voice navigation, Chrome and Edge) and `speechSynthesis` (read aloud).
- **Platform:** Cloudflare Pages (manual upload), Cloudflare Web Analytics.
- **AI:** Claude Code.

## 🧭 How the Work Went

- **Context.** 6-7 November 2026, Málaga: a team of six who had not met before planned and built the proposal in about 15 hours.
- **Jury.** Representatives of Google GSEC, 42 Málaga (Fundación Telefónica) and ALIANDO.
- **Scope.** A prototype with every screen connected, from welcome and test to the company portal and accessibility settings.
- **Governed implementation.** The prototype was built with Claude Code in several iterations, directed and reviewed by me.
- **Verification.** Tested by more than 200 real users recruited through social media. Designed to WCAG 2.2 AA criteria; not formally audited and not tested with the target audience.

## 👩‍💼 What I Did Myself

- Researched the problem and the target group for the team's proposal.
- Designed the user flows of the platform.
- Designed the accessibility features and settings.
- Directed Claude Code, reviewed the results and iterated.

## 🤖 What I Did With AI

- Claude Code wrote the application code from my direction, in several iterations.

## 📐 Key Decisions & Trade-offs

- **No accounts, data stays on the device** (`localStorage`) - privacy; cost: no progress across devices and no real messaging.
- **Accessibility as the core, set per user** - one product for all needs; cost: voice navigation works only in browsers that support the Web Speech API.
- **Anonymous candidate profiles, visible only after opt-in** - protects candidates; cost: production needs a backend and explicit GDPR consent.
- **B2B portal as the revenue source** - a clear business case for the 2% quota; cost: the company side is simulated.
- **Role models from public profiles, mentors as samples** - realistic content within 15 hours; cost: mentor profiles and videos are placeholders.

## ✅ Results

- First prize at the 2nd Femtech Hackathon, with the maximum score (5/5) for alignment with the challenge and for technical execution (team result).
- Selected for mentoring by TeamLabs (team result).
- Tested by more than 200 real users.

## ⚡ Quick Start

```bash
npm install
npm run dev     # http://localhost:5173
npm run build   # type check + production build
```

## 📁 Repository Structure

- `README.md` - this file; `README.es.md` - Spanish version; `README.ru.md` - Russian version
- `index.html`, `vite.config.ts`, `package.json` - app entry and build setup
- `src/` - screens, components, data and state of the app
- `public/` - favicon
- `docs/screenshots/` - screenshots
- `AGENTS.md` - short guide for coding agents

---

*This README shows how a six-person hackathon team and an AI coding partner turned a vocational-guidance idea into a working accessible prototype in about 15 hours.*

**Contact:** [LinkedIn](https://www.linkedin.com/in/tamara-vorobyeva) · License: MIT
