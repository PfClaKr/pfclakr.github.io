+++
title = "42 Paris"
description = "The projects I completed at École 42 Paris, grouped by theme: from libft in C to a Rust kernel, BGP-EVPN labs and Kubernetes, each linked to its code and a write-up."
in_menu = true
+++

[École 42](https://42.fr) has no teachers and no lectures. Students learn by building projects, and every project is graded by
other students in face-to-face peer evaluations. There are no tuition fees; instead, admission goes through the Piscine, four weeks
of daily exercises, and once in, everyone follows the same common core before moving on to the outer core, where specialisations
begin.

These are the projects I completed at 42 Paris (login `ychun`), grouped by theme. Each name links to its repository, and the full
index lives in [PfClaKr/Ecole42Paris](https://github.com/PfClaKr/Ecole42Paris).

<p class="stats-42"><a href="https://42cv.dev/ychun" rel="noopener"><img src="https://42cv.dev/api/badge/cmp1jhhsl00020jt1xrx8atv5/stats?cursusId=21&amp;coalitionId=48" alt="ychun's 42 stats" loading="lazy" decoding="async"></a></p>

## C foundations

Working with memory and strings directly, without the standard library. The `libft` built here gets reused in every C project that follows.

| Project | What it is | Stack |
|---|---|---|
| [libft](https://github.com/PfClaKr/Ecole42Paris_libft) | My own C standard library (strings, memory, linked lists), reused in later projects · [write-up](/posts/42/common-core/libft/) | C |
| [ft_printf](https://github.com/PfClaKr/Ecole42Paris_ftprintf) | `printf` re-implemented with variadic arguments · [write-up](/posts/42/common-core/ft-printf/) | C |
| [get_next_line](https://github.com/PfClaKr/Ecole42Paris_GNL) | Reads a file descriptor line by line with a static buffer; the bonus handles several fds at once · [write-up](/posts/42/common-core/get-next-line/) | C |
| [push_swap](https://github.com/PfClaKr/Ecole42Paris_PushSwap) | Sorts integers on two stacks with a minimal number of operations, using pivot-based partitioning between the stacks plus a `checker` · [write-up](/posts/42/common-core/push-swap/) | C |
| [so_long](https://github.com/PfClaKr/Ecole42Paris_Solong) | A small 2D game rendered with MiniLibX · [write-up](/posts/42/common-core/so-long/) | C, MiniLibX |

## Unix processes & concurrency

Projects that run straight into how the operating system handles processes: signals, `fork` and pipes, threads and mutexes.

| Project | What it is | Stack |
|---|---|---|
| [minitalk](https://github.com/PfClaKr/Ecole42Paris_Minitalk) | Client/server that sends text bit by bit using only `SIGUSR1`/`SIGUSR2` · [write-up](/posts/42/common-core/minitalk/) | C, signals |
| [minishell](https://github.com/PfClaKr/Ecole42Paris_MiniShell) | A bash-like shell: parsing, pipes, redirections, heredoc, environment and builtins (team of two) · [write-up](/posts/42/common-core/minishell/) | C |
| [Philosophers](https://github.com/PfClaKr/Ecole42Paris_Philosophers) | The dining philosophers problem with threads and mutexes · [write-up](/posts/42/common-core/philosophers/) | C, pthreads |

## Graphics

A ray tracer built from scratch, from vector maths to lighting, with nothing to lean on but MiniLibX for the window.

| Project | What it is | Stack |
|---|---|---|
| [miniRT](https://github.com/PfClaKr/Ecole42Paris_miniRT) | A ray tracer: spheres, planes, cylinders and cones, Phong lighting and shadows; the bonus adds checkerboard, bump and image textures · [write-up](/posts/42/common-core/minirt/) | C, MiniLibX |

## C++

Classes, inheritance, templates and the STL in C++98, step by step, ending with a working HTTP server built on them.

| Project | What it is | Stack |
|---|---|---|
| [CPP Modules 00–09](https://github.com/PfClaKr/Ecole42Paris_CppModule) | From classes and polymorphism to templates and STL containers, ending with a Bitcoin exchange, an RPN calculator and Ford-Johnson merge-insert sort · [write-up](/posts/42/common-core/cpp-modules/) | C++98 |
| [webserv](https://github.com/PfClaKr/Ecole42Paris_Webserv) | An HTTP/1.1 server with an nginx-style config, non-blocking I/O, static files, uploads and CGI (team project) · [write-up](/posts/42/common-core/webserv/) | C++98 |

## Low level & kernel

From assembly and calling conventions down to Linux kernel modules and a kernel that boots from nothing.

| Project | What it is | Stack |
|---|---|---|
| [libasm](https://github.com/PfClaKr/libasm-x86_64) | `strlen`, `strcpy`, `strcmp`, `strdup`, `read` and `write` in x86-64 assembly, following the System V ABI · [write-up](/posts/42/outer-core/unix/libasm/) | NASM |
| [little-penguin-1](https://github.com/PfClaKr/Ecole42Paris_LittlePenguin) | Linux kernel assignments: building a custom kernel, modules, USB hot-plug, misc devices, debugfs and procfs · [write-up](/posts/42/outer-core/unix/little-penguin/) | C, Linux |
| [KFS 1–4](https://github.com/PfClaKr/KFS) | A kernel from scratch: boot, GDT/IDT, interrupts, paging, a heap allocator and a shell (team of two) · [write-up](/posts/42/outer-core/unix/kfs-rust-kernel/) | Rust |

## Security

Looking inside vulnerable binaries and a backdoor in isolated virtual machines, to understand how they work and how to defend against them.

| Project | What it is | Stack |
|---|---|---|
| [RainFall](https://github.com/PfClaKr/Ecole42Paris_Rainfall) | 14 binary-exploitation levels: reverse engineering, stack and heap overflows, format strings · [write-up](/posts/42/outer-core/security/rainfall/) | GDB, Python |
| [OverRide](https://github.com/PfClaKr/Ecole42Paris_Override) | 10 more exploitation levels, the follow-up to RainFall · [write-up](/posts/42/outer-core/security/override/) | GDB, Python |
| [ft_shield](https://github.com/PfClaKr/Ecole42Paris_ft_shield) | An educational trojan for a sandboxed VM, to understand how persistence and backdoors work and how to spot them · [write-up](/posts/42/outer-core/security/ft-shield/) | C, systemd |

## Networking

From building packets by hand to the overlay networks used in data centres.

| Project | What it is | Stack |
|---|---|---|
| [ft_ping](https://github.com/PfClaKr/Ecole42Paris_ft_ping) | `ping` re-implemented with raw ICMP sockets: checksum, TTL, timeouts and RTT statistics · [write-up](/posts/42/outer-core/system-administration/ft-ping-raw-sockets/) | C |
| [BADASS](https://github.com/PfClaKr/Ecole42Paris_BADASS) | GNS3 labs with FRRouting: static and multicast VXLAN, then a BGP-EVPN spine-leaf fabric with a route reflector · [write-up](/posts/42/outer-core/system-administration/badass-bgp-evpn-vxlan/) | GNS3, FRR, Docker |

## DevOps & web

Running services with containers, Kubernetes and GitOps, plus a real-time web app built as a team.

| Project | What it is | Stack |
|---|---|---|
| [Inception](https://github.com/PfClaKr/Ecole42Paris_Inception) | nginx (TLS), WordPress/PHP-FPM and MariaDB, each in its own hand-written container · [write-up](/posts/42/common-core/inception/) | Docker Compose |
| [Inception-of-Things](https://github.com/PfClaKr/Ecole42Paris_Inception_of_Things) | A K3s cluster on Vagrant, Ingress routing by host, then GitOps with Argo CD on K3d (team of two) · [write-up](/posts/42/outer-core/system-administration/inception-of-things/) | Vagrant, K3s, Argo CD |
| [ft_transcendence](https://github.com/sleepychloe/ft_transcendance) | A real-time multiplayer Pong web app with 42 OAuth, a 3D mode, tournaments and ELK logging (team of three, 125/100) · [write-up](/posts/42/common-core/ft-transcendence/) | Django, Channels, PostgreSQL, Three.js |
