+++
title = "Ymemo 3 : le téléphone, les photos et un chemin de retour"
description = "Ymemo sur Android : le cœur Rust via flutter_rust_bridge, Syncthing livré sous la forme d'un faux .so, des photos en blobs à chiffrement convergent, une clé de données enveloppée qui rend les changements de mot de passe instantanés et les codes de récupération possibles, l'historique lu directement dans les journaux, et l'appairage de deux appareils en un scan et une approbation."
tags = ["rust", "flutter", "android", "sync", "security"]
date = 2026-08-23T20:00:00
+++

Les [parties 1](/fr/posts/etc/personal/ymemo/ymemo-1-architecture/) et [2](/fr/posts/etc/personal/ymemo/ymemo-2-vault-merge/)
ont construit un coffre qui fusionne correctement entre ordinateurs. Mais une application de notes qui ne suit pas
sur le téléphone n'est qu'une moitié d'application, les notes contiennent aussi des images, et les mots de passe
s'oublient. Cette partie traite de ces trois points.

## Le même cœur sur Android

L'application téléphone est en Flutter, et tout ce qui est sous les écrans est le même cœur Rust que sur le
bureau. `ymemo-ffi` expose le coffre via `flutter_rust_bridge`, qui génère le côté Dart ; les liaisons générées sont
versionnées, donc construire l'application ne demande pas le générateur. La version du NDK Android est figée pour
que Gradle et `cargo-ndk` utilisent la même, et les textes de l'interface viennent du même catalogue que ceux du
bureau, si bien qu'une traduction s'écrit une fois pour les deux applications.

## Syncthing sur un téléphone

Sur le bureau, Syncthing est un binaire à côté de l'application. Android complique les choses : une application
ne peut exécuter que des fichiers de son répertoire de bibliothèques natives, là où l'installateur décompresse les
bibliothèques `.so`. Syncthing, compilé pour l'architecture du téléphone, est donc livré sous le nom
`jniLibs/<abi>/libsyncthing.so`. C'est un exécutable, pas une bibliothèque ; le nom sert à le faire décompresser dans
le seul répertoire d'où Android laisse une application lancer quelque chose, et la construction précise de ne pas
le compresser dans l'APK.

Le démon ne tourne que lorsque l'application est au premier plan. Android gèle de toute façon les processus en
arrière-plan, et le garder en vie voudrait dire un service de premier plan avec une notification permanente pour
une application de notes. Ouvrir l'application démarre Syncthing et rattrape les autres appareils ; la fermer
l'arrête. L'appairage fonctionne comme sur le bureau : la caméra scanne le QR code de l'autre appareil, ou le code
à six chiffres le trouve sur le même Wi-Fi.

Deux fuites propres à Android sont aussi fermées. Le cache SQLite en clair est exclu des sauvegardes Android, qui
le copieraient sinon vers un compte cloud. Et tant que le verrouillage en arrière-plan est actif, l'application
masque son contenu dans le sélecteur d'applications, pour qu'un coffre verrouillé ne montre pas ses notes en
miniature.

## Les photos

Une photo jointe à une note vit sous forme de blob à côté des journaux :

```text
vault/
  blobs/<sha256 du clair>.ymblob
```

Trois propriétés la font s'accorder avec le reste de la conception :

- Les blobs sont immuables, parce que leur nom est le hachage de leur contenu. Comme les journaux, ils ne
  peuvent pas entrer en conflit, et la même photo jointe sur deux appareils devient un seul fichier.
- Le chiffrement est convergent : le nonce est dérivé du hachage du clair au lieu d'être tiré au hasard. La même
  photo se chiffre donc en les mêmes octets sur chaque appareil. Avec un nonce aléatoire, deux appareils ajoutant la
  même photo écriraient deux fichiers différents sous un même nom, et Syncthing en ferait des copies de conflit. Des
  photos différentes ont des hachages différents, donc un nonce n'est jamais réutilisé. Le prix : qui détient le
  coffre peut voir que deux blobs sont la même photo, sans pouvoir voir la photo.
- Rien n'est jamais supprimé. Retirer une photo d'une note laisse son blob sur le disque. Dans un système en ajout
  seul, un appareil ne peut pas savoir si la note d'un autre appareil y fait encore référence, et une mauvaise
  suppression ferait disparaître une photo ailleurs. L'espace disque est le prix de ne jamais perdre une image.

Sur le bureau, une photo s'affiche sur la note et se redimensionne ; sur le téléphone, elle vient de la galerie ou
de l'appareil photo.

## Une clé de données derrière le mot de passe

Si le mot de passe maître dérivait la clé qui chiffre tout, le changer coûterait cher (chaque journal rechiffré,
sur chaque appareil) et un mot de passe oublié serait définitif. Le coffre a donc une clé de données aléatoire
de 32 octets qui chiffre les journaux et les blobs, et le mot de passe ne fait que l'envelopper :

```mermaid
flowchart TB
  pw["mot de passe maître"] -->|Argon2id| pk["clé du mot de passe"]
  rc["code de récupération"] -->|Argon2id| rk["clé de récupération"]
  pk -->|enveloppe| dk["clé de données<br>32 octets aléatoires"]
  rk -->|enveloppe| dk
  dk -->|chiffre| logs["journaux et blobs"]
```

