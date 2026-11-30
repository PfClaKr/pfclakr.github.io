+++
title = "Comment ce blog est construit"
description = "Un petit générateur de site statique : les dossiers deviennent des URL, le Markdown devient du HTML à la construction, trois langues partagent un seul jeu de templates, la recherche se passe de service, et le fond est un module WebAssembly de 4,6 Ko."
tags = ["rust", "webassembly", "tools"]
date = 2026-11-04T20:00:00
+++

Ce blog, c'est un petit générateur de site statique écrit pour lui, plus un dossier de Markdown. Rien ne
tourne sur un serveur : une construction transforme le dossier en HTML ordinaire, et GitHub Pages sert les
fichiers. Cet article montre comment les morceaux s'emboîtent.

```mermaid
flowchart LR
  content["content/<br>Markdown + TOML"] --> md["Markdown → HTML<br>coloration, sommaire"]
  md --> tera["Tera<br>en / fr / ko"]
  tera --> out["public/<br>HTML, flux, recherche"]
```

## Les dossiers sont les URL

Un article est un dossier qui contient un fichier Markdown par langue. Les dossiers sans fichier Markdown
sont des catégories, à n'importe quelle profondeur, et le chemin du dossier est l'URL :

```text
content/posts/
  unix/
    _dir.toml                    title = { en = "Unix", fr = "Unix", ko = "Unix" }
    boot/
      2026-11-05-grub-ab/
        en.md  fr.md  ko.md      le même article en trois langues
        diagram.png              référencé par ![...](diagram.png)
```

Cet article devient `/posts/unix/boot/grub-ab/`, `/fr/posts/unix/boot/grub-ab/` et
`/ko/posts/unix/boot/grub-ab/`. La date du nom de dossier date l'article, donc la liste des dossiers est
aussi la chronologie, et une heure dans le front matter (`date = 2026-11-05T09:00:00`) ordonne les articles
d'un même jour. Les images restent à côté du texte et leurs chemins relatifs sont réécrits vers le dossier
de ressources de l'article. Chaque catégorie a sa page de liste avec un `tree` de ses sous-dossiers, et un
article montre l'arbre de sa catégorie sous le texte.

Un article qui n'existe que dans une langue apparaît quand même dans les autres listes, avec un badge qui
indique sa langue : aucune liste n'a de trou.

## Le Markdown à la construction

`pulldown-cmark` transforme le Markdown en flux d'événements, et le générateur en réécrit certains au
passage :

- **Le code** est coloré par `syntect` avec les grammaires supplémentaires de `two-face` (TOML,
  TypeScript, Dockerfile...). Il écrit des classes CSS plutôt que des couleurs en ligne, donc une seule
  feuille de style couvre le thème clair et le thème sombre, sans JavaScript.
- **Les titres** reçoivent un id, une ancre `#` et une entrée dans le sommaire.
- **Les encadrés** s'écrivent à la manière de GitHub (`> [!WARNING]`) ou de Docusaurus
  (`:::warning Titre`). Les deux donnent la même boîte, avec un titre par défaut dans la langue de
  l'article.
- **Les blocs Mermaid** restent en texte pour `mermaid.js`, qui ne se charge que sur les pages qui en ont.

Le résultat est du HTML ordinaire dans la page, ce que veulent les moteurs de recherche et les lecteurs de
flux.

## Trois langues, un seul jeu de templates

Les pages sont des templates [Tera](https://keats.github.io/tera/) rendus une fois par langue. Chaque
texte de l'interface (menus, dates, « 3 min de lecture ») vient de `i18n/en.toml`, `fr.toml` ou `ko.toml`.

| Page | en | fr | ko |
|---|---|---|---|
| Accueil | `/` | `/fr/` | `/ko/` |
| Articles | `/posts/` | `/fr/posts/` | `/ko/posts/` |
| Un article | `/posts/<dossiers>/<slug>/` | `/fr/posts/...` | `/ko/posts/...` |

Chaque page relie ses traductions par `hreflang` (et `x-default` pour l'anglais), et chaque langue a son
flux Atom, ses entrées de sitemap et son index de recherche. Les commentaires passent par giscus, sur
GitHub Discussions, et les trois traductions d'un article partagent un fil : une question posée en
français est visible du lecteur coréen.

## Une recherche sans service

La construction écrit un petit index JSON par langue : titre, tags, résumé et texte de chaque article. La
boîte de recherche (`/` ou `Ctrl+K`) le télécharge à sa première ouverture et cherche dans le navigateur.
Une correspondance dans le titre compte le plus, puis les tags, puis le résumé, puis le corps, et le
résultat montre le passage du texte autour de la correspondance.

## Le fond

L'ASCII animé derrière les pages est un module WebAssembly de 4,6 Ko, écrit en Rust `no_std` sans
dépendance. Il garde une grille de 200 × 112 et expose quelques fonctions :

```rust
#[no_mangle] pub extern "C" fn chars() -> *const u8 { unsafe { OUT.as_ptr() } }
#[no_mangle] pub extern "C" fn step_ripple(mx: i32, my: i32, down: i32) { /* ... */ }
#[no_mangle] pub extern "C" fn step_life(mx: i32, my: i32, click: i32, gen: i32) { /* ... */ }
#[no_mangle] pub extern "C" fn step_field(mx: i32, my: i32) { /* ... */ }
```

À chaque image, JavaScript passe la position du pointeur, appelle un `step_*` et copie les caractères de
la grille dans un `<pre>`. `ripple` est une équation d'onde que le curseur perturbe, `life` le jeu de la
vie de Conway dans lequel on peut dessiner, et `field` un champ de vecteurs de charges qui dérivent, que le
curseur remue. Le pied de page passe de l'un à l'autre ou coupe le fond, et le choix est mémorisé.
Derrière le texte, il tourne à 24 images par seconde, et il s'arrête quand l'onglet est caché.

## Écrire et publier

`blog serve` construit le site, le sert sur `localhost:1111` avec un serveur fait de `std::net`, et
vérifie les sources toutes les 400 ms. Quand quelque chose a changé, il reconstruit, et les pages ouvertes,
qui interrogent `/__livereload`, se rechargent d'elles-mêmes. `blog new unix/bash/my-post ko` crée un
brouillon avec son front matter déjà rempli.

Publier, c'est pousser sur `main`. Un workflow GitHub Actions lance les tests, construit le site et
déploie `public/` sur GitHub Pages. Tout le générateur tient en environ 2 800 lignes de Rust sur dix
crates, et la construction complète de toutes les pages dans les trois langues prend deux secondes environ.
