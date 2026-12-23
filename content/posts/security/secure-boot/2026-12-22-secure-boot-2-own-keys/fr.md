+++
title = "Secure Boot 2 : créer et enregistrer ses propres PK, KEK et db"
description = "Créer et enregistrer ses propres clés Secure Boot dans QEMU et OVMF : les formats de fichiers, l'ordre d'enregistrement, le passage du Setup Mode au User Mode, le démarrage d'images signées et non signées, puis la mise à jour de db et la révocation par dbx, avec les sorties réelles."
tags = ["security", "linux", "secure-boot", "uefi", "qemu"]
date = 2026-12-22T20:00:00
+++

La [partie 1](/fr/posts/security/secure-boot/secure-boot-1-chain/) expliquait que la configuration par défaut d'une
distribution fait confiance à tout ce que Microsoft et la distribution ont signé. Une machine qui ne doit exécuter qu'une
seule image ne devrait avoir que votre clé dans db. Dans cet article, on crée ces clés, on les enregistre, et on vérifie que
tout le reste est vraiment refusé.

Je vous recommande de commencer dans QEMU, car enregistrer une mauvaise clé sur une vraie carte peut vous mettre dans une
situation très délicate. Avec OVMF, le micrologiciel UEFI de QEMU, la NVRAM est un simple fichier : en cas de problème, il
suffit de le recopier.

## Préparation

Tout est fait sur Ubuntu 24.04, et voici les paquets nécessaires.

```sh
sudo apt install ovmf qemu-system-x86 openssl efitools sbsigntool uuid-runtime \
    systemd-ukify systemd-boot-efi busybox-static cpio mtools python3-virt-firmware
sudo install -m 644 /boot/vmlinuz-$(uname -r) vmlinuz
```

OVMF sépare le code et les variables dans des fichiers différents.

| Fichier | Contenu |
|---|---|
| `OVMF_CODE_4M.secboot.fd` | Le code du micrologiciel avec Secure Boot. Utilisé en lecture seule |
| `OVMF_VARS_4M.fd` | Une NVRAM vide. Pas de PK, donc Setup Mode |
| `OVMF_VARS_4M.ms.fd` | Une NVRAM avec les clés de Microsoft. Proche d'un PC ordinaire |

## Créer les clés

On crée trois paires de clés et on les convertit dans le format que lit le micrologiciel.

```sh
GUID=$(uuidgen)
for n in PK KEK db; do
    openssl req -new -x509 -newkey rsa:2048 -nodes -sha256 -days 3650 \
        -subj "/CN=Example Robotics $n/" -keyout $n.key -out $n.crt
    cert-to-efi-sig-list -g $GUID $n.crt $n.esl
done
sign-efi-sig-list -g $GUID -k PK.key  -c PK.crt  PK  PK.esl  PK.auth
sign-efi-sig-list -g $GUID -k PK.key  -c PK.crt  KEK KEK.esl KEK.auth
sign-efi-sig-list -g $GUID -k KEK.key -c KEK.crt db  db.esl  db.auth
```

Les extensions prêtent à confusion au début. Chaque fichier a son rôle :

| Fichier | Ce que c'est |
|---|---|
| `.key` | La clé privée. Elle ne va jamais sur la machine |
| `.crt` | Le certificat, utilisé pour signer les images et vérifier les signatures |
| `.esl` | EFI Signature List : le certificat dans le format d'une variable UEFI |
| `.auth` | Une ESL avec une signature qui dit « change cette variable ainsi ». Seul format accepté en User Mode |

L'option `-k` de `sign-efi-sig-list` montre la structure des droits de la partie 1 : la PK est signée par elle-même, la KEK
par la PK, et db par la KEK. Le GUID est une étiquette qui indique qui a ajouté l'entrée, on peut donc générer n'importe quelle
nouvelle valeur. Il devient utile plus tard, quand on veut retrouver et supprimer seulement ses propres entrées.

