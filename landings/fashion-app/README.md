**English** · [Русский](README.ru.md)

# 👗 Fashion App - Landing-Page Prototype Built from a Specification

**Author:** Tamara Vorobyeva · [LinkedIn](https://www.linkedin.com/in/tamara-vorobyeva) · [GitHub](https://github.com/tamara-vorobyeva)

**My role:** product owner and project manager; the product idea, scope, decisions and acceptance were mine. AI (Claude) drafted the specification, and Claude Code wrote the code under my written working rules.

> **Disclaimer.** Self-initiated, non-commercial portfolio project. Not affiliated with any brand shown; product data is fictional. Brand names and logos belong to their owners and are used for demonstration only.

> **Status (December 2026):** clickable prototype with mock data and no backend. Some texts are marked placeholders, and known gaps between code and specification are listed in the [open issues log](docs/open-issues.md) (in Russian).

<p align="center">
  <img src="docs/preview.webp" alt="Landing page in English: navigation, hero photo and a headline on a clothes hanger" width="90%">
</p>

## 🔗 Links

### Solution

- [Live prototype](https://www.mylook365.de/) (Russian and English)

### Case

- [Specification](docs/spec.md) (in Russian)
- [Working rules for the AI agent](CLAUDE.md) (in Russian)

---

## 📌 Business Case Overview

- **Idea.** An app that helps women aged 20-35 choose outfits from fashion brands and manage a personal wardrobe.
- **Need.** Show the product idea before investing in development.
- **Solution.** A landing page designed to collect a waitlist and attract partner brands. These are goals of the page, not results.

## 🎯 Objectives

- Turn an informal brief into a specification that can be built and tested.
- Test the feature set in a static prototype without a backend.
- Keep the AI coding agent within the approved scope.

## ✨ Key Features

- **Three tabs.** "For me", "For brands" and "About us", plus a mobile-app page.
- **Feature cards.** Wardrobe, collections, looks, brands and virtual try-on; AI features are simulated.
- **Forms.** Waitlist, newsletter and brand application, with validation and protection against double submission.
- **Two languages.** RU/EN switcher that also covers product data, pop-up windows and forms.

## 🧰 Tools & AI Stack

- **Requirements and spec:** Claude (chat).
- **Implementation:** Claude Code; HTML5, CSS3, JavaScript without frameworks.
- **Platform:** Cloudflare Pages.
- **Version control:** Git, one commit per stage.

## 🧭 How the Work Went

- **Requirements.** Found missing edge cases and legal gaps, such as consent for personal data, before any code was written.
- **Specification.** 11 versions (v7.0 to v10.4) with a changelog and 28 acceptance criteria.
- **Governed implementation.** Nine stages, each tested before the commit; no push without my approval.
- **Change rounds.** Forms, consent wording, header, footer, wardrobe feature and language switcher.

## 👩‍💼 What I Did Myself

- Defined the idea, target audience and goal of the page.
- Decided every open point in the specification.
- Reviewed two rounds of technical feedback and chose what to accept.
- Tested the builds in the browser and rejected those that missed the brief, such as a language switcher that did not work.

## 🤖 What I Did With AI

- Claude drafted and revised the specification from my brief and decisions.
- Claude Code wrote the prototype stage by stage and fixed the defects I reported.

## 📐 Key Decisions & Trade-offs

- **Waitlist and brand applications only** - one clear goal for the page; cost: no login, search or favourites.
- **No call-to-action button in the header** - visitors should see the content first; cost: one less entry point to the waitlist.
- **AI features simulated** - enough to show the user experience; cost: their quality cannot be tested.
- **Own translation dictionary instead of a plugin** - full control over wording; cost: every new text is translated by hand.

## ✅ Results

- A published prototype and a versioned specification with 28 acceptance criteria.
- Lighthouse, mobile, 2 October 2026: performance rose from 57 to 95-99 in most runs (one run showed 79); accessibility 97, best practices 100.
- No horizontal scroll at 375, 768 and 1440 px and no console errors in my checks.

## 📁 Repository Structure

- `README.md`, `README.ru.md` - project description
- `index.html`, `style.css`, `script.js` - prototype
- `docs/` - specification, open issues, preview image
- `img/` - photos, logos and icons
- `CLAUDE.md` - working rules for the AI agent

---

*This README shows how I took a product idea to a published prototype, with AI as the implementation partner.*

**Contact:** [LinkedIn](https://www.linkedin.com/in/tamara-vorobyeva) · License: MIT
