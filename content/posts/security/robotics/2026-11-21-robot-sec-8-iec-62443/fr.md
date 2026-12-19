+++
title = "Cybersécurité des robots 8 : l'IEC 62443 appliquée à un robot"
description = "Se servir de l'IEC 62443 comme référence sans viser la certification : les parties qui comptent pour un fabricant de robots, le robot dessiné en zones et conduits, les niveaux de sécurité et ce qu'ils supposent de l'attaquant, les sept exigences fondamentales appliquées à un robot Debian, et les huit pratiques de développement de l'IEC 62443-4-1 comme liste de contrôle pour l'équipe."
tags = ["security", "robotics", "iec-62443"]
date = 2026-11-21T20:00:00
+++

L'IEC 62443 n'est pas une loi, et aucun texte de cette série ne l'impose. Elle les traverse pourtant tous :
les exigences essentielles du CRA se lisent comme un résumé de la norme, les lignes directrices du règlement
Machines y renvoient, et les clients industriels utilisent son vocabulaire quand ils posent leurs questions.
Sur les robots sur lesquels je travaille, c'est une référence plutôt qu'un objectif de certification : le cadre
autour duquel la conception et sa documentation sont organisées. Cette partie montre à quoi cela ressemble.

## Les parties qui comptent

La série est vaste, mais elle se découpe nettement selon son destinataire :

| Partie | Pour | Contenu |
|---|---|---|
| 1-x | Tout le monde | Concepts, vocabulaire, les sept exigences fondamentales |
| 2-x | Exploitants, prestataires | Programme de sécurité de l'exploitant ; 2-4 pour les intégrateurs et la maintenance |
| 3-x | Intégrateurs système | 3-2 analyse de risque par zones et conduits ; 3-3 exigences système par niveau de sécurité |
| 4-x | Fournisseurs de produits | **4-1** cycle de développement sécurisé ; **4-2** exigences techniques des composants |

Un fabricant de robots est un fournisseur de produits, donc 4-1 et 4-2 sont les parties écrites pour lui. 3-2 et
3-3 comptent aussi, parce qu'elles décrivent comment le client ou l'intégrateur placera le robot dans son
système, et donc quelles questions reviendront.

## Le robot en zones et conduits

L'IEC 62443 raisonne en zones (des groupes d'actifs aux mêmes exigences de sécurité) reliées par des
conduits (les chemins de communication entre elles, qui portent les protections). Dessiner un robot de
cette façon est l'exercice le plus utile de toute la série, parce qu'il oblige à mettre chaque connexion sur la
page :

```mermaid
flowchart TB
  subgraph site["Réseau du site client"]
    wms["WMS / système de flotte"]
  end
  subgraph robot["Robot"]
    subgraph navz["Zone navigation"]
      nav["Ordinateur de navigation<br>Debian, IHM web locale"]
    end
    subgraph safez["Zone sécurité"]
      plc["Automate de sécurité, scrutateurs"]
    end
  end
  laptop["Portable du technicien"]
  wms <-->|"C1 : Wi-Fi"| nav
  laptop -->|"C2 : maintenance, Ansible en SSH"| nav
  nav -->|"C3 : demandes seulement"| plc
  laptop -.->|"C4 : outil de configuration de sécurité"| plc
```

Chaque conduit reçoit une courte description : qui l'utilise, ce qui y passe, et ce qui le protège. C1 est le
Wi-Fi du client, que le robot ne contrôle pas : le robot doit le supposer hostile et y exposer le moins
possible. C2 est le chemin le plus puissant, donc authentifié par technicien et fermé sur C1. C3 transporte des
demandes que l'automate valide, si bien qu'une zone navigation compromise ne peut pas forcer l'entrée de la zone
sécurité ([partie 6](/fr/posts/security/robotics/robot-sec-6-machinery/)). C4 n'existe que pendant la
maintenance, derrière son propre mot de passe.

## Les niveaux de sécurité

L'IEC 62443 gradue la protection en quatre niveaux de sécurité, définis par l'attaquant auquel ils doivent
résister :

| SL | Protection contre |
|---|---|
| 1 | Une violation fortuite ou involontaire |
| 2 | Une violation intentionnelle avec des moyens simples, peu de ressources, des compétences génériques, une faible motivation |
| 3 | Une violation intentionnelle avec des moyens sophistiqués, des ressources modérées, des compétences propres aux systèmes industriels |
| 4 | La même, avec des ressources étendues et une forte motivation |

Le niveau se fixe par zone et par conduit, et la norme distingue la cible (SL-T, ce que demande l'analyse de
risque), la capacité (SL-C, ce dont le composant est capable) et le niveau atteint (SL-A, ce qui est réellement
déployé). Pour un robot d'entrepôt sur le réseau d'un client, le SL 2 sur la zone exposée au réseau est le
niveau que les clients citent le plus souvent, et une cible raisonnable pour la conception même sans demande.

## Les sept exigences fondamentales

Chaque exigence technique de 3-3 et 4-2 se range sous l'une de sept exigences fondamentales. Lues face au robot,
elles résument les parties précédentes de cette série :

