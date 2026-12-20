# AGENTS.md

## Project
AdaptaTech: accessible vocational-guidance prototype for girls and women with disabilities. Hackathon prototype, not a launched product. UI language: Spanish.

## Stack
React 19, TypeScript, Tailwind CSS 4, Vite. Hosted on Cloudflare Pages (manual upload of the `dist` folder).

## Commands
- Install: `npm install`
- Run: `npm run dev` (http://localhost:5173)
- Build: `npm run build` (type check + production build)
- Test: no tests

## Rules
- Keep all UI text in Spanish.
- Keep every accessibility setting working (text size, contrast, easy reading, large buttons, voice navigation, read aloud); the design target is WCAG 2.2 AA.
- No backend and no accounts: data stays in `localStorage`.
- Mentor, company, job and video data are simulated; never present them as real.
- No keys, tokens or personal data in the repository.
- No commit or push without the author's approval.

## More
User-facing description: `README.md` (English) and `README.es.md` (Spanish).
