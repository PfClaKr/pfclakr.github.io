+++
title = "Cybersécurité des robots 4 : le CRA, gestion des vulnérabilités et notification"
description = "Les huit exigences de gestion des vulnérabilités de l'annexe I, partie II du CRA comme un processus qu'un fabricant de robots peut faire tourner, et l'horloge de notification de l'article 14 qui tourne depuis le 11 septembre 2026 : ce qui compte comme activement exploité, qui est prévenu sous 24 heures, et comment les mises à jour de sécurité atteignent des robots sur des sites sans internet."
tags = ["security", "robotics", "regulation", "cra"]
date = 2026-10-30T20:00:00
+++

La [partie 3](/fr/posts/security/robotics/robot-sec-3-cra-requirements/) portait sur ce que le robot doit
être en sortant de l'usine. Celle-ci porte sur ce que le fabricant doit continuer à faire ensuite, pendant
toute la période de support : trouver les vulnérabilités, les corriger, prévenir, et, depuis le
11 septembre 2026, en notifier certaines aux autorités en quelques heures.

## L'annexe I, partie II comme un processus

La partie II liste huit exigences. Lues l'une après l'autre, elles ressemblent à des obligations séparées ;
remises dans l'ordre, elles décrivent une boucle :

| Partie II | Exigence | Dans la boucle |
|---|---|---|
| (1) | Identifier et documenter les composants et les vulnérabilités, avec un SBOM couvrant au moins les dépendances de premier niveau | **Savoir ce qu'il y a dedans** |
| (2) | Traiter et corriger les vulnérabilités sans délai ; mises à jour de sécurité séparées des mises à jour fonctionnelles quand c'est techniquement possible | **Corriger** |
| (3) | Tester et revoir la sécurité régulièrement | **Trouver** |
| (4) | Une fois un correctif disponible, divulguer publiquement les vulnérabilités corrigées : description, produits touchés, impact, gravité, remède | **Informer** |
| (5) | Avoir et appliquer une politique de divulgation coordonnée | **Recevoir** |
| (6) | Faciliter le partage d'informations sur les vulnérabilités, avec une adresse de contact | **Recevoir** |
| (7) | Distribuer les mises à jour de façon sûre | **Livrer** |
| (8) | Diffuser les mises à jour de sécurité sans délai et gratuitement, avec des messages d'information | **Livrer** |

```mermaid
flowchart TB
  recv["Recevoir<br>signalements, flux CVE"] --> triage["Trier<br>concerné ? exploitable ?"]
  triage -->|non concerné| vex["Noter pourquoi<br>(VEX)"]
  triage -->|concerné| fix["Corriger<br>bundle de sécurité"]
  fix --> tell["Avis<br>clients, public"]
  tell --> deliver["Livrer<br>site par site"]
  deliver --> recv
```

## Savoir ce qu'il y a dedans : le SBOM

Tout le reste dépend du point (1). Une image de robot construite à partir de Debian contient près d'un millier
de paquets avant même le logiciel du fabricant, et un flux de vulnérabilités ne sert à rien si l'on ne sait
pas lesquelles de ses entrées nous concernent.

Sur les robots sur lesquels je travaille, le SBOM est produit dans le pipeline de CI qui construit l'image :
syft lit le système de fichiers racine construit et écrit un document CycloneDX, envoyé à Dependency-Track à
chaque release. Dependency-Track garde une version de projet par release, compare en continu ses composants
aux bases de vulnérabilités, et lève un constat quand un nouveau CVE touche un paquet déjà sur le terrain.
La [partie 5](/fr/posts/security/robotics/robot-sec-5-sbom-cve/) détaille la mise en place pour une image
Debian et là où elle devient bruyante.

Le CRA demande de garder le SBOM dans la documentation technique, pas de le publier. Les clients le
demanderont quand même, et le leur remettre est en général une affaire de contrat.

## Recevoir : une porte pour ceux qui signalent

Les points (5) et (6) concernent les gens extérieurs à l'entreprise qui trouvent des problèmes : chercheurs,
équipes sécurité des clients, intégrateurs. Il leur faut une adresse et une promesse sur la suite :

- un contact sécurité facile à trouver : une adresse `security@`, et un fichier `security.txt` sous
  `/.well-known/` sur le site de l'entreprise (RFC 9116), qui pointe vers elle et vers la politique ;
- une politique de divulgation qui dit comment les signalements sont accusés, en combien de temps un
  correctif est attendu, et quand la personne peut publier ;
- quelqu'un qui lit vraiment la boîte, ce qui semble évident et c'est là qu'échouent la plupart des
  programmes.

Les découvertes du fabricant lui-même comptent aussi, comme les vulnérabilités dans le code des autres :
quand le fabricant en trouve une dans un composant intégré, libre compris, il doit la signaler à qui
maintient ce composant.

## Trier : concerné, exploitable, urgent

La plupart des constats d'un scanner de SBOM ne demandent pas de correctif sur le robot : la fonction
vulnérable n'est pas utilisée, le service ne tourne pas, ou le paquet n'est là que pour la construction. Le
CRA ne demande pas de tout corriger ; il demande de traiter les vulnérabilités selon le risque qu'elles
représentent. Le travail consiste à décider, pour chaque constat, et à écrire la décision :

- non concerné, avec la raison (les déclarations VEX sont la façon standard de le noter, et
  Dependency-Track peut les garder constat par constat) ;