| FR | Nom | Sur ce robot |
|---|---|---|
| 1 | Contrôle d'identification et d'authentification | Mots de passe de l'IHM par robot ou par site, clés SSH par technicien |
| 2 | Contrôle d'utilisation | Rôles dans l'IHM ; modes de maintenance autorisant le mouvement derrière une authentification (et un sélecteur à clé quand il existe) |
| 3 | Intégrité du système | Bundles RAUC signés ; Secure Boot et racine vérifiée ensuite ([partie 10](/fr/posts/security/robotics/robot-sec-10-update-chain/)) |
| 4 | Confidentialité des données | TLS quand l'IHM sort du robot ; identifiants stockés protégés |
| 5 | Restriction des flux de données | Zones navigation et sécurité séparées ; pare-feu à refus par défaut sur l'ordinateur de navigation |
| 6 | Réponse en temps utile aux événements | Événements de sécurité journalisés, journaux collectés en maintenance, processus de la [partie 4](/fr/posts/security/robotics/robot-sec-4-cra-vulnerabilities/) |
| 7 | Disponibilité des ressources | Sécurité indépendante de Linux, repli A/B, services qui se dégradent sous charge |

L'IEC 62443-4-2 répartit ensuite ses exigences par type de composant : applications logicielles, équipements
embarqués, équipements hôtes et équipements réseau. Dans ces termes, l'ordinateur de navigation est un
équipement hôte, l'IHM une application logicielle, et l'automate de sécurité un équipement embarqué, chacun avec
sa liste.

## L'IEC 62443-4-1 comme liste de contrôle d'équipe

La partie 4-1 ne regarde pas du tout le robot ; elle regarde la façon dont l'équipe le construit. Elle définit
huit pratiques, et même sans audit elles font une bonne liste de contrôle pour juger si le processus derrière le
robot tient :

| Pratique | Ce qu'elle demande | Ce que cela donne pour une équipe robot |
|---|---|---|
| SM, gestion de la sécurité | Rôles, responsabilités, protection des clés privées, formation | Qui tranche les questions de sécurité ; comment la clé de signature RAUC est gardée |
| SR, exigences de sécurité | Modèle de menace et exigences par produit | Le diagramme de zones ci-dessus, mis par écrit |
| SD, sécurité dès la conception | Défense en profondeur, revues de conception | Séparation sécurité/navigation, services minimaux |
| SI, implémentation sûre | Règles de codage, analyse statique, revues | Revue de code, analyseurs dans la CI |
| SVV, vérification et validation | Tests de sécurité, tests d'intrusion compris | Tests sur l'IHM et les services exposés |
| DM, gestion des défauts | Recevoir et traiter les vulnérabilités | Tri dans Dependency-Track, politique de divulgation ([partie 5](/fr/posts/security/robotics/robot-sec-5-sbom-cve/)) |
| SUM, gestion des mises à jour | Qualifier et livrer les mises à jour de sécurité | Bundles de sécurité, livrés par les techniciens |
| SG, guides de sécurité | Documentation d'installation et d'exploitation sûres | Un guide de déploiement pour les clients : placement réseau, comptes, politique de mise à jour |

La dernière est facile à oublier et peu coûteuse : un client à qui l'on dit « mettez les robots sur leur propre
VLAN, seul le système de flotte a besoin de les joindre » le fera en général.

## Comment se choisit le SL-T

Pour que le niveau de sécurité cible ne soit pas choisi au jugé, l'IEC 62443-3-2 définit une démarche d'appréciation du risque.
En bref, elle se déroule ainsi.

1. Définir le système considéré (SuC, System under Consideration) : ce qui est dans le périmètre, ce qui est dehors, et quelles
   connexions relient les deux. Pour un robot, le robot lui-même et le système de gestion des robots sont dedans, le WMS du client
   est un système externe.
2. Appréciation initiale du risque : supposer qu'aucune mesure de sécurité n'existe et regarder la pire conséquence. C'est là que se
   fixe l'ampleur des conséquences, par exemple si le robot peut blesser quelqu'un ou arrêter l'entrepôt.
3. Découper en zones et conduits : regrouper les actifs de risque et de fonction semblables. Le schéma plus haut est le résultat de
   cette étape.
4. Appréciation détaillée du risque : pour chaque zone et chaque conduit, examiner menaces, vulnérabilités, impact et
   vraisemblance, et ajouter des mesures jusqu'à ce que le risque résiduel soit acceptable. C'est là que se fixe le SL-T de chaque
   zone.
5. Documenter : consigner le résultat dans une spécification des exigences de cybersécurité (CRS).

Un fabricant ne connaît pas le site du client, donc les étapes 2 et 4 supposent un « déploiement type », et il vaut la peine
d'écrire cette hypothèse telle quelle dans le guide de sécurité (SG) vu plus haut. Un client qui déploie autrement peut alors juger
lui-même de ce qui change.

## Pourquoi s'en servir sans certification

Des schémas de certification existent (ISASecure pour 4-1 et 4-2, le schéma de l'IECEE), et certains clients les
demanderont un jour. D'ici là, prendre l'IEC 62443 comme référence rapporte déjà : elle donne aux échanges avec
les clients un vocabulaire commun, à la documentation technique du CRA une structure que les auditeurs
connaissent, et transforme « le robot est-il sûr ? » en une série de questions qui ont des réponses. Si la
certification devient un objectif plus tard, le diagramme de zones et la liste 4-1 sont le point de départ.

Ensuite : [partie 9](/fr/posts/security/robotics/robot-sec-9-anssi-hardening/), durcir l'ordinateur Linux avec
les recommandations de l'ANSSI.
