+++
title = "vimzip devlog 3: language servers, pictures and CP949"
description = "Language servers for Rust, Python, Go, TypeScript and more behind a :Lsp switch, pictures and PDFs opened like any file through a small Go helper, and saving Korean CP949 files with GNU libiconv."
tags = ["vim", "tools"]
date = 2026-11-22T10:00:00
+++

This part is about the files [vimzip](/posts/etc/personal/vimzip/vimzip/) can work with: code in more languages,
pictures and PDFs, and text in legacy encodings.

## Language servers for more than C

ALE already speaks the language server protocol, so supporting a language is mostly a row in a table: the
servers to try in order and how to install them. clangd for C/C++, rust-analyzer, pyright or pylsp for
Python, gopls, the Dart SDK for Dart and Flutter, tsserver, lua-language-server, bash-language-server and
zls. Whichever is installed is used, with no configuration. Where none is, vimzip falls back to tags.

`:Lsp` (or `Space cl`) lists them with what's missing and how to get it. `Enter` turns one on or off,
`:Lsp rust off` does it directly, and the choice is saved in `~/.config/vimzip/lsp.json`. Servers are
stopped when you switch project, so they don't pile up.

![:Lsp: pyright and tsserver found, the rest with their install command](lsp.webp)

With a server running you get its errors as you save, `gd`, `gr`, `K` and completion. Here pyright
catches a single `Sample` passed where a `list[Sample]` is expected, and `Space ce` shows the full message:

![pyright's error in full, under the line it's about](pyerr.webp)

### What the Language Server Protocol exchanges

The Language Server Protocol (LSP) is an agreement under which an editor and a language server exchange JSON-RPC messages over
standard input and output. Each message carries a `Content-Length` header, much like HTTP, followed by a blank line and the JSON body.

```text
Content-Length: 151

{"jsonrpc":"2.0","id":1,"method":"textDocument/definition","params":{"textDocument":{"uri":"file:///src/main.c"},"position":{"line":11,"character":4}}}
```

The flow goes roughly like this. The editor announces what it can do with `initialize`, the server answers with what it can do, and
then the editor sends `textDocument/didOpen` when a file is opened and `didChange` when it is edited. Go-to-definition and completion
are requests the editor asks and the server answers, while the error list is a notification the server pushes on its own with
`textDocument/publishDiagnostics` whenever an analysis finishes. Because editor and language are separated this way, an editor that
implements the one protocol supports every language that has a server.

## Pictures and PDFs, in a terminal

Opening `logo.png` in Vim normally gives a screen of binary. In vimzip, pictures and PDFs open like any
file (from the tree, `Ctrl+p`, `:e`) in a read-only tab. Vim can't draw pixels, so a small Go program,
`vimzip-view`, does the decoding. It fits the picture into the window's cells and prints each row as
runs of half blocks: the `▀` character with its foreground set to the upper pixel and its background
to the lower one, two square pixels per cell. Vim turns those runs into highlights and redraws the
picture whenever the window changes size. A PDF opens as its text (through `pdftotext` when it's
installed), so you can read, search and copy it. `o` hands the file to the system viewer.

![og.png drawn with half blocks: two pixels per cell, the fallback that works everywhere](image.webp)

Every color needs a highlight group, and Vim has room for about 20,000 of them (past that it fails with
`E849`), so a few colorful pictures at full color would use them all up. Colors are rounded to 16 levels
per channel, and the upper and lower halves of a cell get one text property each, which Vim combines: a
group per color instead of one per pair of colors. Pictures from git (in the timeline, or `Space gd`
against the last commit) are drawn side by side like a diff.

## Saving a CP949 file

Korean files written on Windows are often in CP949 or EUC-KR. A static Vim linked against musl opens them
fine and then refuses to save them with `E213: Cannot convert`, because musl's `iconv` can *read* CJK
encodings but not write them. So vimzip's build compiles GNU libiconv statically and links Vim against it,
with a list of GNU mirrors to fall back on when ftp.gnu.org doesn't answer. CP949, EUC-KR, Shift-JIS and
GBK files save in their own encoding.

### How CP949 differs from EUC-KR

EUC-KR encodes the KS X 1001 character set, which has only the 2,350 most common Hangul syllables, so characters such as "똠" or "햏"
cannot be written in it. Modern Hangul syllables, built from an initial, a medial and a final, number 11,172 in all, and CP949
(Unified Hangul Code, UHC) is Microsoft's encoding that fills the remaining 8,822 into byte ranges EUC-KR did not use.

So CP949 contains EUC-KR, and a file in EUC-KR reads the same when opened as CP949. The reverse fails: read a file with even one
CP949-only character as EUC-KR, and conversion stops at that character. The encoding that Korean Windows labels "ANSI" is CP949, so
when opening a Korean file made on Windows, reading it as CP949, as in `:e ++enc=cp949`, is the safe choice.

## Smaller things

- Searching for text that isn't a valid regex (`foo(`, `a[i]`) finds it as typed.
- Renaming or deleting a file in the tree takes its tab along, and deleted files don't come back as tabs.
- Quickfix and location lists stay out of the tab bar.
- The timeline handles non-ASCII file names, and autosave says when a save fails.

Next: [part 4](/posts/etc/personal/vimzip/vimzip-log/log-4-vscode-features/), VS Code's editor features.
