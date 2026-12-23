+++
title = "Secure Boot 3 : un GRUB signé qui contient sa propre configuration"
description = "GRUB lit normalement grub.cfg sur une ESP non signée. Cet article construit un GRUB signé avec le sélecteur de slot et une clé publique dans l'image, lui fait vérifier le noyau, l'initrd et la ligne de commande, et passe en revue les pièges rencontrés, le tout dans QEMU."
tags = ["security", "linux", "secure-boot", "grub", "boot"]
date = 2026-12-22T21:00:00
+++

Après la [partie 2](/fr/posts/security/secure-boot/secure-boot-2-own-keys/), le micrologiciel ne démarre que des exécutables que
nous avons signés. Mais les mises à jour A/B demandent [un GRUB qui choisit un slot](/fr/posts/unix/boot/grub-ab/), et GRUB lit ce
qu'il doit faire dans `grub.cfg`. Même avec un GRUB signé, si ce fichier se trouve sur l'ESP non signée, toute personne capable de
modifier l'ESP obtient un shell root en ajoutant simplement `init=/bin/sh` à la ligne de commande du noyau.

Au travail, j'utilise nos propres clés, un GRUB et un noyau signés, et dm-verity. La structure et la configuration de cet article
ne sont toutefois pas celles du travail : je les ai construites de zéro dans QEMU pour expliquer le principe.

## Ce qu'il faut vérifier

Voici ce que GRUB lit pendant le démarrage, un élément à la fois.

| Fichier | Ce qui arrive si on peut le modifier | Donc |
|---|---|---|
| Le sélecteur de slot | Des commandes GRUB arbitraires s'exécutent | Le placer dans l'image de GRUB et signer le tout |
| `grubenv` | L'ordre des slots et les essais changent | Le laisser modifiable, et limiter les variables lues |
| La configuration de démarrage du slot | La ligne de commande du noyau change | Vérifier une signature |
| `vmlinuz` | Un autre noyau s'exécute | Vérifier une signature |
| `initrd.img` | Du code arbitraire s'exécute avant le montage de la racine | Vérifier une signature |

`grubenv` fait exception parce que GRUB et Linux doivent tous deux y écrire. On ne peut pas signer un fichier qui change à chaque
démarrage. Le but est donc que le pire qu'on puisse faire avec lui soit de choisir entre deux slots signés.

Il y a deux grandes façons de vérifier le reste.

| | Signatures GPG | Chaînage d'une UKI |
|---|---|---|
| Vérifié par | GRUB, avec des fichiers `.sig` | Le micrologiciel, avec db |
| Unité | Chaque fichier | Noyau, initrd et ligne de commande dans un seul fichier |
| Clés | Une de plus : une clé publique GPG dans GRUB | La clé db suffit |
| Nom du slot dans la ligne de commande | Possible, avec une variable de GRUB | Fixé au moment de la signature |

Si votre système passe `rauc.slot=A` dans la ligne de commande, comme avec RAUC, la méthode GPG s'intègre naturellement, et cet
article se concentre donc sur elle. On revient à l'UKI vers la fin.

## Organisation du disque

| Partition | Contenu |
|---|---|
| `ESP` | Le GRUB signé, `grubenv` |
| `boot_A`, `boot_B` | Noyau, initrd, configuration du slot `slot.cfg`, et un `.sig` pour chacun |
| `rootfs_A`, `rootfs_B` | Le système de fichiers racine et son arbre de hachage |

Dans l'article précédent sur l'A/B, le noyau se trouvait dans `/boot`, à l'intérieur du système de fichiers racine. Ici, il a sa
propre partition : dans la partie 4, on place le hash de la racine dans la ligne de commande, et le hash de la racine ne peut pas
être stocké dans la racine.

## La configuration à placer dans GRUB

Le sélecteur est presque le même que dans l'article sur l'A/B.

```bash
# embedded.cfg : placé dans l'image signée de GRUB
set superusers=nobody
export superusers

search --no-floppy --label ROBOT_ESP --hint hd0,gpt1 --set=esp
regexp --set=1:disk '^([^,]+),' "$esp"
set envfile=($esp)/EFI/BOOT/grubenv

set ORDER="A B"
set A_OK=0
set A_TRY=0
set B_OK=0
set B_TRY=0
load_env --skip-sig --file $envfile ORDER A_OK A_TRY B_OK B_TRY

set SLOT=
for s in $ORDER; do
  if [ "$s" = A ]; then ok=$A_OK; try=$A_TRY; fi
  if [ "$s" = B ]; then ok=$B_OK; try=$B_TRY; fi
  if [ "$ok" = 1 -a "$try" = 0 ]; then SLOT=$s; break; fi
done

if [ "$SLOT" = A ]; then set A_TRY=1; set root=($disk,gpt2); fi
if [ "$SLOT" = B ]; then set B_TRY=1; set root=($disk,gpt3); fi
if [ -n "$SLOT" ]; then
  save_env --file $envfile A_TRY B_TRY
  echo "ab: ORDER=$ORDER A=$A_OK/$A_TRY B=$B_OK/$B_TRY -> slot $SLOT"
  export SLOT
  source /slot.cfg
fi

echo "No bootable slot, rebooting"
sleep 5
reboot
```

