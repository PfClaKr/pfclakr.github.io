+++
title = "Ymemo 4: 1.0"
description = "What it takes for Ymemo to be an app other people can install: a first-run question that prevents split vaults, a vault name, notes that stay off the taskbar, home-screen widgets that go blank when locked, a fingerprint that can't derive a key, sync that waits for an unmetered network, a log a user can attach, and an order that survives two devices rearranging at once."
tags = ["rust", "flutter", "android", "sync"]
date = 2026-09-06T20:00:00
+++

Ymemo is at 1.0: installers for Windows, Debian, Fedora and Android on a releases page, and an app meant to be
installed by someone who has never heard of Syncthing or CRDTs. The parts before this one were about making the
vault correct ([part 2](/posts/etc/personal/ymemo/ymemo-2-vault-merge/)) and making it work on a phone
([part 3](/posts/etc/personal/ymemo/ymemo-3-phone-photos/)). This one is about what changes when the person in front
of it isn't the person who wrote it.

![The desktop: the list on the left, three notes on the desk](desktop.webp)

## The first question

The most dangerous moment for a vault is the first run, because a new device that creates a vault of its own can
never merge with the others ([part 2](/posts/etc/personal/ymemo/ymemo-2-vault-merge/) has the details). So the
first screen asks one question, and spends its words on what each answer leads to:

![The first-run screen: start fresh, or connect to another device](setup.webp)

"Start fresh" is for a first device: choose a password, get a recovery code, start writing. "Connect to another
device" brings an existing vault over, and the screen says plainly why pressing the other button first would be a
mistake. Explaining the consequence turns out to work better than any warning dialog.

A vault can also be given a name. It's stored in the vault itself, so every device connected to it shows the same
name in its heading, which helps when one person ends up with a work vault and a personal one.

## Notes that behave like notes

A desk with eight notes on it isn't eight applications, so notes stay out of the taskbar, and they sit among other
windows rather than always on top, since a note you have to move to read what's under it is in the way. A pin on
the title bar puts the one you're keeping in view above everything; the tray brings the rest forward. Keeping
windows off the taskbar needs Windows or X11: a native Wayland session has no way to ask for it, so there notes keep
their taskbar buttons.

The opacity set on a note lifts while it's being written in and comes back when the focus leaves it, so you never
read your own sentence through the desktop behind it.

## On the phone and its home screen

![The phone: the list of notes, and a note open in the editor](mobile.webp)

The phone has the same notes, folders and photos, and adds three home-screen widgets: a write bar that opens
straight into a new note (or into the photo picker), a sticky that keeps one note on the home screen in its own
colour, and a list of folders and recent notes. Two shortcuts sit behind a long press on the icon. All of them go
blank the moment the app locks, since a home screen that shows what the password is hiding defeats the password.

## A fingerprint can't derive a key

Unlocking with a fingerprint looks like a small convenience and is a real trade-off. Every other way into the vault
derives a key from something the user knows, but a fingerprint gives the app nothing to derive a key from: the
system only answers "yes, that's the owner". So turning it on stores a second copy of the data key in storage
encrypted by the Android Keystore, with no expiry, and the system's biometric prompt guards reading it. It can only
be turned on from inside the unlocked app, the one moment the key exists, and the setting says what it trades. If
the stored key stops opening the vault, it's dropped and the password takes over.

## Sync speed, and networks that cost money

Two devices see each other's changes after the sending device's file watcher notices the change and the receiving
one next looks. With the defaults that's about twenty seconds, and the advanced settings trade battery for speed in
both directions.

On a phone, sync holds while the network is metered and catches up as soon as it's back on an unmetered one. The
question asked of Android is "is this network unmetered?", not "is this Wi-Fi?": a metered Wi-Fi hotspot from
another phone is exactly the case to avoid. Syncthing's own crash reporting is switched off, since the whole point
is that nothing goes anywhere the user didn't pair.

### How Android decides a network is metered

Android labels each network with a "not metered" capability (`NET_CAPABILITY_NOT_METERED`), and the recommended approach is for apps
to look at this capability rather than the connection type. Mobile data is metered by default and Wi-Fi is treated as unmetered by
default, with exceptions.

- Another Android phone's hotspot: the phone sharing its connection marks its DHCP replies, so the receiving phone automatically
  treats that Wi-Fi as metered.
- The user's choice: each saved Wi-Fi network has a setting to treat it as metered, which can be switched on or off.
- Data Saver: when it is on, background data on metered networks is restricted altogether.

For background work, a common approach is a WorkManager constraint of `NetworkType.UNMETERED`, so the system runs the work itself
when the condition holds. An app that wants to watch directly registers a network callback with `ConnectivityManager` and is told
the moment the capabilities change.

## A log someone can attach

A Windows release build has no console, and on Android a process's standard error goes nowhere, so on both
platforms people actually use, every message explaining why sync didn't start would vanish. Diagnostics go to a
small rotating file next to the vault instead: a few hundred kilobytes of timestamps and error messages, written so
it never contains memo text and can be attached to a bug report without reading it first.

## An order that survives two devices

Notes keep the order you put them in: drag one between two rows to place it, onto a folder to file it. The order is
per folder, and it syncs, which is harder than it sounds. A position number doesn't survive two devices rearranging
the same folder: moving one note renumbers every note after it, so two devices write conflicting numbers for notes
neither of them touched, and one arrangement silently loses.

So the order is a fractional index: each note has a key, a string compared alphabetically, and there's always
room for another key between any two. Moving a note writes one new key for that note only. Two devices that drop
something into the same gap produce two different keys, both survive, and every device agrees on the result; when
two keys happen to be equal, the note's ID breaks the tie so they don't swap places from one device to the next.

## Shipping

The update check, still the only request to anyone's server, names the one file the machine needs (the `.deb`,
the `.rpm`, the installer or the APK) rather than pointing at a page with seven downloads. The README leads with
what the app does and shows it syncing:

![A note typed on one device appearing on the other](sync.gif)

Next: [part 5](/posts/etc/personal/ymemo/ymemo-5-markdown-order/), Markdown, fonts and a faster merge.
