+++
title = "Secure Boot 1 : ce que le micrologiciel vérifie avant de démarrer"
description = "La chaîne de confiance d'UEFI Secure Boot, suivie à travers les signatures de vrais binaires : à qui appartiennent PK, KEK, db et dbx et ce que chacune décide, pourquoi les distributions intercalent shim, et ce que cette chaîne protège ou ne protège pas."
tags = ["security", "linux", "secure-boot", "uefi"]
date = 2026-12-21T20:00:00
+++

Dans l'[article sur la chaîne de mise à jour](/fr/posts/security/robotics/robot-sec-10-update-chain/), le dernier maillon
était le robot lui-même. On peut vérifier la signature d'un bundle avec tout le soin possible, cela ne vaut rien si
quelqu'un peut remplacer le disque qui contient le programme de vérification et son trousseau de clés. Pour l'éviter, il
faut se demander dès la mise sous tension : « ce qu'on s'apprête à exécuter, est-ce bien nous qui l'avons fait ? » Sur
x86, le premier à poser la question est UEFI Secure Boot.

Cette série parcourt Secure Boot en six parties : le principe, l'enregistrement de ses propres clés, un GRUB et un noyau
signés, dm-verity, le TPM, et la gestion des clés. Cette première partie sert moins à taper des commandes qu'à voir
comment la chaîne tient. Toutes les sorties montrées ici viennent réellement des paquets d'Ubuntu 24.04 et d'OVMF, le
micrologiciel UEFI de QEMU.

## La signature est dans le fichier

Comme on l'a vu dans la [partie 1 sur le démarrage](/fr/posts/unix/boot/boot-1-firmware/), un chargeur de démarrage UEFI
est un exécutable PE/COFF posé sur l'ESP. La signature Secure Boot n'est pas un fichier séparé : elle est attachée à la fin
de cet exécutable, et l'entrée de la table des certificats dans l'en-tête indique où elle se trouve. On peut donc la
regarder directement avec `sbverify`.

```console
$ sbverify --list shimx64.efi.signed.latest
signature 1
image signature issuers:
 - /C=US/ST=Washington/L=Redmond/O=Microsoft Corporation/CN=Microsoft Corporation UEFI CA 2011
image signature certificates:
 - subject: /C=US/.../CN=Microsoft Windows UEFI Driver Publisher
   issuer:  /C=US/.../CN=Microsoft Corporation UEFI CA 2011
```

Ce qui est signé n'est pas le hash du fichier entier, mais son hash Authenticode. Il est calculé sans les parties qui
changent forcément quand on ajoute une signature : la somme de contrôle de l'en-tête, l'entrée de la table des certificats
et les certificats eux-mêmes. Un même binaire a donc le même hash avant et après la signature, quelle que soit la clé
utilisée. Cela ressemble à un détail, mais c'est important plus loin pour comprendre les listes de révocation.

## Quatre variables

Le micrologiciel juge les signatures à partir de quatre variables UEFI stockées en NVRAM.

| Variable | Nom | Contient | Pour la modifier |
|---|---|---|---|
| `PK` | Platform Key | Le propriétaire de la machine. Une seule | Une signature de la PK actuelle |
| `KEK` | Key Exchange Key | Les clés autorisées à mettre à jour db et dbx | Une signature de la PK |
| `db` | Liste d'autorisation | Les certificats et hashs autorisés à s'exécuter | Une signature d'une KEK (ou de la PK) |
| `dbx` | Liste d'interdiction | Les certificats et hashs interdits | Une signature d'une KEK (ou de la PK) |

Il y en a quatre parce que leurs rôles diffèrent. Seules db et dbx servent pendant le démarrage ; PK et KEK décident qui a
le droit de modifier ces listes. Sur un PC, la PK appartient en général au fabricant et les KEK au fabricant et à
Microsoft, ce qui permet à Microsoft de mettre à jour la liste d'interdiction sans passer par chaque fabricant.

