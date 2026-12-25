# Teamfinder - case study: scope, specification and decisions

**English** · [Русский](case-study.ru.md)

> **Disclaimer.** An independent project, not an official Ostrovok product. The app mockup ([index.html](index.html)) is a concept with fictional people; the tables use mock data.

*Shortened extracts from the specification (version 3.26). The full specification, administrator guide and code are not published; available on request.*

---

## Context

- **Problem.** Ostrovok hackathon participants without a team need one, and teams need people for specific roles. They search for each other in a shared Telegram chat, while teams are registered only in the organizer's bot.
- **Constraints.** A working tool before team formation closes; no backend, hosting or dependence on the organizer's systems; the whole path must work on a phone in Russia without VPN; raw responses are never published.
- **My role.** Product and project manager: scope, requirements, decisions, questions to the organizer, testing and acceptance. AI (Claude) drafted the specification and wrote code following my decisions and written working rules.

---

## 1. Architecture options considered

| Option | Time to launch | Available in Russia without VPN | Filtering on a phone | Risks | Decision |
| --- | --- | --- | --- | --- | --- |
| A. Google Forms + Google Sheets + Apps Script | Hours | Depends on each participant's access to Google | Medium: Google Sheets filters | A sheet is less convenient on a phone than a website | **Chosen** |
| B. Forms + Sheets + static site | 1-2 days | Viewing needs only the site | Good | Hosting, data build, update delay | Roadmap |
| C. Apps Script website (HTML Service) | 1-2 days | Depends on each participant's access to Google | Good | Quotas, Google warning about a third-party script | Rejected |
| D. No-code builders on top of Sheets (Glide, Softr, etc.) | Hours | Not checked, foreign services | Good | Pricing, limits, service dependency | Rejected |
| E. Own backend with applications and invitations | Weeks | Depends on hosting | Good | Misses the deadline | Roadmap |

---

## 2. Decisions that shaped the product

- **The Administrator sheet is private, the Board holds values only.** All responses go to the Administrator sheet (private). A separate file, the interactive Board "Looking for a team / Looking for a member" (a public Google Sheet), receives only allowed columns as values: no formulas, links to the Administrator sheet, timestamps or codes.
- **No Google sign-in.** Many open the form from Telegram without signing in, and for some participants in Russia Google sign-in may not work. A person is identified by Telegram handle and a 4-digit code chosen in the first form.
- **A separate "Update status" form.** Few people keep the "Edit response" link; without a separate form the Board would fill up with people who already have a team.
- **Fallback path.** If the Google Form does not open, the participant sends the answers to the administrator in Telegram, who enters them manually.
- **Stack as free text mapped to a dictionary.** About 150 checkboxes on a phone mean several screens of scrolling; synonyms and spellings are merged into one value after submission.

### Example of a decision record: scheduled refresh interval

- **Decision.** The Board refreshes every 10 minutes instead of 5, in addition to the refresh after each submission.
- **Why.** A free Google account has a total trigger runtime limit of 90 minutes a day. Every 5 minutes means 288 scheduled runs a day, every 10 minutes means 144, which leaves headroom for peak days.
- **Test result.** One refresh took under 3 seconds, so 5 minutes would also fit; 10 minutes was chosen for headroom.
- **Cost.** Administrator edits appear within 10 minutes, not 5; an urgent refresh can be run manually.
- **How to check.** Execution log in the script editor, "Duration" column.

---

## 3. Considered and rejected

| Option | Benefit | Why rejected |
| --- | --- | --- |
| Notify the administrator of a track change | The administrator sees that a participant changed track | A confirmation checkbox in the form is enough; extra daily work for the administrator |
| Check vacant roles against free places in the team | Roles beyond free places are hidden | A team may search for alternative roles while undecided; the organizer's bot already enforces the limit of 5; the check would hide genuine roles |
| Automatic data transfer when forms are recreated after launch | Responses and moderation move in one action | Time saving: no recreation is planned after launch, texts are edited in the form editor; manual transfer is described as a last resort |

---

## 4. Risk register

