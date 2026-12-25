# Pixel-art animations

Two short looping scenes about a Jack Russell terrier, drawn entirely in code: no sprite sheets, image files or libraries.

## Dog and cat

**[Watch it](https://dog-cat-ypj.pages.dev)** · [source](dog-cat/index.html)

A dog follows a scent to a rose bush, dives in head first and comes nose to nose with a very surprised cat. A tennis ball as a peace offering wins the cat over.

## Dog adventure

**[Watch it](https://dog-adventure.pages.dev)** · [source](dog-adventure/index.html)

A dog spots ducks in a pool in an Andalusian garden and takes them for real ones. It believes so firmly that it can even smell them. A run-up and a belly slide along the diving board later, the ducks turn out to be plastic. The board has the last word, and the day ends with a nap next to the cat, each dreaming of their own prey.

## Controls

- The sound is off by default: the speaker button in the top right corner turns it on.
- In *Dog adventure*, a click while the dog is still looking at the ducks skips straight to the run-up.

## How it is built

- One self-contained HTML file per scene, vanilla JavaScript.
- Canvas on a 128×96 logical grid, scaled up without smoothing.
- A state machine drives the story; the scene loops.
- All sounds are synthesized in the browser with the Web Audio API.

To run a scene locally, open its `index.html` in a browser.

## My role

I direct the scenes: the story, the timing and the look, reviewing each version and sending it back until it reads right. Claude Code writes the code.

The lessons from these iterations are collected in the [animation guide](ANIMATION_GUIDE.md) (in Russian): staging, motion, sound, typical mistakes and a checklist for the next scene.
