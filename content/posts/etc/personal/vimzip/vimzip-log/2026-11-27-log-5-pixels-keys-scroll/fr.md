+++
title = "Journal de vimzip 5 : de vrais pixels, des touches qu'on retrouve, un défilement fluide"
description = "Des images et des pages de PDF en vrais pixels grâce à sixel et kitty, les octants d'Unicode 16 pour GNOME Terminal, un écran d'accueil et un menu Space pour découvrir les touches, un installateur qui pose des questions, et quatre patchs à Vim lui-même pour un défilement fluide dans Konsole."
tags = ["vim", "linux", "tools"]
date = 2026-11-27T10:00:00
+++

Cette partie porte sur la finition de [vimzip](/fr/posts/etc/personal/vimzip/vimzip/) : des images qui ressemblent à des
images, des touches qu'on trouve sans rien lire d'abord, et un défilement qui paraît fluide.

## De vrais pixels

Les demi-blocs, deux pixels par cellule, marchent dans n'importe quel terminal. Les terminaux capables de
dessiner de vrais pixels en reçoivent :

- sixel, dans les terminaux qui annoncent à Vim qu'ils le gèrent : Windows Terminal, Konsole, WezTerm,
  foot, xterm, et GNOME Terminal ou Terminator quand leur VTE est compilé avec ;
- le protocole graphique de kitty, dans kitty et Ghostty.

`vimzip-view` encode l'image pour la taille de cellule annoncée par le terminal. Le plus dur est côté Vim :
une image sixel est dessinée *par-dessus* l'écran de Vim, qui ne sait pas qu'elle est là. Le moindre
redessin l'effacerait, donc vimzip la redessine dès que les fenêtres, leur défilement ou une popup
par-dessus changent. Les PDF fonctionnent de la même façon : avec `pdftoppm` (poppler) installé, leurs
pages s'affichent comme des images, `n` / `p` tournent les pages et `t` passe au texte.

Les terminaux sans pixels ont aussi une option plus fine. Unicode 16 ajoute les octants, des caractères
qui divisent une cellule en 2 × 4 parties, quatre fois plus fins que les demi-blocs. VTE 0.80 est la
première version qui les dessine elle-même au lieu de compter sur la police, donc GNOME Terminal et
Terminator ont des octants. Tout le reste, tmux compris, garde les demi-blocs. L'aperçu Markdown utilise
la même visionneuse pour les images qu'il référence.

### Ce qui distingue sixel du protocole kitty

Les deux envoient des images au terminal sous forme de séquences d'échappement, mais ils partent d'endroits assez différents.

| | sixel | protocole graphique kitty |
|---|---|---|
| Origine | Terminaux et imprimantes DEC des années 1980 | Le terminal kitty, vers 2017 |
| Données | Format à palette qui écrit des numéros de couleur par bandes de six pixels de haut | PNG ou RGB(A) brut, encodé en base64 |
| Couleur | Limitée par la taille de la palette (en général 256 couleurs) | Couleurs vraies et transparence |
| Après le dessin | Traité comme du texte à l'écran, disparaît quand on écrit par-dessus | Gardé sous un identifiant d'image, peut être déplacé ou effacé |

sixel est ancien mais largement pris en charge, alors que le protocole kitty permet d'envoyer une image une fois puis de la replacer par
son identifiant, ce qui est bien plus efficace quand la même image doit être redessinée souvent, comme pendant un défilement. On vérifie
en général qu'un terminal prend en charge sixel en cherchant un `4` dans la réponse à la requête Primary Device Attributes
(`ESC [ c`), et le protocole kitty en envoyant une petite commande de requête pour voir si une réponse revient.

## Les mêmes touches partout

