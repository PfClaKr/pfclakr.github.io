+++
title = "Five ASCII Christmas trees you can run inside the post"
description = "Five ASCII Christmas trees in Python, using only the standard library. Press Run and your browser executes it with real CPython. How the trees are drawn, and how a terminal script that never ends runs in a web page without changing a line."
tags = ["python", "webassembly", "ascii-art"]
image = "/posts/etc/christmas-tree/og.jpg"
+++

For Christmas, I drew a tree out of ASCII characters using only the Python standard library, and since one felt like too few,
I kept changing the shape until there were five. It is a terminal script, but in this post you can press the Run button below
and watch it right away, and pick another tree with the tabs above it.

```python run file=christmas.py args=classic,layers,spiral,branches,forest size=98x67 poster=tree-*.webp glow
```

To see it in your terminal, download [`christmas.py`](/posts/etc/christmas-tree/christmas.py) and run it. There is nothing to
install, and any terminal with 24-bit colour will do. Add a name to choose the shape. The bigger the window, the bigger the tree, and `Ctrl+C` brings your
screen back. The comments in the code are in Korean.

```bash
python3 christmas.py          # classic
python3 christmas.py forest
```

| Name | Shape |
|---|---|
| `classic` | the basic tree, wrapped in gold garlands |
| `layers` | a fir that flares out at every tier, with snow along its edges |
| `spiral` | a band of leaves and a band of gold slowly turning around a pole |
| `branches` | a sparse tree whose branches grow one by one, with balls at the tips |
| `forest` | a small wood of three overlapping trees of different sizes |

## How the tree is drawn

The screen is a grid of 98 columns by 66 rows, and each cell holds a character, a colour and how strongly it glows. The
position of every leaf, light and ornament is worked out once at the start, along with the time each cell appears.
Leaves near the bottom get an earlier time, so drawing only the cells that already exist makes the tree look as if it grows
from the ground up.

For random numbers I used `noise(n)`, built on `sin`, instead of `random`. The same cell always gets the same value, so the
leaves keep their characters from frame to frame without my storing anything. The snowflakes work the same way: their
position follows directly from the time `t`, so there is no need to remember the previous frame.

Changing the shape turned out to be simpler than I expected. The function that fills in the leaves takes another function that
says how wide the tree is at a given height, so `classic`, `layers` and `forest` differ only in that width and in their
colours. `branches` draws each branch outwards cell by cell instead of filling in leaves, and only `spiral` is calculated
again for every frame. It turns 2,000 points wound around a cone a little at a time and draws the ones at the back first, so
the front bands hide the back ones and the tree seems to rotate.

A terminal has no glow effect, so I paint a dark mix of the character's colour behind it instead. This page blends those
background colours with the neighbouring cells, which makes it look a little softer than in a terminal.

## Running Python in a web page

The Python that runs in your browser is [Pyodide](https://pyodide.org), CPython built for WebAssembly. I also tried the much
smaller MicroPython, but it has no `math.hypot`, so the code would have needed changes, and it was about four times slower.
Pyodide draws a frame in about 7 ms, which is enough for 60 frames per second, but it is a download of about 6 MB. That is
why nothing is fetched until you press Run.

The difficulty was that this script loops forever with `while True`. On the page's own thread it would freeze the whole post,
so it runs in a web worker and only its output is sent to the page. The page has a small terminal that reads the escape
sequences for colours and cursor moves, and draws the result on a canvas. The script does not know it is inside a browser,
and I did not change a single line of the terminal code.

`time.sleep()` also needed some care. In a browser it normally keeps the CPU busy while it waits, so where the browser can
suspend the worker, I made it really rest. In those browsers the tree pauses when you scroll away and continues when you come
back. In the others, it stops when it leaves the screen.

Switching trees with the tabs works the same way: the resting script gets a `Ctrl+C`, and the next tree starts right away in
the same Python.

When writing a post, all I have to do is add `run` to the code block.

````markdown
```python run file=christmas.py size=98x67
```
````

I am keeping this on the blog, so the Python code in future posts will be runnable too. Merry Christmas.
