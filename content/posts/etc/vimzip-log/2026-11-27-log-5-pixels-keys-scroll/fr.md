+++
title = "Journal de vimzip 5 : de vrais pixels, des touches qu'on retrouve, un défilement fluide (24–27 novembre)"
description = "Des images et des pages de PDF en vrais pixels grâce à sixel et kitty, les octants d'Unicode 16 pour GNOME Terminal, un écran d'accueil et un menu Space pour découvrir les touches, un installateur qui pose des questions, et quatre patchs à Vim lui-même pour un défilement fluide dans Konsole."
tags = ["vim", "linux", "tools"]
date = 2026-11-27T10:00:00
+++

La dernière étape de cette série, c'est la finition : des choses qui marchaient déjà après la
[partie 4](/fr/posts/etc/vimzip-log/log-4-vscode-features/), mais qui pouvaient être plus belles, plus faciles
à découvrir ou plus fluides.

## De vrais pixels

La visionneuse d'images de la [partie 3](/fr/posts/etc/vimzip-log/log-3-lsp-images/) dessinait des
demi-blocs, deux pixels par cellule. Le 24 novembre, elle a appris à dessiner de vrais pixels dans les
terminaux qui en sont capables :

- **sixel**, dans les terminaux qui annoncent à Vim qu'ils le gèrent : Windows Terminal, Konsole, WezTerm,
  foot, xterm, et GNOME Terminal ou Terminator quand leur VTE est compilé avec ;
- **le protocole graphique de kitty**, dans kitty et Ghostty.

`vimzip-view` encode l'image pour la taille de cellule annoncée par le terminal. Le plus dur est côté Vim :
une image sixel est dessinée *par-dessus* l'écran de Vim, qui ne sait pas qu'elle est là. Le moindre
redessin l'effacerait, donc vimzip la redessine dès que les fenêtres, leur défilement ou une popup
par-dessus changent. Les PDF ont eu le même traitement : avec `pdftoppm` (poppler) installé, leurs pages
s'affichent comme des images, `n` / `p` tournent les pages et `t` passe au texte.

Les terminaux sans pixels y gagnent aussi. Unicode 16 a ajouté les **octants**, des caractères qui divisent
une cellule en 2 × 4 parties, quatre fois plus fins que les demi-blocs. VTE 0.80 est la première version qui
les dessine elle-même au lieu de compter sur la police, donc GNOME Terminal et Terminator ont maintenant des
octants. Tout le reste, tmux compris, garde les demi-blocs. L'aperçu Markdown utilise la même visionneuse
pour les images qu'il référence.

## Les mêmes touches partout

