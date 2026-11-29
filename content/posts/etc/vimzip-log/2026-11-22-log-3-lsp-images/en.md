+++
title = "vimzip devlog 3: language servers, pictures and CP949 (Nov 22)"
description = "One day: language servers for Rust, Python, Go, TypeScript and more behind a :Lsp switch, pictures and PDFs opened like any file through a small Go helper, saving Korean CP949 files with GNU libiconv, and a long tail of fixes."
tags = ["vim", "tools"]
date = 2026-11-22T10:00:00
+++

After [part 2](/posts/etc/vimzip-log/log-2-small-machines/) the repository went quiet for four days,
and then November 22 brought eleven merged pull requests. Three things in that day are worth a closer
look.

## Language servers for more than C

Until then [vimzip](/posts/etc/vimzip/) only knew one language server, clangd, and fell back to tags
everywhere else. ALE already speaks the protocol, so the work was mostly a table: for each language, the
servers to try in order and how to install them. clangd for C/C++, rust-analyzer, pyright or pylsp for
Python, gopls, the Dart SDK for Dart and Flutter, tsserver, lua-language-server, bash-language-server,
zls, and later cmake-language-server. Whichever is installed is used, with no configuration.

`:Lsp` (or `Space cl`) lists them with what's missing and how to get it. `Enter` turns one on or off,
`:Lsp rust off` does it directly, and the choice is saved in `~/.config/vimzip/lsp.json`. Servers are
stopped when you switch project, so they don't pile up.

![:Lsp: pyright and tsserver found, the rest with their install command](lsp.png)

With a server running you get its errors as you save, `gd`, `gr`, `K` and completion. Here pyright
catches a single `Sample` passed where a `list[Sample]` was expected, and `Space ce` shows the full message:

![pyright's error in full, under the line it's about](pyerr.png)

The next day, the fallback without a server got wider too: `gd`, symbol search and project words work in
Ruby, PHP, Kotlin, C# and other projects through ctags.

## Pictures and PDFs, in a terminal

Opening `logo.png` in Vim normally gives a screen of binary. Now pictures and PDFs open like any file
(from the tree, `Ctrl+p`, `:e`) in a read-only tab. Vim can't draw pixels, so a small Go program,
`vimzip-view`, does the decoding. It fits the picture into the window's cells and prints each row as
runs of **half blocks**: the `▀` character with its foreground set to the upper pixel and its background
to the lower one, two square pixels per cell. Vim turns those runs into highlights and redraws the
picture whenever the window changes size. A PDF opens as its text (through `pdftotext` when it's
installed), so you can read, search and copy it. `o` hands the file to the system viewer.

![og.png drawn with half blocks: two pixels per cell, the fallback that works everywhere](image.png)

Every color needs a highlight group, and Vim has room for about 20,000 of them, so a few colorful
pictures at full color used them all up and failed with `E849`. Colors are now rounded to 16 levels per
channel, and the upper and lower halves of a cell get one text property each, which Vim combines: a
group per color instead of one per pair of colors. Pictures
from git (in the timeline, or `Space gd` against the last commit) are drawn side by side like a diff.

This was the first version. Two days later it learned real pixels, in [part 5](/posts/etc/vimzip-log/log-5-pixels-keys-scroll/).

## Saving a CP949 file

Korean files written on Windows are often in CP949 or EUC-KR. vimzip opened them fine and then refused to
save them with `E213: Cannot convert`. The reason was the static build: vimzip links against musl, and
musl's `iconv` can *read* CJK encodings but not write them. The build now compiles GNU libiconv statically
and links Vim against it, with a list of GNU mirrors to fall back on when ftp.gnu.org doesn't answer. CP949,
EUC-KR, Shift-JIS and GBK files now save in their own encoding.

## The long tail

Most of the pull requests on the 22nd and the morning of the 23rd were fixes found by actually using
the thing. A sample:

- Searching for text that isn't a valid regex (`foo(`, `a[i]`) finds it as typed.
- Renaming or deleting a file in the tree takes its tab along, and deleted files don't come back as tabs.
- A file without a final newline is saved without one, and a file opened again starts where you left it.
- `Tab` and `>>` indent the way the file already does, spaces or tabs.
- `Ctrl+a` on `007` gives `008`, not the octal `010`.
- Quickfix and location lists stay out of the tab bar, and `:e` on a folder opens it in the tree.

Next: [part 4](/posts/etc/vimzip-log/log-4-vscode-features/), the day most of VS Code's editor features
arrived.
