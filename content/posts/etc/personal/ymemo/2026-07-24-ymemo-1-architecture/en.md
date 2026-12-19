+++
title = "Ymemo 1: sticky notes without a server"
description = "What Ymemo is and how it's put together: a Rust core shared by a Slint desktop app and a Flutter phone app, one append-only encrypted log per device, a hidden Syncthing that only moves files, and pairing by QR code or a six-digit code on the local network."
tags = ["rust", "sync", "tools"]
date = 2026-07-24T20:00:00
+++

Ymemo is a sticky-note app for my own devices: notes on the desktop, the same notes on the phone, kept in
sync with each other. The constraint that shapes everything else is that there is no server. No account, no
cloud copy, no company in the middle that can read the notes or go away with them. Each device holds a
complete copy, works with the network off, and talks directly to the others.

This part is about how that's put together. [Part 2](/posts/etc/personal/ymemo/ymemo-2-vault-merge/) goes
into the encryption and how two devices' edits merge.

## Four principles

- Local-first. Every device has the whole vault on its disk. Opening a note never waits for the network.
- Peer to peer. Devices find each other and copy changes directly.
- End-to-end encryption. Anything that leaves a device is ciphertext.
- Merge, don't overwrite. Two devices that changed things at the same time end up with both changes, not
  one of them.

## The pieces

```mermaid
flowchart TB
  desk["ymemo-desktop<br>Slint, tray and sticky windows"] --> core
  ffi["ymemo-ffi<br>flutter_rust_bridge"] --> core
  phone["Flutter app<br>Android"] --> ffi
  core["ymemo-core (Rust)<br>model, SQLite cache, Automerge,<br>encryption, logs, sync control, pairing"]
  core -->|writes encrypted logs| dir["vault directory"]
  sync["Syncthing<br>bundled as ymemo-sync"] -->|copies files between devices| dir
```

Everything that matters lives in `ymemo-core`, a Rust library: the data model, the encryption, the merge, the
local database and the control of the sync daemon. The desktop app is written in Rust with Slint, a GUI toolkit
without a web view, which keeps a tray app with a dozen windows open light. The phone app is Flutter, calling
the same core through `flutter_rust_bridge`; for now it's a scaffold, and the desktop is where the notes live.

## A log per device

The vault is a directory, and its layout is the most important design decision in the project:

```text
vault/
  vault.json               salt and a key check, written once
  logs/<device-id>.ymlog   one append-only encrypted log per device
```

Each device only ever appends to its own log file. It never rewrites it and never touches another device's.
Two devices can't edit the same file, so there are no file conflicts to resolve, ever. What would have been
conflicts are differences in *content*, and those are handled by merging the changes recorded in all the logs
([part 2](/posts/etc/personal/ymemo/ymemo-2-vault-merge/)). Each record in a log is encrypted on its own,
so the file is opaque to anything that copies it.

On top of the logs, each device keeps a SQLite database with the current state of every note, rebuilt from the
merged logs. That's what the UI reads; it's a cache, never synced, and can always be thrown away and rebuilt.

## Syncthing moves the files

Finding other devices, getting through NATs, falling back to relays when two devices can't reach each other
directly: all of that is hard and already solved by Syncthing. Ymemo doesn't reimplement it; it ships it.

The Syncthing binary is bundled in the installers, renamed `ymemo-sync`, and run as a child process with its
own configuration directory. The core starts it on a free local port, reads the API key from the configuration
it generates, and drives it through its REST API: register the vault directory as a shared folder, add a peer,
list the devices it's shared with, remove one. When the app exits, the daemon goes with it. The user never sees
Syncthing's interface, or even its name in the process list.

The important property is that Syncthing doesn't need to be trusted. It carries files that are already
encrypted, and since every file only ever grows at one end, it never has to decide which version wins.

### How Syncthing finds and connects devices

A Syncthing device ID is the SHA-256 hash of a TLS certificate each device generates, written in base32, so the identity is the key
itself rather than a name. Two devices accept a connection only when each knows the other's ID, and the connection always runs the
Block Exchange Protocol (BEP) over TLS.

There are three ways to find the other side.

| Method | How it works | When it is used |
|---|---|---|
| Local discovery | Announces "this ID is here" on the local network over UDP 21027 | Same Wi-Fi or LAN |
| Global discovery | Registers its own address with public discovery servers and looks up the peer's address by ID | Different networks |
| Relays | Connects through a relay server when the two devices cannot reach each other directly | Both behind NAT |

Even through a relay, TLS is established between the two devices, so the relay cannot read anything and only passes bytes along.
Files are cut into blocks whose hashes are compared, and only changed blocks are sent, which suits logs that only grow at the end
particularly well: the earlier blocks stay the same, so only the newly appended end travels.

## Pairing

Two devices sync once each knows the other's Syncthing device ID, a 56-character string nobody wants to type.
There are two ways to exchange it:

- A QR code: the device shows `YMEMO1:` followed by its device ID, as a QR code or as text to paste.
- A six-digit code on the local network: each device shows a code that changes every minute. Typing the
  other device's code broadcasts a request over UDP on the local network; the device whose code it is answers,
  and both learn each other's ID.

Six digits is very little entropy, so the code isn't sent as is: it's run through Argon2 to derive a key that
encrypts the exchange, and being able to decrypt it proves the sender knows the code. Guessing is bounded by
Argon2's cost, a rate limit per attempt, the one-minute lifetime, and a new code right after a successful pair.
The exchange only hands over device IDs; Syncthing does the rest.

## On the desktop

The desktop app lives in the tray. Each note is its own frameless window that saves as you type, folds to its
title bar on a double-click, and snaps to the screen edges and to other notes while being dragged. Each note has
its own colour and opacity, notes can be filed into nested folders by drag and drop in the list, and a panel
lists the devices the vault is shared with. Every fifteen seconds, the app merges whatever new records Syncthing
has brought in.

Two platform details are worth knowing. On Windows, the app uses Slint's software renderer, because the default
OpenGL renderer fails on machines without proper GPU drivers, such as virtual machines and remote desktops. On
Linux under Wayland, it runs through XWayland, because snapping needs to know and set window positions, which
Wayland doesn't allow.

The installers (a `.deb`, an `.rpm` built in a Fedora container, and a Windows installer that also adds the
firewall rule Syncthing needs) are built by CI on every version tag.

Next: [part 2](/posts/etc/personal/ymemo/ymemo-2-vault-merge/), the vault and the merge.