Vous voudrez peut-être RSA 4096 ou ECDSA, mais ce qui est pris en charge varie d'un micrologiciel à l'autre. RSA 2048 avec
SHA-256 est la combinaison qui fonctionne partout ; pour autre chose, vérifiez d'abord sur la vraie carte.

## Une image de test

GRUB viendra dans la partie 3. Ici, on veut seulement voir si les signatures fonctionnent, et on utilise donc une UKI (Unified
Kernel Image), qui réunit le noyau, l'initrd et la ligne de commande dans un seul exécutable EFI. Un initramfs qui affiche
l'état de Secure Boot puis éteint la machine suffit.

```sh
mkdir -p root/bin root/proc root/sys root/dev
cp /bin/busybox root/bin/
cat > root/init <<'EOT'
#!/bin/busybox sh
/bin/busybox mount -t proc proc /proc
/bin/busybox dmesg | /bin/busybox grep -i 'secure boot'
/bin/busybox poweroff -f
EOT
chmod +x root/init
(cd root && find . | cpio -o -H newc | gzip) > initrd.gz

ukify build --linux=vmlinuz --initrd=initrd.gz \
    --cmdline="console=ttyS0 loglevel=1" --output=test.efi
sbsign --key db.key --cert db.crt --output test.signed.efi test.efi
sbverify --cert db.crt test.signed.efi        # Signature verification OK
```

Seule la clé db signe des images. PK et KEK ne servent qu'à modifier des variables et ne signent donc jamais d'image. On place
maintenant la version signée et la version non signée chacune dans une image d'ESP. Avec mtools, il n'y a besoin ni de root ni
de montage.

```sh
esp() {
    truncate -s 64M $1
    mformat -i $1 -F ::
    mmd -i $1 ::/EFI ::/EFI/BOOT
    mcopy -i $1 $2 ::/EFI/BOOT/BOOTX64.EFI
}
esp unsigned.img test.efi
esp signed.img test.signed.efi
```

## Enregistrer : directement dans le fichier

Avec OVMF, le plus rapide est d'écrire les clés directement dans le fichier de variables.

```sh
virt-fw-vars -i /usr/share/OVMF/OVMF_VARS_4M.fd -o vars.fd \
    --set-pk $GUID PK.crt --add-kek $GUID KEK.crt --add-db $GUID db.crt --sb
```

On peut maintenant démarrer.

```sh
boot() {
    qemu-system-x86_64 -machine q35,smm=on -cpu max -m 1024 -nographic -net none -no-reboot \
        -global driver=cfi.pflash01,property=secure,value=on \
        -drive if=pflash,format=raw,unit=0,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.secboot.fd \
        -drive if=pflash,format=raw,unit=1,file=vars.fd \
        -drive if=virtio,format=raw,file=$1
}
boot signed.img
boot unsigned.img        # Ctrl-A X pour quitter
```

`smm=on` et `secure=on` s'oublient facilement. Ils font en sorte que seul le code SMM du micrologiciel puisse écrire dans la
zone des variables. Sans eux, le système invité peut modifier directement la flash de la NVRAM, et enregistrer des clés n'a plus
de sens. L'image signée donne :

```text
BdsDxe: starting Boot0001 "UEFI Non-Block Boot Device" from PciRoot(0x0)/Pci(0x2,0x0)
EFI stub: UEFI Secure Boot is enabled.
[    0.000000] secureboot: Secure boot enabled
[    0.000000] Kernel is locked down from EFI Secure Boot mode; see man kernel_lockdown.7
```

Avec l'image non signée, le noyau ne démarre même pas.

```text
BdsDxe: failed to load Boot0001 "UEFI Non-Block Boot Device" from PciRoot(0x0)/Pci(0x2,0x0): Access Denied
BdsDxe: No bootable option or device was found.
```

## Enregistrer : depuis Linux

