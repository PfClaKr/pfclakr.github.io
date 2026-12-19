+++
title = "Ymemo 7: settings as pages, and screens that change their scale"
description = "Settings as a side menu of pages that save as they change, and the HiDPI bugs that only show up on real Windows desks: a note that grows by half on every reopen at 150%, a new note hidden under its parent's title bar, and every note drawn at a phone's scale after a Remote Desktop session. Plus two save races on the phone, and where Ymemo stands."
tags = ["rust", "flutter", "windows", "design"]
date = 2026-11-07T20:00:00
+++

After the design pass of [part 6](/posts/etc/personal/ymemo/ymemo-6-logs-design/), two things remain that only
daily use on real machines turns up: settings that grew one switch at a time, and screens whose scale isn't what the
app thinks it is.

## Settings as pages

Settings are a side menu of pages (general, notes, sync, lock and security, data, shortcuts, about) instead of one
long scrolling dialog, and every change applies as it's made, without an "OK" to forget. The notes page shows a live
preview of a note with the default colour, opacity and text size chosen, and the shortcuts page lists every keyboard shortcut in one
place. The sync page leads to the linked devices, or says why sync is off and where to get the installer that
includes it; the phone's settings lead to its device screen the same way.

The read view a note uses when nobody is typing in it is shared with the history preview, so a past version looks
exactly like the note did. Links are set in the note's ink colour with their address faded, and a note whose writing
runs past its window fades at the clipped edge instead of cutting a line in half. `Ctrl+F` puts the caret in the
list's find box.

## A note that grows on every reopen

On a screen at 150%, a note closed at 300×220 can come back at 450×330, then 675×495: half as big again on every
restart, unlock or reopen. The cause is a unit mix-up that only appears at a scale other than 100%.

A window's position can only be given in physical pixels, the unit screens are described in. A new window's
size, though, is given before the window exists, and until the windowing layer has made it, Slint knows no scale
factor and reads any size at 1.0. Saving the size in physical pixels and restoring it as a logical size therefore
multiplies it by the scale each time. So sizes are remembered in logical pixels and positions in physical ones,
which also keeps a note the same size to read when the scale changes under it. Settings written before hold sizes the
old reading already took as logical, so nothing jumps on the first start.

The same missing scale factor would put a new note's offset from its parent at 28 physical pixels at any scale, short
of a 36-pixel title bar at 150%, so the new note would open with its title bar hidden under its parent's. The scale is
therefore read from the real window before placing a new note or a dialog.

## Every note at a phone's scale

The strangest one needs a phone and Remote Desktop. Connect to the desk from a phone, come back to the physical
screen, and Windows puts every note back where it was without sending `WM_DPICHANGED`. The windows are at 100% again,
while winit, and therefore Slint, still hold the phone's scale: every note draws its writing enormous and cut off.

There's no event to react to, so the app watches for it. For a while after the set of screens changes (long enough
for Windows to finish putting windows back, which takes several seconds after a session switch; the log shows screens
settling seventeen seconds apart on a return from Remote Desktop), each window's drawing scale is compared with its
screen's. A window that disagrees is nudged so that Windows sends its DPI again. The number of nudges per window is
capped: a window that still disagrees after a few is standing across two screens on purpose, and jiggling it would be
the bug.

The lock, settings, security, history and approval windows get the same rescue, since the lock window is often the
very first thing on screen after a return to the desk. And a note's title-bar buttons, which are fitted to its
logical width, are refitted when the scale changes even if no resize follows, because after a Remote Desktop session
none may.

### How Windows handles scaling

On Windows, 100% is 96 DPI and 150% is 144 DPI, and an app declares how much it knows about this value as its "DPI awareness".

| Level | Behaviour |
|---|---|
| Unaware | The app always draws at 96 DPI, and Windows stretches the bitmap, which looks blurry |
| System | Draws at the DPI at startup; Windows stretches it on a monitor with a different scale |
| Per-monitor (v1) | Gets `WM_DPICHANGED` when the monitor changes and redraws itself |
| Per-monitor v2 | Like v1, plus Windows scales title bars, scrollbars, dialogs and child windows |

Most recent UI toolkits run as per-monitor v2, and so lean heavily on a single `WM_DPICHANGED` at the moment the scale changes. The
message carries the new DPI along with a suggested rectangle, "move to this size and position", and when it does not arrive, as
above, the scale the app holds and the real screen drift apart. Remote Desktop changes the session's DPI to fit the screen of the
connecting device, which makes it an environment where this drift shows up particularly often.

## Two races on the phone

Both are about something finishing later than it was asked for.

Saving while typing. The editor writes a note asynchronously. Recording as saved whatever the field holds *after*
the write returns would mark letters typed while the write was in flight as saved without their ever being written;
every later save would find nothing changed, and those letters would be lost when the app went away. So what's
recorded as saved is what was taken before the write started.

Search results arriving out of order. The list reloads from several places at once (the merge timer, the log
watch, the catch-up after resume, every keystroke of a search), and each reload is a series of calls into the core that
can finish in any order. A slower, older reload could land last, leaving the matches for "br" on screen under "bre".
So each reload carries a serial number, and only the newest one reaches the screen.

Smaller fixes on the phone: a photo in the writing is placed using the text field's own layout, so the system's text
size doesn't shift it; links in a Markdown region are underlined with their address faded, as on the desktop; a
failure shows its message rather than the exception it came wrapped in.

## Where Ymemo stands

Version 1.5.1 runs on Windows, Debian, Fedora and Android, from one Rust core of about 22,000 lines, 6,000 lines of
Slint for the desktop and 7,500 of Dart for the phone. What [part 1](/posts/etc/personal/ymemo/ymemo-1-architecture/)
set out still holds: every device has the whole vault, changes travel as encrypted logs that only ever grow, Syncthing
carries them without being trusted, and no server of anyone's stands in between. Everything since has been about
what that design looks like to someone who just wants their notes on both screens.
