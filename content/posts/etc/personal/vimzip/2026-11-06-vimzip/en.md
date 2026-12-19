+++
title = "vimzip: a Vim dev environment you just unzip"
description = "A single statically-linked tarball that turns any x86-64 Linux box into my full Vim setup, with no root, no package manager and no glibc surprises. How it's built and why each piece is there."
tags = ["vim", "linux", "tools"]
updated = 2026-11-29
+++

> [!NOTE]
> vimzip has changed a lot since this post. The [vimzip devlog](/posts/etc/personal/vimzip/vimzip-log/log-1-vscode-look/) covers what it does now, and the [keymap post](/posts/etc/personal/vimzip/vimzip-keymap/) has the current keys.

I spend a lot of time on machines that aren't mine: a fresh VM, a 42 cluster box, a customer's server over SSH. Every time I ran into the same friction: the system Vim is old, there's no `clangd`, I can't `apt install` anything, and `pip`/`npm` are a minefield behind a proxy. So I made vimzip: one tarball you unzip in your home directory, and you have my entire editor.

```sh
curl -fsSL https://github.com/PfClaKr/vimzip/releases/latest/download/vimzip-linux-x86_64.tar.gz | tar -xz -C ~
~/vimzip/install.sh
vim .
```

No root, no system packages touched. It symlinks `~/.local/bin/vim`, sets `EDITOR=vim`, and that's it. To uninstall, delete the folder.

![vim . opens the tree, the last file, and the editor](layout.webp)

