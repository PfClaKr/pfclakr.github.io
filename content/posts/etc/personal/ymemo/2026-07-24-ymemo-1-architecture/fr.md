+++
title = "Ymemo 1 : des notes autocollantes sans serveur"
description = "Ce qu'est Ymemo et comment il est construit : un cœur en Rust partagé par une application de bureau en Slint et une application téléphone en Flutter, un journal chiffré en ajout seul par appareil, un Syncthing caché qui ne fait que transporter des fichiers, et l'appairage par QR code ou par un code à six chiffres sur le réseau local."
tags = ["rust", "sync", "tools"]
date = 2026-07-24T20:00:00
+++

Ymemo est une application de notes autocollantes pour mes propres appareils : des notes sur le bureau, les mêmes
sur le téléphone, synchronisées entre elles. La contrainte qui façonne tout le reste, c'est qu'il n'y a pas de
serveur. Pas de compte, pas de copie dans le cloud, pas d'entreprise au milieu qui pourrait lire les notes ou
disparaître avec elles. Chaque appareil garde une copie complète, fonctionne réseau coupé, et parle directement
aux autres.

Cette partie montre comment c'est assemblé. La [partie 2](/fr/posts/etc/personal/ymemo/ymemo-2-vault-merge/)
entre dans le chiffrement et la fusion des modifications de plusieurs appareils.

## Quatre principes

- Local d'abord. Chaque appareil a le coffre entier sur son disque. Ouvrir une note n'attend jamais le
  réseau.
- Pair à pair. Les appareils se trouvent et se copient les modifications directement.
- Chiffrement de bout en bout. Tout ce qui quitte un appareil est chiffré.
- Fusionner, pas écraser. Deux appareils qui ont changé quelque chose en même temps gardent les deux
  changements, pas l'un des deux.

## Les pièces

```mermaid
flowchart TB
  desk["ymemo-desktop<br>Slint, barre des tâches et notes"] --> core
  ffi["ymemo-ffi<br>flutter_rust_bridge"] --> core
  phone["Application Flutter<br>Android"] --> ffi
  core["ymemo-core (Rust)<br>modèle, cache SQLite, Automerge,<br>chiffrement, journaux, synchro, appairage"]
  core -->|écrit des journaux chiffrés| dir["répertoire du coffre"]
  sync["Syncthing<br>livré sous le nom ymemo-sync"] -->|copie les fichiers entre appareils| dir
```

Tout ce qui compte vit dans `ymemo-core`, une bibliothèque Rust : le modèle de données, le chiffrement, la
fusion, la base locale et le pilotage du démon de synchronisation. L'application de bureau est écrite en Rust
avec Slint, une boîte à outils graphique sans vue web, ce qui garde légère une application de zone de
notification avec une douzaine de fenêtres ouvertes. L'application téléphone est en Flutter et appelle le même
cœur via `flutter_rust_bridge` ; pour l'instant c'est un squelette, et les notes vivent sur le bureau.

## Un journal par appareil

Le coffre est un répertoire, et sa disposition est la décision de conception la plus importante du projet :

```text
vault/
  vault.json               sel et contrôle de clé, écrits une fois
  logs/<device-id>.ymlog   un journal chiffré en ajout seul par appareil
```

Chaque appareil n'écrit qu'à la fin de son propre journal. Il ne le réécrit jamais et ne touche jamais celui
d'un autre. Deux appareils ne peuvent pas modifier le même fichier, donc il n'y a jamais de conflit de fichiers à
résoudre. Ce qui aurait été des conflits devient des différences de *contenu*, traitées en fusionnant les
changements enregistrés dans tous les journaux ([partie 2](/fr/posts/etc/personal/ymemo/ymemo-2-vault-merge/)).
Chaque enregistrement est chiffré séparément, donc le fichier est opaque pour qui le copie.

Au-dessus des journaux, chaque appareil garde une base SQLite avec l'état actuel de chaque note, reconstruite à
partir des journaux fusionnés. C'est ce que lit l'interface ; c'est un cache, jamais synchronisé, qu'on peut
toujours jeter et reconstruire.

## Syncthing transporte les fichiers

Trouver les autres appareils, traverser les NAT, passer par des relais quand deux appareils ne se joignent pas
directement : tout cela est difficile, et Syncthing l'a déjà résolu. Ymemo ne le réimplémente pas ; il
l'embarque.

