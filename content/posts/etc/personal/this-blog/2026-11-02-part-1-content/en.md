+++
title = "How this blog is built 1: from folders to HTML"
description = "How a folder of Markdown becomes pages: posts as folders, TOML front matter that rejects typos, dates from folder names, and a Markdown pass that highlights code at build time, numbers headings, rewrites image paths and draws Mermaid only where it's used."
tags = ["rust", "tools"]
date = 2026-11-02T20:00:00
+++

This blog is a small static site generator I wrote for it, plus a folder of Markdown. Nothing runs on a
server: a build turns the folder into plain HTML, and GitHub Pages serves the files. In this series I explain
how it works, in three parts:

1. from folders to HTML (this part)
2. [three languages, search and feeds](/posts/etc/personal/this-blog/part-2-languages/)
3. [the background and the workflow](/posts/etc/personal/this-blog/part-3-background/)

```mermaid
flowchart LR
  content["content/<br>Markdown + TOML"] --> md["Markdown → HTML<br>highlighting, TOC"]
  md --> tera["Tera<br>en / fr / ko"]
  tera --> out["public/<br>HTML, feeds, search"]
```

## A post is a folder

The generator walks `content/posts/`. A directory that contains `en.md`, `fr.md` or `ko.md` is a post;
any other directory is a folder, at any depth, and the folder path becomes the URL:

```text
content/posts/
  unix/
    _dir.toml                    title = { en = "Unix", fr = "Unix", ko = "Unix" }
    boot/
      2026-11-05-grub-ab/
        en.md  fr.md  ko.md      one post, three languages
        diagram.png              ![...](diagram.png) in any of them
```

The three files in one folder are translations of each other, so there's no table to keep in sync: being
in the same folder is the link. That post becomes `/posts/unix/boot/grub-ab/`, and every folder above it
gets its own listing page. `_dir.toml` is optional: it gives a folder a name per language and a `weight`
to order it among its siblings. Folder names can't contain spaces, and the build stops with the file name
if one does.

## Front matter that rejects typos

Every file starts with TOML between `+++` lines:

```toml
title = "GRUB A/B boot"
description = "Used for search results and link previews"
date = 2026-11-05T09:00:00
tags = ["linux", "boot"]
```

The struct it's read into is marked `#[serde(deny_unknown_fields)]`, so `tittle = ...` or `tag = [...]`
is a build error naming the file, not a field that's silently ignored. The other fields are optional:
`updated`, `draft` (left out of the build unless `--drafts` is passed), `image` for a custom link preview,
`slug` to change one language's URL, and `toc` and `comments`, both on by default. An empty `title` is
an error too.

The date can be left out: the folder name `2026-11-05-grub-ab` already carries it, and the slug is the
folder name minus the date. A time (`T09:00:00`) only orders posts published on the same day. Sorting the
folders by name therefore gives the timeline, both on disk and on the site.

## When a translation is missing

`config.toml` lists the languages in order (`en`, `fr`, `ko`). That order is the language switcher's, and
also the fallback order: a post written only in Korean still shows up in the English and French listings,
with a badge naming its language, so no listing has holes. Search indexes it the same way.

When a post moves into a folder, its old address (`/posts/<slug>/`) keeps working: the build writes a
small page there with a `canonical` link to the new address, `noindex`, and an immediate redirect.

## The Markdown pass

Markdown goes through [`pulldown-cmark`](https://github.com/pulldown-cmark/pulldown-cmark), with tables,
footnotes, task lists, strikethrough, heading attributes and GitHub alerts turned on. The parser produces
a stream of events (start of a heading, some text, end of a heading...), and the generator rewrites some
of them on the way to HTML.

Code blocks are collected whole and handed to [`syntect`](https://github.com/trishume/syntect), with
the extra grammars from `two-face` (TOML, TypeScript, Dockerfile...). It writes CSS classes, not colors:

```html
<pre class="code hl-code"><code><span class="hl-source hl-rust">...</span></code></pre>
```

The build generates the matching stylesheet from two themes, One Half Light by default and One Half Dark
under `[data-theme="dark"]`, so switching the theme recolors the code without touching the HTML, and no
JavaScript highlighter is loaded.

Headings get an id from their text. The slug keeps letters of any script, so a Korean heading gets a
Korean anchor (`러스트 소유권 이해하기` → `#러스트-소유권-이해하기`) and a French one keeps its accents.
Repeated headings get `-1`, `-2`. Each heading gets a `#` link, and the `h2` and `h3` headings make the
table of contents.

Images with a relative path are rewritten to the post's asset folder and get `loading="lazy"`, so a
picture sits next to the text that uses it and only downloads when it's scrolled to. The generator also
reads the file's header (PNG, WebP, JPEG or GIF) and writes its `width` and `height`, so the browser keeps
the right space for it and the text doesn't jump when it arrives. The screenshots are lossless WebP,
about a third of the size of the same PNG.

Alerts can be written GitHub's way or Docusaurus's way:

```markdown
> [!WARNING]
> GitHub's syntax.

:::warning Before you reboot
Docusaurus's syntax, with an optional title.
:::
```

The `:::` blocks are expanded before parsing, line by line: only at the start of a line, never inside a
code fence, and they can nest. Both forms produce the same box, and without a title it says "Warning",
"Attention" or "주의" depending on the post's language.

Mermaid blocks are kept as text in a `<pre class="mermaid">`, and the page loads `mermaid.js` only if
it has one, and only once a diagram comes near the screen. On a phone, a left-to-right flowchart is often too wide for the column, so the script also
draws it top-to-bottom and keeps whichever is narrower. It draws again when the theme changes.

### CommonMark and the extensions

When Markdown first appeared there was nothing that deserved to be called a specification, and implementations read list indentation
and emphasis markers slightly differently. CommonMark, started in 2014, settled those differences, and most parsers now take it as
their reference. Syntax that CommonMark does not have, such as tables, strikethrough, task lists and autolinks, GitHub defined
separately in an extension spec called GFM (GitHub Flavored Markdown), while footnotes and heading attributes still have no official
spec and vary between implementations.

`pulldown-cmark` follows CommonMark and lets each of these extensions be switched on as an option. The "pull" in its name means the
parser does not build the whole document as a tree: the caller pulls events one at a time. Without a full tree it uses little memory
and is fast, and stepping into the event stream to rewrite just what you want, as above, is easy. The price is that anything that
needs context, such as "what is under this heading", means carrying your own state along.

## What else falls out of the pass

While the events go by, the generator also collects plain text:

- the first paragraph, cut to 160 characters, which becomes the description when the front matter
  has none;
- the whole text without code, for the search index;
- a word count, which gives the reading time at 220 words a minute.

So one pass over each file produces its HTML, its table of contents, its summary and its search text. The
next part puts that into pages in three languages:
[part 2, three languages, search and feeds](/posts/etc/personal/this-blog/part-2-languages/).
