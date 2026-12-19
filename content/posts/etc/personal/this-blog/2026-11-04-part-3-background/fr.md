+++
title = "Comment ce blog est construit 3 : le fond animé et la façon de travailler"
description = "L'ASCII animé derrière les pages : un module WebAssembly de 4,6 Ko en Rust no_std avec trois simulations pilotées par le curseur, la façon dont la page le retient, et le serveur de développement et le déploiement autour de tout le site."
tags = ["rust", "webassembly", "tools"]
date = 2026-11-04T20:00:00
+++

Après le contenu de la [partie 1](/fr/posts/etc/personal/this-blog/part-1-content/) et les pages de la
[partie 2](/fr/posts/etc/personal/this-blog/part-2-languages/), cette partie traite de la seule chose qui bouge, le
fond en ASCII, puis de la façon dont le site s'écrit et se publie.

## Un module de 4,6 Ko

Le fond est une grille de caractères calculée par un module WebAssembly écrit en Rust `no_std`. Pas de
bibliothèque standard, pas d'allocateur, pas de dépendance et pas de `wasm-bindgen` : l'état vit dans des
tableaux statiques et le module exporte de simples fonctions.

```rust
#![no_std]
#![no_main]

const GW: usize = 200;          // colonnes
const GH: usize = 112;          // lignes
const OW: usize = GW + 1;       // plus un '\n' par ligne

static mut OUT: [u8; OW * GH] = [0; OW * GH];

#[no_mangle] pub extern "C" fn chars() -> *const u8 { unsafe { OUT.as_ptr() } }
#[no_mangle] pub extern "C" fn step_ripple(mx: i32, my: i32, down: i32) { /* ... */ }
#[no_mangle] pub extern "C" fn step_life(mx: i32, my: i32, click: i32, gen: i32) { /* ... */ }
#[no_mangle] pub extern "C" fn step_field(mx: i32, my: i32) { /* ... */ }
```

La page charge le module la première fois qu'un fond est choisi, enveloppe `OUT` dans un `Uint8Array` sur
la mémoire du module, puis à chaque image appelle un `step_*` avec la cellule du pointeur, décode les
octets et les dessine ligne par ligne sur un `<canvas>` derrière le contenu. Le module pèse 4,6 Ko.

Un canvas plutôt qu'un `<pre>` de texte, pour deux raisons. Un bloc de texte de la taille de l'écran
compterait comme le « plus grand élément affiché » de la page, qui semblerait lente tant que le fond n'est
pas dessiné ; un canvas ne compte jamais. Et le canvas reste caché jusqu'à ce que le script l'ait
dimensionné et placé, si bien que le placer ne compte pas comme un décalage de mise en page.

### Ce qui décide de la taille d'un module WebAssembly

Du Rust compilé en WebAssembly atteint souvent des centaines de Ko, et l'essentiel ne vient pas du code lui-même mais de ce qu'il
entraîne avec lui. Voici les endroits à regarder en premier pour réduire la taille.

- Le formatage : un seul `format!`, ou un message de `panic!` avec `{}`, embarque tout `core::fmt`, qui devient facilement le plus
  gros morceau d'un petit module.
- Les paniques : par défaut, le code qui déroule la pile en cas de panique est inclus, et `panic = "abort"` dans le profil release
  l'enlève.
- L'allocateur : utiliser le tas fait entrer un allocateur, et garder l'état dans des tableaux statiques permet de s'en passer.
- Les liaisons : `wasm-bindgen` est pratique mais génère du code de liaison, et quand seuls des nombres traversent la frontière,
  des fonctions `extern "C"` suffisent.

Côté compilateur, un profil release comme celui ci-dessous est courant, et passer ensuite le `wasm-opt -Oz` de Binaryen retire
souvent encore quelques dizaines de pour cent.

```toml
[profile.release]
opt-level = "z"      # priorité à la taille
lto = true
codegen-units = 1
panic = "abort"
strip = true
```

