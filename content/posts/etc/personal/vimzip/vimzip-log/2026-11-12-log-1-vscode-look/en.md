+++
title = "vimzip devlog 1: looking like VS Code"
description = "A VS Code-style status bar that Vim can't draw on its own, git marks on the scrollbar, a timeline under the file tree, and every key grouped under Space by topic, with a help page to find them."
tags = ["vim", "tools"]
date = 2026-11-12T10:00:00
+++

[vimzip](/posts/etc/personal/vimzip/vimzip/) aims to look like the editor most people already know, and to make its keys
easy to find. This part covers the screen and the keys.

![the status bar, git marks at the right edge, a lint error and the line blame](layout.webp)

## A status bar Vim can't draw

lightline only draws the tab bar. The status bar is vimzip's own, laid out like VS Code's: mode, branch
and error/warning counts on the left; `Ln, Col`, tab size, encoding, line endings and language on the
right. It comes in seven themes (`gray` by default, then `vimgreen`, `vscode`, `gruvbox`, `nord`,
`tokyonight`, `minimal`), and `:Theme nord` tries one.

The hard part is that VS Code has one bar for the whole window, and Vim doesn't. Neovim has
`laststatus=3` for exactly this; Vim gives every window its own status line. So vimzip draws one bar out
of several: the status lines along the bottom edge of the screen work together. The leftmost one draws the
bar's left half, the rightmost one draws the right half, and the ones in between draw plain bar. A window
that has another window below it gets a thin title row instead, naming the window underneath (`TIMELINE`,
`TERMINAL`), like VS Code's panel headers. Because the current window's bar can sit in another window's
status line, all of them are redrawn when the cursor or the mode changes.

### How Vim draws a status line

Vim's status line is drawn from a small syntax written into a single option, `statusline`. `%f` is the file name, `%m` the modified
flag, `%l` and `%c` the line and column, `%=` a separator that pushes what follows to the right, and a highlight group name such as
`%#StatusErr#` changes the colour from that point on.

```vim
set laststatus=2
set statusline=%#StatusMode#\ %{mode()}\ %*%f%m%=Ln\ %l,\ Col\ %c\ 
```

`%{...}` holds a Vim script expression, and a function after `%!` can return the whole status line string. When each window's status
line is drawn, that function is called for that window, and inside it `g:statusline_winid` tells which window is being drawn. Being
able to return a different string per window is what makes it possible to join several windows' status lines into one bar, as above.

## Git marks on the scrollbar

VS Code shows added and changed lines on its scrollbar, scaled to the whole file. vimzip does the same with
one popup per window, pinned to its right edge and as tall as the window. The file's changes are scaled to
that height, and the popup is masked (transparent) wherever there's no mark, so the text underneath stays
readable. A click on a mark jumps to that change.

## A timeline under the tree

`Space gt` opens VS Code's Timeline: the commits that touched the current file, in a panel under the file
tree. `Enter` on one opens what that commit changed as a side-by-side diff, and `q` in the diff goes back.

| The timeline under the tree | `Enter`: what that commit changed |
|---|---|
| ![the timeline panel listing the commits of parse.c](timeline.webp) | ![a side-by-side diff of one commit](timeline-diff.webp) |

## Smaller things

- Long names in the tree show in full when the mouse rests on them.
- `Ctrl+v` pastes in vimzip's terminals, and the borders between windows are thin lines.
- Project search can start from the selection or the word under the cursor, searched as plain text.
- The debugger accepts breakpoints before the program starts and shows its details in popups.
- Panel sizes follow the screen, and squeezed windows don't crash.

## Every key, grouped by topic

The keys vimzip adds are grouped under `Space` by topic: `f` find, `g` git, `c` code, `t` terminal,
`d` debug. Where Vim already has a key for something, vimzip uses that key rather than inventing one.

`Space ?` opens one page with every key. It's split into two parts, the keys vimzip adds and Vim's own
keys, each grouped by topic, and it also lists the `:` commands of Vim and the plugins. The help and the
README are in English; the README stays short and leaves the details to the help page.

![Space ?: the keys vimzip adds, by topic](keys.webp)

The current version of every key is in the [keymap post](/posts/etc/personal/vimzip/vimzip-keymap/). Next:
[part 2](/posts/etc/personal/vimzip/vimzip-log/log-2-small-machines/), small machines and big files.
