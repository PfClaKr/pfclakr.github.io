+++
title = "sed: the stream editor, beyond s///"
description = "How sed actually works (pattern space, addresses, hold space), and the one-liners I keep coming back to: ranges, in-place edits, multi-line joins, and the GNU vs BSD traps."
tags = ["bash", "sed", "unix", "shell"]
+++

A lot of people know exactly one sed command, `s/old/new/g`. That already covers a lot, but sed is really a small
programming language, and the rest of it is what makes one-liners like "change `port` only inside
the `[server]` section" or "join lines that end with a backslash" possible. So in this post I start
with how sed works, because once that clicks, the scripts that looked cryptic become much easier to read.

I ran every example with GNU sed 4.9, and I point out where BSD/macOS sed behaves differently.

## sed looks at one line at a time

sed reads its input one line at a time into a buffer called the pattern space, runs the whole
script against it, prints the pattern space, and moves on to the next line. That is the entire loop.

```bash
printf 'a\nb\nc\n' | sed 's/b/B/'
# a
# B
# c
```

The automatic print at the end of each cycle is why `-n` exists: it turns that print off, so only
lines you print explicitly with `p` come out.

```bash
printf 'a\nb\nc\n' | sed -n '2p'     # b
sed -n '5,10p' big.log              # lines 5 to 10, like head | tail
sed 3q file                         # print 3 lines then quit: head -n 3
```

## Using substitution properly

The full form is `s/regex/replacement/flags`.

- Flags: `g` replaces every match on the line, a number replaces only the Nth match, `p` prints
  the line if a substitution happened (useful with `-n`), and GNU adds `I` for case-insensitive.
- Any delimiter: the character after `s` is the delimiter, so paths don't need escaping.
- `&` in the replacement is the whole match; `\1`…`\9` are capture groups.
- `-E` switches to extended regular expressions (`+`, `?`, `()`, `|` without backslashes).
  Both GNU and BSD sed accept `-E`.

```bash
echo 'one one one' | sed 's/one/two/2'                 # one two one
echo 'PATH=/usr/local/bin' | sed 's#/usr/local#/opt#'  # PATH=/opt/bin
echo 'error 42' | sed -E 's/[0-9]+/[&]/'               # error [42]
echo 'Turing, Alan' | sed -E 's/^([^,]+), (.+)$/\2 \1/' # Alan Turing
```

GNU sed also understands case conversion in the replacement: `\U` uppercases until `\E`,
`\L` lowercases, `\u`/`\l` change one character. Handy for renaming identifiers:

```bash
echo 'max_retry_count' | sed -E 's/_([a-z])/\U\1/g'    # maxRetryCount (GNU only)
```

## Addresses: choosing which lines

A command can be prefixed by an address that decides which lines it runs on. Without one, it
runs on every line.

| Address | Meaning |
|---|---|
| `3` | line 3 |
| `$` | the last line |
| `/re/` | lines matching `re` |
| `10,20` | lines 10 to 20 |
| `/BEGIN/,/END/` | from a line matching `BEGIN` to the next line matching `END` |
| `/re/,+2` | the matching line and the two after it (GNU) |
| `0~2` | every second line: first~step (GNU) |
| `addr!` | every line that does **not** match `addr` |

Ranges are what make sed really useful for config files. For example, if you want to change `port` only inside the
`[server]` section of an INI file and leave `[client]` alone, you can do this:

```bash
cat config.ini
# [server]
# port=80
# [client]
# port=1

sed '/^\[server\]/,/^\[/ s/^port=.*/port=8080/' config.ini
# [server]
# port=8080
# [client]
# port=1
```

The range starts at `[server]` and ends at the next line starting with `[`, so the substitution only
sees the lines in between. Here are a few more I use often:

```bash
sed -e '/^[[:space:]]*#/d' -e '/^[[:space:]]*$/d' app.conf  # drop comments and blank lines
sed -n '/ERROR/,+2p' app.log                                # each error and two lines of context
sed '/keep/!d' list.txt                                     # delete everything that doesn't match
seq 1 6 | sed -n '0~2p'                                     # 2 4 6
```

## Commands other than s

| Command | Does |
|---|---|
| `d` | delete the pattern space and start the next cycle |
| `p` | print the pattern space |
| `q` | print (unless `-n`) and quit |
| `a text`, `i text`, `c text` | append after, insert before, or replace the line |
| `y/abc/xyz/` | transliterate characters, like `tr` |
| `=` | print the current line number |
| `r file`, `w file` | read a file into the output, write the line to a file |