Ces règles ne s'appliquent qu'une fois une PK enregistrée. Avec une PK vide, le micrologiciel est en Setup Mode et
n'importe qui peut écrire des clés. Dès qu'une PK est écrite, il passe en User Mode et n'accepte plus que des mises à jour
signées. On verra cette transition se produire dans la partie 2.

Pour rendre cela moins abstrait, ouvrons un fichier de variables d'OVMF qui contient les clés de Microsoft, comme un PC
ordinaire.

```console
$ virt-fw-vars -i /usr/share/OVMF/OVMF_VARS_4M.ms.fd -p -v
name=PK
    subject CN=Ubuntu OVMF Secure Boot (PK/KEK key)
name=KEK
    subject CN=Ubuntu OVMF Secure Boot (PK/KEK key)
    subject CN=Microsoft Corporation KEK CA 2011
    subject CN=Microsoft Corporation KEK 2K CA 2023
name=db
    subject CN=Microsoft Windows Production PCA 2011
    subject CN=Microsoft Corporation UEFI CA 2011
    subject CN=Microsoft UEFI CA 2023
    subject CN=Microsoft Option ROM UEFI CA 2023
    subject CN=Windows UEFI CA 2023
```

(Seules les lignes subject de ces variables sont gardées, pour la lisibilité.) Les certificats de db ont des usages
différents. Ceux dont le nom contient Windows servent au chargeur de démarrage de Windows, et les UEFI CA sont les clés avec
lesquelles Microsoft signe les binaires d'autres sociétés. Le shim de Linux fait partie de ce second groupe.

## L'ordre de la décision

Quand le micrologiciel reçoit un exécutable, il décide dans cet ordre.

```mermaid
flowchart TD
    A[Exécutable EFI] --> B{Hash ou certificat<br/>dans dbx ?}
    B -- oui --> X[Refusé]
    B -- non --> C{Hash dans db, ou signature menant<br/>à un certificat de db ?}
    C -- non --> X
    C -- oui --> R[Exécuté]
```

dbx l'emporte toujours sur db. Même avec une signature valide, un fichier présent dans la liste d'interdiction ne s'exécute
pas, car c'est le seul moyen de retirer un binaire signé et distribué avant qu'on y découvre une vulnérabilité.

Pour voir si le contenu est vraiment vérifié, il suffit d'inverser un seul bit dans la section de code du shim ci-dessus et
de démarrer dessus :

```text
BdsDxe: loading Boot0001 "UEFI Non-Block Boot Device" from PciRoot(0x0)/Pci(0x2,0x0)
BdsDxe: failed to load Boot0001 "UEFI Non-Block Boot Device" from PciRoot(0x0)/Pci(0x2,0x0): Access Denied
BdsDxe: No bootable option or device was found.
```

Un fichier sans aucune signature donne exactement le même `Access Denied`. Du point de vue du micrologiciel, ce sont deux
fichiers qu'il n'a aucune raison d'autoriser.

## Pourquoi shim est nécessaire

Si db ne contient que les clés de Microsoft, une distribution Linux aurait besoin d'une signature de Microsoft à chaque mise
à jour de GRUB ou du noyau. On ne peut pas publier des correctifs de sécurité de cette façon. Les distributions n'envoient
donc à Microsoft que shim, un petit programme qui ne change presque jamais. Le certificat de la distribution est intégré
dans shim, et à partir de là c'est shim qui poursuit la vérification avec la clé de la distribution. Extrait du shim
d'Ubuntu, ce certificat est le suivant :

```console
$ openssl x509 -inform DER -in vendor.der -noout -subject
subject=C = GB, ST = Isle of Man, L = Douglas, O = Canonical Ltd., CN = Canonical Ltd. Master Certificate Authority
```

C'est exactement l'émetteur des signatures de GRUB et du noyau. En résumé, la chaîne se présente ainsi :

| Ce qui s'exécute | Signé par | Vérifié par | À partir de |
|---|---|---|---|
| `shimx64.efi` | Microsoft UEFI CA | Le micrologiciel | `db`, `dbx` |
| `grubx64.efi` | Canonical | shim | Le certificat intégré à shim, MOK, `db` |
| `vmlinuz` | Canonical | GRUB le demande à shim | Idem |
| Modules du noyau | La clé de compilation du noyau, ou une MOK | Le noyau | Les trousseaux du noyau |

