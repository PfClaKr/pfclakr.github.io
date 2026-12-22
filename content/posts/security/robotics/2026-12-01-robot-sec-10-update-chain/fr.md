+++
title = "Cybersécurité des robots 10 : sécuriser la chaîne de mise à jour"
description = "Suivre une mise à jour de sécurité depuis le pipeline de CI jusqu'au démarrage suivant du robot : où vit la clé de signature RAUC, une PKI qui permet rotation et révocation, les bundles verity, le portable d'un technicien et Ansible comme transport, le refus des retours en arrière, et la chaîne Secure Boot qui rend digne de confiance l'ancre de confiance du robot lui-même."
tags = ["security", "robotics", "linux", "rauc", "secure-boot"]
date = 2026-12-01T20:00:00
+++

Chacun des textes de cette série finit par demander la même chose : que le fabricant puisse corriger un robot
sur le terrain, et que personne d'autre ne puisse le modifier. Le CRA veut des mises à jour de sécurité et leur
distribution sûre ([partie 3](/fr/posts/security/robotics/robot-sec-3-cra-requirements/),
[partie 4](/fr/posts/security/robotics/robot-sec-4-cra-vulnerabilities/)), le règlement Machines veut un
logiciel de sécurité protégé et des modifications traçables ([partie 6](/fr/posts/security/robotics/robot-sec-6-machinery/)),
l'EN 18031 a son mécanisme de mise à jour sûre. Cette dernière partie suit une mise à jour sur toute la chaîne
et regarde chaque maillon.

## La chaîne

```mermaid
flowchart TB
  ci["GitLab CI<br>image, bundle"] --> sign["Signature<br>clé RAUC"]
  sign --> reg["Registre de paquets"]
  reg --> laptop["Portable du technicien"]
  laptop -->|"Ansible en SSH"| robot["Robot : rauc install<br>vérifier, écrire la partition inactive"]
  robot --> boot["GRUB A/B<br>compteur, mark good"]
```

