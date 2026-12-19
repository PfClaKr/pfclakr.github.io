+++
title = "Ymemo 2 : le coffre et la fusion"
description = "Comment Ymemo chiffre sans envoyer de clé nulle part (Argon2id, XChaCha20-Poly1305, un sel dans vault.json), pourquoi un CRDT Automerge plutôt que « la dernière écriture gagne », ce qui se passe quand deux appareils créent deux coffres en même temps, et pourquoi un journal illisible ne doit pas empêcher les autres de fusionner."
tags = ["rust", "sync", "security", "crdt"]
date = 2026-07-29T20:00:00
+++

La [partie 1](/fr/posts/etc/personal/ymemo/ymemo-1-architecture/) a décrit la disposition : un journal chiffré en
ajout seul par appareil dans un répertoire partagé, transporté entre appareils par Syncthing. Cette partie ouvre
les journaux : comment ils sont chiffrés, comment un nouvel appareil obtient la clé sans que personne ne la lui
envoie, et comment les enregistrements de plusieurs appareils deviennent un seul ensemble de notes.

## Une clé, dérivée, jamais envoyée

Tous les appareils d'un coffre partagent une clé symétrique. Elle n'est jamais transmise ; chaque appareil la
dérive :

```mermaid
flowchart LR
  pw["mot de passe maître"] --> argon["Argon2id"]
  salt["sel<br>dans vault.json"] --> argon
  argon --> key["clé de 32 octets"]
  key --> aead["XChaCha20-Poly1305<br>un nonce aléatoire par enregistrement"]
```

Le sel est aléatoire, 16 octets, créé avec le coffre et stocké dans `vault.json`, qui n'est pas secret. Un nouvel
appareil qui reçoit le répertoire du coffre par Syncthing a le sel ; l'utilisateur tape le même mot de passe
maître ; Argon2id produit la même clé. Pas de QR code contenant une clé, pas de dépôt de clé, rien à intercepter.

Chaque enregistrement est chiffré avec XChaCha20-Poly1305 sous un nonce aléatoire neuf de 24 octets. Ce long
nonce est la raison de choisir XChaCha plutôt que ChaCha20 : des nonces aléatoires de cette taille ne se
rencontrent pas en pratique, donc il n'y a pas de compteur à garder cohérent entre appareils. Poly1305
authentifie chaque enregistrement : un enregistrement chiffré avec une autre clé, ou dont un bit a changé, échoue
au déchiffrement au lieu de produire du bruit. Sur le disque, un journal n'est qu'une suite d'enregistrements :

```text
[u32 LE longueur][nonce (24 o) || chiffré + tag] [u32 LE longueur][...] ...
```

`vault.json` contient aussi `key_check` : une chaîne fixe chiffrée avec la clé. Le déverrouillage la déchiffre
d'abord, donc un mauvais mot de passe échoue tout de suite avec un message clair, au lieu de quelque part au
milieu d'une fusion. Cela veut dire aussi que quiconque détient une copie du coffre peut essayer des mots de passe
hors ligne aussi vite qu'Argon2id le permet. C'est le prix de l'absence de serveur pour limiter les essais, et la
raison pour laquelle le mot de passe maître doit en être un vrai.

### Les trois coûts d'Argon2id

Argon2id est une fonction de dérivation de clé rendue lente et gourmande en mémoire exprès, et trois valeurs règlent à quel point.

- La mémoire (m) : la quantité de mémoire à remplir pendant le calcul. Les GPU et le matériel dédié ont beaucoup de cœurs mais peu de
  mémoire par cœur, donc c'est cette valeur qui freine le plus les essais en parallèle d'un attaquant.
- Les itérations (t) : le nombre de passes sur cette mémoire. C'est le levier pour ajouter du temps quand on ne peut plus augmenter
  la mémoire.
- Le parallélisme (p) : le nombre de voies utilisées en même temps. Il raccourcit le calcul de l'utilisateur légitime, mais fait de
  même pour l'attaquant.

La RFC 9106 recommande t=1, p=4, m=2 Gio quand la mémoire ne manque pas, et t=3, p=4, m=64 Mio sinon, tandis que l'OWASP propose des
combinaisons comme m=19 Mio, t=2, p=1 comme plancher pour des services web qui traitent beaucoup de requêtes à la fois. Pour une
application où un téléphone et un ordinateur ouvrent le même coffre, on choisit en général des valeurs qui déverrouillent en une
seconde environ sur l'appareil le plus faible, et on les stocke avec le coffre, comme le sel, pour que les anciens coffres s'ouvrent
encore si on les augmente plus tard.

