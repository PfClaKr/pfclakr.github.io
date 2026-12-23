+++
title = "Cybersécurité des robots 9 : durcir un robot Linux avec les recommandations de l'ANSSI"
description = "Le guide de configuration GNU/Linux de l'ANSSI (BP-028 v2.0) lu pour un robot embarqué plutôt qu'un serveur : ce qu'apporte déjà une racine A/B en lecture seule, le pare-feu, le sandboxing systemd et les réglages sysctl en place, pourquoi le durcissement va dans /usr plutôt que dans un /etc en overlay, et les étapes suivantes : AppArmor et options de démarrage."
tags = ["security", "robotics", "linux", "anssi"]
date = 2026-11-26T20:00:00
+++

Le CRA demande une surface d'attaque limitée et des mécanismes d'atténuation de l'exploitation
([partie 3](/fr/posts/security/robotics/robot-sec-3-cra-requirements/), exigences (j) et (k)), et l'IEC 62443
demande l'intégrité du système et la restriction des flux ([partie 8](/fr/posts/security/robotics/robot-sec-8-iec-62443/)).
Aucun des deux ne dit comment faire sur un système Linux. Pour cela, la référence en France est le guide de
l'ANSSI *Recommandations de configuration d'un système GNU/Linux* (ANSSI-BP-028), dont la version 2.0 date
d'octobre 2022.

## Le guide, et comment le lire pour un robot

Le guide est une liste de recommandations groupées par thème (matériel et démarrage, noyau, partitionnement,
comptes, services, contrôle d'accès, journalisation), chacune associée à l'un de quatre niveaux :

| Niveau | Pour |
|---|---|
| Minimal | Tout système |
| Intermédiaire | Tout système, avec un peu plus d'effort |
| Renforcé | Systèmes aux besoins de sécurité ou à l'exposition plus élevés |
| Élevé | Systèmes aux besoins forts, qui acceptent un vrai coût d'exploitation |

Il est écrit pour des serveurs et des postes de travail, donc le lire pour un robot veut dire trier chaque
recommandation en trois piles : ce que la conception du robot apporte déjà, ce qui s'applique tel quel, et ce
qui ne s'applique pas (des partitions `/home` séparées pour des utilisateurs qui n'existent pas, par exemple).
Écrire ce tri, avec une raison pour chaque « ne s'applique pas », représente l'essentiel de la documentation
qu'un auditeur voudra voir.

## Ce que la conception apporte déjà

Plusieurs recommandations du guide trouvent leur réponse dans l'architecture du système plutôt que dans sa
configuration, une bonne raison de construire les robots ainsi :

- Une racine en lecture seule. Le système de fichiers racine est une partition d'une paire A/B, montée en
  lecture seule, remplacée en entier par les mises à jour. Exécutables et bibliothèques ne peuvent pas être
  modifiés sur place, et un mauvais changement repart avec la partition.
- Une installation minimale. L'image est construite à partir d'une liste de paquets, pas enrichie à la main
  sur un système en marche, donc retirer un paquet est un changement de recette qui apparaît dans le SBOM
  ([partie 5](/fr/posts/security/robotics/robot-sec-5-sbom-cve/)).
- Des données séparées. Journaux, cartes et configuration du site vivent sur leur propre partition, qui peut
  être montée en `nodev,nosuid,noexec` puisque rien n'y doit jamais s'exécuter.

## Ce qui est en place : pare-feu, sandboxing, sysctl

Trois couches de configuration sont déjà dans l'image.

Un pare-feu à refus par défaut. `nftables` rejette le trafic entrant sauf ce qui est explicitement autorisé.
L'IHM n'écoutant qu'en local et les techniciens arrivant par le chemin de maintenance, la chaîne d'entrée reste
très courte :

```text
table inet filter {
  chain input {
    type filter hook input priority 0; policy drop;
    ct state established,related accept
    iif lo accept
    iifname "maint0" tcp dport 22 accept    # techniciens, interface de maintenance seulement
    icmp type echo-request limit rate 5/second accept
  }
}
```

Le sandboxing systemd. Chaque service écrit par le fabricant tourne avec les restrictions qu'il supporte. Un
drop-in comme celui-ci retire l'essentiel de ce dont pourrait se servir un attaquant qui prendrait le contrôle
du processus de l'IHM :

```ini
# /usr/lib/systemd/system/hmi.service.d/hardening.conf
[Service]
DynamicUser=yes
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
RestrictNamespaces=yes
SystemCallFilter=@system-service
CapabilityBoundingSet=
```

`systemd-analyze security hmi.service` note le résultat et liste ce qui reste ouvert, ce qui permet de resserrer
service par service et de montrer les progrès.

Les réglages du noyau. Le guide recommande un ensemble de valeurs `sysctl` qui réduisent ce qu'un processus
non privilégié peut apprendre ou faire : masquer les pointeurs et le journal du noyau, restreindre `ptrace`,
désactiver le BPF non privilégié, protéger les liens symboliques et physiques, et refuser côté réseau les
redirections ICMP et le routage par la source :

