+++
title = "Cybersécurité des robots 3 : les exigences essentielles du CRA, en termes d'ingénieur"
description = "Les treize exigences produit de l'annexe I du CRA confrontées à un vrai robot : Debian sur x86, une IHM web locale avec un mot de passe partagé par rôle, un accès de service par Ansible, des mises à jour RAUC signées et un Secure Boot avec ses propres clés. Ce que devient chaque exigence, et où sont les manques."
tags = ["security", "robotics", "regulation", "cra", "linux"]
date = 2026-10-25T20:00:00
+++

L'annexe I du CRA a deux parties. La partie II porte sur le processus de gestion des vulnérabilités, objet de
la [partie 4](/fr/posts/security/robotics/robot-sec-4-cra-vulnerabilities/). La partie I, sujet de celle-ci,
porte sur le produit : treize propriétés qu'il doit avoir, écrites dans la langue du droit plutôt que de
l'ingénierie. Le but ici est de les traduire, face au robot décrit dans la
[partie 1](/fr/posts/security/robotics/robot-sec-1-map/) :

- Debian sur un ordinateur x86, partitions racine A/B avec une racine en lecture seule et un `/etc`
  inscriptible en overlay ;
- une IHM web servie localement par le robot, avec un mot de passe partagé par rôle ;
- du Wi-Fi vers le réseau du client, sans internet ;
- des techniciens de service qui accèdent au robot et déploient par Ansible ;
- des mises à jour en bundles RAUC, signés dans la CI ;
- Secure Boot avec nos propres clés et une racine vérifiée par dm-verity.

## D'abord, l'analyse de risque

Les treize exigences ne sont pas une liste à cocher les yeux fermés. L'article 13 demande au fabricant
d'évaluer les risques cyber du produit, et c'est cette évaluation qui décide quelles exigences s'appliquent
et comment. Elle va dans la documentation technique. Une exigence qui ne s'applique pas demande une raison
écrite ; « le robot n'a pas internet » est un fait à prendre en compte, pas une raison d'ignorer quoi que ce
soit, puisque le réseau du client est un réseau et l'ordinateur portable d'un technicien un appareil.

## Les treize, une par une

| Annexe I, partie I (2) | En clair | Sur ce robot |
|---|---|---|
| (a) | Aucune vulnérabilité exploitable connue à la mise sur le marché | Contrôle avant release sur le rapport de vulnérabilités du SBOM ([partie 5](/fr/posts/security/robotics/robot-sec-5-sbom-cve/)) |
| (b) | Sûr par défaut, avec un retour possible à l'état d'origine | Pas de mot de passe par défaut commun à la flotte ; services coupés sauf besoin ; remise à zéro |
| (c) | Vulnérabilités corrigeables par mises à jour, automatiques si applicable, utilisateurs informés | Bundles RAUC ; « automatique » limité par un site hors ligne |
| (d) | Protection contre les accès non autorisés, et signalement | Comptes IHM, clés par technicien, journal des échecs de connexion |
| (e) | Confidentialité des données stockées et transmises | TLS si l'IHM sort du robot ; partition de données chiffrée |
| (f) | Intégrité des données, commandes, programmes et configuration, et signalement des corruptions | Bundles signés, Secure Boot et racine vérifiée |
| (g) | Minimisation des données | Seuls les journaux et les cartes dont le robot a besoin |
| (h) | Disponibilité des fonctions essentielles, résistance au déni de service | Sécurité indépendante de Linux ; services qui se dégradent au lieu de tomber |
| (i) | Impact minimal sur les autres appareils et réseaux | Pas de tempête de broadcast, pas de scan, reconnexions limitées |
| (j) | Surface d'attaque limitée, interfaces externes comprises | Peu de sockets en écoute, pare-feu à refus par défaut, pas d'outils de debug en production |
| (k) | Atténuation de l'exploitation | Sandboxing systemd, AppArmor, durcissement du noyau ([partie 9](/fr/posts/security/robotics/robot-sec-9-anssi-hardening/)) |
| (l) | Enregistrement et surveillance de l'activité liée à la sécurité, avec désactivation possible | journald, historique des connexions et des mises à jour |
| (m) | L'utilisateur peut effacer toutes les données et réglages de façon sûre | Un effacement qui atteint l'overlay et la partition de données |

