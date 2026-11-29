+++
title = "Journal de vimzip 1 : ressembler à VS Code (9–12 novembre)"
description = "Une barre d'état à la VS Code que Vim ne sait pas dessiner seul, les marques git sur la barre de défilement, une timeline sous l'arbre de fichiers, et tous les raccourcis regroupés sous Space par thème, avec une page d'aide pour les retrouver."
tags = ["vim", "tools"]
date = 2026-11-12T10:00:00
+++

[vimzip](/fr/posts/etc/vimzip/) a reçu 217 commits entre le 9 et le 27 novembre. Cette série les
parcourt dans l'ordre où ils sont arrivés. Les quatre premiers jours portaient sur l'écran et les
touches : ressembler à l'éditeur que la plupart des gens connaissent déjà, et rendre les touches
faciles à trouver.

![9 novembre : la nouvelle barre d'état, les marques git au bord droit, une erreur de lint et le blame de la ligne](layout.png)

## Une barre d'état que Vim ne sait pas dessiner

La première chose à partir a été la ligne d'état de lightline. À sa place, une barre disposée comme
celle de VS Code : mode, branche et nombre d'erreurs et d'avertissements à gauche ; `Ln, Col`, taille
de tabulation, encodage, fins de ligne et langage à droite. Elle existe en sept thèmes (`gray` par
défaut, puis `vimgreen`, `vscode`, `gruvbox`, `nord`, `tokyonight`, `minimal`), et `:Theme nord` en
essaie un.

La difficulté, c'est que VS Code a **une seule** barre pour toute la fenêtre, et pas Vim. Neovim a
`laststatus=3` pour exactement ça ; Vim donne à chaque fenêtre sa propre ligne d'état. vimzip dessine
donc une barre avec plusieurs : les lignes d'état le long du bord inférieur de l'écran travaillent
ensemble. La plus à gauche dessine la moitié gauche de la barre, la plus à droite la moitié droite, et
celles du milieu une barre vide. Une fenêtre qui en a une autre en dessous reçoit à la place une fine
ligne de titre qui nomme la fenêtre du dessous (`TIMELINE`, `TERMINAL`), comme les en-têtes de panneaux
de VS Code. Comme la barre de la fenêtre courante peut se trouver dans la ligne d'état d'une autre,
toutes sont redessinées quand le curseur ou le mode change.

## Les marques git sur la barre de défilement

VS Code montre les lignes ajoutées et modifiées sur sa barre de défilement, à l'échelle du fichier
entier. vimzip fait pareil avec une popup par fenêtre, collée à son bord droit et aussi haute qu'elle.
Les modifications du fichier sont ramenées à cette hauteur, et la popup est masquée (transparente) là
où il n'y a pas de marque, pour que le texte dessous reste lisible. Depuis le 10 novembre, un clic sur
une marque saute à la modification.

## Une timeline sous l'arbre

La timeline (aujourd'hui sur `Space gt`) est celle de VS Code : les commits qui ont touché le fichier courant, dans un panneau
sous l'arbre de fichiers. `Enter` sur l'un d'eux ouvre ce que le commit a changé en diff côte à côte, et
`q` dans le diff revient en arrière.

| La timeline sous l'arbre | `Enter` : ce que le commit a changé |
|---|---|
| ![le panneau timeline listant les commits de parse.c](timeline.png) | ![le diff côte à côte d'un commit](timeline-diff.png) |

## Les petites choses des mêmes jours

- Les noms longs dans l'arbre passaient d'abord à la ligne, puis s'affichent en entier au survol.
- `Ctrl+v` colle dans les terminaux de vimzip, et les bordures entre fenêtres sont devenues de fines lignes.
- La recherche dans le projet peut partir de la sélection ou du mot sous le curseur, cherché tel quel.
- Le débogueur accepte des points d'arrêt avant le démarrage et met ses détails dans des popups.
- La taille des panneaux suit l'écran, et serrer les fenêtres ne fait plus planter.

## Tous les raccourcis, regroupés

Vers le 10 novembre, les touches s'étaient ajoutées une par une et n'avaient plus de logique. Elles ont
été regroupées par thème sous `Space` : **`f` chercher, `g` git, `c` code, `t` terminal, `d` débogage**.
Là où Vim a déjà une touche pour quelque chose, vimzip l'utilise au lieu d'en inventer une.

Pour que ça s'apprenne, `Space ?` ouvre une page avec toutes les touches. Elle se divise en deux, les
touches ajoutées par vimzip et celles de Vim, chacune groupée par thème. Le 11 novembre, l'aide et le
README sont passés en anglais (un README court, les détails dans la page d'aide), et le 12 la page a
couvert davantage de touches de Vim et les commandes `:` de Vim et des plugins.

![Space ? le 12 novembre : les touches ajoutées par vimzip, par thème](keys.png)

La page d'aide continue de changer dans la suite de la série. Sa version actuelle est dans
[l'article sur les raccourcis](/fr/posts/etc/vimzip-keymap/). Ensuite : [partie 2](/fr/posts/etc/vimzip-log/log-2-small-machines/),
petites machines et gros fichiers.