Si l'on place un GRUB non signé derrière shim, c'est cette fois shim qui le refuse, et non le micrologiciel. Le journal du
micrologiciel indique que shim a démarré normalement, et l'écran affiche une boîte d'erreur dessinée par shim. Quand on
cherche l'origine d'un problème de démarrage, cela indique quelle étape a refusé.

```text
                    ERROR
Verification failed: (0x1A) Security Violation
```

La MOK (Machine Owner Key) du tableau est une liste d'autorisation gérée par shim lui-même. Elle permet à l'utilisateur
d'ajouter sa propre clé sans toucher à la db du micrologiciel, et c'est elle qui sert à signer les modules compilés
localement avec DKMS. On en fait la demande avec `mokutil --import`, et elle n'est enregistrée qu'après une validation sur
l'écran de MokManager au démarrage suivant, pour qu'une personne devenue root à distance ne puisse pas ajouter une clé
toute seule.

## Une fois le noyau lancé

Vérifier le noyau ne suffit pas. Si root peut charger un module non signé ou modifier la mémoire du noyau par `/dev/mem`, un
noyau vérifié devient vite un noyau qui ne l'est plus. Les noyaux de distributions comme Ubuntu et Debian se mettent donc
d'eux-mêmes en lockdown quand Secure Boot est actif.

```console
$ dmesg | grep -i 'secure boot'
[    0.000000] secureboot: Secure boot enabled
[    0.000000] Kernel is locked down from EFI Secure Boot mode; see man kernel_lockdown.7
$ cat /sys/kernel/security/lockdown
none [integrity] confidentiality
$ insmod unsigned.ko
insmod: can't insert 'unsigned.ko': Key was rejected by service
```

:::note Si vous compilez votre propre noyau
Détecter Secure Boot et activer lockdown automatiquement est un correctif des distributions ; le noyau officiel ne le fait
pas. Dans la configuration du noyau d'Ubuntu, l'interrupteur est `CONFIG_LOCK_DOWN_IN_SECURE_BOOT=y`. Si vous compilez un
noyau officiel, activez-le avec `lockdown=integrity` sur la ligne de commande.
:::

## Révoquer est plus difficile qu'il n'y paraît

BootHole (CVE-2020-10713), publié en 2020, était un dépassement de tampon dans le code de GRUB qui lit `grub.cfg`. Comme
`grub.cfg` n'est pas signé, toute personne capable d'écrire sur l'ESP pouvait exécuter le code de son choix à travers un GRUB
correctement signé. Publier un GRUB corrigé ne suffisait pas, puisqu'un attaquant pouvait remettre l'ancienne version
vulnérable, dont la signature restait valide.

Il a donc fallu mettre les anciens binaires dans dbx et, avec un hash par version et par distribution, ce seul incident en a
ajouté environ 150. dbx se trouve en NVRAM, où il n'y a que quelques dizaines de Ko, et on ne pouvait pas continuer ainsi. Il
en est sorti SBAT dans shim : chaque binaire porte le nom de ses composants avec un numéro de génération, et une règle comme
« grub doit être au moins de génération N » bloque d'un coup toutes les versions plus anciennes avec un seul nombre.

```console
$ objcopy -O binary --only-section=.sbat grubx64.efi.signed sbat.csv && head -3 sbat.csv
sbat,1,SBAT Version,sbat,1,https://github.com/rhboot/shim/blob/main/SBAT.md
grub,5,Free Software Foundation,grub,2.12,https://www.gnu.org/software/grub/
grub.ubuntu,2,Ubuntu,grub2,2.12-1ubuntu7.3,https://www.ubuntu.com/
```

Retenez que SBAT est vérifié par shim, et non par le micrologiciel. Si l'on retire shim pour signer directement le chargeur
de démarrage avec sa propre clé, on perd aussi ce mécanisme de révocation, et c'est à nous de bloquer les anciennes versions,
avec dbx ou un changement de clé.

