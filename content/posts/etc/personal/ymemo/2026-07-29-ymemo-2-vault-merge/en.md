+++
title = "Ymemo 2: the vault and the merge"
description = "How Ymemo encrypts without sending keys anywhere (Argon2id, XChaCha20-Poly1305, a salt in vault.json), why last-write-wins gave way to an Automerge CRDT, what happens when two devices create two vaults at once, and why one unreadable log must not stop the others from merging."
tags = ["rust", "sync", "security", "crdt"]
date = 2026-07-29T20:00:00
+++

[Part 1](/posts/etc/personal/ymemo/ymemo-1-architecture/) described the layout: one append-only encrypted log
per device in a shared directory, carried between devices by Syncthing. This part opens the logs: how they're
encrypted, how a new device gets the key without anyone sending it, and how the records of several devices
become one set of notes.

## One key, derived, never sent

All devices of a vault share one symmetric key. It's never transmitted; each device derives it:

```mermaid
flowchart LR
  pw["master password"] --> argon["Argon2id"]
  salt["salt<br>in vault.json"] --> argon
  argon --> key["32-byte key"]
  key --> aead["XChaCha20-Poly1305<br>one random nonce per record"]
```

The salt is random, 16 bytes, created with the vault and stored in `vault.json`, which is not secret. A new
device that receives the vault directory through Syncthing has the salt; the user types the same master
password; Argon2id produces the same key. No QR code with a key in it, no key escrow, nothing to intercept.

Each log record is encrypted with XChaCha20-Poly1305 under a fresh random 24-byte nonce. The long nonce is the
reason for choosing XChaCha over plain ChaCha20: random nonces of that size don't collide in practice, so there's
no counter to keep consistent across devices. Poly1305 authenticates each record, so a record encrypted with
another key, or flipped by a bit, fails to decrypt rather than producing garbage. On disk a log is just records
one after another:

```text
[u32 LE length][nonce (24 B) || ciphertext + tag] [u32 LE length][...] ...
```

`vault.json` also holds `key_check`: a fixed string encrypted with the key. Unlocking decrypts it first, so a
wrong password fails at once with a clear message instead of somewhere in the middle of a merge. It also means
that whoever holds a copy of the vault can test passwords offline as fast as Argon2id allows. That's the price
of not having a server to rate-limit guesses, and the reason the master password has to be a real one.

### The three costs of Argon2id

Argon2id is a key derivation function made slow and memory-hungry on purpose, and three values set how much.

- Memory (m): how much memory must be filled during the computation. GPUs and dedicated hardware have many cores but little memory
  per core, so this value does the most to hold back an attacker's parallel guessing.
- Iterations (t): how many passes over that memory. It is the knob for adding time when memory cannot grow any further.
- Parallelism (p): the number of lanes used at once. It shortens the legitimate user's computation, but does the same for an
  attacker.

RFC 9106 recommends t=1, p=4, m=2 GiB where plenty of memory is available, and t=3, p=4, m=64 MiB otherwise, while OWASP gives
combinations such as m=19 MiB, t=2, p=1 as a floor for places like web services that handle many requests at once. For an app where
a phone and a desktop open the same vault, the usual choice is values that unlock in about a second on the weakest device, and the
chosen values are stored with the vault, like the salt, so that raising them later still lets old vaults open.

## Why a CRDT, not last-write-wins

The obvious merge is to replay every record in timestamp order and let the last write win. It's simple, and it
loses data in exactly the case a multi-device app exists for: change a note's colour on the desktop and its title
on the phone while they're apart, and one of the two changes disappears when they meet.

So the records are [Automerge](https://automerge.org/) changes, and the vault is an Automerge document:

```text
ROOT
  memos:  Map<memo_id, { title, body, color, opacity, group_id, created_at, updated_at }>
  groups: Map<group_id, { name, parent_id }>
```

Each device is an Automerge actor whose ID is its device ID, so the changes in a device's log are exactly that
device's changes. Opening the vault reads every log, applies all the changes to one document, and Automerge
takes care of the order: changes can arrive in any sequence and the result is the same on every device. Edits to
different fields of the same note both survive. Two devices changing the *same* field converge on one value,
chosen deterministically, so every device agrees on which.

The merged document is then written into the local SQLite cache that the UI reads. That cache is the only place
the notes exist in plain text, and it never leaves the device.

## Folders that can't loop

Folders nest through a `parent_id`. Merging makes one case possible that a single device would never produce:
on one device folder A is moved into B, while on another B is moved into A. After the merge each is the other's
parent. The tree is therefore built defensively: any folder whose ancestry loops, or whose parent was deleted on
another device, is lifted to the top level instead of disappearing or sending the UI into an endless recursion.
Deleting a folder doesn't delete what's in it either; its contents move up a level.

## Two devices, two vaults

The design has one sharp edge, and it's at the very start. A new device is supposed to receive `vault.json`
from an existing one, then derive the key from its salt. If the user types a password before that file has
arrived, the device has no salt to use, creates a vault of its own with a new salt, and derives a different key.
From then on, the two devices write logs the other can't decrypt, and Syncthing, seeing two different
`vault.json` files, keeps one and renames the other as a conflict copy.

Two things prevent and repair it:

- The first screen asks. When no `vault.json` exists yet, the lock screen offers two explicit choices:
  create a new vault, or connect to an existing device. Choosing to connect doesn't allow creating anything until
  the vault arrives.
- Opening a vault heals a divergent log. If this device's own log doesn't decrypt with the key derived from
  the surviving `vault.json`, the vault looks for the salt in Syncthing's conflict copies, derives the old key
  from the same password, and re-encrypts the device's log with the right key. Devices that already diverged
  come back together the next time they're unlocked.

## One bad log doesn't stop the rest

A log can fail to read for ordinary reasons: Syncthing is halfway through copying it, or it comes from a device
that diverged as above. If that one file could fail the whole merge, a single bad log would stop every other
device's changes from appearing, and on a Windows build without a console nothing would say why. So each log is
read on its own: one that fails is skipped with a warning, and the others merge as usual. The next merge, a few
seconds later, picks it up once it's complete.

Next: [part 3](/posts/etc/personal/ymemo/ymemo-3-phone-photos/), the phone and photos.
