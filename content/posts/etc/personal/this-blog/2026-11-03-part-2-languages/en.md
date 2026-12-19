+++
title = "How this blog is built 2: three languages, search and feeds"
description = "One set of Tera templates rendered per language, hreflang and structured data for search engines, per-language feeds and sitemap, comments shared by translations, a search that runs in the browser, and a theme and fonts that don't flash."
tags = ["rust", "web", "tools"]
date = 2026-11-03T20:00:00
+++

[Part 1](/posts/etc/personal/this-blog/part-1-content/) turned each Markdown file into HTML. This part is about
the pages around it: three languages from one set of templates, what the build writes for search engines
and feed readers, and the parts that run in the browser.

## One set of templates, three languages

The pages are [Tera](https://keats.github.io/tera/) templates (`base.html`, `post.html`, `posts.html`...)
rendered once per language. Every piece of interface text, from the menu to "3 min read", comes from
`i18n/en.toml`, `fr.toml` or `ko.toml`, including the date format:

```toml
# i18n/ko.toml
newer_post = "다음 글"
older_post = "이전 글"
reading_time = "{n}분 읽기"
```

English, the default language, sits at the root and the others under their code:

| Page | en | fr | ko |
|---|---|---|---|
| Home | `/` | `/fr/` | `/ko/` |
| Posts | `/posts/` | `/fr/posts/` | `/ko/posts/` |
| A folder | `/posts/<folders>/` | `/fr/posts/<folders>/` | `/ko/posts/<folders>/` |
| A post | `/posts/<folders>/<slug>/` | `/fr/posts/...` | `/ko/posts/...` |
| A tag | `/tags/<tag>/` | `/fr/tags/<tag>/` | `/ko/tags/<tag>/` |

The language switcher in the header goes to the same page in the other language when it exists, and to
that language's home when it doesn't.

## What search engines see

Each page carries what a crawler needs to understand it without running anything:

- a `canonical` URL, and one `hreflang` link per translation plus `x-default` pointing at English, so a
  search engine shows each reader their own language;
- Open Graph and Twitter Card tags for link previews, with a default image or the post's own;
- JSON-LD: a `BlogPosting` with dates, tags and word count, and a `BreadcrumbList` built from the folder
  names in the page's language.

Next to the pages, the build writes a `sitemap.xml` in which every URL lists its translations, a
`robots.txt`, and one Atom feed per language with the latest 20 posts in full.

### Common hreflang mistakes

`hreflang` looks simple, but break a few rules and search engines quietly ignore it, so it is worth going over them once.

- Links must be reciprocal: if the English page points to the Korean one, the Korean page must point back. A one-sided pair is
  ignored.
- Include the page itself: each page's list must also contain the link for its own language.
- Codes are about language: use ISO 639-1 language codes such as `ko`, `fr` and `en`, adding an ISO 3166-1 country code only when a
  region matters, as in `fr-CA`. A country code alone, such as `kr`, is wrong.
- `canonical` must point to itself: point a translation's `canonical` at the English original and search engines may treat the
  translation as a copy of the same page and drop it from the index.

`x-default` is the page shown to readers who match none of the languages. It usually points to a language picker if there is one,
and otherwise to the page in the most widely read language.

## Comments shared by translations

Comments come from [giscus](https://giscus.app), which keeps them in GitHub Discussions. Each page asks
for a thread by a fixed term, the post's folder path without the date (`unix/boot/grub-ab`), so the three
translations of a post land in the same thread. A question asked under the French version is answered
for the Korean reader too, and the comment widget itself follows the page's language. The comment section
stays hidden until the repository id is filled in `config.toml`.

## Search in the browser

The build writes one JSON index per language, about 250 KB: for every listed post its title, URL, date,
tags, folder, description and plain text (the one collected in part 1), plus the original language when
the post isn't translated. Nothing is downloaded until the search opens (`/` or `Ctrl+K`); then the index
is fetched once and searched locally.

The query and the index are both lowercased, and accents on Latin letters are dropped, so `elegant`
finds `élégant`. Every word of the query adds to a score:

| Where the word is | Points |
|---|---|
| title, at the start | 14 |
| title, elsewhere | 10 |
| tags | 6 |
| description | 3 |
| body | 1, plus a little for each repeat |

Results are sorted by score, the matching words are wrapped in `<mark>`, and the snippet is the 150
characters of text around the first match rather than the description. Arrow keys move through the list
and `Enter` opens the result.

## A theme that doesn't flash

The theme toggle stores its choice in `localStorage`. The trouble with that is timing: if the choice is
read after the CSS, a dark-mode reader sees a white page for a moment. So a few lines in `<head>`, before
any stylesheet, set the theme on `<html>` first:

```js
var t; try { t = localStorage.getItem("theme"); } catch (e) {}
if (t !== "light" && t !== "dark") t = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
document.documentElement.dataset.theme = t;
```

Without a saved choice it follows the system. The code colors from part 1 hang off the same attribute.

## Fonts that don't move the text

Text is set in [Pretendard](https://github.com/orioncactus/pretendard) and code in
[JetBrains Mono](https://www.jetbrains.com/lp/mono/), both served from the site itself. Pretendard's
official files are about 267 KB per weight, and the four weights the stylesheet uses would add up to a
megabyte before a phone shows any text. So the site uses one file instead: Pretendard's variable version,
cut by `tools/subset-font.py` (fontTools) to the characters that appear in the posts, templates and
interface strings, and to weights 400–800. That's about 160 KB for every weight, the same file on every
page, cached after the first one. A font cut per page would be smaller still, but every new page would
then need a new download. The deploy workflow runs the script before each build, so a new post's Hangul
is always in the file; while writing, a character that isn't in it yet is drawn by the official
per-weight files, which a `unicode-range` limited to Hangul keeps from loading otherwise. The site font
and JetBrains Mono are preloaded in `<head>`, and all the CSS (font faces, styles, code colors) is merged
into one file at build time, so the page waits on a single stylesheet. The box-drawing characters of the folder trees come from
JetBrains Mono, so the branches line up with the names.

Next: [part 3, the background and the workflow](/posts/etc/personal/this-blog/part-3-background/).
