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

### Ce qu'échange le protocole des serveurs de langage

Le Language Server Protocol (LSP) est une convention selon laquelle un éditeur et un serveur de langage échangent des messages
JSON-RPC sur l'entrée et la sortie standard. Chaque message porte un en-tête `Content-Length`, un peu comme en HTTP, suivi d'une ligne
vide et du corps JSON.

```text
Content-Length: 151

{"jsonrpc":"2.0","id":1,"method":"textDocument/definition","params":{"textDocument":{"uri":"file:///src/main.c"},"position":{"line":11,"character":4}}}
```

Le déroulement est à peu près le suivant. L'éditeur annonce ce qu'il sait faire avec `initialize`, le serveur répond avec ce qu'il
sait faire, puis l'éditeur envoie `textDocument/didOpen` à l'ouverture d'un fichier et `didChange` à chaque modification. Aller à la
définition ou compléter sont des requêtes que l'éditeur pose et auxquelles le serveur répond, tandis que la liste des erreurs est une
notification que le serveur pousse de lui-même avec `textDocument/publishDiagnostics` chaque fois qu'une analyse se termine. Comme
l'éditeur et le langage sont séparés ainsi, un éditeur qui implémente ce seul protocole prend en charge tous les langages qui ont un
serveur.

## Des images et des PDF dans un terminal

Ouvrir `logo.png` dans Vim affiche d'habitude un écran de binaire. Dans vimzip, images et PDF s'ouvrent
comme n'importe quel fichier (depuis l'arbre, `Ctrl+p`, `:e`) dans un onglet en lecture seule. Vim ne sait
pas dessiner de pixels, alors un petit programme en Go, `vimzip-view`, s'occupe du décodage. Il ajuste
l'image aux cellules de la fenêtre et sort chaque rangée en suites de demi-blocs : le caractère `▀`,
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

### Ce qui distingue CP949 d'EUC-KR

EUC-KR encode le jeu de caractères KS X 1001, qui ne contient que les 2 350 syllabes hangeul les plus courantes, si bien que des
caractères comme « 똠 » ou « 햏 » ne peuvent pas s'y écrire. Les syllabes hangeul modernes, formées d'une initiale, d'une médiane et
d'une finale, sont 11 172 en tout, et CP949 (Unified Hangul Code, UHC) est l'encodage de Microsoft qui loge les 8 822 restantes dans
des plages d'octets qu'EUC-KR n'utilisait pas.

CP949 contient donc EUC-KR, et un fichier en EUC-KR se lit de la même façon quand on l'ouvre en CP949. L'inverse échoue : lisez en
EUC-KR un fichier qui contient un seul caractère propre à CP949, et la conversion s'arrête sur ce caractère. L'encodage que le Windows
coréen appelle « ANSI » est CP949, donc pour ouvrir un fichier coréen créé sous Windows, le lire en CP949, comme avec
`:e ++enc=cp949`, est le choix sûr.

## Les petites choses

- Chercher un texte qui n'est pas une regex valide (`foo(`, `a[i]`) le trouve tel qu'il est tapé.
- Renommer ou supprimer un fichier dans l'arbre emporte son onglet, et les fichiers supprimés ne
  reviennent pas en onglets.
- Les listes quickfix et location restent hors de la barre d'onglets.
- La timeline gère les noms de fichiers non ASCII, et l'enregistrement automatique signale un échec.

Ensuite : [partie 4](/fr/posts/etc/personal/vimzip/vimzip-log/log-4-vscode-features/), les fonctions d'édition de VS Code.
