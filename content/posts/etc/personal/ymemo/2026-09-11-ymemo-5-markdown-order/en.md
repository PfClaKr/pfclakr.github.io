+++
title = "Ymemo 5: Markdown in fences, broken Hangul and a body that merges"
description = "Markdown only where a fence marks it off, the 27 Korean syllables Slint 1.17 can't draw, why a memo's body is an Automerge Text and its title isn't, a device removal that holds because the vault carries it, and a history that reads like git log instead of replaying the whole vault."
tags = ["rust", "sync", "crdt", "performance"]
date = 2026-09-11T20:00:00
+++

After [1.0](/posts/etc/personal/ymemo/ymemo-4-release/), the work is in the details that only show up once notes
are used every day: what happens to an asterisk, why one Korean word looks broken, what two people typing into the
same note at once should get, and why opening a note's history shouldn't freeze the window.

## Markdown where you ask for it

A sticky note is mostly plain writing: a shopping list, a phone number, a line to remember. Rendering all of it as
Markdown means `**` in a shopping list turns into bold and a line starting with `#` turns into a heading, and the
user has to escape things they never meant as formatting. So a note works the way a chat box does:

- ordinary lines are plain text, exactly as typed;
- a bare ```` ``` ```` fence opens a Markdown region, where the marks mean what they say;
- a fence that names a language, ```` ```rust ````, opens a code block, coloured.

The stored note is always the text the user typed. Formatting is only how a note is *shown* while nobody is writing
in it: click into it and the markers come back. On the desktop, Slint's `StyledText` handles the inline marks (bold,
italic, links, lists); headings and code blocks are split out by Ymemo itself, since `StyledText` doesn't do them.
The phone recognises the same subset as it's typed, so a note looks the same on both.

## 27 syllables Slint can't draw

Slint 1.17.1 draws exactly 27 Korean syllables wrong: `U+AC01` to `U+AC1B`, every syllable made of ㄱ + ㅏ + a final
consonant (각, 간, 갈, 감 …), comes out as `가` followed by a loose letter. "감사합니다" reads "가ㅁ사합니다". The text
is stored correctly, the font is fine (the same glyphs render through any other rasteriser), and every neighbouring
block is fine; it's the first block of the Hangul syllable range, the one whose lead-and-vowel index is zero.

Slint does compose *conjoining* jamo correctly, so the workaround is to take those 27 syllables apart into their
conjoining letters on the way to the screen and leave everything else alone. It's applied only where text is
read: interface strings, list rows, a sticky's title, the read view. Never to the body being typed in, because
that field *is* the note: a body held decomposed would delete one letter at a time under backspace and reach the
vault in a form the phone never writes. It lives in one file, with a note to delete it when Slint draws 각 correctly.

### Hangul syllable codes are computed

Unicode's 11,172 modern Hangul syllables sit in order with no gaps from `U+AC00`, so a code can be computed from the numbers of the
initial, medial and final. There are 19 initials, 21 medials and 28 finals, counting "none".

```text
code = 0xAC00 + (initial × 21 + medial) × 28 + final
가 = 0xAC00 + (0 × 21 + 0) × 28 + 0
각 = 0xAC00 + (0 × 21 + 0) × 28 + 1   = U+AC01
갛 = 0xAC00 + (0 × 21 + 0) × 28 + 27  = U+AC1B
```

That the 27 characters above run exactly from `U+AC01` to `U+AC1B` follows from this formula: they are initial ㄱ (0) and medial ㅏ
(0) with finals 1 to 27. The same characters can also be written as conjoining jamo (the `U+1100` block), and in Unicode
normalisation, gathering them into precomposed form is NFC while splitting them into jamo is NFD. macOS's older file system stored
file names in NFD, which is exactly why Korean file names made on a Mac can show up elsewhere with their jamo pulled apart.

## Text that merges, labels that don't