Quand on ne sait pas ce qui pèse, `twiggy top` donne la taille par fonction et `twiggy dominators` montre ce qui a entraîné quoi.

## Trois simulations

ripple est l'équation d'onde sur deux tampons. Chaque cellule devient la moyenne de ses quatre
voisines multipliée par deux, moins sa propre valeur précédente, amortie par 0,965 pour que les vagues
s'éteignent. Le pointeur ajoute de la hauteur sous lui (davantage au clic), une goutte tombe au hasard de
temps en temps, et la hauteur choisit un caractère dans `" .:-=+*oO#@"`.

life est le jeu de la vie de Conway sur un plateau dont les bords se rejoignent. Déplacer le pointeur
dessine des cellules vivantes et un clic lâche un planeur. Les cellules comptent leur âge : les jeunes
s'affichent `o`, les anciennes `#`, et les cellules mortes laissent une trace (`:` puis `.`) pendant
quelques générations. Une génération passe toutes les cinq images, et quand le plateau devient trop calme,
une petite zone aléatoire est réensemencée.

field est un champ de vecteurs. Quatre charges dérivent et rebondissent sur la grille, et une colonne
sur trois d'une ligne sur deux montre la direction de leur champ combiné par `-`, `|`, `/` ou `\`, ou un
point là où il est faible. Le pointeur ajoute un tourbillon qui courbe les flèches autour de lui, et un
clic inverse son sens. Comme une cellule de caractère est plus haute que large, les distances verticales
sont mises à l'échelle du rapport de la cellule pour que le champ paraisse rond.

Chaque simulation a ses couleurs pour le thème clair et le thème sombre, réglées par des variables CSS :
un changement de thème la recolore sans la relancer.

## La retenir

Un fond ne doit rien coûter au lecteur, donc la page le retient :

- sur l'accueil, il suit la fréquence de l'écran ; derrière les articles, 24 images par seconde ;
- il s'arrête quand l'onglet est caché ;
- avec `prefers-reduced-motion`, il n'y a pas de boucle d'animation du tout, il ne redessine que quand le
  pointeur bouge ;
- un clic sur un lien ou un bouton ne fait pas de vague ;
- sur une page de lecture, il reste éteint tant qu'aucun fond n'a été choisi dans le pied de page
  (`bg: ripple life field off`) ; le choix est gardé dans `localStorage` et lu dans `<head>`, comme le
  thème.

## Écrire : `blog serve`

Le générateur est un seul binaire à trois commandes. `blog build` écrit `public/`. `blog new
unix/bash/sed ko` crée le dossier et un fichier au front matter déjà rempli. Et `blog serve` est celle
qu'on utilise en écrivant :

- elle construit le site et sert `public/` sur `localhost:1111` avec un petit serveur HTTP fait de
  `std::net::TcpListener` et d'un thread par connexion ;
- un thread de surveillance vérifie toutes les 400 ms la date de modification la plus récente sous
  `content/`, `templates/`, `static/`, `i18n/` et `config.toml`, reconstruit quand elle change et
  incrémente un numéro de version ;
- les pages construites pour `serve` contiennent un script qui interroge `/__livereload` et recharge la
  page quand la version change.

Enregistrer un fichier Markdown se voit dans le navigateur en moins d'une seconde. Seul un changement du
code Rust demande un redémarrage.

## Publier

Publier, c'est pousser sur `main`. Un workflow GitHub Actions lance `cargo test --locked`, construit le
site, envoie `public/` comme artefact Pages et le déploie. Les pull requests passent les mêmes tests et la
même construction sans déployer : un article ou un template cassé apparaît comme une vérification en
échec avant la fusion.

Le générateur tient en environ 2 800 lignes de Rust sur dix crates (`pulldown-cmark`, `syntect`,
`two-face`, `tera`, `serde`, `toml`, `chrono`, `walkdir`, `anyhow`, `serde_json`), et la construction
complète de toutes les pages dans les trois langues prend deux secondes environ.
