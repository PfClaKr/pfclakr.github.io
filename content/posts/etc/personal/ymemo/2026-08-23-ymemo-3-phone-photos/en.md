+++
title = "Ymemo 3: the phone, photos and a way back"
description = "Ymemo on Android: the Rust core through flutter_rust_bridge, Syncthing shipped as a fake .so, photos as convergent-encrypted blobs, a wrapped data key that makes password changes instant and recovery codes possible, history read straight out of the logs, and linking two devices with one scan and an approval."
tags = ["rust", "flutter", "android", "sync", "security"]
date = 2026-08-23T20:00:00
+++

[Part 1](/posts/etc/personal/ymemo/ymemo-1-architecture/) and [part 2](/posts/etc/personal/ymemo/ymemo-2-vault-merge/)
built a vault that merges correctly between desktops. A sticky-note app that doesn't follow you onto your phone
is half an app, though, and notes are also pictures, and passwords get forgotten. This part covers those three.

## The same core on Android

The phone app is Flutter, and everything below the screens is the same Rust core as on the desktop.
`ymemo-ffi` exposes the vault through `flutter_rust_bridge`, which generates the Dart side; the generated
bindings are committed, so building the app doesn't require the code generator. The Android NDK version is
pinned so Gradle and `cargo-ndk` build with the same one, and the UI strings come from the same catalog as the
desktop's, so a translation is written once for both apps.

## Syncthing on a phone

On the desktop, Syncthing is a binary next to the app. Android makes that harder: an app may only execute files
from its native library directory, the place where the installer unpacks `.so` libraries. So Syncthing, built for
the phone's architecture, ships as `jniLibs/<abi>/libsyncthing.so`. It's an executable, not a library; the name is
what gets it unpacked into the one directory Android lets an app run things from, and the build is told not to
compress it inside the APK.

The daemon runs only while the app is in the foreground. Android freezes background processes anyway, and
keeping it alive would mean a foreground service with a permanent notification for a notes app. Opening the app
starts Syncthing, catches up with the other devices, and closing it stops it. Pairing works as on the desktop:
the camera scans the other device's QR code, or the six-digit code finds it on the same Wi-Fi.

Two Android-specific leaks are closed too. The plaintext SQLite cache is excluded from Android's backups, which
would otherwise copy it to a cloud account. And while background locking is on, the app hides its content from the
app switcher, so a locked vault doesn't show its notes in the thumbnail.

## Photos

A photo attached to a note lives as a blob next to the logs:

```text
vault/
  blobs/<sha256 of the plaintext>.ymblob
```

Three properties make that work with the rest of the design:

- Blobs are immutable, because their name is the hash of their content. Like the logs, they can't conflict,
  and the same photo attached on two devices becomes one file.
- Encryption is convergent: the nonce is derived from the plaintext's hash instead of drawn at random. The
  same photo therefore encrypts to the same bytes on every device. With a random nonce, two devices adding the same
  photo would write two different files under one name, and Syncthing would turn that into conflict copies.
  Different photos hash differently, so nonces are never reused. The cost is that someone holding the vault can see
  that two blobs are the same photo, without being able to see the photo.
- Nothing is ever deleted. Removing a photo from a note leaves its blob on disk. In an append-only system a
  device can't know whether another device's note still refers to it, and a wrong delete would make a photo vanish
  elsewhere. Disk space is the price of never losing a picture.

On the desktop a photo shows on the sticky and can be resized; on the phone it comes from the gallery or the camera.

## A data key behind the password

If the master password derived the key that encrypts everything, changing the password would be expensive (every
log re-encrypted, on every device) and a forgotten password would be final. So the vault has a random 32-byte
data key that encrypts the logs and blobs, and the password only wraps it:

```mermaid
flowchart TB
  pw["master password"] -->|Argon2id| pk["password key"]
  rc["recovery code"] -->|Argon2id| rk["recovery key"]
  pk -->|wraps| dk["data key<br>32 random bytes"]
  rk -->|wraps| dk
  dk -->|encrypts| logs["logs and blobs"]
```

Changing the password rewrites one wrapper in `vault.json`: instant, whatever the size of the vault, and nothing
else on any device changes. A recovery code wraps the same data key a second time. It's shown exactly once,
right after the vault is created: eight groups of four characters from an alphabet without the pairs people
confuse when copying by hand (`I`/`1`, `O`/`0`), which is 160 bits of entropy. With it, a forgotten password
becomes a new password instead of a lost vault. It's also a second key to the vault, so it deserves the same care
as the password; only its wrapper is stored, so a lost code is gone for good.

Vaults created before the wrapping still open (an empty wrapper means "the data key is the password key") and are
rewritten into the new format the first time their password changes.

### Where the same structure shows up

Encrypting data with a random key and wrapping that key with another one is usually called envelope encryption, and it is used in
more places than one might think.

- LUKS disk encryption: the disk is encrypted with a single master key, and each passphrase or key file sits in a key slot as a
  wrapped copy of that master key. LUKS2 allows up to 32 slots, so changing a passphrase or adding a recovery key never re-encrypts
  the whole disk.
- Password managers: a key derived from the master password wrapping the vault's symmetric key is the usual design.
- Cloud KMS: the service hands out a data key, the data is encrypted with it, and only the data key wrapped by the KMS key is stored
  next to the data.

The shared advantage is the one seen above: changing the outer key costs little, whatever the size of the data. The shared
limitation is the same too: if the data key itself leaks, rewrapping does not help, and the data has to be re-encrypted under a new
key.

## History, already in the logs

Every edit is an Automerge change that records which device made it and when, no device rewrites another's log,
and nothing is deleted. The history of every note is therefore already in the vault. Opening a note's history
replays the changes into a fresh document one at a time and reads the note back after each; changes that don't
touch it produce no version. Any version can be put back, which simply writes it again as a new change.

Syncthing has file versioning of its own, and it isn't the history: the copy it keeps of an append-only log is a
prefix of the same log. It's still turned on, for another job: if a crash or a full disk truncates a device's own
log, that truncation syncs everywhere, and Syncthing's kept copy is the way back. It's a backup, not a history.

## Linking with one scan

Syncthing pairs two devices only when each has added the other. Asking the user to scan both ways invites a pair
done halfway, which looks connected and syncs nothing. Syncthing already knows about the missing half: when a device it has never heard of calls, it refuses the
connection and records the caller as pending. Ymemo turns that into a request on the other device. Scanning one
code registers this side and starts calling; the other device shows "a device wants to connect", and allowing it
completes the pair.

A pairing code isn't a secret (it's displayed on a screen), so anyone who copies one could make a request appear.
Both screens therefore show an eight-character code computed from the sorted pair of device IDs, and the person
approving checks that they match, the same numeric comparison Bluetooth pairing uses. A copied code can't make the
same characters appear on the device being impersonated. The six-digit LAN path doesn't need this: its code is a
rotating shared secret, and it already completes both halves.

## The rest

- Locking: lock now, lock after a period idle, or stay unlocked for a set number of days.
- One instance per user, and `ymemo --quit` to close it; installers close a running app before replacing it,
  and uninstalling removes the device's local data.
- An update check, the only request Ymemo makes to anyone's server: about once a day, a plain request to
  GitHub's API for the latest release, carrying no identifier. It only tells the user; nothing is downloaded or
  installed, and it can be switched off.

Next: [part 4](/posts/etc/personal/ymemo/ymemo-4-release/), the road to 1.0.
