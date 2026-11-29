+++
title = "Journal de vimzip 4 : une journée de fonctions VS Code (23 novembre)"
description = "Les couleurs Dark+ de VS Code, les chemins d'include CMake sans toucher au projet, renommer, formater, les corrections rapides, un panneau de problèmes, l'édition multi-curseur, le sticky scroll, les parenthèses colorées, un aperçu Markdown et un démarrage plus rapide, tout le 23 novembre."
tags = ["vim", "tools"]
date = 2026-11-23T10:00:00
+++

Le 23 novembre est la journée la plus chargée de l'histoire de [vimzip](/fr/posts/etc/vimzip/). Elle a
commencé par les corrections qui ont clos la [partie 3](/fr/posts/etc/vimzip-log/log-3-lsp-images/) et
s'est terminée avec l'essentiel de ce qui manque aux gens qui passent de VS Code à Vim.

![main.c : couleurs Dark+, parenthèses colorées selon la profondeur, guides d'indentation, la première ligne de la fonction gardée en haut, et le blame de la ligne](code.png)

## Du code qui ressemble à VS Code

vimzip livre maintenant son propre thème de couleurs, `colors/vimzip.vim`, calqué sur le Dark+ de VS
Code : fonctions, variables, types et constantes ont chacun leur couleur, pas seulement les mots-clés et
les chaînes. Mettre `colorscheme habamax` (ou un autre) dans son vimrc rend l'aspect de Vim, et les thèmes
de la barre d'état restent indépendants.

## CMake sans toucher au projet

En C et C++, clangd doit connaître les chemins d'include et les defines, en général grâce à un
`compile_commands.json` dans le projet. Beaucoup de projets n'en ont pas. vimzip configure maintenant
lui-même les projets CMake, en arrière-plan, la première fois qu'un fichier C/C++ s'ouvre, puis après
l'enregistrement d'un `CMakeLists.txt`. La construction va dans le cache de vimzip, donc le dossier du
projet reste tel quel. Si CMake échoue (un paquet manquant), ou si le projet n'utilise pas CMake du tout,
vimzip se rabat sur les dossiers du projet qui contiennent des en-têtes, comme le chemin d'include par
défaut de VS Code. Le `compile_commands.json` propre au projet passe toujours en premier.
`cmake-language-server` est arrivé le même jour, pour éditer le `CMakeLists.txt` lui-même.

## Éditer comme dans VS Code

Deux pull requests ont apporté l'essentiel de l'éditeur de VS Code en un après-midi :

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

Le second lot concerne la lecture plutôt que la frappe : parenthèses et guillemets qui se ferment seuls,
le mot sous le curseur marqué là où il apparaît ailleurs, guides d'indentation, une popup avec le problème
ou la documentation sous la souris, l'aperçu d'une définition (`Alt+F12`), les symboles du projet selon le
serveur de langage (`Space fS`), le sticky scroll, les parenthèses colorées selon la profondeur et un
aperçu Markdown.

Certaines demandent moins de code qu'on ne croit. Les guides d'indentation sont les `listchars` de Vim :
un `leadmultispace` composé de `│` suivi d'autant d'espaces que la largeur d'indentation du fichier, et
`leadtab` pour les tabulations, si bien que Vim les dessine avec le texte. Le sticky scroll est une popup
en haut de la fenêtre qui contient les lignes ouvrant la fonction, la classe ou le bloc où se trouve la
première ligne affichée.

![Space cv : le README à côté de son aperçu Markdown, image comprise](md.png)

## Les bugs qui sont venus avec

Ajouter autant en une journée dans un seul vimrc de plusieurs milliers de lignes avait un coût prévisible :
des noms se sont télescopés. La fonction derrière `Ctrl+s` avait pris le nom de celle qui enregistre les
sessions, et les sessions ont cessé, sans bruit, d'être enregistrées à la fermeture. Un groupe d'autocmd des
nouvelles aides au défilement portait le nom de celui de la visionneuse d'images, et son `autocmd!` vidait
le groupe de la visionneuse : les images ne s'ouvraient plus. Les deux ont été trouvés et corrigés avant la
fin de la journée.

## Et un démarrage plus rapide

Les derniers commits du jour portaient sur le temps de démarrage. `vim .` est passé de 142 à 103 ms : la
barre d'état n'est dessinée qu'une fois pendant le démarrage, la branche est lue directement dans `.git/HEAD` au lieu de demander à git, le débogueur et la
configuration des serveurs de langage se chargent à la première utilisation, et l'arbre ne force plus de
redessin complet. Ouvrir un seul fichier est passé de 126 à 89 ms en repoussant sa première vérification
et la recherche CMake juste après le premier écran.

Ensuite : [partie 5](/fr/posts/etc/vimzip-log/log-5-pixels-keys-scroll/), de vrais pixels, des touches
qu'on retrouve et un défilement fluide.