```bash
sed '/^\[server\]/a timeout=30' config.ini   # add a line after [server]
printf 'a\nold\nb\n' | sed '/old/c\
new'                                         # replace a whole line
sed -n '$=' file                             # count lines, like wc -l
```

The one-line `a text` form is a GNU extension. POSIX (and BSD) want a backslash and a newline:
`a\` followed by the text on the next line, and that is exactly why scripts written for macOS look so odd.

## In-place editing, and its portability trap

`-i` writes the result back to the file instead of standard output. The catch is that GNU and BSD
disagree on the syntax, so if a script has to run on both, the last line is the safe way:

```bash
sed -i 's/foo/bar/' file        # GNU
sed -i '' 's/foo/bar/' file     # BSD / macOS: the backup suffix is mandatory, '' means none
sed -i.bak 's/foo/bar/' file && rm file.bak   # works on both
```

:::warning
Two more things to know about `-i`: it writes a new file and renames it over the old one, so hard
links to the original are broken (and a symlink is replaced by a regular file unless you pass GNU's
`--follow-symlinks`). And it happily rewrites a file even when nothing matched, which changes its
modification time.
:::

## Working across lines with the hold space

Besides the pattern space, sed has a second buffer, the hold space, that survives from one line
to the next. Five commands move data between them:

| Command | Effect |
|---|---|
| `h` / `H` | copy / append the pattern space to the hold space |
| `g` / `G` | copy / append the hold space to the pattern space |
| `x` | swap the two |

Together with `N` (append the next input line to the pattern space), labels (`:a`) and branches
(`b a` always, `t a` only if a substitution succeeded), this is enough for most multi-line jobs. A few examples:

First, reversing a file, like `tac` does:

```bash
printf '1\n2\n3\n' | sed -n '1!G;h;$p'
# 3
# 2
# 1
```

Read it per line: on every line except the first, append what we held so far (`G`); store the
result back (`h`); on the last line, print it. The hold space grows as "current line, then everything
before it".

Joining all lines with a comma:

```bash
printf 'a\nb\nc\n' | sed ':a;N;$!ba;s/\n/,/g'      # a,b,c
```

`N` keeps appending lines to the pattern space and `$!ba` loops until the last line; then a single
substitution replaces the embedded newlines. (`paste -sd, file` does the same and is easier to read.)

Joining lines that end with a backslash, as in shell scripts or Makefiles:

```bash
printf 'one \\\ntwo \\\nthree\nfour\n' | sed -e ':a' -e '/\\$/N; s/\\\n//; ta'
# one two three
# four
```

Printing the line before each match:

```bash
printf 'a\nb\nMATCH\nc\n' | sed -n '/MATCH/{x;p;x;}; h'    # b
```

Every line is saved with `h`; when a line matches, swap to get the previous one, print it, and
swap back.

## Putting shell variables in

In scripts you end up passing the replacement value as a shell variable, and this is where most mistakes happen. Single quotes do
not expand variables, so you switch to double quotes, and now the characters inside the variable are read as sed syntax.

```bash
v='a/b&c'
echo 'X here' | sed "s/X/$v/"        # error: the / in the value is read as a delimiter
esc=$(printf '%s' "$v" | sed 's/[\/&]/\\&/g')
echo 'X here' | sed "s/X/$esc/"      # a/b&c here
```

In the replacement only three characters are special: the delimiter, `&` and `\`, so putting a backslash in front of those is
enough. A variable inside the regex is much more work, because `.`, `*`, `[`, `^`, `$` and the other metacharacters need escaping
too. For that, a fixed-string match with `grep -F` or awk's `index()` is the better tool.

Data that can contain newlines, such as file names, can be handled with GNU sed's `-z` option. It uses the NUL character instead of
the newline as the line separator, so the output of `find -print0` can be edited and passed straight on to `xargs -0`.

## GNU vs BSD at a glance

| | GNU sed | BSD / macOS sed |
|---|---|---|
| In-place edit | `-i` | `-i ''` |
| `\n`, `\t` in the replacement | yes | no |
| `\U`, `\L` case conversion | yes | no |
| `first~step`, `addr,+N` | yes | no |
| `a text` on one line | yes | no, use `a\` + newline |
| `-E` | yes | yes |

On macOS, `brew install gnu-sed` gives you `gsed`. If a script has to run everywhere, stick to the
POSIX subset and test it with `sed --posix` on GNU.

## When not to use sed

sed is line-oriented and has no notion of fields or nesting. When the job is "the third column
where the second is greater than 100", reach for awk. For JSON use `jq`, for CSV with quoted commas
use a real parser, and if the multi-line script needs more than a couple of `N`/`G` tricks, a few
lines of awk or Python will be easier to read in six months.
