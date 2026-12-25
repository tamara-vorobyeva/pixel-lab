**English** · [Русский](README.ru.md)

# 🐕 Pixel-Art Animations - Two Looping Scenes Drawn in Code

**Author:** Tamara Vorobyeva · [LinkedIn](https://www.linkedin.com/in/tamara-vorobyeva) · [GitHub](https://github.com/tamara-vorobyeva)

**My role:** director of the scenes: story, timing and look. Claude Code wrote the code; I reviewed each version and sent it back until it read right.

> **Status (December 2026):** hobby project; both scenes are published and run in the browser.

<p align="center">
  <img src="dog-cat/screenshot.png" alt="Dog and cat: a Jack Russell follows a scent to a rose bush and imagines a ginger cat" width="48%">
  <img src="dog-adventure/screenshot.png" alt="Dog adventure: a Jack Russell on a diving board above a pool with three plastic ducks" width="48%">
</p>

## 🎬 Scenes

### Dog and Cat

**[Watch it](https://dog-cat-ypj.pages.dev)** · [Source](dog-cat/index.html)

A dog follows a scent to a rose bush, dives in head first and comes nose to nose with a very surprised cat. A tennis ball as a peace offering wins the cat over.

### Dog Adventure

**[Watch it](https://dog-adventure.pages.dev)** · [Source](dog-adventure/index.html)

A dog spots ducks in a pool in an Andalusian garden and takes them for real ones. It believes so firmly that it can even smell them. A run-up and a belly slide along the diving board later, the ducks turn out to be plastic. The board has the last word, and the day ends with a nap next to the cat, each dreaming of their own prey.

## 🕹 Controls

- The sound is off by default: the speaker button in the top right corner turns it on.
- In *Dog Adventure*, a click while the dog is still looking at the ducks skips straight to the run-up.

## 🧰 How It Is Built

- One self-contained HTML file per scene, vanilla JavaScript; no sprite sheets, image files or libraries.
- Canvas on a 128×96 logical grid, scaled up without smoothing.
- A state machine drives the story; the scene loops.
- All sounds are synthesized in the browser with the Web Audio API.

To run a scene locally, open its `index.html` in a browser.

## 📐 What I Learned

The lessons from the iterations are collected in the [animation guide](ANIMATION_GUIDE.md) (in Russian): staging, motion, sound, typical mistakes and a checklist for the next scene.

---

**Contact:** [LinkedIn](https://www.linkedin.com/in/tamara-vorobyeva) · License: MIT