La plupart relèvent des bonnes pratiques ordinaires. Quelques-unes méritent plus d'une ligne.

## (b) et (d) : le mot de passe partagé

Un mot de passe partagé par rôle est la configuration d'IHM la plus courante sur les machines industrielles,
et celle contre laquelle le CRA pousse le plus fort. Le problème n'est pas qu'il soit partagé au sein de
l'équipe d'un site ; c'est que la même valeur par défaut se retrouve sur chaque robot, dans chaque manuel, et
dans la tête de chaque ancien employé et intégrateur. Sûr par défaut veut dire au minimum :

- un mot de passe différent par robot ou par site, fixé à la mise en service plutôt que livré, la valeur
  livrée ne servant qu'à en définir une nouvelle ;
- une limite sur les tentatives de connexion, et les échecs écrits dans le journal pour que le
  « signalement d'accès non autorisé » de (d) ait quelque chose à signaler ;
- et idéalement des comptes personnels pour les techniciens, pour qu'une action remonte à une personne,
  ce que le règlement Machines demandera de toute façon pour les réglages de sécurité
  ([partie 6](/fr/posts/security/robotics/robot-sec-6-machinery/)).

Il en va de même pour le chemin des techniciens. Ansible atteint le robot en SSH, ce qui en fait l'interface
la plus puissante du robot : qui détient cet accès peut installer n'importe quoi. Des clés par technicien
plutôt qu'une clé partagée, l'authentification par mot de passe désactivée, et le démon SSH à l'écoute
seulement là où les techniciens se connectent réellement, pas sur le Wi-Fi du client par défaut.

## (e) et (j) : où l'IHM écoute

Une IHM web servie localement peut vouloir dire deux choses, et la réponse tranche deux exigences d'un coup :

- si elle n'existe que pour l'écran du robot, elle doit écouter sur `127.0.0.1` et nulle part ailleurs.
  Elle ne fait alors pas partie de la surface d'attaque réseau, et le chiffrement du transport ne se pose
  pas ;
- si des opérateurs y accèdent aussi depuis une tablette ou le PC d'un superviseur par le réseau du site,
  c'est un service réseau : il lui faut TLS (un certificat par robot, idéalement émis par une AC en
  laquelle le client a confiance) et l'authentification ci-dessus.

Savoir dans quel cas on est prend une commande sur un robot en marche, et cela vaut la peine parce que la
réalité s'éloigne du design. Un exemple de ce qu'elle montre :

```console
$ ss -tlnpu
Netid State  Local Address:Port  Process
tcp   LISTEN 127.0.0.1:8080      users:(("hmi-server",pid=812))
tcp   LISTEN 0.0.0.0:22          users:(("sshd",pid=640))
```

Tout ce qui est lié à `0.0.0.0` ou `[::]` est joignable depuis chaque réseau où se trouve le robot.
Derrière, une politique `nftables` à refus par défaut qui n'ouvre que ce que la liste ci-dessus doit
ouvrir, pour qu'un service ajouté plus tard ne devienne pas joignable par accident.

## (f) : l'intégrité, et la place du Secure Boot

Les bundles RAUC signés protègent déjà la *livraison* du logiciel : un bundle qui n'est pas signé par la bonne
clé ne s'installe pas. Ce qu'ils ne protègent pas, c'est la suite : avec un accès root, ou avec le disque en
main, quelqu'un peut modifier le système de fichiers racine, le chargeur de démarrage, ou le trousseau de clés
avec lequel le robot vérifie les bundles. La racine en lecture seule rend les changements accidentels
improbables, pas les changements délibérés.