- concerné, peu urgent : corrigé dans le prochain bundle de sécurité ;
- concerné et exploitable depuis le réseau où se trouve le robot : un correctif maintenant, et la
  question de la notification plus bas.

Pour un robot qui n'a qu'une IHM web locale et un accès technicien, « exploitable depuis le réseau du site »
réduit beaucoup le champ, ce qui est précisément pourquoi la
[partie 3](/fr/posts/security/robotics/robot-sec-3-cra-requirements/) s'est attardée sur ce qui écoute où.

## Corriger et livrer : des bundles de sécurité, apportés sur site

Le point (2) demande des mises à jour de sécurité séparées des mises à jour fonctionnelles quand c'est
techniquement possible. Sur un système à base d'images, cela veut dire une branche de release qui ne prend que
des correctifs de sécurité : la même image que celle sur le terrain, avec les paquets Debian et les composants
corrigés, sans nouvelle fonction qui demanderait une revalidation sur site. C'est la différence entre une mise
à jour qu'un client accepte la semaine suivante et une qu'il repousse à la prochaine fenêtre de maintenance,
dans six mois.

Le point (8) demande de diffuser les mises à jour sans délai et gratuitement. Sur des sites sans internet, la
« diffusion » s'arrête à un technicien : le bundle RAUC signé est apporté sur site et déployé par Ansible. Le
délai de livraison devient alors une question de planning, et l'avis de sécurité compte davantage : pour un
problème grave, le client doit être prévenu avant l'arrivée du technicien, avec les mesures qu'il peut
appliquer lui-même en attendant, comme bloquer un port au niveau du réseau.

## Informer : les avis de sécurité

Une fois le correctif disponible, le point (4) demande de divulguer publiquement la vulnérabilité corrigée,
avec assez de détails pour en juger : ce qui est touché, l'impact et la gravité, et quoi faire. La publication
peut être retardée quand divulguer créerait plus de risque qu'elle n'en retire, par exemple tant que la
plupart des robots ne sont pas corrigés. Le support habituel est un avis de sécurité sur le site web, avec une
version lisible par machine en CSAF pour les clients qui les traitent automatiquement.

## Qui attribue les numéros CVE

Les avis de sécurité désignent en général les vulnérabilités par un numéro CVE, et ces numéros ne sont pas choisis par n'importe qui :
ils sont attribués par des organismes appelés CNA (CVE Numbering Authorities), chacun dans son périmètre. Les grands éditeurs, les
distributions Linux et les CERT nationaux sont des CNA, et ce qui sort de leur périmètre revient à un organisme parent ou au CNA de
dernier recours (MITRE).

Un fabricant de robots peut obtenir des numéros pour les vulnérabilités de son produit de deux façons : devenir CNA pour ses propres
produits, ou en demander à un CNA existant. Avec quelques vulnérabilités par an, demander est l'option réaliste, et passer par un
coordinateur qui gère aussi la date de publication règle d'un coup le numéro et le calendrier.

Les vulnérabilités des paquets Debian ont déjà un numéro venu de l'amont ou de Debian, donc l'avis du fabricant cite ce CVE et
ajoute « quelles versions du robot sont touchées et quel bundle corrige ». Il ne faut de nouveaux numéros que pour le code écrit par
le fabricant, comme l'IHM ou le logiciel de gestion. Pour mémoire, l'ENISA est elle aussi enregistrée comme CNA et exploite la base
européenne de vulnérabilités (EUVD) prévue par NIS2.

## L'article 14 : l'horloge de notification

Depuis le 11 septembre 2026, deux types d'événements doivent être notifiés, pour tous les produits du
périmètre, y compris des robots vendus il y a des années :

- une vulnérabilité activement exploitée : il existe des preuves fiables que quelqu'un l'a exploitée sans
  l'autorisation du propriétaire. Un CVE dans le rapport du SBOM n'en est pas une ; un CVE que l'éditeur ou un
  catalogue public signale comme utilisé dans des attaques, ou dont l'exploitation a été vue sur un robot
  client, en est une ;
- un incident grave touchant la sécurité du produit : qui nuit à sa capacité à protéger des données ou
  des fonctions, ou qui conduit à introduire ou exécuter du code malveillant.

| Quand | Vulnérabilité | Incident grave |
|---|---|---|
| 24 h après en avoir pris connaissance | Alerte précoce | Alerte précoce, et s'il semble malveillant |
| 72 h | Notification : le produit, la nature de l'exploitation, les mesures prises, celles que les utilisateurs peuvent prendre | Notification avec le même genre de détails |
| Ensuite | Rapport final dans les 14 jours suivant la disponibilité d'un correctif ou d'une atténuation | Rapport final sous un mois |

Les notifications passent par la plateforme unique de l'ENISA, vers le CSIRT de l'État membre où le fabricant
a son établissement principal et vers l'ENISA en même temps. Les utilisateurs touchés doivent aussi être
informés, avec les mesures qu'ils peuvent appliquer. Une horloge de 24 heures qui démarre un vendredi soir ne
laisse pas le temps de décider qui notifie ; c'est une courte procédure interne à écrire avant d'en avoir
besoin : qui décide que quelque chose est « activement exploité », qui a accès à la plateforme, et qui appelle
les clients.

Ensuite : [partie 5](/fr/posts/security/robotics/robot-sec-5-sbom-cve/), SBOM et CVE pour une image Debian.
