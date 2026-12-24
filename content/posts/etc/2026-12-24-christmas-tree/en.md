+++
title = "An ASCII Christmas tree you can run inside the post"
description = "An ASCII Christmas tree in Python, using only the standard library. Press Run and your browser executes it with real CPython. How the tree is drawn, and how a terminal script that never ends runs in a web page without changing a line."
tags = ["python", "webassembly", "ascii-art"]
image = "/posts/etc/christmas-tree/og.jpg"
+++

I saw an ASCII Christmas tree video by leo.code.art on Instagram, and drew a tree with the same feel using only the Python
standard library, without numpy. It is a terminal script, but in this post you can press the Run button below and watch it
right away.

```python run file=christmas.py size=98x67 poster=tree.webp glow
```

To see it in your terminal, download [christmas.py](/posts/etc/christmas-tree/christmas.py) and run it. There is nothing to
install, and any terminal with 24-bit colour will do. The bigger the window, the bigger the tree, and `Ctrl+C` brings your
screen back. The comments in the code are in Korean.

```bash
python3 christmas.py
```

## How the tree is drawn

The screen is a grid of 98 columns by 66 rows, and each cell holds a character, a colour and how strongly it glows. `build()`
works out the position of every leaf, light and ornament once at the start, and also gives each cell the time it appears.
Leaves near the bottom get an earlier time, so drawing only the cells that already exist makes the tree look as if it grows
from the ground up.

For random numbers I used `noise(n)`, built on `sin`, instead of `random`. The same cell always gets the same value, so the
leaves keep their characters from frame to frame without my storing anything. The snowflakes work the same way: their
position follows directly from the time `t`, so there is no need to remember the previous frame.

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

When writing a post, all I have to do is add `run` to the code block.

````markdown
```python run file=christmas.py size=98x67
```
````

I plan to make the Python code in future posts runnable the same way. Merry Christmas.