On le réunit avec une clé publique GPG dans une seule image de GRUB, qu'on signe avec la clé db. `grub-mkstandalone` place la
configuration et les modules dans un memdisk à l'intérieur de l'image. Ce memdisk a été signé avec l'image, et GRUB ne le vérifie
donc pas séparément.

```bash
gpg --batch --passphrase '' --quick-gen-key "Example Robotics boot" rsa2048 sign never
gpg --export "Example Robotics boot" > boot.pub

grub-mkstandalone -O x86_64-efi -o grub.unsigned.efi \
  --pubkey=boot.pub --disable-shim-lock --sbat sbat.csv \
  --modules "part_gpt fat ext2 pgp gcry_sha256 gcry_sha512 gcry_rsa" \
  --install-modules "part_gpt fat ext2 normal test echo sleep reboot regexp search \
    search_label loadenv linux gzio pgp gcry_sha256 gcry_sha512 gcry_rsa configfile" \
  --locales= --themes= --fonts= boot/grub/grub.cfg=embedded.cfg

sbsign --key db.key --cert db.crt --output BOOTX64.EFI grub.unsigned.efi
```

Avec une clé ajoutée par `--pubkey`, GRUB est dans l'état `check_signatures=enforce` avant même de lire une configuration, et il
demande ensuite un `.sig` pour chaque fichier qu'il ouvre. N'indiquer que les modules nécessaires dans `--install-modules` réduit la
taille de l'image, mais surtout, cela garde le code inutilisé hors du chemin de démarrage.

## Signer un slot

Chaque slot contient trois fichiers, et chacun reçoit une signature détachée.

```bash
cat > boot_A/slot.cfg <<'EOT'
if linux /vmlinuz console=ttyS0 panic=5 ro rauc.slot=$SLOT; then
  if initrd /initrd.img; then
    boot
  fi
fi
EOT
sbsign --key db.key --cert db.crt --output boot_A/vmlinuz vmlinuz
for f in vmlinuz initrd.img slot.cfg; do
    gpg --batch --yes --detach-sign boot_A/$f
done
```

Le noyau est signé deux fois. GRUB vérifie le `.sig` quand il lit le fichier, et la signature db contenue dans le fichier est
vérifiée quand GRUB confie le noyau au micrologiciel pour le lancer. S'il en manque une, il ne démarre pas.

Le démarrage donne ceci :

```text
BdsDxe: starting Boot0001 "UEFI Misc Device" from PciRoot(0x0)/Pci(0x2,0x0)
ab: ORDER=A B A=1/1 B=1/0 -> slot A
EFI stub: UEFI Secure Boot is enabled.
```

## Les pièges

Voilà la version finale, et il y a plusieurs endroits où trébucher avant d'y arriver. Chacun paraît petit, mais si on le laisse tel
quel, les signatures ne servent plus à rien.

### Toujours donner les noms de variables à `load_env`

`--skip-sig` permet à GRUB de lire grubenv sans signature, et on en a donc besoin. Le problème est d'oublier les noms de variables :
toutes les variables de grubenv deviennent alors des variables de GRUB. N'importe qui peut modifier grubenv, et une seule ligne
`check_signatures=no` y désactive la vérification des signatures.

En essayant sans les noms, un `slot.cfg` dont la signature est fausse est exécuté au lieu d'être refusé. Dans cet essai, le lockdown
de GRUB, activé automatiquement quand Secure Boot est actif, a tout de même bloqué une dernière fois au chargement du noyau.

```text
error: verification requested but nobody cares: /vmlinuz.
```

À ce stade, les commandes GRUB de l'attaquant s'exécutent déjà : ne comptez donc pas sur cette seconde ligne de défense et indiquez
les noms. Avec les noms, démarrer avec le même grubenv n'a aucun effet.

### Un script GRUB passe à la ligne suivante après un échec

Si l'on écrit simplement `linux`, `initrd` et `boot` sur trois lignes, une mauvaise signature de l'initrd fait afficher une erreur à
GRUB, qui passe ensuite à `boot`. On obtient un noyau démarré sans son initrd. C'est pour cela que le `slot.cfg` ci-dessus est entouré
de `if`, et il s'arrête alors comme il faut.

