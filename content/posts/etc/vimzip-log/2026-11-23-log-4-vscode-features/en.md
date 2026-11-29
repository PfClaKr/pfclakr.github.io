+++
title = "vimzip devlog 4: a day of VS Code features (Nov 23)"
description = "VS Code's Dark+ colors, CMake include paths without touching the project, rename, format, quick fixes, a problems panel, multi-cursor editing, sticky scroll, bracket colors, a Markdown preview, and a faster start, all on November 23."
tags = ["vim", "tools"]
date = 2026-11-23T10:00:00
+++

November 23 is the busiest day in [vimzip](/posts/etc/vimzip/)'s history. It started with the fixes that
closed [part 3](/posts/etc/vimzip-log/log-3-lsp-images/) and ended with most of what people miss when they
move from VS Code to Vim.

![main.c: Dark+ colors, brackets colored by depth, indent guides, the function's first line kept on top, and the line blame](code.png)

## Code that looks like VS Code

vimzip now ships its own color scheme, `colors/vimzip.vim`, modeled on VS Code's Dark+: functions,
variables, types and constants each get their own color, not just keywords and strings. Putting
`colorscheme habamax` (or any other) in your vimrc gives Vim's own look back, and the status bar themes
stay separate from it.

## CMake without touching the project

For C and C++, clangd needs to know the include paths and defines, normally from a
`compile_commands.json` in the project. Many projects don't have one. vimzip now configures CMake projects
itself, in the background, the first time a C/C++ file opens, and again after a `CMakeLists.txt` is saved.
The build goes into vimzip's cache, so the project folder stays exactly as it was. If CMake fails (a
missing package), or the project doesn't use CMake at all, vimzip falls back to the project's folders that
contain headers, the way VS Code's default include path does. A project's own `compile_commands.json`
always wins. `cmake-language-server` came the same day, for editing the `CMakeLists.txt` itself.

## Editing like VS Code

Two pull requests brought in most of VS Code's editor in one afternoon:

| VS Code | vimzip |
|---|---|
| F2 rename | `Space cr`, through the language server, or the word in this file without one |
| Format document, format on save | `Space cf`; on save when the project has its formatter's settings (`.clang-format`, `.prettierrc`, `rustfmt.toml`, `[tool.ruff.format]`...) |
| `Ctrl+.` quick fix | `Ctrl+.` / `Space ca` |
| Problems panel | `Space cp`, or click `E` / `W` in the status bar |
| `Ctrl+Shift+b` build | `Ctrl+Shift+b` / `Space cb`: CMake, make, cargo, go, zig or npm, errors join the problems |
| Replace in files | `Ctrl+Shift+h` / `Space fc`: every change listed first, `Enter` replaces, `dd` skips one |
| `Ctrl+d`, multi-cursor | `Ctrl+n` (Vim's `Ctrl+d` stays half a page down), then `c` retypes them all |
| Merge conflict buttons | `Space mc` / `mi` / `mb` take current, incoming or both, `]x` / `[x` move between conflicts |
| Branch picker, push, pull | `Space go` (or click the branch), `Space gP`, `Space gF` |

The second batch covers reading rather than typing: brackets and quotes that close themselves, the word
under the cursor marked where else it appears, indent guides, a hover popup with the problem or the
documentation under the mouse, peeking a definition (`Alt+F12`), the language server's project symbols
(`Space fS`), sticky scroll, brackets colored by depth, and a Markdown preview.

Some of these are less code than you'd think. The indent guides are Vim's own `listchars`: a
`leadmultispace` of `│` followed by as many spaces as the file's indent width, and `leadtab` for tabs, so
Vim draws them with the text. Sticky scroll is a popup over the top of the window holding the lines that
open the function, class or block the window's top line is in.

![Space cv: the README beside its Markdown preview, picture included](md.png)

## The bugs that came with it

Adding this much in one day to a single vimrc of several thousand lines had a predictable cost: names
collided. The function behind `Ctrl+s` had taken the name of the one that saves sessions, so sessions
silently stopped being saved on quit. An autocmd group for the new scrolling aids had the picture viewer's
name, and its `autocmd!` emptied the viewer's group, so pictures stopped opening. Both were found and fixed
before the day was over.

## And a faster start

The last commits of the day were about startup time. `vim .` went from 142 to 103 ms: the status bar is
drawn only once while starting, the branch is read straight
from `.git/HEAD` instead of asking git, the debugger and the language-server setup load the first time
they're used, and the tree no longer forces full redraws. Opening a single file went from 126 to 89 ms by
moving its first check and the CMake lookup to right after the first screen.

Next: [part 5](/posts/etc/vimzip-log/log-5-pixels-keys-scroll/), real pixels, keys you can find, and smooth
scrolling.
