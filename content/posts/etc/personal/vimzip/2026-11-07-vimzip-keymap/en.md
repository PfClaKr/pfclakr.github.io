+++
title = "The vimzip keymap, with screenshots"
description = "Every key vimzip adds to Vim, grouped by topic exactly as its Space ? help page shows them, with screenshots of search, panels, the timeline and the debugger. Space is the leader; Vim's own keys all still work."
tags = ["vim", "linux", "tools", "cheatsheet"]
updated = 2026-11-29
+++

This is every key [vimzip](/posts/etc/personal/vimzip/vimzip/) adds to Vim, as of November 27. It mirrors the first page of
vimzip's own help, `Space ?` (or `F1`), so the two always say the same thing. A few rules cover most of it:

- `Space` is the leader, and the keys are grouped under it by topic: `f` find, `g` git, `c` code,
  `t` terminal, `d` debug. Hold `Space` a moment and a menu shows what can follow.
- Every list takes the same keys: `Enter` opens, `Ctrl+v` opens beside, `Ctrl+x` below, `q` closes.
- Vim's own keys all work. They're on the second page of `Space ?`, and the `:` commands on the third.

The [vimzip devlog](/posts/etc/personal/vimzip/vimzip-log/log-1-vscode-look/) covers the features behind these keys.

![vim .: the tree, the editor with a lint error and the line blame, git marks at the right edge](layout.webp)

## Find

| Key | Action |
|---|---|
| `Ctrl+p` / `Space ff` | file by name |
| `Ctrl+Shift+f` / `Space fs` | text in the project · with a selection: that text |
| `Space fw` | word under the cursor |
| `Space fb` / `Space fr` | open files / recent files |
| `Space ft` | function or struct by name |
| `Space fS` | symbol from the language server |
| `Space fc` / `Ctrl+Shift+h` | replace in the project · `Enter` replaces, `dd` skips a line |
| `Space fp` | open another project · `Ctrl+a` add (from a folder tree) · `Ctrl+d` remove · `Ctrl+e` edit the list |

*In the search window*

| Key | Action |
|---|---|
| `Enter` | open |
| `Ctrl+v` / `Ctrl+x` | open beside / below |
| `Ctrl+j` / `Ctrl+k` | next / previous result |
| `Tab` | mark a result (several) |
| `Ctrl+d` / `Ctrl+u` | preview half a page down / up |
| `Ctrl+f` / `Ctrl+b` | preview a page down / up |
| `Shift+Down` / `Shift+Up` | preview a line |
| `Ctrl+/` | hide / show the preview |
| `Alt+a` → `Enter` | all results to a list · then `:cdo s/a/b/g` replaces all |
| `Esc` | cancel |

| Project search (`Space fs`) | Files by name (`Ctrl+p`) |
|---|---|
| ![searching the project for fork, with the preview](search.webp) | ![fuzzy file search](files.webp) |

## Tabs and saving

| Key | Action |
|---|---|
| `Tab` / `Shift+Tab` | next / previous tab |
| click a tab | go to it |
| `Space q` | close the tab |
| `Ctrl+s` | save (autosave is on too) · a new file: asks where |

## Panels

| Key | Action |
|---|---|
| `Space e` / `F2` | file tree (open, focus, close) |
| `Ctrl+Shift+e` | file tree (VSCode key) |
| `Space o` / `F3` | outline (functions) |
| `Space tt` / `F4` | terminal at the bottom |
| `Space a` / `Ctrl+Alt+i` | AI agent on the right |
| `Ctrl+w =` | panels back to default sizes |
| drag an edge | resize (the size is kept) |

*In every list: search, tree, problems*

| Key | Action |
|---|---|
| `Enter` / `Ctrl+v` / `Ctrl+x` | open / beside / below |
| `q` | close a list or panel |
| `Esc` | close a search or popup |

## In the file tree

| Key | Action |
|---|---|
| `Enter` / click | open file, open / close folder |
| `Ctrl+v` / `Ctrl+x` | open beside / below (or `s` `i`) |
| `go` | open but stay in the tree |
| `O` / `X` | open / close all folders below |
| `x` | close the folder you are in |
| `p` / `P` | to the parent folder / the root |
| `m` | add, rename, move, copy, delete |
| `I` / `R` | hidden files / refresh |
| `C` / `u` | folder as root / up one |
| `cd` / `CD` | cd into the folder / root to cwd |
| `A` | full width / back |
| `?` | the tree's own help |

## Terminal

| Key | Action |
|---|---|
| `Space ts` / `Space tv` | new terminal below / beside |
| `Ctrl+w s` / `Ctrl+w v` | (in a terminal) one more |
| `Ctrl+v` | (in a terminal) paste |
| `Ctrl+s` | (in a terminal) save the files |
| `Ctrl+w N` → `y` → `i` | copy: select, `y`, back to typing |

