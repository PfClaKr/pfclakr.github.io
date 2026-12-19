+++
title = "Journal de vimzip 4 : les fonctions d'édition de VS Code"
description = "Les couleurs Dark+ de VS Code, les chemins d'include CMake sans toucher au projet, renommer, formater, les corrections rapides, un panneau de problèmes, l'édition multi-curseur, le sticky scroll, les parenthèses colorées, un aperçu Markdown et un démarrage rapide."
tags = ["vim", "tools"]
date = 2026-11-23T10:00:00
+++

Cette partie porte sur l'éditeur lui-même : ce qui manque le plus aux gens qui passent de VS Code à Vim,
et comment [vimzip](/fr/posts/etc/personal/vimzip/vimzip/) le fournit.

![main.c : couleurs Dark+, parenthèses colorées selon la profondeur, guides d'indentation, la première ligne de la fonction gardée en haut, et le blame de la ligne](code.webp)

## Du code qui ressemble à VS Code

vimzip livre son propre thème de couleurs, `colors/vimzip.vim`, calqué sur le Dark+ de VS Code :
fonctions, variables, types et constantes ont chacun leur couleur, pas seulement les mots-clés et les
chaînes. Mettre `colorscheme habamax` (ou un autre) dans son vimrc rend l'aspect de Vim, et les thèmes de
la barre d'état restent indépendants.

## CMake sans toucher au projet

En C et C++, clangd doit connaître les chemins d'include et les defines, en général grâce à un
`compile_commands.json` dans le projet. Beaucoup de projets n'en ont pas. vimzip configure lui-même les
projets CMake, en arrière-plan, la première fois qu'un fichier C/C++ s'ouvre, puis de nouveau après
l'enregistrement d'un `CMakeLists.txt`. La construction va dans le cache de vimzip, donc le dossier du projet reste tel
quel. Si CMake échoue (un paquet manquant), ou si le projet n'utilise pas CMake du tout, vimzip se rabat
sur les dossiers du projet qui contiennent des en-têtes, comme le chemin d'include par défaut de VS Code.
Le `compile_commands.json` propre au projet passe toujours en premier, et `cmake-language-server` aide à
éditer le `CMakeLists.txt` lui-même.

### Ce que contient compile_commands.json

`compile_commands.json` est une liste qui indique, fichier par fichier, « dans quel répertoire et avec quelle commande ce fichier
est compilé », et clangd y reprend tels quels les chemins d'inclusion, les define et la norme du langage.

```json
[
  {
    "directory": "/src/app/build",
    "file": "/src/app/src/main.c",
    "arguments": ["cc", "-I../include", "-DDEBUG=1", "-std=c11", "-c", "../src/main.c"]
  }
]
```

Chaque outil de construction le produit à sa façon. CMake l'écrit dans le répertoire de build quand on le configure avec
`-DCMAKE_EXPORT_COMPILE_COMMANDS=ON`, et Meson l'y met sans qu'on le demande. Pour un projet avec un simple Makefile, une approche
courante consiste à envelopper une compilation, comme avec `bear -- make`, pour recueillir les commandes de compilateur réellement
exécutées. clangd cherche le fichier dans les répertoires parents du fichier source et dans un `build/` en dessous, donc on lie souvent
le fichier généré dans le répertoire de build à la racine du projet.

## Éditer comme dans VS Code

| VS Code | vimzip |
|---|---|
| F2 renommer | `Space cr`, via le serveur de langage, ou le mot dans ce fichier sans serveur |
| Formater, formater à l'enregistrement | `Space cf` ; à l'enregistrement quand le projet a les réglages de son formateur (`.clang-format`, `.prettierrc`, `rustfmt.toml`, `[tool.ruff.format]`...) |
| `Ctrl+.` correction rapide | `Ctrl+.` / `Space ca` |
| Panneau des problèmes | `Space cp`, ou un clic sur `E` / `W` dans la barre d'état |
| `Ctrl+Shift+b` construire | `Ctrl+Shift+b` / `Space cb` : CMake, make, cargo, go, zig ou npm, les erreurs rejoignent les problèmes |
| Remplacer dans les fichiers | `Ctrl+Shift+h` / `Space fc` : chaque modification listée d'abord, `Enter` remplace, `dd` en saute une |
| `Ctrl+d`, multi-curseur | `Ctrl+n` (le `Ctrl+d` de Vim reste la demi-page vers le bas), puis `c` les retape toutes |
| Boutons de conflit de fusion | `Space mc` / `mi` / `mb` prennent l'actuel, l'entrant ou les deux, `]x` / `[x` passent d'un conflit à l'autre |
| Choix de branche, push, pull | `Space go` (ou un clic sur la branche), `Space gP`, `Space gF` |

Il y a aussi ce qui aide à lire plutôt qu'à taper : parenthèses et guillemets qui se ferment seuls, le mot
sous le curseur marqué là où il apparaît ailleurs, guides d'indentation, une popup avec le problème ou la
documentation sous la souris, l'aperçu d'une définition (`Alt+F12`), les symboles du projet selon le
serveur de langage (`Space fS`), le sticky scroll, les parenthèses colorées selon la profondeur et un
aperçu Markdown.

Certaines demandent moins de code qu'on ne croit. Les guides d'indentation sont les `listchars` de Vim :
un `leadmultispace` composé de `│` suivi d'autant d'espaces que la largeur d'indentation du fichier, et
`leadtab` pour les tabulations, si bien que Vim les dessine avec le texte. Le sticky scroll est une popup
en haut de la fenêtre qui contient les lignes ouvrant la fonction, la classe ou le bloc où se trouve la
première ligne affichée.

![Space cv : le README à côté de son aperçu Markdown, image comprise](md.webp)

## Les petites choses

- Sans serveur de langage, `gd`, la recherche de symboles et les mots du projet marchent dans les projets
  Ruby, PHP, Kotlin, C# et d'autres, grâce à ctags.
- Un fichier sans saut de ligne final est enregistré sans.
- `Tab` et `>>` indentent comme le fait déjà le fichier, espaces ou tabulations.
- `Ctrl+a` sur `007` donne `008`, et non l'octal `010`.
- `:e` sur un dossier l'ouvre dans l'arbre.

## Un démarrage rapide

Tout cela se charge sans rendre Vim lent à ouvrir. `vim .` démarre en environ 0,1 s : la barre d'état
n'est dessinée qu'une fois pendant le démarrage, la branche est lue directement dans `.git/HEAD` au lieu
de demander à git, le débogueur et la configuration des serveurs de langage se chargent à la première
utilisation, et l'arbre ne force pas de redessin complet. Ouvrir un seul fichier est encore un peu plus
rapide, parce que sa première vérification et la recherche CMake attendent juste après le premier écran.

Ensuite : [partie 5](/fr/posts/etc/personal/vimzip/vimzip-log/log-5-pixels-keys-scroll/), de vrais pixels, des touches
qu'on retrouve et un défilement fluide.
