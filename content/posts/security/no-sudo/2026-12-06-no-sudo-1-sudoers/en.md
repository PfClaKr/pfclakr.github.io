+++
title = "Removing sudo 1: what sudoers does, and where it stops"
description = "First part of a series on taking sudo off a Linux robot: what sudo actually does as a setuid binary, what a sudoers rule allows and what it cannot prevent, the security record of a root program running inside its caller's environment, and why it cannot work at all from a service under NoNewPrivileges."
tags = ["security", "linux", "sudo"]
date = 2026-12-06T20:00:00
+++

In [robot cybersecurity part 9](/posts/security/robotics/robot-sec-9-anssi-hardening/) the HMI service went into a
systemd sandbox. The robot still has a few things that must be done as root, though: restarting the HMI, rebooting,
collecting logs, installing an update bundle. Until now the answer was to give the technician account `sudo`.

This series is about taking `sudo` out of the image. It comes in five parts.

1. What sudo and sudoers do, and why we want them gone (this post)
2. [D-Bus](/posts/security/no-sudo/no-sudo-2-dbus/): the channel for *asking* a privileged process
3. [polkit](/posts/security/no-sudo/no-sudo-3-polkit/): where the answer to that request is decided
4. [Two ways](/posts/security/no-sudo/no-sudo-4-two-ways/): rules on the polkit actions that ship with the system, or a root daemon of your own
5. [The choice](/posts/security/no-sudo/no-sudo-5-choice/): what we picked and what it looks like

## What sudo does

`sudo` is a setuid-root executable.

```text
$ ls -l /usr/bin/sudo
-rwsr-xr-x 1 root root ... /usr/bin/sudo
```

Because of the `s` in the mode, whoever runs it, the program starts with effective UID 0. From there it roughly:

1. Reads and parses `/etc/sudoers` (and whatever it includes, usually `/etc/sudoers.d/`).
2. Matches the calling user, the host, and the command with its arguments against the rules.
3. If the rule says so, checks the user's password through PAM.
4. Logs the invocation to syslog (the journal).
5. Cleans the environment, switches UID, GID and supplementary groups to the target user (usually root), and
   `exec`s the command.

In other words, the privileged code starts inside a process the caller created. That is the root of most of
the problems below.

## A sudoers rule

One rule looks like this:

```text
who     host = (as whom) tags:      command
%maint  ALL  = (root)    NOPASSWD:  /usr/bin/systemctl restart hmi.service
```

| Field | Meaning |
|---|---|
| `%maint` | A user, or a group when it starts with `%` |
| `ALL` | Host. Meant for sharing one file across many machines; on a robot it's always `ALL` |
| `(root)` | Which user to run as |
| `NOPASSWD:` etc. | Tags: skip the password, `NOEXEC`, `SETENV`… |
| command | Absolute path of the executable and, optionally, its arguments |

The robot's rules started short: restart the HMI, `reboot`, a log collection script, `rauc install`. The trouble is
that a short rule doesn't mean a small permission.

## Editing sudoers safely

Before the limits, here are the basics worth knowing if you keep using sudo. A single syntax error in sudoers makes sudo refuse to
run at all, so a bad edit on a remote device can lock you out of administrator access in one go.

- Edit with `visudo`: it checks the syntax before saving, and `visudo -c -f /etc/sudoers.d/maint` checks a single file. If an
  image build script generates sudoers files, putting that check in the build is the safe choice.
- File names in `/etc/sudoers.d`: files whose name contains a `.` or ends in `~` are silently ignored. Creating `maint.conf` and
  then wondering why the rule does nothing is a classic.
- Checking your own rights: `sudo -l` lists what the current user may run. It is the first command to run after changing a rule.
- Defaults that go with it: `secure_path` pins the `PATH` of commands run through sudo, `use_pty` runs the command on its own
  pseudo-terminal so that leftover background processes cannot inject into the user's terminal, and `logfile` records sudo use in
  a separate file.

