+++
title = "Tous les raccourcis de vimzip, en images"
description = "Toutes les touches que vimzip ajoute à Vim, groupées par thème exactement comme sa page d'aide Space ?, avec des captures de la recherche, des panneaux, de la timeline et du débogueur. Space est la touche leader ; les touches de Vim marchent toujours."
tags = ["vim", "linux", "tools", "cheatsheet"]
updated = 2026-11-29
+++

Voici toutes les touches que [vimzip](/fr/posts/etc/personal/vimzip/vimzip/) ajoute à Vim, au 27 novembre. La liste reprend la
première page de l'aide de vimzip, `Space ?` (ou `F1`), pour que les deux disent toujours la même chose.
Quelques règles couvrent l'essentiel :

- `Space` est la touche leader, et les touches sont groupées sous elle par thème : `f` chercher, `g` git,
  `c` code, `t` terminal, `d` débogage. Maintenez `Space` un instant et un menu montre ce qui peut suivre.
- Toutes les listes prennent les mêmes touches : `Enter` ouvre, `Ctrl+v` à côté, `Ctrl+x` en dessous,
  `q` ferme.
- Les touches de Vim marchent toutes. Elles sont sur la deuxième page de `Space ?`, et les commandes `:`
  sur la troisième.

Le [journal de vimzip](/fr/posts/etc/personal/vimzip/vimzip-log/log-1-vscode-look/) présente les fonctions derrière ces touches.

![vim . : l'arbre, l'éditeur avec une erreur et le blame de ligne, les marques git au bord droit](layout.webp)

## Rechercher

| Touche | Action |
|---|---|
| `Ctrl+p` / `Space ff` | fichier par son nom |
| `Ctrl+Shift+f` / `Space fs` | texte dans le projet · avec une sélection : ce texte |
| `Space fw` | mot sous le curseur |
| `Space fb` / `Space fr` | fichiers ouverts / récents |
| `Space ft` | fonction ou struct par son nom |
| `Space fS` | symbole du serveur de langage |
| `Space fc` / `Ctrl+Shift+h` | remplacer dans le projet · `Enter` remplace, `dd` saute une ligne |
| `Space fp` | ouvrir un autre projet · `Ctrl+a` ajouter (depuis un arbre de dossiers) · `Ctrl+d` retirer · `Ctrl+e` modifier la liste |

*Dans la fenêtre de recherche*

| Touche | Action |
|---|---|
| `Enter` | ouvrir |
| `Ctrl+v` / `Ctrl+x` | ouvrir à côté / en dessous |
| `Ctrl+j` / `Ctrl+k` | résultat suivant / précédent |
| `Tab` | marquer un résultat (plusieurs) |
| `Ctrl+d` / `Ctrl+u` | aperçu une demi-page plus bas / haut |
| `Ctrl+f` / `Ctrl+b` | aperçu une page plus bas / haut |
| `Shift+Down` / `Shift+Up` | aperçu d'une ligne |
| `Ctrl+/` | masquer / afficher l'aperçu |
| `Alt+a` → `Enter` | tous les résultats dans une liste · puis `:cdo s/a/b/g` remplace tout |
| `Esc` | annuler |