Fermer cette brèche est le rôle d'une chaîne de démarrage vérifiée : UEFI Secure Boot avec les clés du
fabricant, un chargeur et un noyau signés, et un système de fichiers racine dont le hachage est vérifié à la
lecture (dm-verity). C'est déjà en place sur ce robot, et la
[partie 10](/fr/posts/security/robotics/robot-sec-10-update-chain/) la suit jusqu'au bout. L'exigence (f)
demande aussi de *signaler* la corruption : un démarrage qui échoue à la vérification doit laisser une trace
là où un technicien la verra, pas seulement un robot qui ne démarre pas.

## (c) : « automatique » sans internet

Le CRA veut que les mises à jour de sécurité s'installent automatiquement par défaut, avec une option pour
refuser, « le cas échéant ». Sur un robot dans un site sans internet, avec des mises à jour apportées par un
technicien, l'installation automatique telle qu'écrite ne s'applique pas, et l'analyse de risque doit le
dire. Ce qui reste applicable, c'est le reste de (c) : un moyen d'installer les mises à jour de sécurité,
informer l'utilisateur qu'il en existe une, et pouvoir la reporter, ce qui sur un site industriel veut dire la
planifier avec le client plutôt qu'à un moment arbitraire.

## (h) et (i) : le robot comme citoyen du réseau

La disponibilité a un sens précis sur un robot : les fonctions de sécurité ne doivent pas dépendre de la bonne
santé de l'ordinateur Linux. Un déni de service qui sature l'ordinateur de navigation doit arrêter le robot
de façon sûre, pas le rendre dangereux, et cette séparation est surtout une question de conception de la
sécurité machine, que le CRA partage avec le règlement Machines.

L'exigence (i) en est le miroir : le robot ne doit pas nuire au réseau où il vit. En pratique, des boucles de
reconnexion bornées, pas de protocoles de découverte agressifs, et des journaux qui n'inondent pas un serveur
syslog quand quelque chose tourne mal.

## (l) et (m) : les journaux dedans, les données dehors

`journald` en stockage persistant avec une taille plafonnée couvre l'essentiel de (l), à condition que les
événements de sécurité soient vraiment journalisés : connexions et échecs sur l'IHM et en SSH, changements de
privilèges, installations de bundles et changements de partition. La désactivation dont parle le CRA a du
sens pour les produits grand public ; sur un robot industriel, le client voudra plutôt recevoir les journaux
dans son propre système que les couper.

Pour (m), une remise à zéro sur un système A/B avec overlay doit atteindre trois endroits : la couche
supérieure de l'overlay (tout ce qui a changé dans `/etc`), la partition de données (cartes, journaux,
configuration du site), et les identifiants ou certificats installés à la mise en service. Un robot qui
revient d'un client et repart chez un autre ne doit rien emporter du réseau du premier site.

## Ce qu'il faut dire aux utilisateurs

Si l'annexe I fixe les exigences du produit lui-même, l'annexe II liste les informations qui doivent l'accompagner. Pour un
ingénieur, cela ressemble à de la paperasse, mais c'est en réalité un engagement public sur des choix de conception, qui renvoie aux
exigences ci-dessus.

- Le nom et les coordonnées du fabricant, et le point de contact pour signaler des vulnérabilités
- L'identification du produit, sa destination et les mauvais usages prévisibles qui pourraient affecter la sécurité
- L'endroit où trouver la déclaration UE de conformité
- Le type de support de sécurité et sa date de fin
- Comment mettre le produit en service de façon sûre, comment les mises à jour s'installent, et comment effacer les données et
  mettre le produit hors service de façon sûre
- Où obtenir le SBOM, s'il est mis à disposition des utilisateurs

Appliqué au robot, cela veut dire que le guide de mise en service doit contenir une étape pour changer les mots de passe partagés
((b) et (d)), que le guide de mise à jour doit expliquer l'installation d'un bundle de sécurité ((c)), et que le guide de mise hors
service doit décrire l'effacement de la partition de données ((m)). Annoncer la date de fin de support à l'achat renvoie directement
au calendrier Debian de la [partie 2](/fr/posts/security/robotics/robot-sec-2-cra-scope/).

Ensuite : [partie 4](/fr/posts/security/robotics/robot-sec-4-cra-vulnerabilities/), gestion des
vulnérabilités et notification.
