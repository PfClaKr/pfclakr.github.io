+++
title = "Ymemo 6: logs that survive a power cut, photos in the writing, and a design pass"
description = "What a crash or a power cut leaves at the end of an append-only log, and how Ymemo keeps every record that can still be read; small files written atomically; a REST call that can't freeze the app; photos placed between lines of a note; and a design pass: Pretendard, a new icon, dark mode, export, sharing and search snippets."
tags = ["rust", "sync", "design"]
date = 2026-10-01T20:00:00
+++

An append-only log is a simple file format, and a simple format is easy to damage in exactly one place: the end.
This part starts there, with what crashes and power cuts actually leave behind, and then turns to the other half of
these weeks, which is how Ymemo looks and feels.

## What a power cut leaves behind

Each record in a log is a length followed by that many bytes of ciphertext
([part 2](/posts/etc/personal/ymemo/ymemo-2-vault-merge/)). Three things can go wrong with that, and each needs a
different answer.

A torn tail. The app is killed in the middle of writing a record, and the file ends partway through it. On this
device's own log, the half record is cut off the next time the vault opens: it was never written, so nothing is lost
by removing it, and the next append starts on a clean boundary. On another device's log, the same thing is usually
Syncthing in the middle of delivering the file, and that log isn't ours to change, so reading just stops at the last
whole record and picks up the rest next time.

A run of zeros. A power cut can leave a file whose size has grown but whose data was never written, and the file
system hands back zeros. Zeros read as a length of 0, which looks like a perfectly framed empty record, and when it
fails to decrypt it could take every note in the log down with it. So a record shorter than the
smallest thing `append` can write (a nonce and an authentication tag around an empty plaintext) isn't treated as a
record at all.

A damaged record in the middle. When a record's framing looks sound but it won't decrypt, the reader doesn't give
up on the log. It looks for the next place a record really begins and only trusts one that decrypts: the
authentication tag makes a false start practically impossible, and a garbled length is never followed blindly.

```text
[len][record] [len][record] [0000000000000] [len][record] [len][rec…
   opens         opens        skipped:          opens       torn tail:
                               too short                     cut on our own log
```

One distinction keeps this safe. If *no* record in a log decrypts, that's not damage; it's a different key (the
split vault of part 2), and the caller has to hear about it as an error rather than see an empty log. And when the
vault checks whether a log belongs to a key, for healing a split vault, it uses a strict reading where any record
that fails counts as failure, so a log that half opens under the new key is re-encrypted rather than having its older
records skipped for good.

## Small files, written whole

`vault.json`, the settings and the session file are small and rewritten in place. A plain write truncates the file
first and writes the new contents second, so a crash in between leaves an empty or half-written file that the next
start can't read. These files are written to a temporary file next to the target and renamed over it, so a crash
leaves either the old contents or the new ones, never something in between.

### Is renaming enough?

Writing to a temporary file and renaming it holds up against crashes, but surviving a power cut also means caring about the order in
which things actually reach the disk. The operating system gathers writes in its cache and flushes them later, so if the rename
reaches the disk first and the power goes before the content does, an empty file can be left under the new name. The usual order on
POSIX systems is:

1. Write the temporary file and `fsync` it, so its content reaches the disk first.
2. `rename` it over the target name. Within one file system, this step is atomic.
3. `fsync` the directory holding the file, so the rename itself is on disk too.

ext4 sometimes notices the rename-over pattern and flushes the data first, but that is not guaranteed behaviour, and other file
systems do not even do that. Windows has no notion of `fsync` on a directory; instead, an API that replaces the target with a flag
asking for the write to go straight through plays the same role.

## A daemon that stops answering

Some calls to Syncthing's REST API run on the desktop's UI thread, such as applying the list of removed devices during
a merge. The HTTP client's default has no timeout at all, so a daemon that stopped answering would freeze the whole app
for as long as it stayed stuck. Every call has a ten-second limit: generous for a daemon on localhost, short enough
that a stuck one is a hiccup rather than a hang.

Panics are written to the diagnostic log too, with one precaution: the standard library quotes the string it was
working on in some panic messages, which could be a note's text, so quoted spans survive only when they look like
code and anything outside ASCII becomes `?`.

## Photos in the writing

A photo can lie on a note, take a band under the writing, or stand *in* the writing, between two paragraphs, moving
with them. The obstacle is that a note is one text box, and a text box can't have a hole in
it. It can have empty lines, though, and those move with the writing exactly like anything typed. So placing a photo
in the writing inserts blank lines in the body, and the photo is drawn over them, anchored to the line it comes after.
Write another paragraph above it and the picture is still after the same words. The gap belongs to the user: delete
the blank lines and the photo simply lies over the words again.

A picture dragged from a file manager onto a note becomes part of it the same way.

## A design pass

The rest of these weeks went into how the app looks, on both platforms at once:

- Pretendard on the desktop and the phone, so Korean and Latin text share one well-drawn face instead of whatever
  fallback each system picks.
- A new icon, two sticky notes in gold and blue, drawn once from one set of coordinates and used by the tray, the
  windows, the installers and the launcher.
- Dark mode, following the system, with notes kept on their own paper colour rather than inverted.
- Gold for main actions, switches for on/off settings, main buttons on the right everywhere, and a first-run
  screen that welcomes instead of interrogates.
- The list shows a preview of each note and its time, and search shows the part of a note that matched, starting
  on a word and leaving out code fences.
- The desk says whether sync is reaching anyone, or that it's switched off; a new password needs eight characters;
  a note can be deleted from itself.

## Taking notes out, and in

Settings can export every note as a zip of Markdown files, in their folders, with their photos, readable without
Ymemo. On the phone, text or a picture shared from another app becomes a new note, and a note can be shared out the
same way.

## Under the floor

The core is split by concern (the vault and the sync daemon each into modules of their own), the desktop is wired one
small function at a time instead of in two giant ones, and the phone's screens live in their own files. Unused FFI
calls, helpers, strings and resources are gone. None of it is visible, and all of it makes the next change smaller.

Next: [part 7](/posts/etc/personal/ymemo/ymemo-7-settings-dpi/), settings as pages and screens that change scale.