Une vraie machine n'a pas `virt-fw-vars`. L'étape d'usine qui installe les clés passe donc en général par efivarfs, depuis un
Linux démarré en Setup Mode. Avec une NVRAM vide, `efi-updatevar` donne ceci :

```console
SetupMode=1
SecureBoot=0
# efi-updatevar -f /keys/db.auth db
# efi-updatevar -f /keys/KEK.auth KEK
# efi-updatevar -f /keys/PK.auth PK
SetupMode=0
SecureBoot=0
```

L'ordre est important. Le Setup Mode se termine dès que la PK est écrite : db et KEK passent donc en premier, et PK en dernier.
Dans l'autre sens, chaque écriture suivante exige une signature correcte, et s'il y avait une erreur dans les fichiers `.auth`
préparés, il faut effacer les clés dans la configuration du micrologiciel et recommencer. Le `SecureBoot=0` de la dernière ligne
est normal lui aussi : cette valeur indique si le démarrage en cours a été vérifié, et ne passe donc à 1 qu'après un
redémarrage.

:::tip Si vous utilisez efitools dans un initramfs
En interne, `efi-updatevar` lance `mount -l` à travers un shell et crée des fichiers temporaires dans `/tmp`. Le `mount` de
BusyBox n'a pas d'option `-l` : il affiche seulement son aide et échoue. Il faut donc inclure le vrai `mount`, un `/bin/sh` et un
répertoire `/tmp`.
:::

## Ce qui est refusé

Une fois vos propres clés enregistrées, voici ce que donnent différents démarrages.

| Ce qu'on démarre | Résultat |
|---|---|
| Une image signée avec la clé db | Démarre |
| La même image, non signée | `Access Denied` |
| Une image dont un caractère de la ligne de commande a changé après la signature | `Access Denied` |
| Le shim d'Ubuntu, signé par Microsoft | `Access Denied` |
| Une image signée avec une autre clé, non enregistrée | `Access Denied` |

La troisième ligne est refusée parce que la ligne de commande se trouve dans l'UKI et a été signée avec le reste. Dans la
configuration de distribution de la partie 1, le même changement fait dans `grub.cfg` serait passé. La quatrième ligne signifie
que l'« installateur Ubuntu normal sur clé USB », le problème laissé ouvert dans la partie 1, ne démarre plus.

## Changer de clés en User Mode

Les clés doivent pouvoir changer même après la livraison de la machine. En essayant plusieurs choses en root sur un système
enregistré, on obtient ceci.

```console
# efi-updatevar -a -f db2-append.auth db
Failed to update db: Operation not permitted
# lsattr db-d719b2cb-3d3a-4596-a3bc-dad00e67656f
----i----------------- db-d719b2cb-3d3a-4596-a3bc-dad00e67656f
```

La mise à jour échoue alors qu'elle est correctement signée, mais c'est le noyau qui l'a bloquée, et non le micrologiciel. Pour
éviter qu'un `rm -rf` efface la NVRAM et rende la machine inutilisable, efivarfs place l'attribut immuable (immutable) sur les
fichiers des variables. Une fois cet attribut retiré dans `/sys/firmware/efi/efivars`, on voit enfin ce que décide le
micrologiciel.

```console
# chattr -i db-* PK-*
# efi-updatevar -a -e -f db2.esl db              # ESL non signée
Can't update variable in User Mode without a key
# efi-updatevar -f someone-else.auth PK          # PK signée avec la clé de quelqu'un d'autre
Cannot write to PK, wrong filesystem permissions
# efi-updatevar -a -f db2-append.auth db         # ajout signé par la KEK
#
```

La deuxième erreur prête à confusion, car elle ressemble à un problème de droits sur un fichier. C'est en fait la façon dont
l'outil rapporte que le micrologiciel a vérifié la signature et l'a refusée. Si l'on regarde la NVRAM ensuite, la PK d'origine
est toujours là. L'essentiel est que même root ne peut pas modifier la liste d'autorisation sans la clé privée d'une KEK.