Changer le mot de passe réécrit une seule enveloppe dans `vault.json` : instantané, quelle que soit la taille du
coffre, et rien d'autre ne change sur aucun appareil. Un code de récupération enveloppe la même clé de données
une seconde fois. Il n'est affiché qu'une fois, juste après la création du coffre : huit groupes de quatre caractères
tirés d'un alphabet sans les paires qu'on confond en recopiant à la main (`I`/`1`, `O`/`0`), soit 160 bits
d'entropie. Avec lui, un mot de passe oublié devient un nouveau mot de passe plutôt qu'un coffre perdu. C'est aussi
une seconde clé du coffre, qui mérite le même soin que le mot de passe ; seule son enveloppe est stockée, donc un
code perdu l'est pour de bon.

Les coffres créés avant l'enveloppement s'ouvrent toujours (une enveloppe vide veut dire « la clé de données est la
clé du mot de passe ») et sont réécrits au nouveau format au premier changement de mot de passe.

### Là où l'on retrouve la même structure

Chiffrer les données avec une clé aléatoire puis envelopper cette clé avec une autre s'appelle en général le chiffrement par
enveloppe (envelope encryption), et on le trouve à plus d'endroits qu'on ne le croit.

- Le chiffrement de disque LUKS : le disque est chiffré avec une seule clé maîtresse, et chaque phrase de passe ou fichier de clé se
  trouve dans un emplacement de clé sous forme de copie enveloppée de cette clé. LUKS2 accepte jusqu'à 32 emplacements, donc changer
  une phrase de passe ou ajouter une clé de secours ne rechiffre jamais tout le disque.
- Les gestionnaires de mots de passe : une clé dérivée du mot de passe maître qui enveloppe la clé symétrique du coffre est la
  conception habituelle.
- Les KMS dans le cloud : le service fournit une clé de données, les données sont chiffrées avec elle, et seule la clé de données
  enveloppée par la clé du KMS est stockée à côté des données.

L'avantage commun est celui vu plus haut : changer la clé extérieure coûte peu, quelle que soit la taille des données. La limite
commune est la même aussi : si la clé de données elle-même fuit, la ré-envelopper ne sert à rien, et il faut rechiffrer les données
sous une nouvelle clé.

## L'historique, déjà dans les journaux

Chaque modification est un changement Automerge qui enregistre quel appareil l'a faite et quand, aucun appareil ne
réécrit le journal d'un autre, et rien n'est supprimé. L'historique de chaque note est donc déjà dans le coffre.
Ouvrir l'historique d'une note rejoue les changements un à un dans un document neuf et relit la note après chacun ;
les changements qui ne la touchent pas ne produisent pas de version. Toute version peut être restaurée, ce qui
revient simplement à la réécrire comme un nouveau changement.

Syncthing a son propre versionnage de fichiers, et ce n'est pas l'historique : la copie qu'il garde d'un journal en
ajout seul est un préfixe du même journal. Il reste activé, pour un autre rôle : si un plantage ou un disque plein
tronque le journal d'un appareil, cette troncature se synchronise partout, et la copie gardée par Syncthing est le
chemin de retour. C'est une sauvegarde, pas un historique.

## L'appairage en un scan

Syncthing n'appaire deux appareils que lorsque chacun a ajouté l'autre. Demander à l'utilisateur de scanner dans les
deux sens invite un appairage à moitié fait, qui a l'air connecté et ne synchronise rien. Syncthing connaît déjà la
moitié manquante : quand un appareil inconnu appelle, il refuse la connexion et note l'appelant comme en attente.
Ymemo en fait une demande sur l'autre appareil. Scanner un seul code enregistre ce côté et commence à appeler ;
l'autre appareil affiche « un appareil veut se connecter », et l'autoriser complète l'appairage.

Un code d'appairage n'est pas un secret (il s'affiche à l'écran), donc quiconque le copie pourrait faire apparaître
une demande. Les deux écrans affichent donc un code de huit caractères calculé à partir de la paire triée des
identifiants, et la personne qui approuve vérifie qu'ils correspondent : la même comparaison numérique que
l'appairage Bluetooth. Un code copié ne peut pas faire apparaître les mêmes caractères sur l'appareil usurpé. La voie
du code à six chiffres n'en a pas besoin : son code est un secret partagé qui change, et elle complète déjà les deux
moitiés.

## Le reste

- Le verrouillage : verrouiller tout de suite, après une période d'inactivité, ou rester déverrouillé un nombre
  de jours donné.
- Une seule instance par utilisateur, et `ymemo --quit` pour la fermer ; les installateurs ferment
  l'application en cours avant de la remplacer, et la désinstallation supprime les données locales de l'appareil.
- Une vérification de mise à jour, la seule requête que Ymemo envoie au serveur de qui que ce soit : environ une
  fois par jour, une simple requête à l'API de GitHub pour la dernière version, sans aucun identifiant. Elle ne fait
  qu'informer ; rien n'est téléchargé ni installé, et elle peut être désactivée.

Ensuite : [partie 4](/fr/posts/etc/personal/ymemo/ymemo-4-release/), le chemin vers la 1.0.
