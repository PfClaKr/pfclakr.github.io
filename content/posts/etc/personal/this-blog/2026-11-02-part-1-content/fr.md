+++
title = "Comment ce blog est construit 1 : des dossiers au HTML"
description = "Comment un dossier de Markdown devient des pages : un article par dossier, un front matter TOML qui refuse les fautes de frappe, des dates tirées des noms de dossiers, et un passage sur le Markdown qui colore le code à la construction, ancre les titres, réécrit les chemins d'images et ne dessine Mermaid que là où il sert."
tags = ["rust", "tools"]
date = 2026-11-02T20:00:00
+++

Ce blog, c'est un petit générateur de site statique que j'ai écrit pour lui, plus un dossier de Markdown. Rien ne
tourne sur un serveur : une construction transforme le dossier en HTML ordinaire, et GitHub Pages sert les
fichiers. Dans cette série, j'explique comment ça marche, en trois parties :

1. des dossiers au HTML (cette partie)
2. [trois langues, recherche et flux](/fr/posts/etc/personal/this-blog/part-2-languages/)
3. [le fond animé et la façon de travailler](/fr/posts/etc/personal/this-blog/part-3-background/)

```mermaid
flowchart LR
  content["content/<br>Markdown + TOML"] --> md["Markdown → HTML<br>coloration, sommaire"]
  md --> tera["Tera<br>en / fr / ko"]
  tera --> out["public/<br>HTML, flux, recherche"]
```

## Un article est un dossier

Le générateur parcourt `content/posts/`. Un répertoire qui contient `en.md`, `fr.md` ou `ko.md` est un
article ; tout autre répertoire est un dossier, à n'importe quelle profondeur, et le chemin du dossier
devient l'URL :

```text
content/posts/
  unix/
    _dir.toml                    title = { en = "Unix", fr = "Unix", ko = "Unix" }
    boot/
      2026-11-05-grub-ab/
        en.md  fr.md  ko.md      un article, trois langues
        diagram.png              ![...](diagram.png) dans n'importe lequel
```

Les trois fichiers d'un même dossier sont des traductions les uns des autres, il n'y a donc pas de table à
tenir à jour : être dans le même dossier suffit. Cet article devient `/posts/unix/boot/grub-ab/`, et
chaque dossier au-dessus a sa propre page de liste. `_dir.toml` est facultatif : il donne au dossier un
nom par langue et un `weight` pour l'ordonner parmi ses voisins. Les noms de dossiers ne peuvent pas
contenir d'espace, et la construction s'arrête en nommant le fichier fautif.

## Un front matter qui refuse les fautes de frappe

Chaque fichier commence par du TOML entre deux lignes `+++` :

```toml
title = "Démarrage GRUB A/B"
description = "Utilisée dans les résultats de recherche et les aperçus de liens"
date = 2026-11-05T09:00:00
tags = ["linux", "boot"]
```

La structure qui le reçoit porte `#[serde(deny_unknown_fields)]`, donc `tittle = ...` ou `tag = [...]`
est une erreur de construction qui nomme le fichier, et non un champ ignoré sans bruit. Les autres champs
sont facultatifs : `updated`, `draft` (exclu de la construction sans `--drafts`), `image` pour un aperçu
de lien particulier, `slug` pour changer l'URL d'une seule langue, et `toc` et `comments`, activés par
défaut. Un `title` vide est aussi une erreur.

La date peut être omise : le nom de dossier `2026-11-05-grub-ab` la porte déjà, et le slug est le nom du
dossier sans la date. Une heure (`T09:00:00`) ne sert qu'à ordonner les articles d'un même jour. Trier
les dossiers par nom donne donc la chronologie, sur le disque comme sur le site.

## Quand une traduction manque

`config.toml` liste les langues dans l'ordre (`en`, `fr`, `ko`). Cet ordre est celui du sélecteur de
langue, et aussi l'ordre de repli : un article écrit seulement en coréen apparaît quand même dans les
listes anglaise et française, avec un badge qui indique sa langue, si bien qu'aucune liste n'a de trou.
La recherche l'indexe de la même façon.

Quand un article passe dans un dossier, son ancienne adresse (`/posts/<slug>/`) continue de marcher : la
construction y écrit une petite page avec un lien `canonical` vers la nouvelle adresse, `noindex` et une
redirection immédiate.

## Le passage sur le Markdown

