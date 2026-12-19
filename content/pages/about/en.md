+++
title = "About"
description = "About YuGeon JEON, an embedded Linux engineer in Paris: background, experience and contact."
in_menu = true
+++

## Hello

Hi, I'm **YuGeon JEON** (PfClaKr), and I work at a company called BALYO. I live in Paris, and after finishing a
Master's-level programme at 42 Paris, I settled here for good.

At work I mostly look after the Linux OS that goes into autonomous forklifts. Besides building and deploying the OS,
I also handle compatibility with the actual hardware and the SDKs we use in the company. What I think about most these
days is how to keep old robot programs running as they are on today's OS, while keeping the OS itself clean.

Outside work I like digging into low-level things. At 42 I wrote a [32-bit x86 kernel in Rust](/posts/42/outer-core/unix/kfs-rust-kernel/)
and rewrote [libc functions in x86-64 assembly](/posts/42/outer-core/unix/libasm/).

While studying in Paris, I worked part-time in a Korean restaurant. Rent in Paris is high, so working was how I could
keep studying, and after staying at the same place for a long time I ended up taking on the manager role. It has
nothing to do with software, but I learned a lot there, so I kept it on my experience list.

## What this blog covers

I write up things I ran into at work and things I built on my own, hoping they help engineers who, like me, work on Linux OSes.
These are good places to start, by topic.

- Linux boot and shell tools: the [boot process](/posts/unix/boot/boot-1-firmware/) from firmware through the bootloader to the
  initramfs, plus [sed](/posts/unix/bash/sed/) and [awk, xargs, find](/posts/unix/bash/awk-xargs-find/)
- OS updates and image builds: [A/B partitions](/posts/architecture/os/ota-update/ab-partitions/),
  [OverlayFS](/posts/architecture/os/ota-update/overlayfs/), [RAUC](/posts/architecture/os/ota-update/rauc/), and
  [building OS images](/posts/architecture/os/image-build/image-1-preseed/) with preseed, Packer and GitLab CI
- Security: [getting rid of sudo](/posts/security/no-sudo/no-sudo-1-sudoers/) by splitting privileges with D-Bus and polkit, and
  the [robot cybersecurity](/posts/security/robotics/robot-sec-1-map/) series on the rules a robot faces, from the CRA to IEC 62443
- 42 Paris: the write-up for each project is on the [42 Paris page](/42/).
- Personal projects: [vimzip](/posts/etc/personal/vimzip/vimzip/), a vim setup you just unpack;
  [Ymemo](/posts/etc/personal/ymemo/ymemo-1-architecture/), a notes app that syncs without a server;
  [how this blog was built](/posts/etc/personal/this-blog/part-1-content/); and [setting_linux](/posts/etc/setting-linux/), which I
  use on every new Linux machine

## Experience

**Embedded Linux Engineer, R&D System Interface**, BALYO · Apr 2026 – present

- Built a pipeline that runs the OS build, security patches and image creation automatically. One build takes about
  40 minutes, and rolling it out to the robots with Ansible is in progress.
- Moved 20+ versions of robotics SDKs, used for over 10 years on TinyCore, Ubuntu 14–16 and Debian 11, to Debian 13.
- Designed A/B partition OTA updates with RAUC. Data is kept apart from the system, and a failed update rolls back
  safely to the previous state.

**Linux Systems Engineer Intern, R&D System Interface**, BALYO · Sep 2025 – Mar 2026

- Rebuilt the robots' OS from scratch and moved the old boot setup to UEFI.
- Replaced an OS that had been patched by hand for years with an automated build (CI/CD) that gives the same result every time.
- Got older industrial PCs running on the new OS, and gathered logs from many robots on one server for debugging.
- Debugged core robot tools at the C level.

**Restaurant Manager (part-time, alongside studies)**, Restaurant Soon (Champs-Élysées)

- Handled staff, accounting, upkeep and service in a 56-seat Korean restaurant.

## Education

**42 Paris** · 2021 – Oct 2026

RNCP level 7 (Master's) *Expert en architecture informatique*, option information systems and networks.
Every project is listed on the [42 Paris page](/42/).

## Skills

| Area           | Tools                                                  |
|----------------|--------------------------------------------------------|
| Languages      | C, Rust, x86 assembly, C++, Python, Bash               |
| Systems        | Embedded Linux, Linux kernel, UEFI, systemd, Debian    |
| Build & deploy | GitLab CI, Ansible, RAUC (A/B OTA), Docker             |
| Low-level      | Kernel development, reverse engineering, debugging     |

Languages: Korean (native), French (full professional), English (professional working).

## Contact

- GitHub: [@PfClaKr](https://github.com/PfClaKr)
- LinkedIn: [pfclakr](https://www.linkedin.com/in/pfclakr)