![the outline (F3) on the right and a terminal (F4) at the bottom](panels.webp)

## Code

| Key | Action |
|---|---|
| `F12` | go to definition (as `gd`) |
| `Ctrl+click` / `gx` | open link or file:line · on a name: its definition |
| `Space ce` | error on this line in full |
| `Space cr` | rename everywhere (VSCode F2) |
| `Space cf` | format the file · (and on save: `.clang-format`...) |
| `Space ca` / `Ctrl+.` | quick fix for this place |
| `Space cd` / `Alt+F12` | peek the definition |
| mouse on code | its problem or documentation |
| `Space cp` | problems (or click `E` `W`) |
| `Space cb` / `Ctrl+Shift+b` | build the project |
| `Space cl` | language servers on / off |
| `Space cv` / `Ctrl+Shift+v` | Markdown preview beside |
| click the right edge | jump to that change |
| `o` | picture or PDF: system viewer |
| `n` / `p` / `t` | PDF: next / previous page, text |

## Git

| Key | Action |
|---|---|
| `Space gs` | status window |
| `Space gc` | commit of this line |
| `Space gb` | line blame on / off |
| `Space gB` | blame of the whole file |
| `Space gh` | history of this file · with a selection: of those lines |
| `Space gl` | graph of all commits |
| `Space gt` | timeline under the tree |
| `Space gd` | compare with the last commit |
| `Space gp` | preview this change |
| `Space ga` / `Space gu` | stage / undo this change |
| `Space go` | switch branch (or click it) |
| `Space gP` / `Space gF` | push / pull |
| `Space mc` / `mi` / `mb` | conflict: current/incoming/both |
| `]x` / `[x` | next / previous conflict |

## Several places at once

| Key | Action |
|---|---|
| `Ctrl+n` | this word (selection), again: next |
| `Ctrl+p` / `Ctrl+a` | one fewer / all in the file |
| `c` / `i` / `a` | retype / type before / after all |
| `d` / `Esc` | delete them / stop |

## In the git status window (Space gs)

| Key | Action |
|---|---|
| `s` / `u` / `-` | stage / unstage / toggle |
| `=` | show the diff inline |
| `dv` | diff side by side |
| `X` | discard the change |
| `cc` / `ca` | commit / amend the last commit |
| `Enter` | open the file |
| `q` | close |

## In history, blame, timeline

| Key | Action |
|---|---|
| `Enter` / `o` | show that commit |
| `q` | close (timeline: back to file) |

![the timeline (Space gt) under the tree, with the line blame in the editor](timeline.webp)

## Debug (gdb)

| Key | Action |
|---|---|
| `Space dd` / `F5` | start / continue |
| `Space db` / `F9` | breakpoint (also before start) |
| `Space dn` / `F10` | next line |
| `Space di` / `F11` | step into |
| `Space do` / `Shift+F11` | step out |
| `K` | (debugging) value under cursor |
| click `Step`, `Next`… | the buttons over the source |

![stopped at a breakpoint: the source with its buttons on the left, gdb on the right](debug.webp)

## More

| Key | Action |
|---|---|
| `Space ?` / `F1` | this help |
| `Space`, then wait | a menu of the keys after it |

![Space ?: every key on three pages, searchable as you type](keys.webp)

## When a key does not do what you expect

In Vim, a key that misbehaves has usually collided with another mapping, so the first step is to find where it was defined.

- `:verbose nmap <Space>f`: shows normal-mode mappings starting with `Space f`, with the file and line that defined each. Replace
  `nmap` with `imap`, `vmap` or `tmap` for the other modes.
- Overlapping prefixes: if both `Space g` and `Space gs` exist, after `Space g` Vim waits `timeoutlen` (1000 ms by default) for the
  next key. A key that feels slow to respond is usually this wait.
- The Esc delay in terminals: in a terminal, `Alt` combinations and arrow keys arrive as strings starting with Esc, so Vim waits
  `ttimeoutlen` after an Esc to tell them apart. A large value makes leaving a mode with Esc feel slow.
- When the terminal does not pass a key on: press `Ctrl+v` in insert mode and then the key, and Vim inserts exactly what it received.
  If nothing appears, the terminal or tmux took the key first.

When adding mappings in your own configuration, prefer the commands with `nore`, such as `nnoremap`: `nmap` interprets its right-hand
side as mappings again, which can tangle with other mappings and do something unexpected.

## Notes

- `Ctrl+Shift+…` and `Ctrl+Alt+…` keys only work where the terminal passes them through. Each has a `Space`
  alternative listed next to it.
- Settings go in `~/.config/vimzip/vimrc`, read last. `install.sh` writes your first answers there.
