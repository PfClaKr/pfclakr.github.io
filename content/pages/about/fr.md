+++
title = "À propos"
description = "À propos de YuGeon JEON, ingénieur Linux embarqué à Paris : parcours, expérience et contact."
in_menu = true
+++

## Bonjour

Bonjour, je suis **YuGeon JEON** (PfClaKr) et je travaille chez BALYO. Je vis à Paris, et après avoir terminé un
cursus de niveau master à 42 Paris, je me suis installé ici pour de bon.

Au travail, je m’occupe surtout de l’OS Linux embarqué dans des chariots élévateurs autonomes. En plus du build et du
déploiement de l’OS, je gère la compatibilité avec le matériel et les SDK utilisés dans l’entreprise. Ce qui m’occupe
le plus en ce moment, c’est de faire tourner d’anciens programmes de robots tels quels sur l’OS actuel, tout en
gardant l’OS lui-même propre.

En dehors du travail, j’aime creuser le bas niveau. À 42, j’ai écrit un [noyau x86 32 bits en Rust](/fr/posts/42/outer-core/unix/kfs-rust-kernel/)
et réécrit des [fonctions de la libc en assembleur x86-64](/fr/posts/42/outer-core/unix/libasm/).

Pendant mes études à Paris, j’ai travaillé à temps partiel dans un restaurant coréen. Les loyers sont chers à Paris,
donc travailler était ma façon de continuer mes études, et à force de rester au même endroit, j’ai fini par prendre le
rôle de manager. Ça n’a rien à voir avec le logiciel, mais j’y ai beaucoup appris, alors je l’ai gardé dans mon parcours.

## Ce que couvre ce blog

J'y écris ce que j'ai rencontré au travail et ce que j'ai construit de mon côté, en espérant que cela aide les ingénieurs qui, comme
moi, travaillent sur des OS Linux. Voici de bons points de départ, par thème.

- Démarrage Linux et outils du shell : le [processus de démarrage](/fr/posts/unix/boot/boot-1-firmware/), du firmware au chargeur
  d'amorçage puis à l'initramfs, ainsi que [sed](/fr/posts/unix/bash/sed/) et [awk, xargs, find](/fr/posts/unix/bash/awk-xargs-find/)
- Mises à jour et construction d'images : [les partitions A/B](/fr/posts/architecture/os/ota-update/ab-partitions/),
  [OverlayFS](/fr/posts/architecture/os/ota-update/overlayfs/), [RAUC](/fr/posts/architecture/os/ota-update/rauc/), et la
  [construction d'images d'OS](/fr/posts/architecture/os/image-build/image-1-preseed/) avec preseed, Packer et GitLab CI
- Sécurité : [se passer de sudo](/fr/posts/security/no-sudo/no-sudo-1-sudoers/) en répartissant les privilèges avec D-Bus et
  polkit, et la série [cybersécurité des robots](/fr/posts/security/robotics/robot-sec-1-map/) sur les règles qui s'appliquent à un
  robot, du CRA à l'IEC 62443
- 42 Paris : l'article de chaque projet se trouve sur la [page 42 Paris](/fr/42/).
- Projets personnels : [vimzip](/fr/posts/etc/personal/vimzip/vimzip/), un environnement vim qu'il suffit de décompresser ;
  [Ymemo](/fr/posts/etc/personal/ymemo/ymemo-1-architecture/), une application de notes qui se synchronise sans serveur ;
  [la fabrication de ce blog](/fr/posts/etc/personal/this-blog/part-1-content/) ; et [setting_linux](/fr/posts/etc/setting-linux/),
  que j'utilise sur chaque nouvelle machine Linux

## Expérience

**Ingénieur Linux embarqué, R&D System Interface**, BALYO · avr. 2026 – aujourd’hui

- Mise en place d’un pipeline qui enchaîne automatiquement le build de l’OS, les correctifs de sécurité et la création
  de l’image. Un build prend environ 40 minutes, et le déploiement sur les robots via Ansible est en cours.
- Passage vers Debian 13 de plus de 20 versions de SDK robotiques, utilisées depuis plus de 10 ans sur TinyCore,
  Ubuntu 14–16 et Debian 11.
- Conception de mises à jour OTA à partitions A/B avec RAUC. Les données sont séparées du système, et une mise à jour
  ratée revient proprement à l’état précédent.

**Stagiaire ingénieur système Linux, R&D System Interface**, BALYO · sept. 2025 – mars 2026

- Reconstruction de l’OS des robots depuis zéro et passage de l’ancien boot à UEFI.
- Remplacement d’un OS modifié à la main depuis des années par un build automatisé (CI/CD) qui donne le même résultat à chaque fois.
- Adaptation d’anciens PC industriels au nouvel OS, et regroupement des logs de nombreux robots sur un seul serveur pour le débogage.
- Débogage en C des outils robotiques principaux.

**Responsable de restaurant (temps partiel, pendant les études)**, Restaurant Soon (Champs-Élysées)

- Gestion de l’équipe, de la comptabilité, de l’entretien et du service dans un restaurant coréen de 56 couverts.

## Formation

**42 Paris** · 2021 – oct. 2026

Titre RNCP niveau 7 (Bac+5) *Expert en architecture informatique*, option systèmes d’information et réseaux.
Tous les projets sont sur la [page 42 Paris](/fr/42/).

## Compétences

| Domaine          | Outils                                                 |
|------------------|--------------------------------------------------------|
| Langages         | C, Rust, assembleur x86, C++, Python, Bash             |
| Systèmes         | Linux embarqué, noyau Linux, UEFI, systemd, Debian     |
| Build & déploiement | GitLab CI, Ansible, RAUC (OTA A/B), Docker          |
| Bas niveau       | Développement noyau, rétro-ingénierie, débogage        |

Langues : coréen (natif), français (courant professionnel), anglais (professionnel).

## Contact

- GitHub : [@PfClaKr](https://github.com/PfClaKr)
- LinkedIn : [pfclakr](https://www.linkedin.com/in/pfclakr)
