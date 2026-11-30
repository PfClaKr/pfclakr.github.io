+++
title = "How this blog is built"
description = "A small static site generator: folders become URLs, Markdown becomes HTML at build time, three languages share one set of templates, search needs no service, and the background is a 4.6 KB WebAssembly module."
tags = ["rust", "webassembly", "tools"]
date = 2026-11-04T20:00:00
+++

This blog is a small static site generator I wrote for it, plus a folder of Markdown. Nothing runs on a
server: a build turns the folder into plain HTML, and GitHub Pages serves the files. This post walks
through how the pieces fit.

```mermaid
flowchart LR
  content["content/<br>Markdown + TOML"] --> md["Markdown → HTML<br>highlighting, TOC"]
  md --> tera["Tera<br>en / fr / ko"]
  tera --> out["public/<br>HTML, feeds, search"]
```

## Folders are URLs

A post is a folder holding one Markdown file per language. Folders without Markdown files are
categories, at any depth, and the folder path is the URL:

```text
content/posts/
  unix/
    _dir.toml                    title = { en = "Unix", fr = "Unix", ko = "Unix" }
    boot/
      2026-11-05-grub-ab/
        en.md  fr.md  ko.md      the same post in three languages
        diagram.png              referenced as ![...](diagram.png)
```

That post becomes `/posts/unix/boot/grub-ab/`, `/fr/posts/unix/boot/grub-ab/` and
`/ko/posts/unix/boot/grub-ab/`. The date in the folder name dates the post, so the folder listing is also
the timeline, and a time in the front matter (`date = 2026-11-05T09:00:00`) orders posts from the same
day. Images sit next to the text and their relative paths are rewritten to the post's asset folder. Every
category gets its own listing page with a `tree` of its sub-folders, and a post shows the tree of its
category under the text.

A post that exists in only one language still appears in the other listings, with a badge naming its
language, so no listing has holes.

## Markdown at build time

`pulldown-cmark` turns Markdown into a stream of events, and the generator rewrites some of them on the
way through:

- **Code** is highlighted by `syntect` with the extra grammars from `two-face` (TOML, TypeScript,
  Dockerfile...). It writes CSS classes, not inline colors, so one stylesheet covers the light and the
  dark theme and no JavaScript is involved.
- **Headings** get an id, a `#` anchor, and an entry in the table of contents.
- **Alerts** can be written GitHub's way (`> [!WARNING]`) or Docusaurus's way (`:::warning Title`). Both
  render as the same box, with a default title in the post's language.
- **Mermaid** blocks are left as text for `mermaid.js`, which only loads on pages that have one.

The result is plain HTML in the page, which is what search engines and feed readers want.

## Three languages, one set of templates

The pages are [Tera](https://keats.github.io/tera/) templates rendered once per language. Every string
in the interface (menus, dates, "3 min read") comes from `i18n/en.toml`, `fr.toml` or `ko.toml`.

| Page | en | fr | ko |
|---|---|---|---|
| Home | `/` | `/fr/` | `/ko/` |
| Posts | `/posts/` | `/fr/posts/` | `/ko/posts/` |
| A post | `/posts/<folders>/<slug>/` | `/fr/posts/...` | `/ko/posts/...` |

Each page links its translations with `hreflang` (and `x-default` for English), and each language gets
its own Atom feed, sitemap entries and search index. Comments come from giscus, on GitHub Discussions,
and the three translations of a post share one thread, so a question asked in French is visible to the
Korean reader.

## Search without a service

The build writes one small JSON index per language: title, tags, summary and text of every post. The
search box (`/` or `Ctrl+K`) downloads it the first time it opens and searches in the browser. A match
in the title counts most, then tags, then the summary, then the body, and the result shows the part of
the text around the match.

## The background

The moving ASCII behind the pages is a WebAssembly module of 4.6 KB, written in `no_std` Rust with no
dependencies. It holds a 200 × 112 grid and exposes a few functions:

```rust
#[no_mangle] pub extern "C" fn chars() -> *const u8 { unsafe { OUT.as_ptr() } }
#[no_mangle] pub extern "C" fn step_ripple(mx: i32, my: i32, down: i32) { /* ... */ }
#[no_mangle] pub extern "C" fn step_life(mx: i32, my: i32, click: i32, gen: i32) { /* ... */ }
#[no_mangle] pub extern "C" fn step_field(mx: i32, my: i32) { /* ... */ }
```

Each frame, JavaScript passes the pointer position, calls one `step_*`, and copies the grid's characters
into a `<pre>`. `ripple` is a wave equation the cursor disturbs, `life` is Conway's game of life you can
draw into, and `field` is a quiver plot of drifting charges that the cursor stirs. The footer switches
between them or turns the background off, and the choice is remembered. Behind text it runs at 24 frames
a second, and it stops while the tab is hidden.

## Writing and publishing

`blog serve` builds the site, serves it on `localhost:1111` with a server made of `std::net`, and checks
the sources every 400 ms. When something changed it rebuilds, and open pages, which poll
`/__livereload`, reload themselves. `blog new unix/bash/my-post ko` starts a draft with its front matter
filled in.

Publishing is a push to `main`. A GitHub Actions workflow runs the tests, builds the site and deploys
`public/` to GitHub Pages. The whole generator is about 2,800 lines of Rust over ten crates, and a full
build of every page in three languages takes a couple of seconds.
