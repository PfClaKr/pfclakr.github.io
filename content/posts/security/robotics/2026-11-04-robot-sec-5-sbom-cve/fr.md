+++
title = "Cybersécurité des robots 5 : SBOM et CVE pour une image Debian"
description = "Produire un SBOM CycloneDX à partir du système de fichiers racine Debian d'un robot avec syft dans la CI, l'envoyer à Dependency-Track à chaque release, et traiter ce qui revient : correspondance par version amont contre correctifs rétroportés par Debian, volume des CVE du noyau, paquets qui n'ont rien à faire dans l'image, et décisions consignées en VEX."
tags = ["security", "robotics", "cra", "linux", "debian"]
date = 2026-11-04T20:00:00
+++

La [partie 4](/fr/posts/security/robotics/robot-sec-4-cra-vulnerabilities/) disait que la gestion des
vulnérabilités au sens du CRA commence par savoir ce que contient le produit. Sur un robot sous Debian, c'est
une question concrète avec une réponse concrète : la base de paquets de l'image. Cette partie suit cette
réponse depuis le pipeline de CI jusqu'à une liste de constats sur lesquels quelqu'un peut agir.

## D'où vient le SBOM

L'image est construite dans la CI (Packer, puis un bundle RAUC, comme dans la
[série sur la construction d'image](/fr/posts/architecture/os/image-build/image-3-gitlab-ci/)), et le SBOM est
produit à partir de la même sortie de construction, jamais à partir d'un robot sur le terrain. Ainsi il décrit
exactement ce qui a été livré, et peut être régénéré pour n'importe quel tag.

syft convient bien à une image système : pointé sur un répertoire, il lit `/var/lib/dpkg/status`, reconnaît la
distribution grâce à `/etc/os-release`, et repère aussi les paquets de langages (Python, Node, binaires Go)
installés en dehors d'apt. Un job comme celui-ci transforme le système de fichiers racine construit en document
CycloneDX et le confie à Dependency-Track :

```yaml
sbom:
  stage: release
  needs: [build-image]
  rules:
    - if: $CI_COMMIT_TAG
  script:
    - mkdir -p rootfs && sudo mount -o loop,ro output/rootfs.ext4 rootfs
    - syft scan dir:rootfs --source-name robot-os --source-version "$CI_COMMIT_TAG"
        -o cyclonedx-json=sbom.cdx.json
    - sudo umount rootfs
    - curl --fail -X POST "$DT_URL/api/v1/bom" -H "X-Api-Key: $DT_API_KEY"
        -F "projectName=robot-os" -F "projectVersion=$CI_COMMIT_TAG"
        -F "autoCreate=true" -F "bom=@sbom.cdx.json"
  artifacts:
    paths: [sbom.cdx.json]
```

Chaque paquet Debian devient un composant avec une URL de paquet qui porte la version Debian et la release, ce
qui rendra possible une correspondance exacte plus tard :

```text
pkg:deb/debian/openssl@3.0.15-1~deb12u1?arch=amd64&distro=debian-12
```

Le fichier SBOM est aussi gardé comme artefact de release. Il a sa place dans la documentation technique CRA
de cette version, et c'est ce qu'on remet à un client qui le demande.

### Formats et contenu minimal

Les formats de SBOM se sont resserrés autour de deux : SPDX de la Linux Foundation (normalisé en ISO/IEC 5962) et CycloneDX de
l'OWASP (normalisé en ECMA-424). SPDX est parti de la conformité des licences et CycloneDX de l'analyse de sécurité, et comme chacun a
absorbé les fonctions de l'autre, les deux sont aujourd'hui utilisables. Dependency-Track prend CycloneDX nativement, d'où son
usage dans cet article.

Plus important que le format, il y a le contenu de chaque composant, et les éléments minimaux définis par la NTIA américaine servent
souvent de référence : fournisseur, nom du composant, version, identifiant unique, relations de dépendance, auteur du SBOM et
horodatage. Parmi eux, c'est l'identifiant unique qui fait la qualité de la correspondance avec les vulnérabilités. Pour un paquet
Debian, un purl comme `pkg:deb/debian/openssl@3.0.15-1~deb12u1?arch=amd64` indique à l'outil exactement de quelle compilation de
quelle distribution il s'agit. Avec seulement un nom et une version, les outils comparent aux versions amont, ignorent les
correctifs de sécurité rétroportés par Debian et produisent une avalanche de faux positifs. Il n'existe pas encore de spécification
européenne détaillée du contenu d'un SBOM pour le CRA, donc des documents comme la TR-03183-2 du BSI allemand servent souvent de
référence.

## Ce qu'en fait Dependency-Track

Dependency-Track garde une version de projet par release (`robot-os` 3.4.0, 3.4.1, …) et les réanalyse toutes
en continu. C'est le point important : une release propre le jour de sa sortie reçoit un nouveau constat le
jour où un CVE est publié contre un de ses paquets, sans que personne ne reconstruise quoi que ce soit. Son
tableau de bord répond alors à la question que le CRA pose au fabricant : quelles versions sur le terrain sont
touchées par quoi.

Deux choses rendent cette réponse utile plutôt qu'écrasante.

La version sur le terrain doit être connue. Avec des robots sur des sites sans internet, rien ne remonte
automatiquement, donc l'état de ce qui tourne où vient des déploiements eux-mêmes : chaque exécution d'Ansible
qui installe un bundle est le moment de noter le site, le robot et la version. Sans cet état, un constat sur
la 3.2.0 ne se transforme pas en liste de clients à appeler.

Les anciennes versions doivent être retirées. Une version de projet qu'aucun robot ne fait plus tourner
doit être marquée inactive, sinon ses constats noient ceux qui comptent.

## Pourquoi le premier rapport est bruyant

La première fois qu'une image Debian passe dans un scanner de vulnérabilités, le nombre de constats est en
général alarmant. La plupart viennent de quatre sources.

Versions amont contre versions Debian. Debian corrige les problèmes de sécurité dans stable en rétroportant
le correctif, pas en passant à la version amont qui le contient. `openssl 3.0.15-1~deb12u1` peut très bien
contenir un correctif que l'amont n'a livré que dans une 3.0.x ultérieure. Une base qui fait correspondre des
plages de versions amont et des noms CPE, comme la NVD, le signalera quand même. La solution est de comparer les
paquets Debian à des données qui parlent en versions Debian : le suivi de sécurité de Debian, que la base OSV
republie pour l'écosystème Debian. Dans Dependency-Track, cela veut dire activer la source OSV avec l'écosystème
Debian, et regarder avec méfiance les correspondances NVD par CPE sur les paquets `deb`.

Les problèmes que Debian a choisi de ne pas corriger dans stable. Le suivi de sécurité marque certains
problèmes comme mineurs (« no-dsa », « unimportant ») ou reportés. Ce sont de vrais CVE contre le paquet, mais
Debian juge qu'ils ne justifient pas une mise à jour. Chacun demande quand même une décision côté robot, et
en général c'est la même que celle de Debian, consignée.

Le noyau. Depuis que le projet du noyau Linux est devenu sa propre autorité de numérotation CVE en 2024, il
publie un CVE pour presque chaque correctif qui pourrait toucher la sécurité, des dizaines par semaine. Un
paquet noyau aura toujours une longue liste. La réponse pratique est de suivre le noyau par son flux de mises à
jour (celles de Debian, ou la branche stable que suit l'image) et de trier par sous-système : un CVE dans un
système de fichiers ou un pilote que le robot ne charge jamais n'est pas l'égal d'un CVE dans la pile réseau.

Les paquets qui ne devraient pas être là. Compilateurs, en-têtes, outils de documentation et utilitaires
de débogage, utiles pendant la construction ou une fois à un développeur. Chacun ajoute des constats et, plus
important, de la surface d'attaque. Le meilleur tri pour eux est un `apt-get purge` dans la recette de l'image ;
le SBOM les rend faciles à repérer.

## Consigner les décisions

Pour tout ce qui reste, le CRA attend une décision fondée sur le risque, et Dependency-Track donne à chaque
constat un état d'analyse pour cela : *exploitable*, *in triage*, *not affected* (avec une justification comme
« code non atteignable » ou « nécessite une configuration »), *false positive* ou *resolved*. Ces décisions
s'attachent au composant, passent d'une release à l'autre, et s'exportent en document CycloneDX VEX, la façon
standard de dire à un client « ce CVE est dans notre SBOM, et voici pourquoi il ne touche pas le robot ».

Un contrôle avant release en découle naturellement : avant de livrer un tag, aucun constat de gravité haute ou
critique ne doit rester non trié. C'est ce qui se rapproche le plus, vérifiable par un pipeline, de « aucune
vulnérabilité exploitable connue » de l'annexe I.

## Un rythme qui tient

Une fois l'outillage en place, le travail devient une routine plus qu'un projet :

- à chaque release, le SBOM monte et le contrôle s'exécute ;
- chaque semaine, les nouveaux constats sur les versions du terrain sont triés, et le résultat dit si le
  prochain bundle de sécurité peut attendre sa date habituelle ;
- à chaque version intermédiaire et mise à jour de sécurité de Debian qui touche l'image, un bundle de
  sécurité est construit depuis la branche de release du terrain.

Le SBOM et le scanner ne rendent pas un robot sûr. Ce qu'ils font, c'est transformer « sommes-nous
concernés ? » d'une question qui prend une semaine de grep en une question qui prend une minute, et c'est ce
qu'exigent les délais du CRA.

Ensuite : [partie 6](/fr/posts/security/robotics/robot-sec-6-machinery/), le règlement Machines.