[Part 2](/posts/etc/personal/ymemo/ymemo-2-vault-merge/) said that two devices changing the same field converge on
one value. For a colour or a folder ID that's the right answer. For the body of a note it isn't: two devices editing
the same note within the time it takes to sync means one person's sentence silently becomes the note and the other's
survives only in the history.

So a note's body is an Automerge `Text`, which merges concurrent edits instead of picking one. The UI hands the core
the whole body on every save, so the edit is recovered by diffing the old text against the new rather than captured
keystroke by keystroke; two people typing at the very same spot get their letters interleaved. Nothing is lost,
which is the part that matters.

Titles and folder names stay plain strings, on purpose. They're labels, replaced whole rather than added to, and
merging two of them is worse than losing one: rename a folder "Work" on one device and "Home" on the other, and a
character-level merge produces "WHorkme", a name nobody chose that the user now has to notice and repair.
Last-write-wins leaves a name somebody meant, and the other one is still in the history.

## Removing a device, for real

Each vault knows which devices share it, and removing a device has to hold. That's not obvious with Syncthing: every
peer introduces the devices it knows to the others, so a device dropped on one machine is handed straight back by the
machines that still have it. A removal that only one device knows about doesn't stick.

So the list of removed devices lives in the vault document, synced like the notes, with who removed which device
and when. Every machine applies the same list and stops sharing with those devices, and once all of them have,
nobody offers the device again. Devices are paused rather than deleted from Syncthing's configuration, because peers
apply the list at slightly different moments and an outright deletion gets bounced back and forth between them.

It's not a lock, and the code says so. A removed device still has the data key and every note it already received,
and nothing stops it writing to its own log. Shutting out a hostile device would mean a new data key and re-encrypting
every log and blob on every device, which the design deliberately doesn't do. What the list carries is the user's
decision, to every device willing to honour it.

## History, the way git reads a file's

![A note's history: each version with its time, what changed, and the device](history.webp)

Every past version of a note is in the logs ([part 3](/posts/etc/personal/ymemo/ymemo-3-phone-photos/)). Reading
them by replaying every change into a throwaway document and reading the note back after each one is simple, and on
a vault with a year in it that's 31,000 reconstructions to answer a question about the thirty that concern one note:
three seconds of frozen UI on a single click.

The history is read the way `git log -- file` works instead: walk the changes in order, ask each one whether it
touched this note, and read the note at only those points in the live document. Which question is asked makes all
the difference, and the two obvious ones are traps. A full diff between two points walks from the document root and
costs the whole vault per change: 5.1 seconds, nineteen times *worse*. A diff of the map the note lives in costs
every note in the vault per change: 0.44 seconds. What works is one key lookup to see whether the note exists at that
point, then a diff scoped to the note's own object. That's 0.27 s down to 0.11 s on an ordinary vault, and 3.2 s down
to 1.6 s on a very large one.

Each version is read at the causal frontier after a change, not at the change alone: when two devices edited at
once, reading one change by itself shows that branch without the other's edit, and restoring the newest version would
quietly undo it.

## Smaller costs

- A merge that brings nothing new costs nothing: no rebuild, no redraw, no photos decoded again.
- A desk full of notes costs nothing while nobody moves them: window positions aren't polled when nothing moves.
- Rebuilding the local cache is one transaction, not one disk sync per row.
- A note from another device appears as soon as it lands, instead of on the next timer tick.
- Android won't let the app sync in the background (deep Doze defers even the most privileged alarms past half an
  hour), so the phone runs its catch-up merges in the seconds right after it's opened.

## The rest

Photos can take a band of their own under the writing instead of lying on top of it; a note and the list can be
driven from the keyboard, with F2 to rename; and Ymemo can start with the session, hidden in the tray instead of
greeting a freshly booted machine with a password prompt.

Next: [part 6](/posts/etc/personal/ymemo/ymemo-6-logs-design/), damaged logs and a design pass.
