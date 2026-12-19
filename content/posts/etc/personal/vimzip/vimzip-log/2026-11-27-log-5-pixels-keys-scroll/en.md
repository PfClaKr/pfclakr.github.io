+++
title = "vimzip devlog 5: real pixels, keys you can find, smooth scrolling"
description = "Pictures and PDF pages in real pixels through sixel and kitty, Unicode 16 octants for GNOME Terminal, a welcome screen and a Space menu so the keys are discoverable, an installer that asks, and four patches to Vim itself to make scrolling smooth in Konsole."
tags = ["vim", "linux", "tools"]
date = 2026-11-27T10:00:00
+++

This part is about polish in [vimzip](/posts/etc/personal/vimzip/vimzip/): pictures that look like pictures, keys you can
find without reading anything first, and scrolling that feels smooth.

## Real pixels

Half blocks, two pixels per cell, work in any terminal. Terminals that can draw real pixels get them:

- sixel, in the terminals that tell Vim they support it: Windows Terminal, Konsole, WezTerm, foot,
  xterm, and GNOME Terminal or Terminator when their VTE is built with it;
- kitty's graphics protocol, in kitty and Ghostty.

`vimzip-view` encodes the picture for the cell size the terminal reports. The hard part is on Vim's side: a
sixel picture is drawn *over* Vim's screen, and Vim doesn't know it's there. Any redraw would erase it, so
vimzip draws it again whenever the windows, their scrolling or a popup over them change. PDFs work the same
way: with `pdftoppm` (poppler) installed, their pages are shown as pictures, `n` / `p` turn the page and
`t` switches to the text.

Terminals without pixels have a finer option too. Unicode 16 adds octants, characters that split a
cell into 2 × 4 parts, four times finer than half blocks. VTE 0.80 is the first version that draws them
itself rather than relying on the font, so GNOME Terminal and Terminator get octants. Everything else,
including tmux, keeps half blocks. The Markdown preview uses the same viewer for the pictures it links to.

### How sixel and the kitty protocol differ

Both send pictures to the terminal as escape sequences, but they start from quite different places.

| | sixel | kitty graphics protocol |
|---|---|---|
| Origin | 1980s DEC terminals and printers | The kitty terminal, around 2017 |
| Data | A palette format writing colour numbers in bands six pixels tall | Raw PNG or RGB(A), base64-encoded |
| Colour | Bound by the palette size (usually 256 colours) | True colour and transparency |
| After drawing | Treated like text on screen, gone when overwritten | Kept under an image id, can be moved or deleted |

sixel is old but widely supported, while the kitty protocol can send a picture once and place it again by id, which is far more
efficient when the same picture has to be drawn many times, as when scrolling. Whether a terminal supports sixel is usually checked by
looking for a `4` in the reply to the Primary Device Attributes query (`ESC [ c`), and kitty support by sending a small query command
and seeing whether an answer comes back.

## The same keys everywhere

Every list takes the same keys: `Enter` opens, `Ctrl+v` opens beside, `Ctrl+x` below, and `q` closes.
That holds for the searches, the file tree, the problems, a peeked definition and the symbol list. And
`Ctrl+click` (or `gx`) works on anything that points somewhere: a link opens in the browser, a file name with
a position (`src/main.c:12:5`, a Python traceback, a diff's `a/` and `b/` paths) opens at that line, in a
file or in a terminal, and a name in the code jumps to its definition.

## Keys you can find

Grouping the keys under `Space ?` only helps once you know `Space ?` exists. So there are four ways in.
The first start shows a welcome with the handful of keys to begin with. An empty editor lists a few keys.
`F1` opens the full help, as in most programs. And holding `Space` for a moment opens a menu of what can
follow it, which is how VS Code users expect a leader key to behave.

| The first start | `Space`, then wait |
|---|---|
| ![the welcome popup on the first start](welcome.webp) | ![the Space menu listing the key groups](menu.webp) |

## An installer that asks

`install.sh` asks a few questions, and `Enter` keeps the usual answer for each. Start vimzip as `vim`
(linking `vim`, `vi`, `view` and `vimdiff`), or as `vimzip` with your own Vim left alone. Should git and
other programs open it (`EDITOR`, `VISUAL`)? Then the status bar theme, closing brackets, format on save,
line blame, and the AI agent for `Space a`. The answers go to `~/.config/vimzip/vimrc` and to the shell's
rc file (bash, zsh or fish). `--yes` takes every default without asking. `--uninstall` takes it all away,
and if you already had a program named `vim` where the link goes, it's kept beside the link and put back
on uninstall.

## Smooth scrolling, down to Vim's source

Scrolling with a touchpad in Konsole sounds like a small thing. Making it smooth takes changes on both
vimzip's side and in Vim's C source.

On vimzip's side: a touchpad sends wheel steps unevenly, anywhere from 0 to 5 per frame in Konsole, so
moving the text by the steps as they come makes it jump between 0 and 15 lines. vimzip adds the steps up
and moves the window under the mouse a third of the remaining distance every 16 ms. The bracket colors and
sticky lines follow in the same frame, reusing their results from the step before instead of searching
above the window again (6 ms per step instead of 8 in a long function).

That isn't enough on its own, because of how Konsole decides a frame is finished: it shows the screen
about 10 ms after output stops. Vim has four habits that fight this, and vimzip carries a patch for each:

```c
-#define OUT_SIZE	8191
+// Enough for a whole screen update: written while it was drawn, 8 KB at a time,
+// a frame came out over several msec, and a terminal that shows the screen
+// 10 msec after output stops (Konsole) showed two frames as one.
+#define OUT_SIZE	65535
```

- One write per frame. Vim's output buffer is 8 KB, so a full screen update goes out in pieces over
  several milliseconds, and Konsole merges two frames into one. The patch makes it 64 KB.
- Nothing sent for nothing. A mapping or a timer that hides and shows the cursor with nothing drawn in
  between still produces output, 100 times a second with a touchpad, which keeps Konsole waiting 40 ms per
  frame: 25 frames a second. With the patch, Vim sends nothing then.
- Wheel steps in one frame. Steps arriving faster than a frame (a touchpad every 7 ms) each trigger a
  redraw. The patch adds them up into one, halving the output and the CPU.
- Scrolling beside the tree and under popups. Vim redraws every row when a window beside another one
  scrolls, or when popups (sticky lines, git marks) sit over it. The patch lets it move the rows instead:
  two to three times less output per wheel step in terminals without left/right margins, like Konsole.

Together with frames spaced at least 13 ms apart, Konsole shows 50 frames a second while scrolling rather
than 30. The patches live in `patches/vim/` and are applied at build time.

## Where it stands

vimzip is one 22 MB archive that unpacks to 77 MB and needs nothing from the host. `vim .` opens in about
0.15 s with about 18 MB of memory, and in about 0.23 s on LLVM's 190,000 files. The vimrc behind it is
about 6,100 lines. The [keymap post](/posts/etc/personal/vimzip/vimzip-keymap/) has every key.
