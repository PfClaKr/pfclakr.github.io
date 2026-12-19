+++
title = "How this blog is built 3: the background and the workflow"
description = "The moving ASCII behind the pages: a 4.6 KB no_std Rust WebAssembly module with three cursor-driven simulations, how the page drives it gently, and the dev server and deployment around the whole site."
tags = ["rust", "webassembly", "tools"]
date = 2026-11-04T20:00:00
+++

After the content in [part 1](/posts/etc/personal/this-blog/part-1-content/) and the pages in
[part 2](/posts/etc/personal/this-blog/part-2-languages/), this part covers the one thing that moves, the ASCII
background, and then how the site is written and published.

## A 4.6 KB module

The background is a grid of characters computed by a WebAssembly module written in `no_std` Rust. No
standard library, no allocator, no dependencies, and no `wasm-bindgen`: the state lives in static arrays
and the module exports plain functions.

```rust
#![no_std]
#![no_main]

const GW: usize = 200;          // columns
const GH: usize = 112;          // rows
const OW: usize = GW + 1;       // plus a '\n' per row

static mut OUT: [u8; OW * GH] = [0; OW * GH];

#[no_mangle] pub extern "C" fn chars() -> *const u8 { unsafe { OUT.as_ptr() } }
#[no_mangle] pub extern "C" fn step_ripple(mx: i32, my: i32, down: i32) { /* ... */ }
#[no_mangle] pub extern "C" fn step_life(mx: i32, my: i32, click: i32, gen: i32) { /* ... */ }
#[no_mangle] pub extern "C" fn step_field(mx: i32, my: i32) { /* ... */ }
```

The page loads the module the first time a background is chosen, wraps `OUT` in a `Uint8Array` over the
module's memory, and on each frame calls one `step_*` with the pointer's cell, decodes the bytes and draws
them row by row on a `<canvas>` behind the content. The module is 4.6 KB.

It's a canvas rather than a `<pre>` of text for two reasons. A screen-sized block of text would count as
the page's "largest contentful paint", so the page would look slow until the background had drawn; a
canvas never does. And the canvas stays hidden until the script has sized and placed it, so placing it
isn't counted as the layout shifting.

### What decides WebAssembly size

Rust compiled to WebAssembly often lands at hundreds of KB, and most of that is not the code itself but what comes along with it.
These are the usual places to look when shrinking it.

- Formatting: a single `format!`, or a `panic!` message with `{}`, pulls in all of `core::fmt`, which easily becomes the largest
  piece of a small module.
- Panics: by default the code to unwind the stack on panic is included, and `panic = "abort"` in the release profile leaves it out.
- The allocator: using the heap brings in an allocator, and keeping state in static arrays removes the need for one.
- Bindings: `wasm-bindgen` is convenient but generates glue code, and when only numbers cross the boundary, `extern "C"` functions
  are enough.

On the compiler side a release profile like the one below is common, and running Binaryen's `wasm-opt -Oz` after the build often
takes off a few tens of percent more.

```toml
[profile.release]
opt-level = "z"      # optimise for size
lto = true
codegen-units = 1
panic = "abort"
strip = true
```

When it is not clear what is large, `twiggy top` shows size per function and `twiggy dominators` shows what pulled in what.

## Three simulations

ripple is the wave equation on two buffers. Each cell becomes the average of its four neighbors
times two, minus its own previous value, damped by 0.965 so waves fade. The pointer adds height under it
(more on a click), a random drop falls now and then, and the height picks a character from
`" .:-=+*oO#@"`.

life is Conway's game of life on a board that wraps around its edges. Moving the pointer draws live
cells and a click drops a glider. Cells count their age, so young ones show as `o` and older ones as `#`,
and dead cells leave a trace (`:` then `.`) for a few generations. A generation runs every fifth frame,
and when the board gets too quiet a small random patch is seeded again.

field is a quiver plot. Four charges drift and bounce around the grid, and every third column of
every second row shows the direction of their combined field as `-`, `|`, `/` or `\`, or a dot where it's
weak. The pointer adds a vortex that bends the arrows around it, and a click reverses its spin. Since a
character cell is taller than it is wide, the vertical distances are scaled by the cell's aspect ratio so
the field looks round.

Each simulation has its own colors for the light and the dark theme, set through CSS variables so a theme
change recolors it without restarting.

## Driving it gently

A background shouldn't cost the reader anything, so the page holds it back:

- on the home page it runs at the screen's rate; behind posts, at 24 frames a second;
- it stops while the tab is hidden;
- with `prefers-reduced-motion` there's no animation loop at all, it only redraws when the pointer moves;
- a click on a link or a button doesn't splash the background;
- on a reading page it starts off until a background is chosen in the footer (`bg: ripple life field
  off`); the choice is kept in `localStorage` and read in `<head>`, like the theme.

## Writing: `blog serve`

The generator is one binary with three commands. `blog build` writes `public/`. `blog new unix/bash/sed
ko` creates the folder and a file with its front matter filled in. And `blog serve` is the one used while
writing:

- it builds the site and serves `public/` on `localhost:1111` with a small HTTP server made of
  `std::net::TcpListener` and a thread per connection;
- a watcher thread checks the newest modification time under `content/`, `templates/`, `static/`,
  `i18n/` and `config.toml` every 400 ms, rebuilds when it changes, and bumps a version number;
- pages built for `serve` include a script that polls `/__livereload` and reloads when the version
  changes.

Saving a Markdown file shows up in the browser within a second. Only a change to the Rust code needs a
restart.

## Publishing

Publishing is a push to `main`. A GitHub Actions workflow runs `cargo test --locked`, builds the site,
uploads `public/` as a Pages artifact and deploys it. Pull requests run the same tests and build but
don't deploy, so a broken post or template shows up as a failed check before it's merged.

The generator is about 2,800 lines of Rust over ten crates (`pulldown-cmark`, `syntect`, `two-face`,
`tera`, `serde`, `toml`, `chrono`, `walkdir`, `anyhow`, `serde_json`), and a full build of every page in
three languages takes a couple of seconds.