Le Markdown passe par [`pulldown-cmark`](https://github.com/pulldown-cmark/pulldown-cmark), avec les
tableaux, les notes de bas de page, les listes de tâches, le barré, les attributs de titre et les alertes
GitHub activés. L'analyseur produit un flux d'événements (début d'un titre, du texte, fin du titre...), et
le générateur en réécrit certains en route vers le HTML.

Les blocs de code sont récupérés en entier et confiés à
[`syntect`](https://github.com/trishume/syntect), avec les grammaires supplémentaires de `two-face`
(TOML, TypeScript, Dockerfile...). Il écrit des classes CSS, pas des couleurs :

```html
<pre class="code hl-code"><code><span class="hl-source hl-rust">...</span></code></pre>
```

La construction génère la feuille de style correspondante à partir de deux thèmes, One Half Light par
défaut et One Half Dark sous `[data-theme="dark"]` : changer de thème recolore le code sans toucher au
HTML, et aucun colorateur JavaScript n'est chargé.

Les titres reçoivent un id tiré de leur texte. Le slug garde les lettres de toutes les écritures, donc
un titre coréen a une ancre coréenne (`러스트 소유권 이해하기` → `#러스트-소유권-이해하기`) et un titre
français garde ses accents. Les titres répétés reçoivent `-1`, `-2`. Chaque titre a son lien `#`, et les
`h2` et `h3` forment le sommaire.

Les images à chemin relatif sont réécrites vers le dossier de ressources de l'article et reçoivent
`loading="lazy"` : une image reste à côté du texte qui l'utilise et ne se télécharge qu'au moment où on y
arrive. Le générateur lit aussi l'en-tête du fichier (PNG, WebP, JPEG ou GIF) et écrit sa `width` et sa
`height`, pour que le navigateur réserve la place et que le texte ne saute pas à son arrivée. Les
captures d'écran sont en WebP sans perte, environ un tiers de la taille du même PNG.

Les encadrés s'écrivent à la manière de GitHub ou de Docusaurus :

```markdown
> [!WARNING]
> La syntaxe de GitHub.

:::warning Avant de redémarrer
La syntaxe de Docusaurus, avec un titre facultatif.
:::
```

Les blocs `:::` sont développés avant l'analyse, ligne par ligne : seulement en début de ligne, jamais dans
un bloc de code, et ils peuvent s'imbriquer. Les deux formes donnent la même boîte, et sans titre elle
affiche « Attention », « Warning » ou « 주의 » selon la langue de l'article.

Les blocs Mermaid restent en texte dans un `<pre class="mermaid">`, et la page ne charge `mermaid.js`
que si elle en contient un, et seulement quand un diagramme approche de l'écran. Sur un téléphone, un organigramme de gauche à droite est souvent trop large
pour la colonne : le script le dessine aussi de haut en bas et garde le plus étroit. Il redessine quand le
thème change.

### CommonMark et les extensions

À ses débuts, Markdown n'avait rien qui mérite le nom de spécification, et chaque implémentation lisait un peu différemment
l'indentation des listes ou les marques d'emphase. CommonMark, lancé en 2014, a réglé ces écarts, et la plupart des analyseurs s'en
servent aujourd'hui comme référence. La syntaxe absente de CommonMark, comme les tableaux, le texte barré, les listes de tâches et
les liens automatiques, GitHub l'a définie à part dans une spécification d'extension appelée GFM (GitHub Flavored Markdown), tandis
que les notes de bas de page et les attributs de titre n'ont toujours pas de spécification officielle et varient d'une
implémentation à l'autre.

`pulldown-cmark` suit CommonMark et permet d'activer chacune de ces extensions par une option. Le « pull » de son nom signifie que
l'analyseur ne construit pas tout le document en arbre : c'est l'appelant qui tire les événements un par un. Sans arbre complet, il
consomme peu de mémoire et va vite, et il est facile de s'insérer dans le flux d'événements pour ne réécrire que ce qu'on veut, comme
plus haut. En contrepartie, tout ce qui demande du contexte, comme « qu'y a-t-il sous ce titre », oblige à transporter son propre
état.

## Ce que le passage donne en plus

Pendant que les événements défilent, le générateur recueille aussi du texte brut :

- le premier paragraphe, coupé à 160 caractères, qui devient la description quand le front matter
  n'en a pas ;
- le texte entier sans le code, pour l'index de recherche ;
- un nombre de mots, qui donne le temps de lecture à 220 mots par minute.

Un seul passage sur chaque fichier produit donc son HTML, son sommaire, son résumé et son texte de
recherche. La partie suivante en fait des pages en trois langues :
[partie 2, trois langues, recherche et flux](/fr/posts/etc/personal/this-blog/part-2-languages/).
