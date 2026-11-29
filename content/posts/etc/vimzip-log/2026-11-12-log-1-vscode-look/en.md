+++
title = "vimzip devlog 1: looking like VS Code (Nov 9–12)"
description = "A VS Code-style status bar that Vim can't draw on its own, git marks on the scrollbar, a timeline under the file tree, and every key regrouped under Space by topic with a help page to find them."
tags = ["vim", "tools"]
date = 2026-11-12T10:00:00
+++

[vimzip](/posts/etc/vimzip/) got 217 commits between November 9 and 27. This series goes through
them in the order they landed. The first four days were about the screen and the keys: making it
look like the editor most people already know, and making the keys findable.

![November 9: the new status bar, git marks at the right edge, a lint error and the line blame](layout.png)

## A status bar Vim can't draw

The first thing to go was lightline's status line. In its place is a bar laid out like VS Code's:
mode, branch and error/warning counts on the left; `Ln, Col`, tab size, encoding, line endings and
language on the right. It now comes in seven themes (`gray` by default, then `vimgreen`, `vscode`,
`gruvbox`, `nord`, `tokyonight`, `minimal`), and `:Theme nord` tries one.

The hard part is that VS Code has **one** bar for the whole window, and Vim doesn't. Neovim has
`laststatus=3` for exactly this. Vim gives every window its own status line. So vimzip draws one bar
out of several: the status lines along the bottom edge of the screen work together. The leftmost
one draws the bar's left half, the rightmost one draws the right half, and the ones in between draw
plain bar. A window that has another window below it gets a thin title row instead, naming the window
underneath (`TIMELINE`, `TERMINAL`), like VS Code's panel headers. Because the current window's bar
can sit in another window's status line, all of them are redrawn when the cursor or the mode changes.

## Git marks on the scrollbar

VS Code shows added and changed lines on its scrollbar, scaled to the whole file. vimzip does the
same with one popup per window, pinned to its right edge and as tall as the window. The file's
changes are scaled to that height, and the popup is masked (transparent) wherever there's no mark,
so the text underneath stays readable. From November 10 a click on a mark jumps to that change.

## A timeline under the tree

The timeline (now on `Space gt`) is VS Code's Timeline: the commits that touched the current file, in a panel under the
file tree. `Enter` on one opens what that commit changed as a side-by-side diff, and `q` in the diff
goes back.

| The timeline under the tree | `Enter`: what that commit changed |
|---|---|
| ![the timeline panel listing the commits of parse.c](timeline.png) | ![a side-by-side diff of one commit](timeline-diff.png) |

## Smaller things on the same days

- Long names in the tree first wrapped, then switched to showing in full on hover.
- `Ctrl+v` pastes in vimzip's terminals, and the borders between windows became thin lines.
- Project search can start from the selection or the word under the cursor, searched as plain text.
- The debugger accepts breakpoints before the program starts and puts its details in popups.
- Panel sizes follow the screen instead of staying fixed, and squeezing the windows no longer crashes.

## Every key, regrouped

By November 10 the keys had grown one at a time and no longer had a system. They were regrouped by
topic under `Space`: **`f` find, `g` git, `c` code, `t` terminal, `d` debug**. Where Vim already has
a key for something, vimzip uses that key rather than inventing one.

To make that learnable, `Space ?` opens one page with every key. It splits into two parts, the keys
vimzip adds and Vim's own keys, each grouped by topic. On November 11 the help and the README
switched to English (a short one now, with the details in the help page), and on November 12 the
page grew to cover more of Vim's keys and the `:` commands of Vim and the plugins.

![Space ? on November 12: the keys vimzip adds, by topic](keys.png)

The help page keeps changing in the later parts of this series. Its current version is in the
[keymap post](/posts/etc/vimzip-keymap/). Next: [part 2](/posts/etc/vimzip-log/log-2-small-machines/),
small machines and big files.