Une mise à jour qui ajoute une entrée se crée avec `-a`. Attention : sans `-a`, on crée une mise à jour qui remplace toute la db.

```sh
sign-efi-sig-list -a -g $GUID -k KEK.key -c KEK.crt db db2.esl db2-append.auth
```

Pour remplacer une clé, on ajoute d'abord la nouvelle, on attend que toutes les machines utilisent une image signée avec elle, et
on retire seulement ensuite l'ancienne. Cela est lié aux mises à jour A/B, et je compte donc en parler séparément dans la
partie 6.

## Révoquer avec dbx

Pour rendre inutilisable une image déjà signée, on place son hash dans dbx.

```sh
hash-to-efi-sig-list test.signed.efi revoke.esl
sign-efi-sig-list -a -g $GUID -k KEK.key -c KEK.crt dbx revoke.esl revoke.auth
```

Une fois la mise à jour appliquée et la machine redémarrée, l'image signée qui démarrait très bien juste avant est refusée avec
`Access Denied`. Il y a encore une chose à remarquer : signer à nouveau la même image avec la deuxième clé qu'on vient d'ajouter
à db ne change rien, elle est toujours refusée. Une image au contenu différent, signée avec cette deuxième clé, démarre bien, et
la clé n'est donc pas en cause.

La raison est le hash Authenticode de la partie 1. Les signatures sont exclues du calcul : l'image non signée, celle signée avec
la première clé et celle signée avec la deuxième ont donc toutes le même hash. Révoquer par hash bloque « ce contenu » et non
« cette signature », ce qui est exactement ce qu'on veut pour un noyau vulnérable. En revanche, si une clé a fuité, ajouter les
hashs un par un n'en finit pas, et il faut placer le certificat lui-même dans dbx ou le retirer de db.

## Passer à une vraie carte

Même quand tout fonctionne dans QEMU, le vrai matériel demande quelques précautions de plus.

- Mot de passe du micrologiciel : toute personne qui peut entrer dans la configuration du micrologiciel peut désactiver Secure
  Boot ou effacer les clés. Sans mot de passe, un clavier suffit pour annuler tout ce qui précède.
- Option ROM : les pilotes intégrés aux cartes graphiques et réseau sont aussi vérifiés par Secure Boot, et la plupart sont
  signés avec la clé de Microsoft. Si vous retirez cette clé de db, l'écran peut rester noir ou une carte ne pas fonctionner.
  Vérifiez donc d'abord quels périphériques utilisent une Option ROM. On peut aussi ajouter à db, par hash, seulement celles dont
  on a besoin.
- Sauvegarde des clés d'origine : avant l'enregistrement, sauvegardez les quatre variables, par exemple avec
  `efi-readvar -v db -o db.old.esl`. Il est aussi utile de vérifier si le micrologiciel propose un menu pour restaurer les clés
  d'usine.
- Conservation des clés privées : les fichiers `.key` créés plus haut servent aux tests et n'ont pas de phrase secrète. La PK et
  la KEK d'un produit servent rarement et sont en général gardées hors ligne ; la clé db, utilisée souvent, va dans un HSM ou
  derrière un service de signature dédié.

À ce stade, le micrologiciel n'exécute que ce que nous avons signé. Mais l'UKI utilisée pour les tests ne sait pas choisir un
slot, et les mises à jour A/B demandent un chargeur de démarrage qui lit un état et décide, comme
[GRUB](/fr/posts/unix/boot/grub-ab/). Le problème est que GRUB lit sa configuration dans un fichier, et que ce fichier se trouve
sur l'ESP non signée. La partie 3 construira un GRUB signé qui contient sa propre configuration, et fera vérifier le noyau par
GRUB.

## Références

- [Spécification UEFI : Secure Boot and Driver Signing](https://uefi.org/specs/UEFI/2.9_A/32_Secure_Boot_and_Driver_Signing.html)
- [Documentation du noyau Linux : efivarfs](https://docs.kernel.org/filesystems/efivarfs.html)
