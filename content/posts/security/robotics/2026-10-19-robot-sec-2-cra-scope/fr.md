+++
title = "Cybersécurité des robots 2 : le CRA, périmètre, catégories et calendrier"
description = "Ce que le Cyber Resilience Act considère comme un produit, qui porte quelle obligation dans la chaîne, comment les catégories par défaut, importante et critique fixent la procédure d'évaluation, et pourquoi une période de support d'au moins cinq ans se heurte au calendrier de Debian sur un robot qui vit dix ans."
tags = ["security", "robotics", "regulation", "cra"]
date = 2026-10-19T20:00:00
+++

La [partie 1](/fr/posts/security/robotics/robot-sec-1-map/) a placé le Cyber Resilience Act parmi les
autres textes. Cette partie lit de près ses premiers chapitres : ce qu'il couvre, sur qui il fait peser les
obligations, dans quelle catégorie tombe un produit et ce qui en découle, et les dates qui comptent.

## Ce qui est un produit

Le CRA s'applique aux « produits comportant des éléments numériques mis à disposition sur le marché dont la
destination ou l'utilisation raisonnablement prévisible comprend une connexion de données logique ou
physique, directe ou indirecte, à un appareil ou à un réseau ». Le matériel qui contient du logiciel comme
le logiciel vendu seul sont concernés. Deux détails élargissent le filet :

- Le traitement de données à distance fait partie du produit quand celui-ci ne peut pas remplir une de
  ses fonctions sans lui et que le fabricant en est responsable. Un service cloud dont un robot a besoin
  pour fonctionner est couvert comme partie du robot.
- Un logiciel vendu séparément est un produit à part entière. Un gestionnaire de flotte installé sur le
  serveur du client, un outil de configuration pour les techniciens, une application mobile : chacun, s'il
  est mis à disposition sur le marché, a ses propres obligations.

Certains secteurs sont exclus parce que leur propre droit couvre déjà la cybersécurité : dispositifs
médicaux, véhicules à moteur, aviation civile, équipements marins, et produits conçus uniquement pour la
sécurité nationale ou la défense. Un robot d'entrepôt n'est dans aucun d'eux.

Le logiciel libre est hors périmètre quand il n'est pas fourni dans le cadre d'une activité commerciale, et
les fondations qui soutiennent des projets libres relèvent d'un régime allégé de « steward ». Cela ne retire
pas Debian, GRUB ou le noyau Linux des épaules du fabricant : une fois dans un robot vendu, c'est le
fabricant du robot qui en répond, et il doit faire preuve de diligence quand il intègre des composants
tiers.

## Qui porte quoi

| Rôle | Obligations principales |
|---|---|
| **Fabricant** | Respecte les exigences essentielles, évalue la conformité, rédige la documentation technique, appose le marquage CE, gère les vulnérabilités pendant la période de support, notifie |
| **Importateur** | Ne met sur le marché que des produits conformes, vérifie le marquage CE et la documentation, en garde une copie |
| **Distributeur** | Vérifie le marquage CE et la documentation avant de vendre, signale les non-conformités |

Quiconque apporte une « modification substantielle » à un produit déjà sur le marché, ou le vend sous son
propre nom, en devient le fabricant pour ces obligations. Un intégrateur qui modifie le logiciel d'un robot
d'une manière qui touche sa sécurité est dans cette position.

## Les catégories fixent la procédure

La plupart des produits sont dans la catégorie par défaut, et le fabricant peut les évaluer seul (module A,
contrôle interne). Les annexes III et IV listent les produits dont la fonction compte assez pour la sécurité
pour exiger davantage :

| Catégorie | Exemples tirés des annexes | Procédure |
|---|---|---|
| Par défaut | Tout ce qui n'est pas listé, robot mobile compris | Auto-évaluation |
| Importante, classe I | Systèmes d'exploitation, gestionnaires de démarrage, routeurs et commutateurs, VPN, systèmes de gestion de réseau, gestionnaires de mots de passe | Auto-évaluation seulement avec normes harmonisées (ou schéma de certification) appliquées entièrement ; sinon organisme notifié |
| Importante, classe II | Hyperviseurs et runtimes de conteneurs, pare-feu et détection d'intrusion, microcontrôleurs résistants à l'effraction | Organisme notifié |
| Critique | Boîtiers de sécurité matériels, passerelles de compteurs intelligents, cartes à puce et éléments sécurisés | Certification européenne quand elle est exigée, sinon comme la classe II |

La catégorie suit la fonctionnalité principale du produit. Un robot qui fait tourner un système
d'exploitation ne devient pas un système d'exploitation ; il reste dans la catégorie par défaut. Ce sont les
fournisseurs du système d'exploitation, du gestionnaire de démarrage ou d'un routeur intégré au robot qui
suivent les procédures plus strictes pour ces composants, une raison de plus pour le fabricant du robot de
savoir exactement ce qu'il contient.