Les pièces ont été décrites avant : l'image construite par Packer et livrée depuis GitLab CI
([série sur la construction d'image](/fr/posts/architecture/os/image-build/image-3-gitlab-ci/)), RAUC qui vérifie
et installe les bundles ([RAUC](/fr/posts/architecture/os/ota-update/rauc/)), et GRUB qui choisit entre les
partitions avec un compteur de démarrages ([GRUB A/B](/fr/posts/unix/boot/grub-ab/)). La question ici est
différente : à chaque étape, de quoi un attaquant aurait-il besoin pour faire tourner son propre code sur le
robot ?

## Maillon 1 : la clé de signature

La signature du bundle est toute la sécurité de la chaîne. Qui détient la clé peut fabriquer un bundle que chaque
robot installera. Aujourd'hui, la clé est une variable File protégée dans GitLab CI : seuls les pipelines sur
des tags protégés la voient. C'est un début raisonnable, et ses limites sont claires : quiconque peut modifier la
définition du pipeline sur une branche protégée, ou un runner compromis, peut la lire.

Les améliorations, à peu près par ordre d'effort :

- des clés séparées pour le développement et la release. Les bundles de développement sont signés avec une
  clé dont le certificat n'est jamais dans le trousseau d'un robot de production, si bien qu'une clé de
  développeur divulguée ne peut pas toucher le terrain ;
- une étape de signature dédiée sur un runner qui ne fait rien d'autre, pour que la clé ne soit pas exposée à
  tous les jobs du pipeline ;
- une clé qu'on ne peut pas copier : RAUC sait signer via PKCS#11, donc la clé privée peut vivre dans un HSM
  ou un jeton matériel, et signer devient une opération plutôt qu'un fichier.

## Maillon 2 : une PKI plutôt qu'un certificat

Si les robots font confiance exactement au certificat qui signe les bundles, le remplacer oblige d'abord à mettre
à jour le trousseau de chaque robot, ce qui est en soi une mise à jour. Une petite PKI évite le piège :

- le trousseau des robots contient un certificat d'AC racine, gardée hors ligne ;
- les bundles sont signés avec un certificat de signature émis par une AC intermédiaire, à durée de vie
  limitée ;
- la rotation du certificat de signature devient alors invisible pour les robots, et un certificat compromis peut
  être révoqué : RAUC sait vérifier une liste de révocation gardée avec le trousseau.

La configuration RAUC du robot reste courte :

```ini
[system]
compatible=robot-x86
bootloader=grub
bundle-formats=-plain

[keyring]
path=/usr/lib/rauc/ca.cert.pem
check-crl=true
```

`bundle-formats=-plain` refuse l'ancien format de bundle. Le format `verity` qui le remplace porte un arbre de
hachage dm-verity, donc la charge utile est vérifiée bloc par bloc à la lecture, pas seulement une fois au
départ, ce qui compte quand un bundle est lu depuis un support lent ou peu fiable. Si un bundle doit un jour
contenir quelque chose de confidentiel, le format `crypt` ajoute un chiffrement par-dessus, vers les clés des
robots eux-mêmes.

## Maillon 3 : le portable et Ansible

Les mises à jour arrivent sur les sites sans internet dans le portable d'un technicien, et sont déployées par
Ansible. La signature rend le transport indifférent pour l'intégrité : un bundle modifié sur le portable, ou sur
une clé USB en chemin, échoue à la vérification sur le robot. Personne n'a besoin de faire confiance au portable
pour cela.

Le portable compte pour une autre raison : Ansible atteint le robot en SSH avec assez de privilèges pour lancer
`rauc install`, et en général davantage. Un portable compromis ne peut pas forger un bundle, mais il peut se
servir directement de cet accès. C'est pourquoi le chemin des techniciens a été traité comme l'interface la plus
puissante du robot dans la [partie 3](/fr/posts/security/robotics/robot-sec-3-cra-requirements/) : clés par
technicien, pas d'exposition sur le réseau du site, et, quand le déploiement est la seule tâche courante, un
compte qui ne peut pas faire grand-chose d'autre.

## Maillon 4 : refuser les retours en arrière

Un bundle signé n'est pas forcément un bon bundle. Une ancienne release, correctement signée, avec une
vulnérabilité corrigée depuis, passera parfaitement la vérification. RAUC vérifie que le bundle est destiné à ce
type de système (la chaîne `compatible`) mais ne compare pas les versions de lui-même, donc l'anti-retour en
arrière est une décision du fabricant. Un handler de pré-installation de ce genre refuse tout ce qui est plus
ancien que ce qui tourne :

```sh
#!/bin/sh
# /usr/lib/rauc/pre-install
. /usr/lib/os-release                       # IMAGE_VERSION de la partition en cours
if ! dpkg --compare-versions "$RAUC_MF_VERSION" ge "$IMAGE_VERSION"; then
    echo "refusing downgrade from $IMAGE_VERSION to $RAUC_MF_VERSION" >&2
    exit 1
fi
```

Un vrai chemin de retour en arrière reste nécessaire pour le jour où une release se révèle cassée ; il doit
passer par une décision explicite et journalisée, pas seulement par un fichier plus ancien. L'option
`prevent-late-fallback` de RAUC couvre le cas voisin : une fois une nouvelle partition marquée bonne, le système
ne retombe plus sur l'ancienne.

## Maillon 5 : l'ancre de confiance du robot lui-même

Tout ce qui précède repose sur une hypothèse : que le trousseau et le code qui vérifient les bundles sur le robot
sont ceux livrés par le fabricant. Avec une racine en lecture seule mais sans démarrage vérifié, l'hypothèse
tient face aux accidents, pas face à quelqu'un qui a root ou le disque en main. Il peut remplacer le trousseau,
le binaire `rauc` ou le chargeur de démarrage, et chaque mise à jour suivante sera jugée selon ses règles.

Une chaîne de démarrage vérifiée ferme la boucle, et la
[série Secure Boot](/fr/posts/security/secure-boot/secure-boot-1-chain/) montre comment chaque élément se construit :

- UEFI Secure Boot avec les clés du fabricant (ses propres PK, KEK et db enrôlées dans le micrologiciel),
  pour que le micrologiciel ne lance qu'un chargeur signé par le fabricant ;
- un GRUB signé qui vérifie ce qu'il charge. Sa configuration doit être intégrée à l'image signée plutôt que
  lue sur l'ESP, puisque l'ESP n'est pas signée. La sélection de partition et le compteur de démarrages de
  `grubenv` peuvent rester inscriptibles : le pire qu'ils puissent faire est de choisir entre deux partitions
  signées ;
- un noyau signé dont la ligne de commande porte le hachage racine dm-verity de sa partition, pour que le
  système de fichiers racine, trousseau compris, soit vérifié bloc par bloc à la lecture ;
- éventuellement, le TPM pour sceller la clé de la partition de données à cet état mesuré, pour qu'un disque
  sorti du robot soit illisible.

Une fois cela en place, la chaîne est fermée dans les deux sens : le robot n'installe que des bundles signés par
le fabricant, et ne démarre que du logiciel qui continuera à faire respecter cette règle.

## Quand une clé fuit

Une procédure pour le jour où une clé fuit mérite d'être fixée en même temps que la chaîne, parce que ce jour-là il reste peu de
temps pour décider.

1. Établir le périmètre : décider d'abord quelle clé a fui. La clé d'un certificat de signature, l'AC intermédiaire qui l'a émis ou
   la racine mènent à des travaux très différents.
2. Un certificat de signature a fui : le révoquer avec l'AC intermédiaire et livrer la CRL à jour avec le bundle suivant. Les bundles
   signés avec un nouveau certificat de signature s'installent sans rien changer au trousseau du robot.
3. L'AC intermédiaire a fui : la révoquer avec la racine et émettre une nouvelle intermédiaire. C'est l'un des rares jours où la
   racine hors ligne sort, donc mieux vaut décider à l'avance comment elle sort et qui en est témoin.
4. La racine a fui : la base même de la confiance du robot est tombée, donc un trousseau avec une nouvelle racine doit partir dans un
   bundle encore signé sous l'ancienne. Un attaquant peut faire de même, ce qui en fait une course, et sur les robots à démarrage
   vérifié les clés de la chaîne de démarrage changent aussi.
5. Tracer et notifier : vérifier qu'aucun bundle signé avec cette clé n'a été produit hors du fabricant et, si besoin, suivre la
   procédure de notification de la [partie 4](/fr/posts/security/robotics/robot-sec-4-cra-vulnerabilities/).

Une réserve avec une CRL gardée sur le robot : un robot sans internet n'apprend la révocation qu'à sa mise à jour suivante. Le jour
où une fuite est soupçonnée, une petite mise à jour ne contenant que la CRL mérite d'être envisagée. Une CRL a aussi une période de
validité, et sur un robot en `check-crl=true` une CRL expirée laissée en place peut faire échouer la vérification, donc le rythme de
renouvellement de la CRL se fixe avec celui des versions.

## Maillon 6 : la trace

Le dernier maillon n'est pas une protection mais une mémoire. RAUC garde sur le robot l'historique d'installation
et l'état des partitions, et chaque déploiement Ansible connaît le site, le robot et la version installée.
Collectées à chaque visite, ces traces forment l'inventaire du terrain dont Dependency-Track a besoin pour dire
quels clients un nouveau CVE touche ([partie 5](/fr/posts/security/robotics/robot-sec-5-sbom-cve/)), et le
journal de traçabilité de cinq ans des versions du logiciel de sécurité que demande le règlement Machines. Le
compteur de démarrages et l'étape « mark good » en bout de chaîne garantissent que la mise à jour qui a fait tout
cela n'emporte pas le robot avec elle : un bundle qui ne démarre pas revient de lui-même en arrière.

## Où la série laisse le robot

Dix parties plus tard, le robot de la [partie 1](/fr/posts/security/robotics/robot-sec-1-map/) a une liste
claire. Déjà en place : un système A/B en lecture seule, des mises à jour signées, un SBOM et un suivi continu des
vulnérabilités, un pare-feu, des services en sandbox, la chaîne Secure Boot, et des fonctions de sécurité qui ne dépendent pas de
Linux. Ensuite : des mots de passe uniques et des comptes personnels, des profils AppArmor, une PKI derrière la
clé de signature, et l'anti-retour en arrière. Les dates des
règlements décident de l'ordre ; l'essentiel du travail valait la peine de toute façon.
