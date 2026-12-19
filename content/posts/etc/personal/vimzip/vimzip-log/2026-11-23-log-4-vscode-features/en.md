+++
title = "vimzip devlog 4: VS Code's editor features"
description = "VS Code's Dark+ colors, CMake include paths without touching the project, rename, format, quick fixes, a problems panel, multi-cursor editing, sticky scroll, bracket colors, a Markdown preview, and a quick start."
tags = ["vim", "tools"]
date = 2026-11-23T10:00:00
+++

This part is about the editor itself: the things people miss most when they move from VS Code to Vim, and
how [vimzip](/posts/etc/personal/vimzip/vimzip/) provides them.

![main.c: Dark+ colors, brackets colored by depth, indent guides, the function's first line kept on top, and the line blame](code.webp)

## Code that looks like VS Code

vimzip ships its own color scheme, `colors/vimzip.vim`, modeled on VS Code's Dark+: functions, variables,
types and constants each get their own color, not just keywords and strings. Putting
`colorscheme habamax` (or any other) in your vimrc gives Vim's own look back, and the status bar themes
stay separate from it.

## CMake without touching the project

For C and C++, clangd needs to know the include paths and defines, normally from a
`compile_commands.json` in the project. Many projects don't have one. vimzip configures CMake projects
itself, in the background, the first time a C/C++ file opens, and again after a `CMakeLists.txt` is saved.
The build goes into vimzip's cache, so the project folder stays exactly as it was. If CMake fails (a
missing package), or the project doesn't use CMake at all, vimzip falls back to the project's folders that
contain headers, the way VS Code's default include path does. A project's own `compile_commands.json`
always wins, and `cmake-language-server` helps with editing the `CMakeLists.txt` itself.

### What is in compile_commands.json

`compile_commands.json` is a list that records, per file, "which directory this file is compiled in and with which command", and
clangd takes include paths, defines and the language standard straight from it.

```json
[
  {
    "directory": "/src/app/build",
    "file": "/src/app/src/main.c",
    "arguments": ["cc", "-I../include", "-DDEBUG=1", "-std=c11", "-c", "../src/main.c"]
  }
]
```

Each build tool produces it differently. CMake writes it into the build directory when configured with
`-DCMAKE_EXPORT_COMPILE_COMMANDS=ON`, and Meson puts it there without being asked. For a plain Makefile project, a common approach is
to wrap one build, as in `bear -- make`, and collect the compiler commands that actually ran. clangd looks for the file in the source
file's parent directories and in a `build/` below them, so the file generated in the build directory is often linked into the
project root.

## Editing like VS Code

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

Then there's what helps with reading rather than typing: brackets and quotes that close themselves, the
word under the cursor marked where else it appears, indent guides, a hover popup with the problem or the
documentation under the mouse, peeking a definition (`Alt+F12`), the language server's project symbols
(`Space fS`), sticky scroll, brackets colored by depth, and a Markdown preview.

Some of these are less code than you'd think. The indent guides are Vim's own `listchars`: a
`leadmultispace` of `│` followed by as many spaces as the file's indent width, and `leadtab` for tabs, so
Vim draws them with the text. Sticky scroll is a popup over the top of the window holding the lines that
open the function, class or block the window's top line is in.

![Space cv: the README beside its Markdown preview, picture included](md.webp)

## Smaller things

- Without a language server, `gd`, symbol search and project words work in Ruby, PHP, Kotlin, C# and
  other projects through ctags.
- A file without a final newline is saved without one.
- `Tab` and `>>` indent the way the file already does, spaces or tabs.
- `Ctrl+a` on `007` gives `008`, not the octal `010`.
- `:e` on a folder opens it in the tree.

## A quick start

All of this loads without making Vim slow to open. `vim .` starts in about 0.1 s: the status bar is drawn
only once while starting, the branch is read straight from `.git/HEAD` instead of asking git, the debugger
and the language-server setup load the first time they're used, and the tree doesn't force full redraws.
Opening a single file is a little faster still, because its first check and the CMake lookup wait until
right after the first screen.

Next: [part 5](/posts/etc/personal/vimzip/vimzip-log/log-5-pixels-keys-scroll/), real pixels, keys you can find, and smooth
scrolling.
