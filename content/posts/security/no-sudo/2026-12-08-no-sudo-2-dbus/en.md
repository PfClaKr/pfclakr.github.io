+++
title = "Removing sudo 2: D-Bus, the bus as a privilege boundary"
description = "D-Bus as the channel through which unprivileged processes ask root services for work: the system and session buses, names, objects, interfaces and methods, how the bus identifies callers so they can't be forged, and what bus policy can and cannot decide."
tags = ["security", "linux", "dbus"]
date = 2026-12-08T20:00:00
+++

[Part 1](/posts/security/no-sudo/no-sudo-1-sudoers/) ended with the problems that come from sudo turning its caller
into root. In the opposite shape, where you ask a process that already runs as root, the requests travel over D-Bus.
This post looks at D-Bus as a privilege boundary: what it looks like, how the receiving side recognises the sender,
and how much the bus itself can block.

## Two buses

D-Bus is an IPC system. Instead of connecting to each other directly, processes all connect to a relay process, the
bus, which delivers messages to their destination.

| Bus | Belongs to | Socket |
|---|---|---|
| System bus | The whole system. System services like systemd, logind, NetworkManager | `/run/dbus/system_bus_socket` |
| Session bus | One logged-in user. Desktop programs talking to each other | `/run/user/<uid>/bus` |

The privilege boundary is on the system bus: services run as root, clients can be any user. There are two bus
implementations: the classic `dbus-daemon`, and `dbus-broker`, a smaller and faster implementation of the same
protocol. Debian 12 uses `dbus-daemon` by default.

## Names, objects, interfaces, methods

Using the logind method that `systemctl reboot` ends up calling:

| Concept | Example | Meaning |
|---|---|---|
| Well-known name | `org.freedesktop.login1` | The name a service registers. Clients use it to pick a destination |
| Unique name | `:1.42` | A name the bus gives each connection. Fixed until it disconnects, never reused |
| Object path | `/org/freedesktop/login1` | An object inside the service |
| Interface | `org.freedesktop.login1.Manager` | A group of methods, signals and properties |
| Method | `Reboot(b interactive)` | A callable function. `b` is the argument type (boolean) |

`busctl` shows all of it:

```sh
busctl list                                    # names on the bus
busctl introspect org.freedesktop.login1 /org/freedesktop/login1 \
    org.freedesktop.login1.Manager | grep -i reboot
```

In the `introspect` output, a line like `.Reboot  method  b  -  -` is that method. You can call it too:

```sh
busctl call org.freedesktop.login1 /org/freedesktop/login1 \
    org.freedesktop.login1.Manager Reboot b false
```

That is essentially what `systemctl reboot` does. Likewise, `systemctl restart hmi.service` calls the `RestartUnit`
method on `org.freedesktop.systemd1`. Run without sudo, these commands have no trouble *sending* the request over the
bus. Whether it's granted is up to the receiver.

## How the receiver knows the sender

This is the property that matters most for D-Bus as a privilege boundary: clients don't claim who they are.

1. When a client connects to the bus's Unix socket, the kernel tells the bus the peer's UID, GID and PID
   (`SO_PEERCRED`). The client can't change those values.
2. The bus gives the connection a unique name (`:1.42`) and remembers its credentials.
3. When the bus delivers a message, the bus fills in the sender field itself. If the client writes another name
   there, it gets overwritten.
4. The service asks the bus about that `sender`. `org.freedesktop.DBus.GetConnectionCredentials(":1.42")` returns the
   connection's `UnixUserID`, `ProcessID` and so on.

Compared with sudo, the difference is clear. sudo starts inside the caller's process and has to distrust its
environment item by item. A D-Bus service is already running in its own environment, and all it gets from the caller
is a typed message and an identity vouched for by the kernel.

| | sudo | D-Bus service |
|---|---|---|
| Where privileged code runs | A process the caller created | A separate process, already running |
| Inherited from the caller | Environment, fds, rlimits, terminal | Nothing. Only the message arguments |
| Caller identity | Read from its own UIDs | Passed on by the bus, from the kernel |
| Under `NoNewPrivileges` | Doesn't work | Irrelevant, it's just a message |
| Unit of permission | Executable and arguments | Methods the service defines |

## Bus policy

Before delivering a message, the bus also checks its own policy. System bus policy is XML; on Debian it lives in
`/usr/share/dbus-1/system.d/` (and `/etc/dbus-1/system.d/` for administrators). The default policy
(`/usr/share/dbus-1/system.conf`) forbids owning names and calling methods, and each service opens what it needs in
its own file.

```xml
<!-- /usr/share/dbus-1/system.d/com.example.Robot1.conf -->
<busconfig>
  <policy user="root">
    <allow own="com.example.Robot1"/>
  </policy>
  <policy group="maint">
    <allow send_destination="com.example.Robot1"/>
  </policy>
</busconfig>
```

Only root may own this name (no other process can grab it and pretend to be the service), and only the `maint` group
may send it messages. `send_interface` and `send_member` narrow it down to an interface or a method.

But that's as far as bus policy can see.

- It can't see arguments. You can't write "allow `RestartUnit("hmi.service")` but not
  `RestartUnit("ssh.service")`".
- It doesn't know the situation. Whether the caller is sitting at the local console, came in over SSH, or has an
  active desktop session isn't something policy can use.
- It can't ask a human. A decision like "allowed if you type a password" is beyond the bus.

So the policy files for systemd or logind effectively let anyone send them messages, and each service decides per
method. Instead of every service writing that decision code itself, there is one place to ask: polkit.

## Things to try

```sh
busctl status org.freedesktop.systemd1           # the process owning that name, with credentials
busctl tree org.freedesktop.systemd1             # object tree
busctl monitor org.freedesktop.login1            # messages going by (as root)
```

`busctl monitor` needing root is the same story: listening in on other people's messages is itself a privileged
operation.

### Calling a method yourself

If objects and methods still feel abstract, calling one with `busctl` is the fastest way to get a feel for them. Most reads are
allowed for an ordinary user.

```sh
busctl introspect org.freedesktop.hostname1 /org/freedesktop/hostname1      # interfaces, methods, properties
busctl call org.freedesktop.systemd1 /org/freedesktop/systemd1 \
  org.freedesktop.systemd1.Manager GetUnit s ssh.service
# o "/org/freedesktop/systemd1/unit/ssh_2eservice"
busctl get-property org.freedesktop.systemd1 /org/freedesktop/systemd1/unit/ssh_2eservice \
  org.freedesktop.systemd1.Unit ActiveState
# s "active"
```

The `s` after the method name is the type signature of the arguments: one string. The `o` that comes back means an object path,
and you can see the `.` in the unit name escaped as `_2e`. Call a method that changes state, such as `StartUnit`, the same way as an
ordinary user and you get an error like "Interactive authentication required" instead. systemd did not simply refuse: it asked
polkit and passed on the answer. How that question is decided is the subject of the next post.

Next: [part 3](/posts/security/no-sudo/no-sudo-3-polkit/), polkit.