## Le calendrier, et les robots déjà vendus

| Date | S'applique |
|---|---|
| 10 déc. 2024 | Entrée en vigueur du règlement |
| 11 juin 2026 | Règles pour les organismes qui évalueront la conformité |
| 11 sept. 2026 | Notification des vulnérabilités activement exploitées et des incidents graves (article 14) |
| 11 déc. 2027 | Tout le reste |

Les produits mis sur le marché avant le 11 décembre 2027 ne relèvent des exigences essentielles que s'ils
sont modifiés substantiellement ensuite. L'obligation de notification fait exception : depuis le
11 septembre 2026, elle couvre tous les produits du périmètre, y compris ceux vendus il y a des années. Un
robot de 2022 qui tourne encore dans un entrepôt doit être notifié si l'une de ses vulnérabilités est
exploitée.

La Commission a publié en juillet 2026 des lignes directrices sur l'application du règlement, et les normes
harmonisées sont encore en cours de rédaction : pour l'instant, les références sont le texte, ces lignes
directrices et les normes existantes.

## La période de support rencontre le calendrier de Debian

Le fabricant fixe une période de support qui reflète la durée d'utilisation attendue du produit, et elle ne
peut pas être inférieure à cinq ans, sauf si le produit sert moins longtemps. Pendant cette période, il doit
traiter les vulnérabilités et fournir des mises à jour de sécurité ; chacune doit ensuite rester disponible
au moins dix ans après sa publication, ou jusqu'à la fin de la période de support si c'est plus tard.

Les robots d'entrepôt s'achètent pour une décennie ou plus, donc cinq ans est un plancher, pas un objectif.
C'est là qu'on rencontre la distribution :

| Version de Debian | Support de sécurité normal | Fin de la LTS |
|---|---|---|
| 12 « bookworm » | jusqu'en juillet 2026 | 30 juin 2028 |
| 13 « trixie » (stable depuis août 2025) | jusqu'en août 2028 | 30 juin 2030 |

Un robot livré sous bookworm en 2025 avec une période de support de dix ans survit de sept ans au support de
sécurité gratuit de Debian. Il n'y a que quelques façons de combler l'écart, et chacune est une décision à
prendre avant la livraison, pas après :

- prévoir des mises à niveau majeures du système sur le terrain, ce qu'une disposition A/B rend
  réaliste : la nouvelle version s'installe dans la partition inactive comme n'importe quelle mise à jour ;
- acheter un support commercial étendu pour l'ancienne version, pour les années au-delà de la LTS ;
- raccourcir la période de support à ce qui peut vraiment être tenu, et l'annoncer, puisque le CRA
  exige d'indiquer la fin du support au moment de l'achat.

## Ce que contient la documentation technique

Que l'évaluation soit faite en interne ou par un organisme notifié, elle repose sur la documentation technique rédigée par le
fabricant. L'annexe VII en fixe la table des matières, qui se lit à peu près ainsi du point de vue d'un fabricant de robots.

1. Une description générale : destination, versions logicielles qui influent sur la sécurité, informations fournies aux
   utilisateurs (annexe II)
2. Une description de la conception, du développement, de la production et du traitement des vulnérabilités : architecture du
   système, SBOM, politique de divulgation des vulnérabilités, contact de signalement, distribution sécurisée des mises à jour
3. L'évaluation des risques de cybersécurité
4. Les éléments pris en compte pour fixer la période de support
5. La liste des normes harmonisées ou spécifications communes appliquées et, pour ce qui n'est pas couvert par une norme, la façon
   dont l'exigence est remplie
6. Les rapports d'essais et de vérification
7. Une copie de la déclaration UE de conformité

Cette documentation doit rester à la disposition des autorités de surveillance du marché pendant dix ans après la mise sur le
marché, ou pendant la période de support si elle est plus longue. Plutôt que de la rédiger d'un coup, le plus réaliste est de
ranger sous cette table des matières les résultats des activités vues dans cette série (évaluation des risques, SBOM, traitement des
vulnérabilités, chaîne de mise à jour) au fur et à mesure.

## Sanctions

Ne pas respecter les exigences essentielles ou les obligations du fabricant peut coûter jusqu'à
15 millions d'euros ou 2,5 % du chiffre d'affaires annuel mondial, le montant le plus élevé étant retenu.
Plus concrètement, une autorité de surveillance du marché peut ordonner le retrait ou le rappel d'un produit
non conforme.

Ensuite : [partie 3](/fr/posts/security/robotics/robot-sec-3-cra-requirements/), les exigences
essentielles en termes d'ingénieur.