| Risk | Likelihood | Impact | Response |
| --- | --- | --- | --- |
| Google Forms does not open for some participants | Medium | High | Test from phones without VPN before launch; based on results, a fallback in the instructions from day one |
| People do not update status and the Board goes stale | High | Medium | "Update status" form, daily reminder in the chat; hiding forms not updated for 4 days is the organizer's decision |
| Someone changes another person's form or status | Low | Medium | Code tied to the handle: without the right code the change is not applied |
| First form under someone else's handle; spam with invented handles | Low | Medium | Solution limitation: forms do not know the account. The handle owner confirms identity to the administrator in Telegram; spike alert and manual moderation |
| Refresh failure (renamed question, deleted tab) | Medium | High | The script stops before writing, so the Board is not wiped; Google error email; "Troubleshooting" section in the administrator guide |
| The Board is inconvenient on a phone | Medium | Medium | Descriptions and frozen headers in tabs, filtering instructions; web catalogue on the roadmap |
| Team composition on the Board differs from the bot | High | Low | The Board is only for searching; the final composition is in the bot |
| Spam or inappropriate text in a form | Low | Medium | Moderation by the administrator |
| Daily trigger limit (90 minutes) exhausted | Low | High | Refresh every 10 minutes; monitor run duration; if exceeded, switch to 15 minutes |
| One person is captain of two teams | Low | Low | Solution limitation: one team per captain handle; question to the organizer |

---

## 5. Roles and responsibilities (RACI)

As product / PM I prepare the solution and hand it over to the organizer; I do not administer it after the live launch.

| Activity | Organizer | Administrator (organizer side) | Product / PM (until hand-over) | Participant / captain |
| --- | --- | --- | --- | --- |
| 1. Approve role list, form and consent texts | A | C | R | - |
| 2. Set the closing date and enter it in the settings | A | R | C | I |
| 3. Live launch | A | R | C | - |
| 4. Publish links in the hackathon chat | A | R | - | I |
| 5. Daily check of problem forms and moderation | I | A, R | - | - |
| 6. Fallback path, hiding forms on request | I | A, R | - | C |
| 7. Fill in the form, update status | - | I | - | R |
| 8. Register the team in the organizer's bot | A | - | - | R |
| 9. Close team formation | A | R | - | I |
| 10. Data after the hackathon: decide and execute | A | R | - | - |

R - responsible, A - accountable, C - consulted, I - informed.

---

## 6. How the specification was run

- **Authorship of every decision.** Each is labelled: organizer requirement (from their guide), product decision (mine) or proposal (from AI, awaiting my approval).
- **Versions.** 55 versions in three days (1.0 → 3.26, 14-16 October 2026), each with a change log entry.
- **Rejected options with reasons** stay in the specification, so closed questions are not reopened.
- **Open questions to the organizer are tracked separately**, for example the closing date, consent text requirements, who administers the sheet, whether the bot can remind participants to update status.
- **Glossary.** One object, one term in the specification and the administrator guide.
- **Documentation review before hand-over.** Shared glossary approved; contradictions between the specification and the administrator guide resolved; live forms checked against the specification; form texts and code aligned with final wording.

**Specification structure:** summary; goal and scope; architecture; forms; Administrator sheet; Board; participant instructions; personal data and security; testing and acceptance; work plan; open questions to the organizer; risks; roles and responsibilities; appendices: stack dictionary, role list, official track names, roadmap, organizer requirements, participant instruction text, glossary.

---

## 7. Testing and acceptance

- **Automated tests:** 47 checks pass: Board rules, form field validation and a smoke test of the sheet code on fake data.
- **Live test plan** on a real Google account: test forms, repeat submission, wrong code, closing a role, moderation, closing team formation.
- **Phone checks without VPN:** four checks: Android on two different mobile operators, iPhone on a mobile network and any phone on home Wi-Fi as a control.
- **Acceptance criteria** are recorded in the specification.
- **Testers:** 13 real people tested the tool.
- **Status:** testing complete, no errors found.

---

## 8. Further solution details

- **Why low-code.** There was not enough time for a full app and no way to set up a backend; the solution minimizes the organizers' maintenance effort and fits into their existing process: the captain registers the team in the organizer's Telegram bot.
- **Moderation is optional.** Responses reach the Board automatically; the organizer can monitor the forms but does not have to.
- **One form per person.** The Board keeps the latest form for each handle; the code from the first form must match in all later ones. A team name stays with the first captain. The administrator can reset a code.
- **Statuses.** Irreversible team actions require confirmation.
- **Role list.** The organizer's three roles (analyst, product, developer) at the top level, plus roles added by participants (designer, project manager) and specializations (for example, frontend or backend).
- **Rules for the AI agent.** Scope limits ("what is NOT done"), mandatory code rules and the working mode "don't invent: if it is not in the specification, stop and ask"; no new files or commits without approval.
- **Implementation.** One `setup()` run creates the forms, sheets, settings and triggers; `rebuild()` refreshes the Board after each form and every 10 minutes.
- **Documentation outcome.** After review, the specification, administrator guide and form texts are consistent. Includes test data, a spam alert and closing team formation with one command.
