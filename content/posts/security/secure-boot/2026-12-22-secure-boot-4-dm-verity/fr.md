+++
title = "Secure Boot 4 : vérifier le système de fichiers racine avec dm-verity"
description = "Comment dm-verity rattache tout un système de fichiers racine à un seul hash : construire l'arbre de hachage, porter le hash racine sur une ligne de commande signée, ce qui se passe vraiment quand un bloc change et comment l'autre slot prend le relais, et la brèche qui reste dans les zones modifiables."
tags = ["security", "linux", "secure-boot", "dm-verity"]
date = 2026-12-22T22:00:00
+++

Après la [partie 3](/fr/posts/security/secure-boot/secure-boot-3-signed-grub/), le noyau, l'initrd et la ligne de commande sont tous
vérifiés par signature. Mais personne ne regarde encore le système de fichiers racine. Si quelqu'un sort le disque et remplace un seul
fichier dans `/usr/bin`, la chaîne que nous avons construite l'exécutera sans rien dire. Monter la racine en lecture seule n'y change
rien : c'est seulement la promesse que le système en marche n'y écrira pas, et cela ne dit pas si le contenu du disque est le bon.

## On ne peut pas tout lire au démarrage

La méthode la plus simple serait de calculer le hash de toute l'image racine à chaque démarrage. C'est ce qu'on fait pour le noyau, mais
une racine fait plusieurs gigaoctets, et tout lire à chaque fois rend le démarrage très lent. Et si le disque change après la
vérification, on ne le sait pas.

dm-verity résout cela avec un arbre de hachage. L'image est découpée en blocs de 4096 octets, et l'on calcule le hash de chaque bloc. Ces
hashs sont regroupés en blocs, dont on calcule de nouveau le hash, et ainsi de suite jusqu'à ce qu'il n'en reste qu'un.

```mermaid
flowchart TD
    R[Hash racine] --> H1[Bloc de hashs]
    H1 --> H2[Bloc de hashs]
    H1 --> H3[Bloc de hashs]
    H2 --> D1[Données 0]
    H2 --> D2[Données 1]
    H3 --> D3[Données 2]
    H3 --> D4[Données 3]
```

Si l'on peut faire confiance au seul hash racine tout en haut, on peut vérifier n'importe quel bloc au moment où il est lu, en suivant les
hashs de ce bloc jusqu'au sommet. L'arbre lui-même n'a pas besoin d'être de confiance et peut donc se trouver juste après les données : si
on le modifie, le hash racine ne correspond plus.

## Construire l'arbre de hachage

Pour une image en lecture seule, le système de fichiers peut être squashfs ou ext4, peu importe. On construit l'image et on ajoute l'arbre à
la fin.

```sh
mksquashfs rootfs/ root.img -noappend -all-root
offset=$(stat -c %s root.img)
veritysetup format --hash-offset=$offset --root-hash-file=root.hash root.img root.img
```

```text
VERITY header information for root.img
Hash type:              1
Data blocks:            1984
Data block size:        4096
Hash blocks:            17
Hash block size:        4096
Hash algorithm:         sha256
Salt:                   d77744840f36dab8a4fa090ed5afdcb0379531ffd72734a37a3328c311a08493
Root hash:              d1fbc4dc1ebff91c97c21a0008fad5ddc63931c4962d8a302d9184f75c3239d7
```

17 blocs de hashs pour 1984 blocs de données, c'est moins de 1 %. Un hash fait 32 octets, un bloc de 4096 octets en contient donc 128, et le
rapport reste à peu près le même pour des images plus grandes.

## Où placer le hash racine

Ce seul hash représente toute la racine : il doit donc se trouver dans un endroit signé. Le `slot.cfg` de la partie 3 est exactement cet
endroit.

```bash
if linux /vmlinuz console=ttyS0 panic=5 ro rauc.slot=$SLOT \
    roothash=d1fbc4dc…3239d7 verity.offset=8126464; then
  if initrd /initrd.img; then
    boot
  fi
fi
```

La chaîne est ainsi complète. Le micrologiciel vérifie GRUB, GRUB vérifie `slot.cfg`, et le hash qu'il contient vérifie chaque bloc de la
racine. Une nouvelle image a un hash différent : la partition de démarrage, avec le noyau, l'initrd et `slot.cfg`, doit donc toujours être
livrée par paire avec la partition racine.

## L'ouvrir dans l'initramfs

Le périphérique verity doit exister avant le montage de la racine, et c'est donc le travail de l'initramfs. Réduit à l'essentiel :

```sh
for x in $(cat /proc/cmdline); do case $x in
    rauc.slot=*)     slot=${x#*=};;
    roothash=*)      hash=${x#*=};;
    verity.offset=*) off=${x#*=};;
esac; done

modprobe dm-verity
dev=/dev/disk/by-partlabel/rootfs_$slot
if veritysetup open $dev root $dev $hash --hash-offset=$off --panic-on-corruption &&
   mount -o ro /dev/mapper/root /mnt; then
    exec switch_root /mnt /sbin/init
fi
reboot -f
```

Redémarrer en cas d'échec au lieu d'ouvrir un shell est important aussi. Quand l'initramfs d'une distribution ne trouve pas la racine, il
ouvre aimablement un shell de débogage, et ici, ce shell serait une porte pour contourner la vérification. Avec initramfs-tools, l'argument du
noyau `panic=` provoque un redémarrage au lieu d'ouvrir un shell.

Si vous utilisez un initramfs avec systemd plutôt que votre propre script, `systemd-veritysetup-generator` lit `roothash=`,
`systemd.verity_root_data=` et `systemd.verity_root_hash=` et fait le même travail.

