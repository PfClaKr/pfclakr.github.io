+++
title = "vimzip devlog 5: real pixels, keys you can find, smooth scrolling (Nov 24–27)"
description = "Pictures and PDF pages in real pixels through sixel and kitty, Unicode 16 octants for GNOME Terminal, a welcome screen and a Space menu so the keys are discoverable, an installer that asks, and four patches to Vim itself to make scrolling smooth in Konsole."
tags = ["vim", "linux", "tools"]
date = 2026-11-27T10:00:00
+++

The last stretch of this series is about polish: things that already worked after
[part 4](/posts/etc/vimzip-log/log-4-vscode-features/) but could look better, be easier to discover, or
feel smoother.

## Real pixels

The picture viewer from [part 3](/posts/etc/vimzip-log/log-3-lsp-images/) drew half blocks, two pixels per
cell. On November 24 it learned to draw real pixels in terminals that can:

- **sixel**, in the terminals that tell Vim they support it: Windows Terminal, Konsole, WezTerm, foot,
  xterm, and GNOME Terminal or Terminator when their VTE is built with it;
- **kitty's graphics protocol**, in kitty and Ghostty.

`vimzip-view` encodes the picture for the cell size the terminal reports. The hard part is on Vim's side: a
sixel picture is drawn *over* Vim's screen, and Vim doesn't know it's there. Any redraw would erase it, so
vimzip draws it again whenever the windows, their scrolling or a popup over them change. PDFs got the same
treatment: with `pdftoppm` (poppler) installed, their pages are shown as pictures, `n` / `p` turn the page
and `t` switches to the text.

Terminals without pixels got something better too. Unicode 16 added **octants**, characters that split a
cell into 2 × 4 parts, four times finer than half blocks. VTE 0.80 is the first version that draws them
itself rather than relying on the font, so GNOME Terminal and Terminator now get octants. Everything else,
including tmux, keeps half blocks. The Markdown preview uses the same viewer for the pictures it links to.

## The same keys everywhere

Every list now takes the same keys: `Enter` opens, `Ctrl+v` opens beside, `Ctrl+x` below, and `q` closes.
That holds for the searches, the file tree, the problems, a peeked definition and the symbol list. And
`Ctrl+click` (or `gx`) works on anything that points somewhere: a link opens in the browser, a file name with
a position (`src/main.c:12:5`, a Python traceback, a diff's `a/` and `b/` paths) opens at that line, in a
file or in a terminal, and a name in the code jumps to its definition.

## Keys you can find

After [part 1](/posts/etc/vimzip-log/log-1-vscode-look/) the keys had a system, but you still had to know
`Space ?` existed. November 24 added four ways in. The first start shows a welcome with the handful of keys
to begin with. An empty editor lists a few keys. `F1` opens the full help, as in most programs. And holding
`Space` for a moment opens a menu of what can follow it, which is how VS Code users expect a leader key to
behave.

| The first start | `Space`, then wait |
|---|---|
| ![the welcome popup on the first start](welcome.png) | ![the Space menu listing the key groups](menu.png) |

## An installer that asks

`install.sh` used to make one symlink. Now it asks a few questions, and `Enter` keeps the usual answer for
each. Start vimzip as `vim` (linking `vim`, `vi`, `view` and `vimdiff`), or as `vimzip` with your own Vim
left alone. Should git and other programs open it (`EDITOR`, `VISUAL`)? Then the status bar theme, closing
brackets, format on save, line blame, and the AI agent for `Space a`. The answers go to
`~/.config/vimzip/vimrc` and to the shell's rc file (bash, zsh or fish). `--yes` takes every default without
asking. `--uninstall` takes it all away, and if you already had a program named `vim` where the link goes,
it's kept beside the link and put back on uninstall.

## Smooth scrolling, down to Vim's source

The last three days went into something that sounds small: scrolling with a touchpad in Konsole. It looked
jerky, and fixing it went all the way into Vim's C source.

First, vimzip's side. A touchpad sends wheel steps unevenly, anywhere from 0 to 5 per frame in Konsole, so
the text jumped between 0 and 15 lines. vimzip now adds the steps up and moves the window under the mouse a
third of the remaining distance every 16 ms. The bracket colors and sticky lines follow in the same frame,
reusing their results from the step before instead of searching above the window again (8 ms per step down
to 6 in a long function).

That wasn't enough, because of how Konsole decides a frame is finished: it shows the screen about 10 ms
after output stops. Vim had four habits that fought this, and vimzip now carries a patch for each:

```c
-#define OUT_SIZE	8191
+// Enough for a whole screen update: written while it was drawn, 8 KB at a time,
+// a frame came out over several msec, and a terminal that shows the screen
+// 10 msec after output stops (Konsole) showed two frames as one.
+#define OUT_SIZE	65535
```

- **One write per frame.** Vim's output buffer was 8 KB, so a full screen update went out in pieces over
  several milliseconds, and Konsole merged two frames into one.
- **Nothing sent for nothing.** A mapping or a timer that hid and showed the cursor with nothing drawn in
  between still produced output, 100 times a second with a touchpad, and kept Konsole waiting 40 ms per
  frame: 25 frames a second.
- **Wheel steps in one frame.** Steps arriving faster than a frame (a touchpad every 7 ms) each triggered a
  redraw. They now add up into one, halving the output and the CPU.
- **Scrolling beside the tree and under popups.** Vim redrew every row when a window beside another one
  scrolled, or when popups (sticky lines, git marks) sat over it. The patch lets it move the rows instead:
  two to three times less output per wheel step in terminals without left/right margins, like Konsole.

Together with frames spaced at least 13 ms apart, Konsole now shows 50 frames a second while scrolling
instead of 30. The patches live in `patches/vim/`, applied at build time until Vim has fixes of its own.

## Where it stands

Eighteen days and 217 commits after the [first post](/posts/etc/vimzip/), the vimrc went from about 600
lines to 6,100. It's still one 22 MB archive that unpacks to 77 MB, needs nothing from the host, and opens
`vim .` in about 0.15 s with about 18 MB of memory (about 0.23 s on LLVM's 190,000 files). The
[keymap post](/posts/etc/vimzip-keymap/) has every key as of now.