Chaque liste prend désormais les mêmes touches : `Enter` ouvre, `Ctrl+v` ouvre à côté, `Ctrl+x` en dessous,
et `q` ferme. C'est vrai pour les recherches, l'arbre de fichiers, les problèmes, une définition en aperçu et
la liste des symboles. Et `Ctrl+clic` (ou `gx`) marche sur tout ce qui pointe quelque part : un lien s'ouvre
dans le navigateur, un nom de fichier avec une position (`src/main.c:12:5`, une traceback Python, les chemins
`a/` et `b/` d'un diff) s'ouvre à cette ligne, dans un fichier ou dans un terminal, et un nom dans le code
saute à sa définition.

## Des touches qu'on retrouve

Après la [partie 1](/fr/posts/etc/vimzip-log/log-1-vscode-look/), les touches avaient une logique, mais il
fallait encore savoir que `Space ?` existait. Le 24 novembre a ajouté quatre entrées. Le premier démarrage
affiche un accueil avec les quelques touches pour commencer. Un éditeur vide en liste quelques-unes. `F1`
ouvre l'aide complète, comme dans la plupart des programmes. Et maintenir `Space` un instant ouvre un menu de
ce qui peut suivre, comme les utilisateurs de VS Code s'y attendent pour une touche leader.

| Le premier démarrage | `Space`, puis attendre |
|---|---|
| ![la popup d'accueil au premier démarrage](welcome.png) | ![le menu Space listant les groupes de touches](menu.png) |

## Un installateur qui pose des questions

`install.sh` se contentait de créer un lien symbolique. Il pose maintenant quelques questions, et `Enter`
garde la réponse habituelle pour chacune. Lancer vimzip comme `vim` (en liant `vim`, `vi`, `view` et
`vimdiff`), ou comme `vimzip` en laissant votre Vim tranquille. Git et les autres programmes doivent-ils
l'ouvrir (`EDITOR`, `VISUAL`) ? Puis le thème de la barre d'état, la fermeture des parenthèses, le formatage
à l'enregistrement, le blame de ligne et l'agent IA de `Space a`. Les réponses vont dans
`~/.config/vimzip/vimrc` et dans le fichier rc du shell (bash, zsh ou fish). `--yes` prend tous les choix
par défaut sans demander. `--uninstall` retire tout, et si un programme nommé `vim` occupait déjà la place
du lien, il est gardé à côté et remis en place à la désinstallation.

## Un défilement fluide, jusque dans le source de Vim

Les trois derniers jours sont passés sur quelque chose qui paraît petit : défiler au pavé tactile dans
Konsole. Ça saccadait, et la correction est allée jusque dans le code C de Vim.

D'abord, côté vimzip. Un pavé tactile envoie ses crans de molette de façon irrégulière, de 0 à 5 par image
dans Konsole, si bien que le texte sautait de 0 à 15 lignes. vimzip additionne maintenant les crans et
déplace la fenêtre sous la souris d'un tiers de la distance restante toutes les 16 ms. Les parenthèses
colorées et les lignes collantes suivent dans la même image, en réutilisant leurs résultats de l'étape
précédente au lieu de chercher à nouveau au-dessus de la fenêtre (8 ms par étape ramenées à 6 dans une
longue fonction).

Ça ne suffisait pas, à cause de la façon dont Konsole décide qu'une image est finie : il affiche l'écran
environ 10 ms après l'arrêt de la sortie. Vim avait quatre habitudes qui contrariaient ça, et vimzip
embarque maintenant un patch pour chacune :

```c
-#define OUT_SIZE	8191
+// Enough for a whole screen update: written while it was drawn, 8 KB at a time,
+// a frame came out over several msec, and a terminal that shows the screen
+// 10 msec after output stops (Konsole) showed two frames as one.
+#define OUT_SIZE	65535
```

- **Une écriture par image.** Le tampon de sortie de Vim faisait 8 Ko, donc une mise à jour complète de
  l'écran partait en morceaux sur plusieurs millisecondes, et Konsole fusionnait deux images en une.
- **Rien envoyé pour rien.** Un mapping ou un timer qui cachait puis réaffichait le curseur sans rien
  dessiner entre les deux produisait quand même de la sortie, 100 fois par seconde avec un pavé tactile, et
  faisait attendre Konsole 40 ms par image : 25 images par seconde.
- **Les crans dans une seule image.** Les crans arrivant plus vite qu'une image (un pavé tactile toutes les
  7 ms) déclenchaient chacun un redessin. Ils s'additionnent maintenant en un seul, ce qui divise par deux la
  sortie et le CPU.
- **Défiler à côté de l'arbre et sous les popups.** Vim redessinait chaque ligne quand une fenêtre voisine
  d'une autre défilait, ou quand des popups (lignes collantes, marques git) la recouvraient. Le patch lui fait
  déplacer les lignes à la place : deux à trois fois moins de sortie par cran dans les terminaux sans marges
  gauche/droite, comme Konsole.

Avec des images espacées d'au moins 13 ms, Konsole affiche maintenant 50 images par seconde pendant le
défilement au lieu de 30. Les patchs sont dans `patches/vim/`, appliqués à la construction en attendant que
Vim ait ses propres corrections.

## Où on en est

Dix-huit jours et 217 commits après le [premier article](/fr/posts/etc/vimzip/), le vimrc est passé
d'environ 600 lignes à 6 100. C'est toujours une seule archive de 22 Mo qui se décompresse en 77 Mo, ne
demande rien à l'hôte et ouvre `vim .` en environ 0,15 s avec environ 18 Mo de mémoire (environ 0,23 s sur
les 190 000 fichiers de LLVM). [L'article sur les raccourcis](/fr/posts/etc/vimzip-keymap/) contient toutes
les touches à jour.
