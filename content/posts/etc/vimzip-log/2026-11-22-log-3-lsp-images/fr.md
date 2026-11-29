+++
title = "Journal de vimzip 3 : serveurs de langage, images et CP949 (22 novembre)"
description = "Une journée : des serveurs de langage pour Rust, Python, Go, TypeScript et d'autres derrière un interrupteur :Lsp, des images et des PDF ouverts comme n'importe quel fichier grâce à un petit outil en Go, l'enregistrement de fichiers coréens en CP949 avec GNU libiconv, et une longue série de corrections."
tags = ["vim", "tools"]
date = 2026-11-22T10:00:00
+++

Après la [partie 2](/fr/posts/etc/vimzip-log/log-2-small-machines/), le dépôt est resté calme quatre
jours, puis le 22 novembre a vu onze pull requests fusionnées. Trois choses de cette journée méritent
qu'on s'y arrête.

## Des serveurs de langage au-delà du C

Jusque-là, [vimzip](/fr/posts/etc/vimzip/) ne connaissait qu'un serveur de langage, clangd, et se
rabattait sur les tags partout ailleurs. ALE parle déjà le protocole, donc le travail tenait surtout dans
une table : pour chaque langage, les serveurs à essayer dans l'ordre et comment les installer. clangd pour
C/C++, rust-analyzer, pyright ou pylsp pour Python, gopls, le SDK Dart pour Dart et Flutter, tsserver,
lua-language-server, bash-language-server, zls, et plus tard cmake-language-server. Celui qui est installé
est utilisé, sans configuration.

`:Lsp` (ou `Space cl`) les liste avec ce qui manque et comment l'obtenir. `Enter` en allume ou en éteint
un, `:Lsp rust off` le fait directement, et le choix est gardé dans `~/.config/vimzip/lsp.json`. Les
serveurs s'arrêtent quand on change de projet, pour ne pas s'accumuler.

![:Lsp : pyright et tsserver trouvés, les autres avec leur commande d'installation](lsp.png)

Avec un serveur actif, on obtient ses erreurs à l'enregistrement, `gd`, `gr`, `K` et la complétion. Ici,
pyright repère un seul `Sample` passé là où une `list[Sample]` était attendue, et `Space ce` montre le message en
entier :

![l'erreur complète de pyright, sous la ligne concernée](pyerr.png)

Le lendemain, le repli sans serveur s'est aussi élargi : `gd`, la recherche de symboles et les mots du
projet marchent dans les projets Ruby, PHP, Kotlin, C# et d'autres, grâce à ctags.

## Des images et des PDF dans un terminal

Ouvrir `logo.png` dans Vim affiche d'habitude un écran de binaire. Maintenant, images et PDF s'ouvrent
comme n'importe quel fichier (depuis l'arbre, `Ctrl+p`, `:e`) dans un onglet en lecture seule. Vim ne sait
pas dessiner de pixels, alors un petit programme en Go, `vimzip-view`, s'occupe du décodage. Il ajuste
l'image aux cellules de la fenêtre et sort chaque rangée en suites de **demi-blocs** : le caractère `▀`,
avec sa couleur de texte réglée sur le pixel du haut et son fond sur celui du bas, soit deux pixels carrés
par cellule. Vim transforme ces suites en couleurs et redessine l'image quand la fenêtre change de taille.
Un PDF s'ouvre en texte (via `pdftotext` s'il est installé), qu'on peut lire, chercher et copier. `o`
confie le fichier à la visionneuse du système.

![og.png dessinée en demi-blocs : deux pixels par cellule, le repli qui marche partout](image.png)

Chaque couleur demande un groupe de surlignage, et Vim n'en a qu'environ 20 000 : quelques images très
colorées en pleine couleur les épuisaient et échouaient avec `E849`. Les couleurs sont désormais arrondies
à 16 niveaux par canal, et les moitiés haute et basse d'une cellule reçoivent chacune une propriété de
texte, que Vim combine : un groupe par couleur au lieu d'un par paire de couleurs. Les images venant de git (dans la timeline, ou `Space gd` contre le dernier commit) sont
dessinées côte à côte comme un diff.

C'était la première version. Deux jours plus tard, elle a appris les vrais pixels, dans la [partie 5](/fr/posts/etc/vimzip-log/log-5-pixels-keys-scroll/).

## Enregistrer un fichier en CP949

Les fichiers coréens écrits sous Windows sont souvent en CP949 ou EUC-KR. vimzip les ouvrait très bien,
puis refusait de les enregistrer avec `E213: Cannot convert`. La cause était le binaire statique : vimzip
est lié à musl, et l'`iconv` de musl sait *lire* les encodages CJK mais pas les écrire. La construction
compile maintenant GNU libiconv en statique et y lie Vim, avec une liste de miroirs GNU de secours quand
ftp.gnu.org ne répond pas. Les fichiers CP949, EUC-KR, Shift-JIS et GBK s'enregistrent dans leur propre
encodage.

## La longue traîne

La plupart des pull requests du 22 et du matin du 23 étaient des corrections trouvées en se servant
vraiment de l'outil.
Un échantillon :

- Chercher un texte qui n'est pas une regex valide (`foo(`, `a[i]`) le trouve tel qu'il est tapé.
- Renommer ou supprimer un fichier dans l'arbre emporte son onglet, et les fichiers supprimés ne
  reviennent plus en onglets.
- Un fichier sans saut de ligne final est enregistré sans, et un fichier rouvert reprend là où on l'avait laissé.
- `Tab` et `>>` indentent comme le fait déjà le fichier, espaces ou tabulations.
- `Ctrl+a` sur `007` donne `008`, et non l'octal `010`.
- Les listes quickfix et location restent hors de la barre d'onglets, et `:e` sur un dossier l'ouvre dans l'arbre.

Ensuite : [partie 4](/fr/posts/etc/vimzip-log/log-4-vscode-features/), le jour où la plupart des
fonctions d'édition de VS Code sont arrivées.
