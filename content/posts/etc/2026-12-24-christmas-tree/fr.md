+++
title = "Un sapin de Noël en ASCII à exécuter dans l'article"
description = "Un sapin de Noël en ASCII écrit en Python, avec la seule bibliothèque standard. Un clic sur Exécuter et le navigateur le lance avec le vrai CPython. Comment le sapin est dessiné, et comment un script de terminal sans fin tourne dans une page web sans en changer une ligne."
tags = ["python", "webassembly", "ascii-art"]
image = "/posts/etc/christmas-tree/og.jpg"
+++

J'ai vu sur Instagram une vidéo de sapin de Noël en ASCII de leo.code.art, et j'ai dessiné un sapin dans le même esprit avec
la seule bibliothèque standard de Python, sans numpy. C'est un script de terminal, mais dans cet article il suffit de cliquer
sur le bouton Exécuter ci-dessous pour le voir.

```python run file=christmas.py size=98x67 poster=tree.webp glow
```

Pour le voir dans votre terminal, téléchargez [christmas.py](/posts/etc/christmas-tree/christmas.py) et lancez-le. Il n'y a
rien à installer, et tout terminal qui affiche les couleurs en 24 bits convient. Plus la fenêtre est grande, plus le sapin
l'est aussi, et `Ctrl+C` vous rend votre écran. Les commentaires du code sont en coréen.

```bash
python3 christmas.py
```

## Comment le sapin est dessiné

L'écran est une grille de 98 colonnes sur 66 lignes, et chaque case contient un caractère, une couleur et l'intensité de son
halo. `build()` calcule une seule fois, au départ, la position des feuilles, des lumières et des boules, et donne aussi à
chaque case l'instant où elle apparaît. Cet instant est plus proche pour les feuilles du bas : en ne dessinant que les cases
déjà nées, le sapin semble pousser à partir du sol.

Pour le hasard, j'ai utilisé `noise(n)`, construit sur `sin`, à la place de `random`. Une même case reçoit toujours la même
valeur, donc les feuilles gardent leur caractère d'une image à l'autre sans que j'aie à le mémoriser. Les flocons suivent le
même principe : leur position se calcule directement à partir du temps `t`, sans se souvenir de l'image précédente.

Un terminal n'a pas d'effet de halo, alors je peins derrière le caractère un mélange sombre de sa couleur. Cette page fond ces
couleurs avec celles des cases voisines, ce qui donne un résultat un peu plus doux que dans un terminal.

## Exécuter Python dans une page web

Le Python qui tourne dans votre navigateur est [Pyodide](https://pyodide.org), c'est-à-dire CPython compilé en WebAssembly.
J'ai aussi essayé MicroPython, bien plus léger, mais il n'a pas `math.hypot`, il aurait donc fallu modifier le code, et il
était environ quatre fois plus lent. Pyodide dessine une image en 7 ms environ, ce qui suffit pour 60 images par seconde,
mais il pèse environ 6 Mo. C'est pourquoi rien n'est téléchargé avant le clic sur Exécuter.

La difficulté, c'est que ce script tourne sans fin avec `while True`. Sur le même thread que la page, il bloquerait tout
l'article : il tourne donc dans un web worker, et seule sa sortie est envoyée à la page. Celle-ci contient un petit terminal
qui lit les séquences d'échappement pour les couleurs et les déplacements du curseur, et dessine le résultat sur un canvas. Le
script ne sait pas qu'il est dans un navigateur, et je n'ai pas changé une seule ligne du code prévu pour le terminal.

`time.sleep()` a aussi demandé un peu d'attention. Dans un navigateur, il occupe normalement le processeur pendant l'attente,
alors, là où le navigateur sait suspendre le worker, j'ai fait en sorte qu'il se repose vraiment. Dans ces navigateurs, le
sapin se met en pause quand il sort de l'écran et reprend quand vous revenez. Dans les autres, l'exécution s'arrête.

Quand j'écris un article, il suffit d'ajouter `run` au bloc de code.

````markdown
```python run file=christmas.py size=98x67
```
````

Je compte rendre exécutable de la même façon le code Python des prochains articles. Joyeux Noël.