Even with all that in place, some problems remain, and those are the four limits below.

## Limit 1: rules allow executables and arguments, not tasks

All sudoers can see is a path and an argument string. It has no idea what that program can do as root.

- Wildcards in arguments. The sudoers manual has the example: `/bin/cat /var/log/messages*` also matches
  `cat /var/log/messages /etc/shadow`, because `*` matches anything, spaces included.
- Programs that can escape to a shell. `less`, `vi`, `find`, `tar`, `awk` and many others can run other commands
  or write any file. [GTFOBins](https://gtfobins.github.io/) lists these escapes program by program. Giving someone
  `sudo less` "just to read logs" gives them a root shell.
- No arguments means all of them. A rule like `/usr/bin/systemctl` without arguments allows every argument.

The `NOEXEC` tag stops the allowed program from running other programs, but not from doing things as root itself (an
editor saving any file it likes). That's why ANSSI's guide has several recommendations just for sudo: spell out the
arguments, don't use negation (`!`), edit files through `sudoedit`. sudo can be used strictly, but all the strictness
is on whoever writes the rules.

## Limit 2: a root program inside the caller's environment

From the moment it runs, a setuid program receives a lot of input chosen by the attacker: arguments, environment
variables, open file descriptors, resource limits, signals, the terminal, the current directory. sudo has to distrust
all of it while parsing a complex configuration file as root. So sudo's security record is mostly about sudo itself,
not about badly written rules.

| CVE | What |
|---|---|
| CVE-2019-14287 | With a rule that excludes root, like `(ALL, !root)`, `sudo -u#-1` ran as UID 0 |
| CVE-2021-3156 (Baron Samedit) | Heap overflow in argument handling. Users *not* in sudoers could get root |
| CVE-2023-22809 | `sudoedit` accepted extra file names hidden in `EDITOR` and similar variables, allowing edits to files the rule didn't allow |

The second one matters most. However narrow the sudoers file, having sudo installed at all was attack surface
open to every local user on the robot. With sudo not in the image, that whole class of bugs stops being the robot's
problem.

## Limit 3: unusable from a sandboxed service

In part 9 the HMI service got `NoNewPrivileges=yes`. A process with that flag, and all its children, can never gain
privileges through `exec`. The kernel ignores the setuid bit, so if the HMI runs `sudo reboot`, sudo doesn't become
root and fails.

That's not a bug, it's the point: the flag is there so that an attacker who takes over the HMI can't climb through a
setuid program. But it means the "Reboot" button on the HMI screen can't be built on sudo. Service hardening and sudo
don't go together, and privileged work has to take another path.

## Limit 4: the rules live in `/etc`

sudo starts from `/etc/sudoers` and reads only what that file includes. Vendor rules in `/etc/sudoers.d/` fall into
the trap from [part 9's section on `/usr`](/posts/security/robotics/robot-sec-9-anssi-hardening/): `/etc` is a
writable overlay, so a rule edited once in the field hides every later version the updates ship. Rules that hand out
privileges are exactly the files that should only change through an update.

## A different shape: asking

All four limits come from one thing: sudo is a tool that turns the caller into root. Flip it around. A process
running as root is already there, and the unprivileged caller just asks it: "please restart the HMI". The process
that receives the request checks who's asking, decides whether that's allowed, and does the work in its own
environment.

- The privileged code doesn't inherit the caller's environment variables or file descriptors.
- What gets allowed is a "task" defined by the receiving side, not an executable and its arguments.
- The request is just a message on a socket, so `NoNewPrivileges` doesn't come into it.

On Linux the channel for those requests is D-Bus, and the place that answers "may this caller do this?" is polkit.
It's already what happens when you run `systemctl` as a non-root user.

Next: [part 2](/posts/security/no-sudo/no-sudo-2-dbus/), D-Bus.