Le binaire de Syncthing est livré dans les installateurs, renommé `ymemo-sync`, et lancé comme processus enfant
avec son propre répertoire de configuration. Le cœur le démarre sur un port local libre, lit la clé d'API dans la
configuration qu'il génère, et le pilote par son API REST : déclarer le répertoire du coffre comme dossier
partagé, ajouter un pair, lister les appareils avec qui il est partagé, en retirer un. Quand l'application
s'arrête, le démon s'arrête avec elle. L'utilisateur ne voit jamais l'interface de Syncthing, ni même son nom
dans la liste des processus.

La propriété importante, c'est qu'il n'y a pas besoin de faire confiance à Syncthing. Il transporte des fichiers
déjà chiffrés, et comme chaque fichier ne grandit que par un bout, il n'a jamais à décider quelle version gagne.

### Comment Syncthing trouve et relie les appareils

L'identifiant d'un appareil Syncthing est le hachage SHA-256 d'un certificat TLS que chaque appareil génère, écrit en base32 :
l'identité est donc la clé elle-même et non un nom. Deux appareils n'acceptent une connexion que si chacun connaît l'identifiant de
l'autre, et la connexion passe toujours par le Block Exchange Protocol (BEP) au-dessus de TLS.

Il y a trois façons de trouver l'autre côté.

| Méthode | Fonctionnement | Quand elle sert |
|---|---|---|
| Découverte locale | Annonce « cet identifiant est ici » sur le réseau local en UDP 21027 | Même Wi-Fi ou même LAN |
| Découverte globale | Enregistre sa propre adresse auprès de serveurs de découverte publics et cherche celle du pair par son identifiant | Réseaux différents |
| Relais | Se connecte via un serveur relais quand les deux appareils ne peuvent pas se joindre directement | Tous deux derrière un NAT |

Même via un relais, TLS est établi entre les deux appareils, donc le relais ne peut rien lire et ne fait que passer des octets. Les
fichiers sont découpés en blocs dont on compare les hachages, et seuls les blocs modifiés sont envoyés, ce qui convient
particulièrement bien à des journaux qui ne grandissent qu'à la fin : les premiers blocs restent identiques, et seule la fin
nouvellement ajoutée circule.

## L'appairage

Deux appareils se synchronisent dès que chacun connaît l'identifiant Syncthing de l'autre, une chaîne de
56 caractères que personne ne veut taper. Il y a deux façons de l'échanger :

- Un QR code : l'appareil affiche `YMEMO1:` suivi de son identifiant, en QR code ou en texte à coller.
- Un code à six chiffres sur le réseau local : chaque appareil affiche un code qui change toutes les
  minutes. Taper le code de l'autre appareil diffuse une demande en UDP sur le réseau local ; l'appareil à qui
  appartient le code répond, et chacun apprend l'identifiant de l'autre.

Six chiffres, c'est très peu d'entropie, donc le code n'est pas envoyé tel quel : il passe par Argon2 pour
dériver une clé qui chiffre l'échange, et réussir à le déchiffrer prouve que l'expéditeur connaît le code. Les
essais sont bornés par le coût d'Argon2, une limite par tentative, la durée de vie d'une minute, et un nouveau
code juste après un appairage réussi. L'échange ne transmet que des identifiants ; Syncthing fait le reste.

## Sur le bureau

L'application de bureau vit dans la zone de notification. Chaque note est sa propre fenêtre sans bordure, qui
s'enregistre à la frappe, se replie sur sa barre de titre d'un double-clic, et s'aimante aux bords de l'écran et
aux autres notes quand on la déplace. Chaque note a sa couleur et son opacité, les notes se rangent dans des
dossiers imbriqués par glisser-déposer dans la liste, et un panneau liste les appareils avec qui le coffre est
partagé. Toutes les quinze secondes, l'application fusionne les nouveaux enregistrements apportés par Syncthing.

Deux détails de plateforme méritent d'être connus. Sous Windows, l'application utilise le moteur de rendu
logiciel de Slint, parce que le moteur OpenGL par défaut échoue sur les machines sans vrais pilotes graphiques,
comme les machines virtuelles et les bureaux à distance. Sous Linux avec Wayland, elle passe par XWayland, parce
que l'aimantation doit connaître et fixer la position des fenêtres, ce que Wayland ne permet pas.

Les installateurs (un `.deb`, un `.rpm` construit dans un conteneur Fedora, et un installateur Windows qui ajoute
aussi la règle de pare-feu dont Syncthing a besoin) sont produits par la CI à chaque tag de version.

Ensuite : [partie 2](/fr/posts/etc/personal/ymemo/ymemo-2-vault-merge/), le coffre et la fusion.
