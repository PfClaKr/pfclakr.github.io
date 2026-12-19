+++
title = "Journal de vimzip 1 : ressembler à VS Code"
description = "Une barre d'état à la VS Code que Vim ne sait pas dessiner seul, les marques git sur la barre de défilement, une timeline sous l'arbre de fichiers, et toutes les touches groupées sous Space par thème, avec une page d'aide pour les retrouver."
tags = ["vim", "tools"]
date = 2026-11-12T10:00:00
+++

[vimzip](/fr/posts/etc/personal/vimzip/vimzip/) veut ressembler à l'éditeur que la plupart des gens connaissent déjà, et
rendre ses touches faciles à trouver. Cette partie traite de l'écran et des touches.

![la barre d'état, les marques git au bord droit, une erreur de lint et le blame de la ligne](layout.webp)

## Une barre d'état que Vim ne sait pas dessiner

lightline ne dessine que la barre d'onglets. La barre d'état est celle de vimzip, disposée comme celle de
VS Code : mode, branche et nombre d'erreurs et d'avertissements à gauche ; `Ln, Col`, taille de tabulation,
encodage, fins de ligne et langage à droite. Elle existe en sept thèmes (`gray` par défaut, puis
`vimgreen`, `vscode`, `gruvbox`, `nord`, `tokyonight`, `minimal`), et `:Theme nord` en essaie un.

La difficulté, c'est que VS Code a une seule barre pour toute la fenêtre, et pas Vim. Neovim a
`laststatus=3` pour exactement ça ; Vim donne à chaque fenêtre sa propre ligne d'état. vimzip dessine donc
une barre avec plusieurs : les lignes d'état le long du bord inférieur de l'écran travaillent ensemble. La
plus à gauche dessine la moitié gauche de la barre, la plus à droite la moitié droite, et celles du milieu
une barre vide. Une fenêtre qui en a une autre en dessous reçoit à la place une fine ligne de titre qui
nomme la fenêtre du dessous (`TIMELINE`, `TERMINAL`), comme les en-têtes de panneaux de VS Code. Comme la
barre de la fenêtre courante peut se trouver dans la ligne d'état d'une autre, toutes sont redessinées
quand le curseur ou le mode change.

### Comment Vim dessine une ligne d'état

La ligne d'état de Vim se dessine à partir d'une petite syntaxe écrite dans une seule option, `statusline`. `%f` est le nom du
fichier, `%m` l'indicateur de modification, `%l` et `%c` la ligne et la colonne, `%=` un séparateur qui pousse la suite vers la
droite, et un nom de groupe de surbrillance comme `%#StatusErr#` change la couleur à partir de là.

```vim
set laststatus=2
set statusline=%#StatusMode#\ %{mode()}\ %*%f%m%=Ln\ %l,\ Col\ %c\ 
```

`%{...}` contient une expression Vim script, et une fonction placée après `%!` peut renvoyer toute la chaîne de la ligne d'état. Quand
la ligne d'état de chaque fenêtre est dessinée, cette fonction est appelée pour cette fenêtre, et `g:statusline_winid` y indique
quelle fenêtre est en train d'être dessinée. C'est cette possibilité de renvoyer une chaîne différente par fenêtre qui permet de
réunir les lignes d'état de plusieurs fenêtres en une seule barre, comme plus haut.

## Les marques git sur la barre de défilement

VS Code montre les lignes ajoutées et modifiées sur sa barre de défilement, à l'échelle du fichier entier.
vimzip fait pareil avec une popup par fenêtre, collée à son bord droit et aussi haute qu'elle. Les
modifications du fichier sont ramenées à cette hauteur, et la popup est masquée (transparente) là où il n'y
a pas de marque, pour que le texte dessous reste lisible. Un clic sur une marque saute à la modification.

## Une timeline sous l'arbre

`Space gt` ouvre la Timeline de VS Code : les commits qui ont touché le fichier courant, dans un panneau
sous l'arbre de fichiers. `Enter` sur l'un d'eux ouvre ce que le commit a changé en diff côte à côte, et
`q` dans le diff revient en arrière.

| La timeline sous l'arbre | `Enter` : ce que le commit a changé |
|---|---|
| ![le panneau timeline listant les commits de parse.c](timeline.webp) | ![le diff côte à côte d'un commit](timeline-diff.webp) |

## Les petites choses

- Les noms longs dans l'arbre s'affichent en entier quand la souris s'y pose.
- `Ctrl+v` colle dans les terminaux de vimzip, et les bordures entre fenêtres sont de fines lignes.
- La recherche dans le projet peut partir de la sélection ou du mot sous le curseur, cherché tel quel.
- Le débogueur accepte des points d'arrêt avant le démarrage et montre ses détails dans des popups.
- La taille des panneaux suit l'écran, et des fenêtres serrées ne font pas planter.

## Toutes les touches, groupées par thème

Les touches ajoutées par vimzip sont groupées sous `Space` par thème : `f` chercher, `g` git, `c` code,
`t` terminal, `d` débogage. Là où Vim a déjà une touche pour quelque chose, vimzip l'utilise au lieu d'en
inventer une.

`Space ?` ouvre une page avec toutes les touches. Elle se divise en deux, les touches ajoutées par vimzip
et celles de Vim, chacune groupée par thème, et liste aussi les commandes `:` de Vim et des plugins. L'aide
et le README sont en anglais ; le README reste court et laisse les détails à la page d'aide.

![Space ? : les touches ajoutées par vimzip, par thème](keys.webp)

La version actuelle de toutes les touches est dans [l'article sur les raccourcis](/fr/posts/etc/personal/vimzip/vimzip-keymap/).
Ensuite : [partie 2](/fr/posts/etc/personal/vimzip/vimzip-log/log-2-small-machines/), petites machines et gros fichiers.
