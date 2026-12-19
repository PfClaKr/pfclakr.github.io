+++
title = "Comment ce blog est construit 2 : trois langues, recherche et flux"
description = "Un seul jeu de templates Tera rendu pour chaque langue, hreflang et données structurées pour les moteurs de recherche, des flux et un sitemap par langue, des commentaires partagés entre traductions, une recherche qui tourne dans le navigateur, et un thème et des polices qui ne clignotent pas."
tags = ["rust", "web", "tools"]
date = 2026-11-03T20:00:00
+++

La [partie 1](/fr/posts/etc/personal/this-blog/part-1-content/) a transformé chaque fichier Markdown en HTML.
Cette partie porte sur les pages autour : trois langues à partir d'un seul jeu de templates, ce que la
construction écrit pour les moteurs de recherche et les lecteurs de flux, et ce qui tourne dans le
navigateur.

## Un jeu de templates, trois langues

Les pages sont des templates [Tera](https://keats.github.io/tera/) (`base.html`, `post.html`,
`posts.html`...) rendus une fois par langue. Chaque texte de l'interface, du menu à « 3 min de lecture »,
vient de `i18n/en.toml`, `fr.toml` ou `ko.toml`, format de date compris :

```toml
# i18n/fr.toml
newer_post = "Plus récent"
older_post = "Plus ancien"
```

L'anglais, langue par défaut, est à la racine, et les autres sous leur code :

| Page | en | fr | ko |
|---|---|---|---|
| Accueil | `/` | `/fr/` | `/ko/` |
| Articles | `/posts/` | `/fr/posts/` | `/ko/posts/` |
| Un dossier | `/posts/<dossiers>/` | `/fr/posts/<dossiers>/` | `/ko/posts/<dossiers>/` |
| Un article | `/posts/<dossiers>/<slug>/` | `/fr/posts/...` | `/ko/posts/...` |
| Un tag | `/tags/<tag>/` | `/fr/tags/<tag>/` | `/ko/tags/<tag>/` |

Le sélecteur de langue de l'en-tête mène à la même page dans l'autre langue quand elle existe, et à
l'accueil de cette langue sinon.

## Ce que voient les moteurs de recherche

Chaque page porte ce dont un robot a besoin pour la comprendre sans rien exécuter :

- une URL `canonical`, et un lien `hreflang` par traduction plus `x-default` vers l'anglais, pour qu'un
  moteur de recherche montre à chacun sa langue ;
- des balises Open Graph et Twitter Card pour les aperçus de liens, avec une image par défaut ou celle de
  l'article ;
- du JSON-LD : un `BlogPosting` avec dates, tags et nombre de mots, et un `BreadcrumbList` construit avec
  les noms de dossiers dans la langue de la page.

À côté des pages, la construction écrit un `sitemap.xml` où chaque URL liste ses traductions, un
`robots.txt`, et un flux Atom par langue avec les 20 derniers articles en entier.

### Les erreurs fréquentes avec hreflang

`hreflang` a l'air simple, mais il suffit d'enfreindre quelques règles pour que les moteurs de recherche l'ignorent sans rien dire,
donc mieux vaut les passer en revue une fois.

- Les liens doivent être réciproques : si la page anglaise pointe vers la page coréenne, la page coréenne doit pointer en retour.
  Une paire à sens unique est ignorée.
- La page elle-même doit figurer : la liste de chaque page contient aussi le lien vers sa propre langue.
- Les codes désignent une langue : on utilise les codes de langue ISO 639-1 comme `ko`, `fr` et `en`, et on n'ajoute un code pays
  ISO 3166-1 que si la région compte, comme dans `fr-CA`. Un code pays seul, comme `kr`, est faux.
- Le `canonical` doit pointer vers la page elle-même : faites pointer le `canonical` d'une traduction vers l'original anglais, et
  les moteurs risquent de la traiter comme une copie de la même page et de la retirer de l'index.

`x-default` est la page montrée aux lecteurs qui ne correspondent à aucune des langues. Elle pointe en général vers un sélecteur de
langue s'il existe, sinon vers la page dans la langue la plus lue.