```text
ab: ORDER=A B A=1/1 B=1/0 -> slot A
error: bad signature.
No bootable slot, rebooting
```

### Sans `--disable-shim-lock`, le noyau ne se charge pas

Quand Secure Boot est actif, GRUB essaie par défaut de demander à shim de vérifier le noyau. Comme nous utilisons nos propres clés et
que nous avons retiré shim, il n'y a personne à qui demander, et l'on obtient cette erreur.

```text
error: shim_lock protocol not found.
```

Cette option indique que l'image est prévue pour fonctionner sans shim. Si l'on retire aussi `--pubkey`, il ne reste personne pour
vérifier quoi que ce soit, et GRUB refuse alors de charger le noyau. C'est le message `nobody cares` vu plus haut.

### `search --file` demande aussi une signature

Si l'on cherche l'ESP avec `search --file /EFI/BOOT/grubenv`, GRUB ouvre vraiment le fichier et échoue parce qu'il n'y a pas de `.sig`.
Il suffit d'utiliser `--label`, qui n'ouvre aucun fichier. Tout le monde peut copier un label, mais même si GRUB arrive sur un faux
disque, les fichiers qui s'y trouvent doivent toujours passer la vérification des signatures.

### Ne pas tomber dans un shell

Toute personne qui a accès au shell de GRUB peut taper `set check_signatures=no`. Une fois la configuration exécutée jusqu'au bout,
GRUB passe à un menu ou à un shell. La dernière ligne est donc un `reboot`, et `superusers` est défini en plus. S'il désigne un
utilisateur sans mot de passe, personne ne peut se connecter. En retirant volontairement le `reboot`, on voit la différence.

| Configuration | Quand il n'y a aucun slot à démarrer |
|---|---|
| Sans `superusers` | Le shell `grub>` s'ouvre directement |
| `superusers=nobody` | S'arrête à `Enter username:` |

## L'attaquer

En changeant une seule chose à la fois sur le disque terminé, on obtient ceci.

| Ce qui a changé | Résultat |
|---|---|
| `init=/bin/sh` ajouté à `slot.cfg` | Pas exécuté, redémarrage |
| Un octet ajouté à la fin de `initrd.img` | `bad signature` |
| Un noyau avec une signature GPG valide mais sans signature db | `cannot load image` |
| `check_signatures=no` ajouté à `grubenv` | Ignoré |

Comme `A_TRY=1` est enregistré avant chaque essai, un slot A refusé de cette façon fait passer le démarrage suivant sur B. Le
mécanisme qui bloque les attaques et celui qui rattrape les mises à jour ratées empruntent finalement le même chemin.

## L'autre voie : une UKI

On peut aussi laisser GRUB choisir seulement le slot, et confier le reste à une UKI comme celle de la partie 2. On ajoute le module
`chain` et `slot.cfg` devient :

```bash
if chainloader /uki.efi; then boot; fi
```

Ici, c'est la db du micrologiciel qui vérifie l'UKI, et une UKI sans signature db est refusée avec `cannot load image`. Le grand
avantage est qu'il n'y a qu'une seule unité : on ne peut pas perdre seulement l'initrd par erreur. En contrepartie, la ligne de
commande est fixée à la signature, et pour utiliser la même image dans A et dans B, l'initramfs doit trouver son slot autrement. Si
vous partez de zéro sans avoir à vous intégrer à RAUC, c'est le choix le plus simple.

:::note Mettre à jour GRUB lui-même
Dans cette organisation, le GRUB de l'ESP n'appartient à aucun slot. Gardez-le petit pour qu'il n'ait presque jamais besoin d'une mise
à jour. La partie 6 décrit l'ordre à suivre quand il le faut.
:::

À ce stade, tout est relié par des signatures, de la mise sous tension jusqu'au noyau, à l'initrd et à la ligne de commande. Mais
personne ne vérifie encore le système de fichiers racine, où se trouvent nos propres programmes. Dans la
[partie 4](/fr/posts/security/secure-boot/secure-boot-4-dm-verity/), on ajoute un hash à la ligne de commande ci-dessus pour relier
toute la racine à cette chaîne.

## Références

- [Manuel de GRUB : Using digital signatures](https://www.gnu.org/software/grub/manual/grub/html_node/Using-digital-signatures.html)
- [Manuel de GRUB : UEFI secure boot and shim](https://www.gnu.org/software/grub/manual/grub/html_node/UEFI-secure-boot-and-shim.html)
- [Manuel de GRUB : Lockdown](https://www.gnu.org/software/grub/manual/html_node/Lockdown.html)
- [Documentation de RAUC : Integration](https://rauc.readthedocs.io/en/latest/integration.html)
- [UAPI Group : Unified Kernel Images](https://uapi-group.org/specifications/specs/unified_kernel_image/)
