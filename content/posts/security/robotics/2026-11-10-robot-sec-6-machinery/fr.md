+++
title = "Cybersécurité des robots 6 : le règlement Machines, là où la sécurité rencontre la cybersécurité"
description = "Ce que demandent les points 1.1.9 et 1.2.1 de l'annexe III du règlement Machines à partir du 20 janvier 2027, lus sur un robot mobile dont les fonctions de sécurité tournent dans un automate de sécurité séparé avec des scrutateurs laser : ce qu'un ordinateur Linux compromis ne doit pas pouvoir faire, la protection de la configuration de sécurité, et les preuves d'intervention gardées cinq ans."
tags = ["security", "robotics", "regulation", "safety"]
date = 2026-11-10T20:00:00
+++

Le CRA ([parties 2 à 5](/fr/posts/security/robotics/robot-sec-2-cra-scope/)) voit un robot comme un ordinateur
qui doit résister aux attaques. Le règlement Machines, règlement (UE) 2023/1230, le voit comme une machine qui
ne doit blesser personne, et à partir du 20 janvier 2027 il dit, pour la première fois, qu'une attaque est
l'un des chemins par lesquels une machine peut finir par blesser quelqu'un. Cette partie lit ses deux
exigences de cybersécurité sur un robot à l'architecture de sécurité classique.

## L'architecture