## Des commentaires partagés entre traductions

Les commentaires viennent de [giscus](https://giscus.app), qui les garde dans GitHub Discussions. Chaque
page demande un fil par un terme fixe, le chemin du dossier de l'article sans la date
(`unix/boot/grub-ab`) : les trois traductions d'un article arrivent dans le même fil. Une question posée
sous la version française reçoit une réponse visible du lecteur coréen, et le widget lui-même suit la
langue de la page. La zone de commentaires reste cachée tant que l'id du dépôt n'est pas renseigné dans
`config.toml`.

## La recherche dans le navigateur

La construction écrit un index JSON par langue, d'environ 250 Ko : pour chaque article listé, son titre,
son URL, sa date, ses tags, son dossier, sa description et son texte brut (celui recueilli dans la
partie 1), plus sa langue d'origine quand l'article n'est pas traduit. Rien n'est téléchargé avant
l'ouverture de la recherche (`/` ou `Ctrl+K`) ; l'index est alors récupéré une fois et interrogé
localement.

La requête et l'index sont mis en minuscules, et les accents des lettres latines sont retirés, donc
`elegant` trouve `élégant`. Chaque mot de la requête ajoute des points :

| Où se trouve le mot | Points |
|---|---|
| titre, au début | 14 |
| titre, ailleurs | 10 |
| tags | 6 |
| description | 3 |
| corps | 1, plus un peu à chaque répétition |

Les résultats sont triés par score, les mots trouvés sont entourés de `<mark>`, et l'extrait est le
passage de 150 caractères autour de la première correspondance plutôt que la description. Les flèches
parcourent la liste et `Entrée` ouvre le résultat.

## Un thème qui ne clignote pas

Le bouton de thème garde son choix dans `localStorage`. Le problème est le moment : si le choix est lu
après le CSS, un lecteur en mode sombre voit une page blanche un instant. Quelques lignes dans `<head>`,
avant toute feuille de style, posent donc d'abord le thème sur `<html>` :

```js
var t; try { t = localStorage.getItem("theme"); } catch (e) {}
if (t !== "light" && t !== "dark") t = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
document.documentElement.dataset.theme = t;
```

Sans choix enregistré, il suit le système. Les couleurs du code de la partie 1 dépendent du même attribut.

## Des polices qui ne font pas bouger le texte

Le texte est en [Pretendard](https://github.com/orioncactus/pretendard) et le code en
[JetBrains Mono](https://www.jetbrains.com/lp/mono/), tous deux servis par le site. Les fichiers officiels de
Pretendard pèsent environ 267 Ko par graisse, et les quatre graisses de la feuille de style feraient un
mégaoctet avant qu'un téléphone n'affiche le moindre texte. Le site utilise donc un seul fichier : la
version variable de Pretendard, découpée par `tools/subset-font.py` (fontTools) aux caractères présents
dans les articles, les templates et les textes de l'interface, et aux graisses 400 à 800. Cela fait
environ 160 Ko pour toutes les graisses, le même fichier sur toutes les pages, en cache après la première.
Une police découpée page par page serait encore plus petite, mais chaque nouvelle page demanderait un
nouveau téléchargement. Le workflow de déploiement lance le script avant chaque construction, donc le
hangeul d'un nouvel article est toujours dans le fichier ; pendant l'écriture, un caractère qui n'y est pas
encore est dessiné par les fichiers officiels par graisse, qu'un `unicode-range` limité au hangeul empêche
de charger le reste du temps. La police du site et JetBrains Mono sont préchargées dans `<head>`, et tout le
CSS (polices, styles, couleurs du code) est fusionné en un fichier à la construction : la page n'attend
qu'une feuille de style. Les caractères de dessin des arbres de dossiers viennent de JetBrains Mono,
donc les branches s'alignent avec les noms.

Ensuite : [partie 3, le fond animé et la façon de travailler](/fr/posts/etc/personal/this-blog/part-3-background/).