Chaque liste prend les mêmes touches : `Enter` ouvre, `Ctrl+v` ouvre à côté, `Ctrl+x` en dessous, et `q`
ferme. C'est vrai pour les recherches, l'arbre de fichiers, les problèmes, une définition en aperçu et la
liste des symboles. Et `Ctrl+clic` (ou `gx`) marche sur tout ce qui pointe quelque part : un lien s'ouvre
dans le navigateur, un nom de fichier avec une position (`src/main.c:12:5`, une traceback Python, les chemins
`a/` et `b/` d'un diff) s'ouvre à cette ligne, dans un fichier ou dans un terminal, et un nom dans le code
saute à sa définition.

## Des touches qu'on retrouve

Ranger les touches sous `Space ?` n'aide que si l'on sait que `Space ?` existe. Il y a donc quatre
entrées. Le premier démarrage affiche un accueil avec les quelques touches pour commencer. Un éditeur vide
en liste quelques-unes. `F1` ouvre l'aide complète, comme dans la plupart des programmes. Et maintenir
`Space` un instant ouvre un menu de ce qui peut suivre, comme les utilisateurs de VS Code s'y attendent
pour une touche leader.

| Le premier démarrage | `Space`, puis attendre |
|---|---|
| ![la popup d'accueil au premier démarrage](welcome.webp) | ![le menu Space listant les groupes de touches](menu.webp) |

## Un installateur qui pose des questions

`install.sh` pose quelques questions, et `Enter` garde la réponse habituelle pour chacune. Lancer vimzip
comme `vim` (en liant `vim`, `vi`, `view` et `vimdiff`), ou comme `vimzip` en laissant votre Vim
tranquille. Git et les autres programmes doivent-ils l'ouvrir (`EDITOR`, `VISUAL`) ? Puis le thème de la
barre d'état, la fermeture des parenthèses, le formatage à l'enregistrement, le blame de ligne et l'agent
IA de `Space a`. Les réponses vont dans `~/.config/vimzip/vimrc` et dans le fichier rc du shell (bash, zsh
ou fish). `--yes` prend tous les choix par défaut sans demander. `--uninstall` retire tout, et si un
programme nommé `vim` occupait déjà la place du lien, il est gardé à côté et remis en place à la
désinstallation.

## Un défilement fluide, jusque dans le source de Vim

Défiler au pavé tactile dans Konsole paraît être un détail. Pour que ce soit fluide, il faut des
changements côté vimzip et dans le code C de Vim.

Côté vimzip : un pavé tactile envoie ses crans de molette de façon irrégulière, de 0 à 5 par image dans
Konsole, si bien que suivre les crans tels qu'ils arrivent fait sauter le texte de 0 à 15 lignes. vimzip
additionne les crans et déplace la fenêtre sous la souris d'un tiers de la distance restante toutes les
16 ms. Les parenthèses colorées et les lignes collantes suivent dans la même image, en réutilisant leurs
résultats de l'étape précédente au lieu de chercher à nouveau au-dessus de la fenêtre (6 ms par étape au
lieu de 8 dans une longue fonction).

Ça ne suffit pas à soi seul, à cause de la façon dont Konsole décide qu'une image est finie : il affiche
l'écran environ 10 ms après l'arrêt de la sortie. Vim a quatre habitudes qui contrarient ça, et vimzip
embarque un patch pour chacune :

```c
-#define OUT_SIZE	8191
+// Enough for a whole screen update: written while it was drawn, 8 KB at a time,
+// a frame came out over several msec, and a terminal that shows the screen
+// 10 msec after output stops (Konsole) showed two frames as one.
+#define OUT_SIZE	65535
```

- Une écriture par image. Le tampon de sortie de Vim fait 8 Ko, donc une mise à jour complète de
  l'écran part en morceaux sur plusieurs millisecondes, et Konsole fusionne deux images en une. Le patch
  le porte à 64 Ko.
- Rien envoyé pour rien. Un mapping ou un timer qui cache puis réaffiche le curseur sans rien dessiner
  entre les deux produit quand même de la sortie, 100 fois par seconde avec un pavé tactile, ce qui fait
  attendre Konsole 40 ms par image : 25 images par seconde. Avec le patch, Vim n'envoie rien dans ce cas.
- Les crans dans une seule image. Les crans arrivant plus vite qu'une image (un pavé tactile toutes les
  7 ms) déclenchent chacun un redessin. Le patch les additionne en un seul, ce qui divise par deux la
  sortie et le CPU.
- Défiler à côté de l'arbre et sous les popups. Vim redessine chaque ligne quand une fenêtre voisine
  d'une autre défile, ou quand des popups (lignes collantes, marques git) la recouvrent. Le patch lui fait
  déplacer les lignes à la place : deux à trois fois moins de sortie par cran dans les terminaux sans marges
  gauche/droite, comme Konsole.

Avec des images espacées d'au moins 13 ms, Konsole affiche 50 images par seconde pendant le défilement
plutôt que 30. Les patchs sont dans `patches/vim/` et appliqués à la construction.

## Où on en est

vimzip tient dans une seule archive de 22 Mo qui se décompresse en 77 Mo et ne demande rien à l'hôte.
`vim .` s'ouvre en environ 0,15 s avec environ 18 Mo de mémoire, et en environ 0,23 s sur les 190 000
fichiers de LLVM. Le vimrc derrière fait environ 6 100 lignes. [L'article sur les raccourcis](/fr/posts/etc/personal/vimzip/vimzip-keymap/)
contient toutes les touches.