Sur les robots sur lesquels je travaille, la sécurité ne tourne pas sous Linux. Les fonctions de sécurité
(champs de protection autour du robot, surveillance de la vitesse, arrêt d'urgence) vivent dans un automate de
sécurité séparé, relié à des scrutateurs laser de sécurité et à des codeurs, tous configurés avec les outils de
leurs fabricants. L'ordinateur Linux navigue : il planifie les trajets, dialogue avec les systèmes du client et
l'IHM, et envoie à l'automate des demandes comme le jeu de champs à utiliser pour la vitesse et la direction du
moment.

```mermaid
flowchart TB
  nav["Ordinateur de navigation<br>Debian, IHM, Wi-Fi"] -->|demandes : jeu de champs, vitesse| plc["Automate de sécurité"]
  scan["Scrutateurs laser de sécurité"] --> plc
  enc["Codeurs"] --> plc
  plc -->|arrêt sûr, limite de vitesse| drive["Variateurs et freins"]
  tool["Outil de configuration du fabricant"] -.->|mot de passe, maintenance seulement| plc
  tool -.-> scan
```

Cette séparation est bonne pour la sécurité des personnes, et elle se révèle bonne pour la cybersécurité aussi,
parce qu'elle pose une question claire : si l'ordinateur Linux est entièrement compromis, que peut-il faire
faire au robot ?

## Ce que demande le règlement

Deux exigences essentielles de santé et de sécurité de l'annexe III parlent de protection contre les attaques.

1.1.9, protection contre la corruption. Connecter un autre appareil à la machine, directement ou à
distance, ne doit pas créer de situation dangereuse. Les composants matériels qui transmettent des signaux ou
des données liés à la sécurité doivent être protégés contre une corruption accidentelle ou intentionnelle. Le
logiciel et les données critiques pour la conformité de la machine doivent être identifiés et protégés de même,
la version du logiciel lié à la sécurité installée doit pouvoir être identifiée, et la machine doit recueillir
des preuves des interventions légitimes ou illégitimes sur ce logiciel ou sa configuration.

1.2.1, sécurité et fiabilité des systèmes de commande. En plus des points anciens, les systèmes de commande
doivent désormais résister aux tentatives malveillantes raisonnablement prévisibles de tiers menant à une
situation dangereuse, et garder un journal de traçabilité des interventions et des versions du logiciel de
sécurité chargées après la mise sur le marché, disponible cinq ans après chaque chargement.

Le périmètre est plus étroit que celui du CRA : le règlement ne s'intéresse qu'aux attaques qui peuvent créer
un danger. Il est aussi plus strict là où il s'applique, parce que la sécurité est ce dont le marquage CE de la
machine a toujours parlé.

## Un ordinateur de navigation compromis

Partir du pire cas côté Linux rend les exigences concrètes. Supposons qu'un attaquant soit root sur
l'ordinateur de navigation. La conception de la sécurité doit garantir qu'il ne peut toujours pas :

- modifier la configuration de sécurité : champs de protection, limites de vitesse et programme de
  l'automate ne doivent pas être modifiables depuis l'ordinateur de navigation. En pratique, les interfaces de
  configuration de l'automate et des scrutateurs sont protégées par leurs propres mots de passe et ne sont pas
  joignables depuis les réseaux de l'ordinateur Linux, hors session de maintenance ;
- faire aboutir une demande dangereuse : l'ordinateur de navigation demande un jeu de champs ; l'automate
  décide si cette demande est cohérente avec ce qu'il mesure lui-même (vitesse des codeurs, direction), et se
  replie sur le champ le plus protecteur ou un arrêt quand elle ne l'est pas ;
- cacher ce qu'il a fait : les interventions sont enregistrées côté sécurité, pas seulement dans un journal
  Linux que root pourrait modifier.

Rien de tout cela n'est nouveau pour les ingénieurs sécurité : c'est le raisonnement utilisé contre un
ordinateur de navigation défaillant, appliqué à un ordinateur malveillant. Ce qu'ajoute le 1.2.1(a), c'est que
le raisonnement doit être documenté en pensant aux attaquants, et que « l'ordinateur de navigation n'enverrait
jamais ça » n'est plus un argument.

## Connecter un appareil

La première phrase du 1.1.9 porte sur les connexions : brancher quelque chose sur le robot, ou s'y connecter à
distance, ne doit pas créer de danger. Pour un robot mobile, les connexions sont connues :

- le port de maintenance où un technicien branche un portable, par lequel Ansible déploie
  ([partie 4](/fr/posts/security/robotics/robot-sec-4-cra-vulnerabilities/)) ;
- le lien Wi-Fi vers le réseau du client ;
- les ports USB de l'ordinateur ;
- les interfaces de configuration des équipements de sécurité.

Pour chacune, l'analyse de sécurité doit dire ce qu'on peut faire par elle et ce qui l'empêche de créer un
danger : authentification, sélecteur à clé ou dispositif de validation pour les modes de maintenance qui
autorisent le mouvement, ou le simple fait que l'automate de sécurité reste maître quoi qu'il arrive par ce
lien.

## Identifier, protéger, prouver

La seconde moitié du 1.1.9 et le 1.2.1(f) portent sur savoir ce qui est installé et pouvoir prouver qui l'a
changé. Sur un robot comme celui-ci, cela fait trois enregistrements :

- La configuration de sécurité : le programme de l'automate et les configurations des scrutateurs ont
  chacun une version et une somme de contrôle. Les sommes attendues pour une release donnée ont leur place dans
  le dossier technique, et afficher les valeurs actuelles sur l'IHM rend visible un changement silencieux.
- Le logiciel côté Linux sur lequel repose l'analyse de sécurité. L'essentiel du logiciel de navigation
  n'est pas du logiciel de sécurité ; certaines données peuvent l'être, par exemple des paramètres qui
  sélectionnent les jeux de champs. Ce que l'analyse de risque classe comme critique pour la conformité doit
  être identifié par sa version, et ses installations journalisées : l'historique d'installation de RAUC, avec
  l'enregistrement des déploiements Ansible, dit déjà ce qui a été installé et quand.
- Qui l'a fait. Un journal de traçabilité n'est une preuve que s'il nomme quelqu'un. Des mots de passe
  partagés sur les outils de configuration de sécurité et l'IHM le rendent impossible, ce qui rejoint la
  conclusion de la [partie 3](/fr/posts/security/robotics/robot-sec-3-cra-requirements/) côté CRA.

Ces enregistrements doivent survivre cinq ans après chaque chargement de logiciel de sécurité. Un journal
tourné au bout d'un mois sur le disque du robot ne convient pas ; copier le journal des interventions hors du
robot à chaque visite de maintenance, avec l'enregistrement des déploiements, convient.

## Qui fait l'évaluation de la conformité

Avec le règlement Machines aussi, la plupart des machines sont évaluées par le fabricant lui-même (contrôle interne). Un organisme
notifié n'est obligatoire que pour les machines à haut risque listées à l'annexe I, et ce qui frappe dans le nouveau règlement, c'est
que cette liste inclut désormais les composants de sécurité et les machines dont les fonctions de sécurité reposent sur un
comportement auto-évolutif, comme l'apprentissage automatique.

Pour un robot mobile, cette distinction découle directement des choix de conception. Une fonction de sécurité qui arrête le robot
devant une personne, réalisée avec des composants au comportement figé comme un scanner laser de sécurité certifié et un automate de
sécurité, reste hors de cette liste ; confiez la même décision à un modèle entraîné et un organisme notifié devient nécessaire. C'est
pourquoi beaucoup de fabricants utilisent caméras et modèles pour la navigation et l'efficacité, et gardent la fonction de sécurité
sur un chemin séparé qui n'apprend pas.

Cette structure aide aussi la cybersécurité. Avec un chemin de sécurité séparé de l'ordinateur de navigation sous Linux, il est facile
de montrer, comme plus haut, que la fonction de sécurité survit à la compromission de l'ordinateur de navigation.

## Normes et calendrier

La norme harmonisée pour ces exigences est en cours d'écriture : le prEN 50742, « Sécurité des machines —
Protection contre la corruption », est passé en enquête publique au printemps 2026 et n'est pas encore cité.
D'ici là, l'ISO/TR 22100-4 (lignes directrices sur les aspects de sécurité informatique pour les fabricants de
machines) et l'IEC 62443 ([partie 8](/fr/posts/security/robotics/robot-sec-8-iec-62443/)) sont les références
habituelles, à côté de l'ISO 3691-4 pour la sécurité des chariots sans conducteur elle-même.

Les exigences s'appliquent aux machines mises sur le marché à partir du 20 janvier 2027. Des fédérations
industrielles ont demandé de repousser le 1.1.9 et le 1.2.1(f) à décembre 2027 pour s'aligner sur le CRA ; au
moment où j'écris, ce n'est pas fait. Les robots déjà sur le terrain restent sous la directive Machines à
laquelle ils ont été certifiés, sauf modification substantielle.

Ensuite : [partie 7](/fr/posts/security/robotics/robot-sec-7-red/), l'acte délégué RED et l'EN 18031.
