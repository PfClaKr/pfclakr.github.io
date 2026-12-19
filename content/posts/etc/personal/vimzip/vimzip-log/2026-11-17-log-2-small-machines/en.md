+++
title = "vimzip devlog 2: small machines and big files"
description = "Reading a container's CPU quota and memory limit to decide how much to do in the background, a cache that cleans itself, and what keeps a 6 MB line of JSON, a big commit or a held arrow key from freezing the editor."
tags = ["vim", "linux", "tools"]
date = 2026-11-17T10:00:00
+++

The point of [vimzip](/posts/etc/personal/vimzip/vimzip/) is to run on machines that aren't mine, and those are often
small: a CI runner, a container with half a CPU, a VM with 1 GB of RAM. vimzip does a lot in the
background, so it needs to know how much room it has. This part covers that, and the safeguards for big
files and big projects.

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
core of the host. And under 2 CPUs or 1 GB free, vimzip runs light: line blame starts off (`Space gb`
turns it on), files are checked on save rather than also on open, the git marks refresh less often, the
completion word list is built the first time it's used, clangd runs without its background index, and
under 1 GB free the language servers start off. `:VimzipInfo` shows what it found and chose, and
`g:vimzip_lite = 1` (or `0`) overrides it.

![:VimzipInfo on a 4-CPU machine: full mode, rg threads, language servers, cache size](info.webp)

### Where is my cgroup?

To read `cpu.max` as above, you first need the path of the cgroup this process belongs to, and `/proc/self/cgroup` gives it. Under
cgroup v2 it is a single line such as `0::/user.slice/user-1000.slice/session-3.scope`, and that path goes under `/sys/fs/cgroup`.
Inside a container, the cgroup namespace usually makes the path show as `0::/`, and then `/sys/fs/cgroup` itself is your cgroup.

| File (v2) | Content | With no limit |
|---|---|---|
| `cpu.max` | `quota period`, in microseconds | `max 100000` |
| `memory.max` | Memory limit, in bytes | `max` |
| `memory.current` | Memory in use now | |
| `cpuset.cpus.effective` | The CPU numbers available | |

v1 keeps a separate hierarchy per controller, so `/proc/self/cgroup` lists several lines, and "no limit" shows up not as `max` but as
a huge number such as `9223372036854771712`. The `1.0e15` comparison in the code above filters out that case. CPU-counting tools also
differ in what they count: `nproc` and `sched_getaffinity` count the CPUs this process may run on, but whether a quota is taken into
account depends on the tool and its version.

## A cache that cleans itself

Undo history, sessions, tags and word lists all live in `~/.cache/vimzip`, and on a machine you use
for months that folder would only grow. vimzip cleans it at most once a day. Tags and word lists, which
can be rebuilt, go after 90 unused days. Undo history and sessions go after a year, or a month once their
file or folder no longer exists. Paths too long for a file name are stored under a hash, and those can't
be traced back to their file, so they only age out.

## Big files, big projects

Some things are only slow on real projects, so vimzip watches for them:

- A 6 MB line. In minified or generated files (one line of JSON, a bundled `.js`), word wrap and the
  bracket match would walk the whole line on every redraw, and every key would take seconds. vimzip turns
  both off in such files.
- Many symbols. The outline asks ctags for the file's symbols, and a file with thousands of them takes
  seconds each time. The outline shows at most 1,000, and none for files over 3 MB, which ctags alone takes
  seconds to read.
- Reopening a big session. gitgutter diffs every listed buffer when it starts, including a restored
  session's files that aren't loaded yet. Those read as empty, so each diff would be the whole file, and
  30 big files would hold vim for 4 seconds. vimzip diffs only the visible ones, and the rest when they're
  shown.
- A big commit. `git show --stat` diffs every file, which takes 12 seconds on a commit that imports
  190,000 files. The commit popup (`Space gc`) lists only the first files.
- A held arrow key. Beside the file tree, Vim scrolls one line by redrawing the whole window, five
  times the output of a plain scroll, and the terminal falls behind while a key is held. vimzip asks
  whether the terminal supports left/right margins, so it can scroll only the editor's columns.

Next: [part 3](/posts/etc/personal/vimzip/vimzip-log/log-3-lsp-images/), language servers and pictures.
