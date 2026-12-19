+++
title = "Cybersécurité des robots 1 : quelles règles s'appliquent, et quand"
description = "Une carte des textes européens qui touchent un robot mobile connecté : le Cyber Resilience Act, le règlement Machines, l'acte délégué RED et NIS2, ce que chacun régit, sur qui il fait peser les obligations, et les dates entre 2025 et 2027."
tags = ["security", "robotics", "regulation"]
date = 2026-10-14T20:00:00
+++

La sécurité, c'était ce qu'un fabricant de robots faisait parce que les clients le demandaient. Dans
l'Union européenne, cela devient ce que la loi demande, à travers plusieurs textes à la fois, chacun avec
son périmètre et son calendrier. Cette série les passe en revue du point de vue d'un ingénieur Linux
embarqué : ce qu'ils exigent, et ce que cela donne sur un vrai robot.

Le robot que j'ai en tête tout au long est du genre sur lequel je travaille : une machine mobile autonome
dans un entrepôt, sous Debian sur un ordinateur x86, reliée au réseau du client en Wi-Fi, sans connexion à
internet au-delà du site du client. Rien d'exotique, et déjà assez pour tomber sous l'essentiel de ce qui
suit.

## Le calendrier

| Date | Ce qui se passe |
|---|---|
| 1er août 2025 | L'acte délégué RED (UE) 2022/30 s'applique : la cybersécurité devient une exigence essentielle pour les équipements radio capables d'aller sur internet |
| 11 sept. 2026 | Les obligations de notification du Cyber Resilience Act s'appliquent, à tous les produits de son périmètre, y compris ceux déjà sur le marché |
| 20 janv. 2027 | Le règlement Machines (UE) 2023/1230 remplace la directive Machines, avec des exigences de cybersécurité pour les fonctions de sécurité |
| 11 déc. 2027 | Le CRA s'applique entièrement ; le même jour, l'acte délégué RED est abrogé pour éviter deux régimes qui se recouvrent |

NIS2 n'est pas dans ce tableau, parce qu'il ne régit pas les produits. Il arrive par les clients, plus bas.

## Deux familles de règles

Les textes se rangent en deux familles, et les confondre est la première source de confusion.

```mermaid
flowchart TB
  subgraph product["Règles produit (CE)"]
    CRA["Cyber Resilience Act"]
    MR["Règlement Machines"]
    RED["Acte délégué RED"]
  end
  subgraph org["Règles d'organisation"]
    NIS2["NIS2, contrôlé en France par l'ANSSI"]
  end
  NIS2 --> cust["Exigences des clients dans les contrats"]
  cust --> std["IEC 62443, questionnaires, audits"]
  std -.-> product
```

Les règles produit s'appliquent à ce qui est vendu. Le fabricant doit les respecter avant de mettre le
produit sur le marché européen, documenter comment dans le dossier technique, et le déclarer par le
marquage CE. Un robot porte déjà un marquage CE pour la sécurité ; ces textes ajoutent la cybersécurité à
ce que ce marquage signifie.

Les règles d'organisation s'appliquent à une entreprise et à la façon dont elle exploite ses systèmes.
NIS2 en fait partie : il dit aux hôpitaux, aux fournisseurs d'énergie, aux opérateurs de transport et de
logistique et à beaucoup d'industriels comment gérer leur propre sécurité, fournisseurs compris. Un
fabricant de robots rencontre NIS2 surtout indirectement, quand un client concerné écrit des exigences de
sécurité dans un contrat d'achat.

## Le Cyber Resilience Act

Le CRA, règlement (UE) 2024/2847, couvre tout « produit comportant des éléments numériques » dont l'usage
prévu inclut une connexion de données à un appareil ou à un réseau. Un robot avec un port Ethernet ou une
carte Wi-Fi est dedans. Il demande trois choses au fabricant :

- La sécurité dès la conception : les exigences essentielles de son annexe I, comme l'absence de
  vulnérabilité exploitable connue à la mise sur le marché, une configuration sûre par défaut, une surface
  d'attaque réduite, la protection des données et la capacité à recevoir des mises à jour de sécurité.