Après le démarrage, on voit que la racine vient d'un périphérique mappé, et non d'une partition.

```text
ab: ORDER=A B A=1/1 B=1/0 -> slot A
EFI stub: UEFI Secure Boot is enabled.
rootfs: release 1.0, /dev/mapper/root / squashfs ro,relatime,errors=continue,threads=single 0 0
```

## Quand un bloc change

On change seulement 4 octets à la position 4 000 000 de l'image, puis on redémarre :

```text
rootfs: release 1.0, /dev/mapper/root / squashfs ro,relatime,errors=continue,threads=single 0 0
[    3.879838] device-mapper: verity: sha256 using implementation "sha256-generic"
[    4.884743] Kernel panic - not syncing: dm-verity device corrupted
[    4.891226] Rebooting in 5 seconds..
```

Remarquez que le démarrage a bien commencé. dm-verity vérifie à la lecture, et rien ne se passe donc tant que personne ne lit le fichier qui
contient le bloc modifié. Mais dès que ce fichier est lu, le système s'arrête avant que le mauvais contenu n'arrive au programme.

L'architecture A/B aide ici aussi. `A_TRY=1` a été enregistré avant le démarrage, et A a redémarré sans être confirmé comme bon : le démarrage
suivant passe donc sur B.

```text
ab: ORDER=A B A=1/1 B=1/1 -> slot B
rootfs: release 2.0, /dev/mapper/root / squashfs ro,relatime,errors=continue,threads=single 0 0
```

On peut choisir ce qui se passe quand une corruption est détectée.

| Option | Comportement | Quand |
|---|---|---|
| (par défaut) | Seule cette lecture échoue avec une erreur d'E/S | Déconseillé : le système peut continuer à moitié cassé |
| `--restart-on-corruption` | Redémarre aussitôt | Ne laisse pas le temps d'écrire un journal |
| `--panic-on-corruption` | Kernel panic | Avec `panic=5`, laisse un message puis redémarre |
| `--ignore-corruption` | L'enregistre et continue | Développement |

Je vous recommande d'activer pstore pour que le message de panic survive au redémarrage. Comme on l'a vu dans
l'[article sur le CRA](/fr/posts/security/robotics/robot-sec-3-cra-requirements/), l'exigence n'est pas seulement de bloquer la corruption, mais
aussi de la signaler, et il faut une trace pour distinguer un bit inversé par un disque usé d'une modification volontaire.

## L'intégrer aux mises à jour

Dans RAUC, faire de la partition de démarrage un enfant du slot racine garantit que les deux sont toujours mises à jour ensemble.

```ini
[slot.rootfs.0]
device=/dev/disk/by-partlabel/rootfs_A
type=raw
bootname=A

[slot.boot.0]
device=/dev/disk/by-partlabel/boot_A
type=raw
parent=rootfs.0
```

Le point essentiel est que le `type` du slot racine est `raw` et non `ext4`. Une image avec verity ne doit pas changer d'un seul bit, et monter
une seule fois ext4 en écriture suffit à modifier son superbloc. Si vous aviez un hook qui monte le slot après l'installation pour y déposer un
fichier de configuration, il faut le supprimer aussi. Les valeurs propres à chaque machine ne peuvent aller que sur la partition de données.

L'ordre de construction est lui aussi fixé.

1. Construire l'image racine et ne plus jamais y toucher.
2. Ajouter l'arbre de hachage et obtenir le hash racine.
3. Générer `slot.cfg` avec le hash racine.
4. Signer le noyau, l'initrd et `slot.cfg`.
5. Réunir les images de démarrage et de racine dans un bundle et le signer pour RAUC.

Deux couches de signatures peuvent sembler superflues, mais elles ont des rôles différents. Celle de RAUC répond à « puis-je accepter ceci ? » au
moment de l'installation, et celles de la chaîne de démarrage répondent à « est-ce toujours la même chose ? » à chaque démarrage.

## La brèche qui reste : les zones modifiables

Une fois la racine complètement figée, il ne reste à un attaquant que les zones modifiables. L'exemple typique est l'overlay de `/etc`. Avec la
structure de l'[article sur overlayfs](/fr/posts/architecture/os/ota-update/overlayfs/), le répertoire upper se trouve sur la partition de données,
et si une unité y est placée sous `/etc/systemd/system`, le système vérifié par verity l'exécute en root au démarrage suivant. Aucun bloc de la
racine n'a changé, et dm-verity n'a donc rien à dire.

Il y a plusieurs façons de réduire ce risque.

- Limiter l'overlay aux quelques fichiers qui doivent vraiment changer au lieu de tout `/etc`, par exemple la configuration réseau ou le nom
  d'hôte.
- Monter la partition de données avec `noexec,nosuid,nodev`. Cela n'empêche pas de lancer un script avec son interpréteur, mais ferme le chemin
  le plus facile.
- Valider la configuration lue sur la partition de données comme si un inconnu l'avait envoyée.
- Pour empêcher quelqu'un de sortir le disque et de modifier la partition de données, il faut la chiffrer.

Ce dernier point est le sujet de l'article suivant. Le chiffrement demande de garder une clé quelque part, et sur une machine où personne ne peut
taper un mot de passe à chaque démarrage, l'endroit où la garder est le TPM. La suite est dans la
[partie 5](/fr/posts/security/secure-boot/secure-boot-5-tpm/).

## Références

- [Documentation du noyau Linux : dm-verity](https://docs.kernel.org/admin-guide/device-mapper/verity.html)
- [Documentation de RAUC : Integration](https://rauc.readthedocs.io/en/latest/integration.html)
- [Documentation de RAUC : Reference](https://rauc.readthedocs.io/en/latest/reference.html)