## Pourquoi un CRDT, pas « la dernière écriture gagne »

La fusion évidente consiste à rejouer chaque enregistrement dans l'ordre chronologique et à laisser gagner la
dernière écriture. C'est simple, et cela perd des données exactement dans le cas pour lequel une application
multi-appareils existe : changer la couleur d'une note sur le bureau et son titre sur le téléphone pendant qu'ils
sont séparés, et l'un des deux changements disparaît quand ils se retrouvent.

Les enregistrements sont donc des changements [Automerge](https://automerge.org/), et le coffre est un document
Automerge :

```text
ROOT
  memos:  Map<memo_id, { title, body, color, opacity, group_id, created_at, updated_at }>
  groups: Map<group_id, { name, parent_id }>
```

Chaque appareil est un acteur Automerge dont l'identifiant est celui de l'appareil, donc les changements du
journal d'un appareil sont exactement les siens. Ouvrir le coffre lit tous les journaux, applique tous les
changements à un seul document, et Automerge s'occupe de l'ordre : les changements peuvent arriver dans n'importe
quel ordre, le résultat est le même sur chaque appareil. Des modifications sur des champs différents d'une même
note survivent toutes les deux. Deux appareils qui changent le *même* champ convergent vers une seule valeur,
choisie de façon déterministe, donc tous les appareils s'accordent sur laquelle.

Le document fusionné est ensuite écrit dans le cache SQLite local que lit l'interface. Ce cache est le seul endroit
où les notes existent en clair, et il ne quitte jamais l'appareil.

## Des dossiers qui ne bouclent pas

Les dossiers s'imbriquent par un `parent_id`. La fusion rend possible un cas qu'un appareil seul ne produirait
jamais : sur un appareil le dossier A est déplacé dans B, pendant que sur un autre B est déplacé dans A. Après la
fusion, chacun est le parent de l'autre. L'arbre est donc construit de façon défensive : tout dossier dont
l'ascendance boucle, ou dont le parent a été supprimé sur un autre appareil, remonte au premier niveau au lieu de
disparaître ou d'envoyer l'interface dans une récursion sans fin. Supprimer un dossier ne supprime pas non plus
son contenu ; celui-ci remonte d'un niveau.

## Deux appareils, deux coffres

La conception a une arête vive, et elle est tout au début. Un nouvel appareil est censé recevoir `vault.json`
d'un appareil existant, puis dériver la clé à partir de son sel. Si l'utilisateur tape un mot de passe avant
l'arrivée de ce fichier, l'appareil n'a pas de sel à utiliser, crée son propre coffre avec un nouveau sel, et
dérive une autre clé. Dès lors, les deux appareils écrivent des journaux que l'autre ne peut pas déchiffrer, et
Syncthing, voyant deux `vault.json` différents, en garde un et renomme l'autre en copie de conflit.

Deux choses l'empêchent et le réparent :

- Le premier écran demande. Tant qu'aucun `vault.json` n'existe, l'écran de verrouillage propose deux choix
  explicites : créer un nouveau coffre, ou se connecter à un appareil existant. Choisir de se connecter interdit de
  créer quoi que ce soit avant l'arrivée du coffre.
- Ouvrir un coffre répare un journal divergent. Si le journal de cet appareil ne se déchiffre pas avec la clé
  dérivée du `vault.json` restant, le coffre cherche le sel dans les copies de conflit de Syncthing, dérive
  l'ancienne clé avec le même mot de passe, et rechiffre le journal de l'appareil avec la bonne clé. Des appareils
  qui ont déjà divergé se retrouvent au déverrouillage suivant.

## Un mauvais journal n'arrête pas les autres

Un journal peut échouer à la lecture pour des raisons ordinaires : Syncthing est en train de le copier, ou il vient
d'un appareil qui a divergé comme ci-dessus. Si ce seul fichier pouvait faire échouer toute la fusion, un mauvais
journal empêcherait les changements de tous les autres appareils d'apparaître, et sur une version Windows sans
console rien ne dirait pourquoi. Chaque journal est donc lu séparément : celui qui échoue est ignoré avec un
avertissement, et les autres fusionnent normalement. La fusion suivante, quelques secondes plus tard, le reprend
une fois complet.

Ensuite : [partie 3](/fr/posts/etc/personal/ymemo/ymemo-3-phone-photos/), le téléphone et les photos.