- La gestion des vulnérabilités pendant toute la période de support, d'au moins cinq ans sauf si le
  produit est censé servir moins longtemps : un moyen de recevoir les signalements, une nomenclature
  logicielle (SBOM), des mises à jour de sécurité sans délai et, quand c'est possible, séparées des mises à
  jour fonctionnelles.
- La notification : depuis le 11 septembre 2026, une vulnérabilité activement exploitée ou un incident
  grave doit être notifié via la plateforme unique de l'ENISA, avec une alerte précoce sous 24 heures.

La plupart des produits, robot mobile compris, sont dans la catégorie par défaut et peuvent être évalués
par le fabricant lui-même. Les catégories « importante » et « critique », qui demandent un tiers (ou, pour la
classe la plus basse, l'application complète des normes harmonisées), concernent par exemple les systèmes d'exploitation, les routeurs, les pare-feu et les cartes à puce : elles
comptent pour un fabricant de robots du côté de ses fournisseurs, pas pour le robot lui-même.

Les normes harmonisées qui permettront de présumer la conformité ne sont pas encore citées ; la série
EN 40000 est toujours en cours de rédaction. D'ici là, on travaille avec le texte lui-même, les lignes
directrices de la Commission et les normes existantes.

## Le règlement Machines

À partir du 20 janvier 2027, le règlement (UE) 2023/1230 remplace la directive Machines pour toutes les
machines, robots mobiles compris. Pour la première fois, les règles de sécurité parlent de cybersécurité, à
deux endroits de l'annexe III :

- 1.1.9, protection contre la corruption : connecter un appareil, localement ou à distance, ne doit pas
  créer de situation dangereuse, et le matériel et le logiciel qui comptent pour la sécurité doivent être
  protégés contre une corruption accidentelle ou intentionnelle, avec des traces des interventions
  légitimes ou non.
- 1.2.1, sécurité et fiabilité des systèmes de commande : entre autres, les systèmes de commande
  doivent résister aux tentatives malveillantes menant à une situation dangereuse, et garder un journal des
  interventions et des modifications du logiciel lié à la sécurité.

L'angle n'est pas celui du CRA. Le CRA protège le produit en tant qu'ordinateur ; le règlement Machines ne
s'intéresse à la sécurité informatique que là où elle peut blesser quelqu'un. Un attaquant qui arrête un
robot est une gêne ; un attaquant qui change ses limites de vitesse ou ses champs de sécurité est un danger.
Des fédérations industrielles ont demandé de reporter ces deux exigences à décembre 2027 pour les aligner
sur le CRA ; au moment où j'écris, rien n'est décidé et la date tient.

## L'acte délégué RED

Un robot avec une carte Wi-Fi est un équipement radio, donc la directive RED s'applique aussi. Depuis le
1er août 2025, son acte délégué (UE) 2022/30 active trois exigences de cybersécurité pour les équipements
radio capables de communiquer sur internet, directement ou via un autre équipement : ne pas nuire au
réseau, protéger les données personnelles et (pour certains équipements) protéger contre la fraude. Les
normes harmonisées sont EN 18031-1, -2 et -3, citées au Journal officiel avec des restrictions.

Un robot qui ne voit que le réseau local du client est en général considéré comme capable d'atteindre
internet à travers lui, donc l'exigence s'applique. Elle a aussi une vie courte : le règlement délégué
(UE) 2026/339 l'abroge à partir du 11 décembre 2027, quand le CRA reprend le même terrain.

## NIS2 et l'ANSSI, par les clients

NIS2, directive (UE) 2022/2555, s'applique aux organisations de secteurs comme l'énergie, les transports,
la santé, l'alimentation et l'industrie. Elles doivent gérer leurs risques cyber, y compris ceux qui
viennent de leurs fournisseurs, et notifier les incidents importants. Chaque pays la transpose dans son
droit ; en France, le projet de loi est encore au Parlement, et l'ANSSI, l'agence nationale de la sécurité
des systèmes d'information, sera l'autorité compétente. L'ANSSI a déjà publié le ReCyF, version de travail
des mesures qu'elle attend des entités concernées.

Pour un fabricant de robots, l'effet est concret même sans loi propre à suivre : un client logistique
concerné demande ce que le robot expose sur son réseau, comment les vulnérabilités sont traitées, comment
les mises à jour sont signées, et de plus en plus des preuves par rapport à une norme reconnue.

## IEC 62443, la langue commune

Cette norme, c'est en général l'IEC 62443. Ce n'est pas une loi, mais c'est ce que demandent les clients
industriels, et c'est d'elle que vient l'essentiel du vocabulaire du domaine : zones et conduits, niveaux
de sécurité, cycle de développement sécurisé pour le fabricant (62443-4-1) et exigences techniques pour les
composants (62443-4-2). Ses idées recoupent largement l'annexe I du CRA, donc le travail fait pour l'un est
rarement perdu pour l'autre.

En pratique, ce sont ces deux-là qui sont sur mon bureau : le CRA parce que ses dates sont fixées, et
l'IEC 62443 comme référence à laquelle on mesure la conception, même quand aucun client ne la demande
formellement. Le règlement Machines et l'acte délégué RED sont
traités avec le marquage CE, et NIS2 arrive sous forme de questions des clients.

## Vocabulaire : règlement, directive, acte délégué, norme harmonisée

À la première lecture, des textes européens qui sont tous « la loi » portent des noms différents, ce qui prête à confusion. Les termes
qui reviennent dans cette série se distinguent ainsi.

| Terme | Sens | Exemple dans cette série |
|---|---|---|
| Règlement | S'applique directement et à l'identique dans tous les États membres | CRA, règlement Machines |
| Directive | Fixe des objectifs que chaque État membre doit transposer dans son droit | NIS2, la directive équipements radio (RED) |
| Règlement délégué | Règles détaillées adoptées par la Commission dans les limites fixées par un acte de base | Règlement délégué RED 2022/30 |
| Norme harmonisée | Norme rédigée par un organisme européen de normalisation à la demande de la Commission et citée au Journal officiel | La série EN 18031 |

En pratique, c'est la dernière ligne qui compte le plus. La loi exige des résultats, comme « une configuration sécurisée par défaut »,
sans dire comment, et suivre une norme harmonisée citée au Journal officiel donne une présomption de conformité pour les exigences
qu'elle couvre. Sans norme harmonisée, ou en ne la suivant qu'en partie, le fabricant doit expliquer comment l'exigence est remplie
autrement, et la documentation technique s'allonge d'autant.

Une fois l'évaluation faite, le fabricant indique les textes et normes appliqués dans la déclaration UE de conformité (DoC), la signe
et appose le marquage CE. Un seul marquage CE porte la déclaration pour plusieurs textes, donc la DoC d'un robot cite côte à côte les
machines, la radio et, à partir de fin 2027, le CRA.

## Dans cette série

1. Quelles règles s'appliquent, et quand (cette partie)
2. [Le CRA : périmètre, catégories et calendrier](/fr/posts/security/robotics/robot-sec-2-cra-scope/)
3. [Les exigences essentielles du CRA, en termes d'ingénieur](/fr/posts/security/robotics/robot-sec-3-cra-requirements/)
4. [Le CRA : gestion des vulnérabilités et notification](/fr/posts/security/robotics/robot-sec-4-cra-vulnerabilities/)
5. [SBOM et CVE pour une image Debian](/fr/posts/security/robotics/robot-sec-5-sbom-cve/)
6. [Le règlement Machines : là où la sécurité rencontre la cybersécurité](/fr/posts/security/robotics/robot-sec-6-machinery/)
7. [L'acte délégué RED et l'EN 18031](/fr/posts/security/robotics/robot-sec-7-red/)
8. [L'IEC 62443 appliquée à un robot](/fr/posts/security/robotics/robot-sec-8-iec-62443/)
9. [Durcir un robot Linux avec les recommandations de l'ANSSI](/fr/posts/security/robotics/robot-sec-9-anssi-hardening/)
10. [Sécuriser la chaîne de mise à jour](/fr/posts/security/robotics/robot-sec-10-update-chain/)
