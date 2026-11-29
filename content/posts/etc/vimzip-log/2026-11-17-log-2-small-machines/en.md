+++
title = "vimzip devlog 2: small machines and big files (Nov 13–17)"
description = "Reading a container's CPU quota and memory limit to decide how much to do in the background, cleaning the cache on its own, and the freezes behind a 6 MB line of JSON, a big commit and a held arrow key."
tags = ["vim", "linux", "tools"]
date = 2026-11-17T10:00:00
+++

The point of [vimzip](/posts/etc/vimzip/) is to run on machines that aren't mine, and those are often
small: a CI runner, a container with half a CPU, a VM with 1 GB of RAM. After [part 1](/posts/etc/vimzip-log/log-1-vscode-look/)
added a lot of things running in the background, this stretch made vimzip notice how much room it has.

## How many CPUs is "this machine"?

`nproc` on a container host can say 64 while the container is allowed half of one. vimzip works it
out in two steps. First, the CPUs this process may run on, from `Cpus_allowed_list` in
`/proc/self/status`. Then that number is capped by the cgroup's quota: `cpu.max` under cgroup v2, or
`cfs_quota_us / cfs_period_us` under v1. Memory works the same way: `MemAvailable` from
`/proc/meminfo`, capped by the cgroup's limit minus what it already uses.

```vim
let quota = split(s:FirstLine(a:cg . '/cpu.max'))          " "50000 100000" = half a CPU
if len(quota) == 2 && quota[0] =~# '^\d\+$'
  let cpus = min([cpus, str2float(quota[0]) / str2float(quota[1])])
endif
...
if l =~# '^\d\+$' && str2float(l) < 1.0e15   " a real limit, not 'max' or v1's "no limit" number
  let mem = min([mem, float2nr((str2float(l) - str2float(s:FirstLine(a:cg . used))) / 1048576.0)])
```

Two things follow from those numbers. `rg` gets as many threads as the CPUs vimzip may use, not every
core of the host. And under 2 CPUs or 1 GB free, vimzip runs **light**: line blame starts off (`Space gb`
turns it on), files are checked on save rather than also on open, the git marks refresh less often, the
completion word list is built the first time it's used, clangd runs without its background index, and
under 1 GB free the language servers start off. `:VimzipInfo` shows what it found and chose, and
`g:vimzip_lite = 1` (or `0`) overrides it.

![:VimzipInfo on a 4-CPU machine: full mode, rg threads, language servers, cache size](info.png)

## A cache that cleans itself

Undo history, sessions, tags and word lists all live in `~/.cache/vimzip`, and on a machine you use
for months that folder only grows. From November 16 vimzip cleans it at most once a day. Tags and word
lists, which can be rebuilt, go after 90 unused days. Undo history and sessions go after a year, or a
month once their file or folder no longer exists. Paths too long for a file name are stored under a
hash, and those can't be traced back to their file, so they only age out.

## Freezes, one by one

The rest of these days went into freezes that only show up on real projects:

- **A 6 MB line.** Minified or generated files (one line of JSON, a bundled `.js`) made every key take
  seconds, because word wrap and the bracket match walk the whole line on every redraw. Both are now
  off in such files.
- **Many symbols.** The outline asks ctags for the file's symbols, and a file with thousands of them
  took seconds each time. It now shows at most 1,000, and none for files over 3 MB, which ctags alone
  takes seconds to read.
- **Reopening a big session.** gitgutter diffs every listed buffer when it starts, including a restored
  session's files that aren't loaded yet. Those read as empty, so each diff was the whole file: 30 big
  files froze vim for 4 seconds. Now only the visible ones are diffed, the rest when they're shown.
- **A big commit.** The commit popup (`Space gc`) ran `git show --stat`, which diffs every file: 12 seconds
  for a commit that imported 190,000 files. It now lists only the first files.
- **A held arrow key.** Beside the file tree, scrolling one line redrew the whole window, five times the
  output of a plain scroll, and the terminal lagged behind while a key was held. vimzip now asks whether
  the terminal supports left/right margins, so it can scroll only the editor's columns.

That last one comes back in a much bigger form in [part 5](/posts/etc/vimzip-log/log-5-pixels-keys-scroll/).
Next: [part 3](/posts/etc/vimzip-log/log-3-lsp-images/), language servers and pictures.