| Recherche dans le projet (`Space fs`) | Fichiers par nom (`Ctrl+p`) |
|---|---|
| ![recherche de fork dans le projet, avec l'aperçu](search.webp) | ![recherche floue de fichiers](files.webp) |

## Onglets et enregistrement

| Touche | Action |
|---|---|
| `Tab` / `Shift+Tab` | onglet suivant / précédent |
| clic sur un onglet | y aller |
| `Space q` | fermer l'onglet |
| `Ctrl+s` | enregistrer (sauvegarde auto active aussi) · un nouveau fichier : demande où |

## Panneaux

| Touche | Action |
|---|---|
| `Space e` / `F2` | arbre de fichiers (ouvrir, y aller, fermer) |
| `Ctrl+Shift+e` | arbre de fichiers (touche VS Code) |
| `Space o` / `F3` | plan (fonctions) |
| `Space tt` / `F4` | terminal en bas |
| `Space a` / `Ctrl+Alt+i` | agent IA à droite |
| `Ctrl+w =` | panneaux à leur taille par défaut |
| glisser un bord | redimensionner (la taille est gardée) |

*Dans toutes les listes : recherche, arbre, problèmes*

| Touche | Action |
|---|---|
| `Enter` / `Ctrl+v` / `Ctrl+x` | ouvrir / à côté / en dessous |
| `q` | fermer une liste ou un panneau |
| `Esc` | fermer une recherche ou une popup |

## Dans l'arbre de fichiers

| Touche | Action |
|---|---|
| `Enter` / clic | ouvrir un fichier, ouvrir / fermer un dossier |
| `Ctrl+v` / `Ctrl+x` | ouvrir à côté / en dessous (ou `s` `i`) |
| `go` | ouvrir en restant dans l'arbre |
| `O` / `X` | ouvrir / fermer tous les dossiers en dessous |
| `x` | fermer le dossier où l'on est |
| `p` / `P` | vers le dossier parent / la racine |
| `m` | ajouter, renommer, déplacer, copier, supprimer |
| `I` / `R` | fichiers cachés / rafraîchir |
| `C` / `u` | dossier comme racine / remonter d'un cran |
| `cd` / `CD` | cd dans le dossier / racine au dossier courant |
| `A` | pleine largeur / retour |
| `?` | l'aide de l'arbre |

## Terminal

| Touche | Action |
|---|---|
| `Space ts` / `Space tv` | nouveau terminal en dessous / à côté |
| `Ctrl+w s` / `Ctrl+w v` | (dans un terminal) un de plus |
| `Ctrl+v` | (dans un terminal) coller |
| `Ctrl+s` | (dans un terminal) enregistrer les fichiers |
| `Ctrl+w N` → `y` → `i` | copier : sélectionner, `y`, revenir à la saisie |

![le plan (F3) à droite et un terminal (F4) en bas](panels.webp)

## Code

| Touche | Action |
|---|---|
| `F12` | aller à la définition (comme `gd`) |
| `Ctrl+clic` / `gx` | ouvrir un lien ou fichier:ligne · sur un nom : sa définition |
| `Space ce` | l'erreur de cette ligne en entier |
| `Space cr` | renommer partout (F2 de VS Code) |
| `Space cf` | formater le fichier · (et à l'enregistrement : `.clang-format`...) |
| `Space ca` / `Ctrl+.` | correction rapide à cet endroit |
| `Space cd` / `Alt+F12` | aperçu de la définition |
| souris sur le code | son problème ou sa documentation |
| `Space cp` | problèmes (ou clic sur `E` `W`) |
| `Space cb` / `Ctrl+Shift+b` | construire le projet |
| `Space cl` | serveurs de langage on / off |
| `Space cv` / `Ctrl+Shift+v` | aperçu Markdown à côté |
| clic au bord droit | aller à ce changement |
| `o` | image ou PDF : visionneuse du système |
| `n` / `p` / `t` | PDF : page suivante / précédente, texte |

## Git

| Touche | Action |
|---|---|
| `Space gs` | fenêtre de statut |
| `Space gc` | commit de cette ligne |
| `Space gb` | blame de ligne on / off |
| `Space gB` | blame de tout le fichier |
| `Space gh` | historique de ce fichier · avec une sélection : de ces lignes |
| `Space gl` | graphe de tous les commits |
| `Space gt` | timeline sous l'arbre |
| `Space gd` | comparer avec le dernier commit |
| `Space gp` | aperçu de ce changement |
| `Space ga` / `Space gu` | indexer / annuler ce changement |
| `Space go` | changer de branche (ou clic dessus) |
| `Space gP` / `Space gF` | push / pull |
| `Space mc` / `mi` / `mb` | conflit : actuel / entrant / les deux |
| `]x` / `[x` | conflit suivant / précédent |

## Plusieurs endroits à la fois

| Touche | Action |
|---|---|
| `Ctrl+n` | ce mot (sélection), encore : le suivant |
| `Ctrl+p` / `Ctrl+a` | un de moins / tous dans le fichier |
| `c` / `i` / `a` | tout retaper / taper avant / après |
| `d` / `Esc` | les supprimer / arrêter |

## Dans la fenêtre de statut git (Space gs)

| Touche | Action |
|---|---|
| `s` / `u` / `-` | indexer / désindexer / basculer |
| `=` | montrer le diff sur place |
| `dv` | diff côte à côte |
| `X` | abandonner le changement |
| `cc` / `ca` | commit / modifier le dernier commit |
| `Enter` | ouvrir le fichier |
| `q` | fermer |

## Dans l'historique, le blame, la timeline

| Touche | Action |
|---|---|
| `Enter` / `o` | montrer ce commit |
| `q` | fermer (timeline : retour au fichier) |

![la timeline (Space gt) sous l'arbre, avec le blame de ligne dans l'éditeur](timeline.webp)

## Débogage (gdb)

| Touche | Action |
|---|---|
| `Space dd` / `F5` | démarrer / continuer |
| `Space db` / `F9` | point d'arrêt (aussi avant le départ) |
| `Space dn` / `F10` | ligne suivante |
| `Space di` / `F11` | entrer dans la fonction |
| `Space do` / `Shift+F11` | sortir de la fonction |
| `K` | (en débogage) valeur sous le curseur |
| clic sur `Step`, `Next`… | les boutons au-dessus du source |

![arrêt sur un point d'arrêt : le source et ses boutons à gauche, gdb à droite](debug.webp)

## Plus

| Touche | Action |
|---|---|
| `Space ?` / `F1` | cette aide |
| `Space` puis attendre | un menu des touches qui suivent |

![Space ? : toutes les touches sur trois pages, avec recherche à la frappe](keys.webp)

## Quand une touche ne fait pas ce qu'on attend

Dans Vim, une touche qui se comporte mal est le plus souvent entrée en collision avec un autre mappage, donc la première étape est de
trouver où elle a été définie.

- `:verbose nmap <Space>f` : affiche les mappages du mode normal qui commencent par `Space f`, avec le fichier et la ligne qui ont
  défini chacun. Remplacez `nmap` par `imap`, `vmap` ou `tmap` pour les autres modes.
- Les préfixes qui se chevauchent : si `Space g` et `Space gs` existent tous les deux, après `Space g` Vim attend la touche suivante
  pendant `timeoutlen` (1000 ms par défaut). Une touche qui semble lente à répondre vient en général de cette attente.
- Le délai d'Échap dans les terminaux : dans un terminal, les combinaisons `Alt` et les flèches arrivent sous forme de chaînes qui
  commencent par Échap, donc Vim attend `ttimeoutlen` après un Échap pour les distinguer. Une valeur élevée rend lente la sortie d'un
  mode avec Échap.
- Quand le terminal ne transmet pas une touche : appuyez sur `Ctrl+v` en mode insertion puis sur la touche, et Vim insère exactement
  ce qu'il a reçu. Si rien n'apparaît, c'est que le terminal ou tmux a pris la touche avant lui.

Pour ajouter des mappages dans votre propre configuration, préférez les commandes avec `nore`, comme `nnoremap` : `nmap` réinterprète
son côté droit comme des mappages, ce qui peut s'emmêler avec d'autres mappages et produire un effet inattendu.

## Notes

- Les touches `Ctrl+Shift+…` et `Ctrl+Alt+…` ne marchent que si le terminal les laisse passer. Chacune a une
  alternative en `Space` notée à côté.
- Les réglages vont dans `~/.config/vimzip/vimrc`, lu en dernier. `install.sh` y écrit vos premières réponses.