## Les certificats de 2011 ont expiré

Les certificats de Microsoft datant de 2011 ont expiré en 2026 : la KEK CA 2011 le 24 juin, l'UEFI CA 2011 le 27 juin et la
Windows Production PCA 2011 le 19 octobre. Les machines n'ont pas pour autant cessé de démarrer ces jours-là, car le
micrologiciel ne regarde en général pas la date d'expiration des certificats au démarrage. Le shim ci-dessus n'est signé
qu'avec la CA de 2011, et en décembre, après l'expiration, il démarrait toujours dans OVMF jusqu'à GRUB.

Ce qui change, ce sont les binaires à venir. Les nouvelles versions de shim ne peuvent être signées qu'avec la clé de 2023.
Une vieille machine sans le certificat de 2023 dans sa db refusera donc un jour un nouveau shim et, à l'inverse, une machine
récente qui n'a que le certificat de 2023 refuse les anciens. Pour un produit à longue durée de vie, il vaut la peine de
regarder ce que contient db.

```sh
mokutil --db | grep -E 'Subject:|Not After'
```

## Ce que cela protège, et ce que cela ne protège pas

| Situation | Avec Secure Boot seul |
|---|---|
| Remplacer le chargeur de démarrage de l'ESP | Bloqué |
| Démarrer un noyau non signé | Bloqué |
| Démarrer un système non signé depuis une clé USB | Bloqué |
| Démarrer l'installateur normal d'une distribution depuis une clé USB | Pas bloqué. Avec la clé de Microsoft dans db, il est lui aussi correctement signé |
| Changer la ligne de commande en modifiant `grub.cfg`, ou changer l'initrd | Pas bloqué. Dans la configuration d'une distribution, ils ne sont pas signés |
| Modifier des fichiers du système de fichiers racine | Pas bloqué |
| Retirer le disque et le lire | Pas bloqué. Le chiffrement est un autre sujet |
| Une vulnérabilité dans un service en cours d'exécution | Pas bloqué |

Les deux lignes du milieu sont les plus importantes quand on fabrique un produit. La configuration par défaut d'une
distribution est conçue pour s'installer sur n'importe quel matériel, et fait donc confiance à tout ce que Microsoft a signé
et à tout ce que la distribution a signé. C'est un choix raisonnable pour un ordinateur portable, mais beaucoup trop large
pour un robot ou une borne qui ne doit exécuter qu'une seule image. Si une personne qui a le disque en main peut démarrer un
installateur Ubuntu depuis une clé USB et modifier la partition racine, le fait que Secure Boot soit actif n'aide pas
beaucoup.

La suite de la série réduit cet écart des deux côtés. D'une part, retirer de db les clés des autres pour n'y laisser que les
siennes, ce qui restreint les signatures auxquelles on fait confiance. D'autre part, faire entrer l'initrd, la ligne de
commande et le système de fichiers racine sous la signature, ce qui étend ce qui est vérifié. La
[partie 2](/fr/posts/security/secure-boot/secure-boot-2-own-keys/) commence par le premier point, en créant et en
enregistrant des clés dans QEMU.

## Références

- [Spécification UEFI : Secure Boot and Driver Signing](https://uefi.org/specs/UEFI/2.9_A/32_Secure_Boot_and_Driver_Signing.html)
- [Red Hat : 2026 Secure Boot certificate changes](https://access.redhat.com/node/7128933)
- [Debian Wiki : SecureBoot/CAChanges](https://wiki.debian.org/SecureBoot/CAChanges)
- [LWN : expiration de l'UEFI CA 2011](https://lwn.net/Articles/1079808/)
- [Ubuntu : BootHole](https://ubuntu.com/security/vulnerabilities/boothole)
- [Oracle : CVE-2020-10713 (BootHole)](https://blogs.oracle.com/linux/post/an-inside-look-at-cve-2020-10713-aka-the-grub2-boothole)
- [shim : SBAT](https://github.com/rhboot/shim/blob/main/SBAT.md)