```ini
# /usr/lib/sysctl.d/90-hardening.conf
kernel.kptr_restrict = 2
kernel.dmesg_restrict = 1
kernel.yama.ptrace_scope = 2
kernel.unprivileged_bpf_disabled = 1
kernel.sysrq = 0
fs.protected_symlinks = 1
fs.protected_hardlinks = 1
fs.suid_dumpable = 0
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.all.send_redirects = 0
net.ipv4.conf.all.accept_source_route = 0
net.ipv4.conf.all.rp_filter = 1
```

### Vérifier que c'est appliqué

Un fichier de configuration présent dans l'image ne garantit pas qu'il soit appliqué, donc il vaut mieux prendre l'habitude de
vérifier sur un robot en marche. Les commandes ci-dessous peuvent aussi aller telles quelles dans un script d'essai de version.

| À vérifier | Commande | Résultat attendu |
|---|---|---|
| Les règles du pare-feu sont chargées | `nft list ruleset` | `policy drop` sur la chaîne input et quelques règles d'autorisation |
| Les ports ouverts | `ss -tulpn` | Uniquement les services documentés |
| Les valeurs sysctl | `sysctl kernel.kptr_restrict kernel.yama.ptrace_scope` | Les mêmes valeurs que dans le fichier |
| La ligne de commande du noyau | `cat /proc/cmdline` | Les options voulues, aucune option de débogage |
| Les options de montage | `findmnt -o TARGET,OPTIONS` | Racine en `ro`, partition de données en `nodev,nosuid,noexec` |
| Le sandboxing des services | `systemd-analyze security` | Le score d'exposition par service, pas pire qu'à la version précédente |
| AppArmor, s'il est utilisé | `aa-status` | Les profils chargés en mode enforce |

Quand une valeur sysctl diffère du fichier, c'est en général qu'un fichier lu plus tard l'a écrasée. `systemd-sysctl` préfère
`/etc` à `/usr/lib` pour des fichiers de même nom, et entre noms différents c'est le dernier dans l'ordre lexical qui l'emporte.
`systemd-analyze cat-config sysctl.d` montre l'ordre dans lequel ils sont réellement lus.

## Pourquoi `/usr` et pas `/etc`

Les deux fichiers ci-dessus sont sous `/usr/lib`, et c'est voulu. Sur ces robots, `/etc` est un overlay : le
`/etc` en lecture seule de la partition, avec une couche inscriptible persistante par-dessus. Comme l'a montré
l'[article sur OverlayFS](/fr/posts/architecture/os/ota-update/overlayfs/), un fichier écrit une fois dans la
couche supérieure masque toutes les versions suivantes de ce fichier livrées par une mise à jour.

Pour le durcissement, c'est un piège dans les deux sens : une modification d'un technicien dans
`/etc/sysctl.d/` survivrait à toutes les mises à jour futures, et une valeur plus stricte livrée par une mise à
jour ne prendrait jamais effet sur un robot où quelqu'un aurait touché le fichier. systemd et `sysctl` lisent
`/usr/lib/...` autant que `/etc/...`, donc les réglages qui appartiennent au fabricant vont dans le `/usr` en
lecture seule, que seule une mise à jour peut changer, et `/etc` reste pour ce qui est vraiment propre à un site.

## Étapes suivantes

Les recommandations des niveaux intermédiaire et renforcé montrent ce qui manque encore :

- Le contrôle d'accès obligatoire. Debian active AppArmor par défaut ; ce qui manque, c'est un profil pour
  chacun des services du fabricant, pour qu'un processus compromis reste confiné aux fichiers et capacités dont
  il a besoin. La démarche habituelle consiste à faire tourner un nouveau profil en mode complain sur un robot de
  test, à l'affiner à partir des journaux, puis à l'imposer.
- Les options de démarrage du noyau. Le guide liste des paramètres qui durcissent le noyau à faible coût,
  comme activer strictement l'IOMMU, mettre la mémoire à zéro à l'allocation et à la libération
  (`init_on_alloc=1 init_on_free=1`), désactiver la fusion des slabs et l'ancienne page `vsyscall`. Chacun demande
  une vérification sur le vrai matériel, certains coûtant en performance ou cassant de vieux pilotes.
- Les supports amovibles. Un port USB sur un robot dans un entrepôt ouvert est une interface ; si rien ne
  doit jamais y être branché hors maintenance, le stockage USB peut être refusé par défaut.

La section matériel et démarrage du guide commence par UEFI Secure Boot
et la protection du chargeur de démarrage. Sans elle, tout ce qui précède peut être défait par qui obtient root
une fois, ou tient le disque en main. C'est le sujet de la dernière partie de cette série.
Secure Boot et dm-verity sont déjà en place, et la
[série Secure Boot](/fr/posts/security/secure-boot/secure-boot-1-chain/) montre comment les construire.

Les recommandations de l'ANSSI existent aussi sous forme de contrôles automatisés : le projet SCAP Security Guide
fait correspondre BP-028 v2.0 à des profils OpenSCAP. Ces profils visent surtout les distributions d'entreprise,
donc sur un robot Debian ils sont une liste à adapter plutôt qu'un scan à lancer tel quel.

Ensuite : [partie 10](/fr/posts/security/robotics/robot-sec-10-update-chain/), sécuriser la chaîne de mise à
jour.