([source](https://github.com/PfClaKr/vimzip))

## Why static linking is the whole trick

The reason "just copy my Vim over" normally fails is shared libraries. A Vim built on Ubuntu 24.04 links against that box's glibc and ncurses; drop it on CentOS 7 and it dies with `GLIBC_2.34 not found`. So vimzip builds Vim statically against musl, not glibc:

```sh
PKG_CONFIG=false ./configure CC="$CC" \
  CPPFLAGS="-I$W/nc/include -I$W/nc/include/ncursesw" \
  LDFLAGS="-static -L$W/nc/lib" \
  --with-features=huge --with-tlib=ncursesw --enable-multibyte \
  --disable-gui --without-x --disable-gpm ...
```

ncurses is compiled first, also static (`--without-shared`), with a generous `--with-fallbacks` list (`xterm-256color`, `screen`, `tmux-256color`…) baked in so the terminal still works even where `/usr/share/terminfo` is missing. The result is one `vim` binary with zero shared-library dependencies, so it runs the same on Alpine, Debian oldstable, or a scratch container. The same approach covers the companion tools: `ctags`, `fzf`, `ripgrep`, `shellcheck` are pulled in as upstream's static release binaries at pinned versions, never from the host.

### Why static linking is hard with glibc

glibc can be linked with `-static`, but the linker warns about it, and some features behave oddly when the result runs. glibc
handles user lookups (`getpwnam`) and host lookups (`getaddrinfo`) through a mechanism called NSS, which loads `libnss_*.so` with
`dlopen` at run time, so even a static binary ends up looking for the system's shared libraries, and from the same glibc version at
that. Character set conversion (`iconv`) loads gconv modules the same way, and locale data is read from system files too.

musl was designed with static linking in mind and has none of this dynamic loading, so a static binary really does stand on its own.
There are differences in return: locale support is simpler, the default memory allocator tends to be slower than glibc's, and the DNS
resolver behaves a little differently. For a program like an editor, which barely touches the network, they rarely matter.

## No plugin manager, just `pack/`

Vim 8+ has a native package layout, so vimzip needs no vim-plug or Lazy. Plugins live under `pack/vimzip/start/` and load automatically; in the repo they're git submodules, and the release just ships the checked-out copies with `.git`/tests stripped. The set is deliberately small and all native-Vimscript (no Node, no Python host):

- ALE handles linting and the LSP client (uses `clangd` when the host has it, falls back to the system compiler otherwise)
- gutentags and tagbar give automatic ctags and a symbol outline
- fzf.vim, nerdtree (+git), gitgutter, fugitive, gv.vim, lightline (+bufferline)

plus Vim's own built-ins that people forget are there: `comment`, `editorconfig`, `matchit`, `termdebug`, and `osc52`.

## The config decisions I actually care about

A portable binary is half of it; the other half is that it behaves like an editor you've already tuned.

`vim .` is a project, not a file. Starting in a directory restores a per-folder session (open splits, the last file you touched) and opens the tree. `Space p` (or `:Project path`) switches to another project in place: it saves this one's tabs, closes its terminals and restores the other one's. The tree follows whatever file you're looking at and dims gitignored entries, like VS Code's explorer, and `:q` closes the current tab, quitting only on the last one. The session and everything else (undo history, swap, tags) live in `~/.cache/vimzip`, never scattered inside your project.

Autosave, because I forget. Leaving insert mode, losing focus or switching buffers triggers a silent `update`, and a burst of normal-mode edits is saved once, a second after the last one. Combined with persistent undo (`undofile`), it feels closer to a modern editor than to classic Vim.

Clipboard over SSH. Yanks are mirrored to the system clipboard via OSC 52 escape sequences, so `y` on a remote box lands in your *local* clipboard if the terminal supports it, with no X forwarding and no `xclip`.

Jump-to-definition that degrades gracefully. With `clangd` it's a real LSP jump; without it, vimzip falls back to project tags, and if even those miss, it generates tags on the fly for the *system headers the current file includes* (walking `cc -M` with the build's own include flags from `compile_commands.json` when there is one), so `gd` on `malloc` still lands in the libc header.

Blame on the line you're reading. Rest the cursor and the last commit for that line (author, how long ago, summary) appears faintly after the end of the line, the way GitLens does it. A `git blame --porcelain -L n,n` runs as a background job on `CursorHold` and the result is drawn as a Vim text property, so it never blocks typing and disappears as soon as the cursor moves. `Space gc` opens the full commit in a popup, and `Space gh` / `Space gl` show the file's history or the whole commit graph through gv.vim. Dimming ignored files in the tree has a small trick behind it: the "ignored" git marker is set to a no-break space, which renders blank but still gives the syntax rule something to match.

Completion from the whole project. `Ctrl+n` also offers words from the repo's source files, including ones you haven't opened. ripgrep collects them into a sorted file in the background and each completion greps that file, so memory stays flat even on huge projects.

There's even an AI-agent panel (`Space a`) that launches whichever of `claude`/`codex`/`gemini`/`aider`/`opencode` it finds. The [full keymap, with screenshots, is its own post](/posts/etc/personal/vimzip/vimzip-keymap/).

## Small, and fast on big projects

| | vimzip | VS Code + C/C++ extension |
|---|---|---|
| Download | 21 MB | 357 MB (215 + 142) |
| Installed | 74 MB | 1,033 MB (632 + 401) |
| Uploaded to an SSH server | the same 74 MB | VS Code Server 283 MB + extensions |
| Server requirements | any x86-64 Linux | glibc 2.28 or newer |

The VS Code column is VSCodium 1.143 and cpptools 1.35 built from the same sources. The release also drops what nobody uses here, the Vim tutor and the non-UTF-8 spell files, and is compressed with `gzip -9`.

Opening a C file with the tree, linting and git markers all on takes about 70 ms and 30 MB of memory. The harder test is LLVM, about 190,000 files, where the first version didn't hold up. Every fix was about doing less work:

- Index only source files. Tags come from `rg --files` limited to source languages, and past 30,000 files test directories are skipped. LLVM's tags went from 474 MB to 140 MB.
- Binary-search the tags. With `tagcase=match`, Vim binary-searches the sorted tags file instead of scanning it: `gd` on LLVM went from 540 ms to 1 ms.
- Sort the tree on one key per entry. NERDTree sorted folders with a Vimscript comparator, `N log N` calls, so a 5,500-file folder took 14 seconds. vimzip computes one key per entry and uses Vim's built-in sort, and renders the tree into a list instead of growing one string.
- Don't block startup. gitgutter's first git calls run after the first screen is drawn, and the project word list is built entirely in the background.

With all of that, `vim .` in LLVM opens in about 0.14 s and uses about 31 MB.

## Keeping it fresh without touching it

Tool versions are pinned in one `versions.env`. A weekly GitHub Action resolves the latest upstream tags, and if anything changed it rebuilds the whole tarball, runs a smoke test (boot Vim headless, confirm plugins loaded, generate help tags), and opens a PR. Merging the PR publishes a new release. So the thing stays current on its own, and every release is one that actually booted.

## Why I like it

The philosophy is boring on purpose: one file, no install step beyond unzip, no state outside two folders, and deleting it leaves no trace. It isn't trying to be Neovim-with-everything. It's the smallest thing that makes a stranger's Linux box feel like my machine, and it works the same whether that box is from 2014 or yesterday.
