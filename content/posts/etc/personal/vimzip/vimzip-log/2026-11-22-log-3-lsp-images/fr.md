+++
title = "Journal de vimzip 3 : serveurs de langage, images et CP949"
description = "Des serveurs de langage pour Rust, Python, Go, TypeScript et d'autres derrière un interrupteur :Lsp, des images et des PDF ouverts comme n'importe quel fichier grâce à un petit outil en Go, et l'enregistrement de fichiers coréens en CP949 avec GNU libiconv."
tags = ["vim", "tools"]
date = 2026-11-22T10:00:00
+++

Cette partie porte sur les fichiers que [vimzip](/fr/posts/etc/personal/vimzip/vimzip/) sait traiter : du code dans plus
de langages, des images et des PDF, et du texte dans d'anciens encodages.

## Des serveurs de langage au-delà du C

ALE parle déjà le protocole des serveurs de langage, donc prendre en charge un langage tient surtout dans
une ligne de table : les serveurs à essayer dans l'ordre et comment les installer. clangd pour C/C++,
rust-analyzer, pyright ou pylsp pour Python, gopls, le SDK Dart pour Dart et Flutter, tsserver,
lua-language-server, bash-language-server et zls. Celui qui est installé est utilisé, sans configuration.
Sans aucun, vimzip se rabat sur les tags.

`:Lsp` (ou `Space cl`) les liste avec ce qui manque et comment l'obtenir. `Enter` en allume ou en éteint
un, `:Lsp rust off` le fait directement, et le choix est gardé dans `~/.config/vimzip/lsp.json`. Les
serveurs s'arrêtent quand on change de projet, pour ne pas s'accumuler.

![:Lsp : pyright et tsserver trouvés, les autres avec leur commande d'installation](lsp.webp)

Avec un serveur actif, on obtient ses erreurs à l'enregistrement, `gd`, `gr`, `K` et la complétion. Ici,
pyright repère un seul `Sample` passé là où une `list[Sample]` est attendue, et `Space ce` montre le message
en entier :

![l'erreur complète de pyright, sous la ligne concernée](pyerr.webp)

## Des images et des PDF dans un terminal

Ouvrir `logo.png` dans Vim affiche d'habitude un écran de binaire. Dans vimzip, images et PDF s'ouvrent
comme n'importe quel fichier (depuis l'arbre, `Ctrl+p`, `:e`) dans un onglet en lecture seule. Vim ne sait
pas dessiner de pixels, alors un petit programme en Go, `vimzip-view`, s'occupe du décodage. Il ajuste
l'image aux cellules de la fenêtre et sort chaque rangée en suites de **demi-blocs** : le caractère `▀`,
avec sa couleur de texte réglée sur le pixel du haut et son fond sur celui du bas, soit deux pixels carrés
par cellule. Vim transforme ces suites en couleurs et redessine l'image quand la fenêtre change de taille.
Un PDF s'ouvre en texte (via `pdftotext` s'il est installé), qu'on peut lire, chercher et copier. `o`
confie le fichier à la visionneuse du système.

![og.png dessinée en demi-blocs : deux pixels par cellule, le repli qui marche partout](image.webp)

Chaque couleur demande un groupe de surlignage, et Vim n'en a qu'environ 20 000 (au-delà, il échoue avec
`E849`) : quelques images très colorées en pleine couleur les épuiseraient. Les couleurs sont donc
arrondies à 16 niveaux par canal, et les moitiés haute et basse d'une cellule reçoivent chacune une
propriété de texte, que Vim combine : un groupe par couleur au lieu d'un par paire de couleurs. Les images
venant de git (dans la timeline, ou `Space gd` contre le dernier commit) sont dessinées côte à côte comme
un diff.

## Enregistrer un fichier en CP949

Les fichiers coréens écrits sous Windows sont souvent en CP949 ou EUC-KR. Un Vim statique lié à musl les
ouvre très bien, puis refuse de les enregistrer avec `E213: Cannot convert`, parce que l'`iconv` de musl
sait *lire* les encodages CJK mais pas les écrire. La construction de vimzip compile donc GNU libiconv en
statique et y lie Vim, avec une liste de miroirs GNU de secours quand ftp.gnu.org ne répond pas. Les
fichiers CP949, EUC-KR, Shift-JIS et GBK s'enregistrent dans leur propre encodage.

## Les petites choses

- Chercher un texte qui n'est pas une regex valide (`foo(`, `a[i]`) le trouve tel qu'il est tapé.
- Renommer ou supprimer un fichier dans l'arbre emporte son onglet, et les fichiers supprimés ne
  reviennent pas en onglets.
- Les listes quickfix et location restent hors de la barre d'onglets.
- La timeline gère les noms de fichiers non ASCII, et l'enregistrement automatique signale un échec.

Ensuite : [partie 4](/fr/posts/etc/personal/vimzip/vimzip-log/log-4-vscode-features/), les fonctions d'édition de VS Code.
