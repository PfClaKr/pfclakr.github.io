+++
title = "Secure Boot 6 : conserver, remplacer et révoquer les clés"
description = "Dernière partie de la série : le rôle de chaque clé d'une chaîne Secure Boot et où la garder, signer sans sortir la clé privée d'un HSM, remplacer la clé db avec des doubles signatures et le piège qui attend dans dbx, et la place du scellement TPM et des mises à jour de l'ESP dans les mises à jour A/B."
tags = ["security", "linux", "secure-boot", "pki", "ota"]
date = 2026-12-22T23:30:00
+++

Avec la [partie 5](/fr/posts/security/secure-boot/secure-boot-5-tpm/), la chaîne va maintenant de la mise sous tension jusqu'à la partition de données. On la construit une fois, mais elle
doit tenir pendant les années que le produit passe sur le terrain. Entre-temps, les personnes qui utilisaient les clés partent, des certificats expirent, et une clé fuit peut-être. Ce dernier
article explique comment changer les clés à ce moment-là, sans rendre les machines inutilisables.

## Quelles clés existent

| Clé | Signe | Fréquence | Si elle est perdue | Si elle fuit |
|---|---|---|---|---|
| PK | Les changements de KEK | Presque jamais | La KEK ne peut être changée qu'avec un accès physique | L'attaquant peut remplacer toute la structure de clés |
| KEK | Les changements de db et dbx | Seulement pour remplacer ou révoquer | db ne peut plus être changée à distance | L'attaquant ajoute sa propre clé à db |
| db | GRUB, le noyau | À chaque version | Plus de nouveau chargeur ni de nouveau noyau | Le chargeur de l'attaquant s'exécute |
| GPG | `slot.cfg`, noyau, initrd | À chaque version | Il faut livrer un nouveau GRUB pour changer la clé | L'initrd de l'attaquant s'exécute |
| RAUC | Les bundles | À chaque version | Plus aucune mise à jour possible | Le bundle de l'attaquant est installé |

Ce qui les sépare, c'est la fréquence d'utilisation. PK et KEK servent peut-être une fois en plusieurs années, et leur place est donc hors ligne. Deux jetons USB dans deux coffres différents, c'est à
la portée même d'une petite entreprise. En contrepartie, écrivez la procédure pour les sortir et les utiliser, et je vous recommande de la répéter environ une fois par an. Si personne ne connaît le code
le jour où l'on en a besoin, avoir la clé ne sert à rien.

Les clés db, GPG et RAUC servent à chaque version, et la CI doit donc pouvoir les atteindre. Mais si on les stocke sous forme de fichiers dans des variables de CI, toutes les personnes qui ont accès au
runner possèdent les clés.

## Laisser la clé en place et n'envoyer que le hash

Avec un HSM ou un serveur de signature, on peut signer sans sortir la clé. Dans une signature PE, ce qui est vraiment signé n'est pas le fichier, mais un petit bloc qui contient son hash : c'est tout ce
que le serveur de build doit envoyer. `pesign` sépare l'opération en deux étapes. On peut s'entraîner avec SoftHSM à la place d'un vrai HSM.

```sh
softhsm2-util --init-token --free --label signing
pkcs11-tool --module $MODULE --login --keypairgen --key-type rsa:2048 --label db-2026 --id 01

mkdir nss && certutil -N -d nss --empty-password      # hsm.crt : certificat de cette clé
certutil -A -d nss -n db-2026 -t ,, -i hsm.crt

pesign -n nss -c db-2026 -i grub.unsigned.efi -E attrs.bin
pkcs11-tool --module $MODULE --login --id 01 --sign -m SHA256-RSA-PKCS \
    --input-file attrs.bin --output-file sig.bin
pesign -n nss -c db-2026 -i grub.unsigned.efi -o BOOTX64.EFI -I attrs.bin -R sig.bin
sbverify --cert hsm.crt BOOTX64.EFI                   # Signature verification OK
```

Pour un GRUB d'environ 1 Mo, seuls les 125 octets de `attrs.bin` sont allés au HSM, et le GRUB signé ainsi démarre bien sur un micrologiciel dont la db ne contient que hsm.crt. `sbsign` a aussi une
option `--engine pkcs11`, mais avec les paquets d'Ubuntu 24.04 et SoftHSM, il s'arrêtait sur une erreur de segmentation, et je n'ai donc pas pu l'utiliser.

Bien sûr, un hash seul ne dit pas à quoi il correspond. Le serveur de signature doit donc regarder qui fait la demande : n'accepter que les tâches de publication d'une branche protégée, et garder une trace
de chaque demande. Les principes de l'[article sur la chaîne de mise à jour](/fr/posts/security/robotics/robot-sec-10-update-chain/) à propos de la clé RAUC s'appliquent tels quels.

## Remplacer la clé db

Changer la clé db est difficile parce que les machines ne sont pas toutes dans le même état. Certaines ne connaissent que l'ancienne clé, d'autres connaissent déjà la nouvelle, et d'autres encore sont
éteintes depuis six mois. C'est là que la double signature aide. Un fichier PE peut porter plusieurs signatures, et il suffit donc de signer à nouveau un fichier déjà signé avec une autre clé.

```console
$ sbsign --key db2.key --cert db2.crt --output grub-dual.efi grub.efi
Image was already signed; adding additional signature
```

En démarrant les trois types d'image sur des machines dans chaque état, on obtient ceci.

| État de la machine | Signée avec l'ancienne clé | Signée avec la nouvelle clé | Signée avec les deux |
|---|---|---|---|
| Seulement l'ancienne clé dans db | Démarre | Refusée | Démarre |
| L'ancienne et la nouvelle clé dans db | Démarre | Démarre | Démarre |
| Seulement la nouvelle clé dans db | Refusée | Démarre | Démarre |
| Les deux dans db, l'ancien certificat dans dbx | Refusée | Démarre | Refusée |

Les trois premières lignes montrent qu'une image signée avec les deux clés démarre sur toutes les machines : c'est donc elle qu'il faut livrer pendant le remplacement. La dernière ligne est le piège.
L'image est refusée alors que sa nouvelle signature est valide et que la nouvelle clé est dans db. Dans OVMF, si une seule des signatures mène à un certificat de la liste d'interdiction, toute l'image est
refusée.

L'ordre est donc le suivant.

1. Créer la nouvelle clé et préparer une mise à jour d'ajout (`-a`) de db, signée avec la KEK.
2. Livrer un GRUB et un noyau signés avec les deux clés. Ils démarrent aussi sur les machines qui ne connaissent que l'ancienne.
3. Ajouter la nouvelle clé à db.
4. Une fois confirmé que toutes les machines ont terminé l'étape 3, livrer des images signées seulement avec la nouvelle clé. Ce n'est fini que quand les deux slots, A et B, ont changé.
5. Seulement ensuite, retirer l'ancienne clé de db ou la placer dans dbx.

Si l'on inverse les étapes 4 et 5, toutes les images à double signature restées sur l'ESP ou dans l'autre slot sont refusées. L'intérêt de l'A/B est de revenir à l'autre côté quand l'un échoue, mais si les
deux slots sont refusés en même temps, il n'y a plus rien vers quoi revenir.

La clé GPG est un peu plus simple. `grub-mkstandalone` accepte plusieurs fois `--pubkey` : on livre d'abord un GRUB qui contient l'ancienne et la nouvelle clé, puis, quand les deux slots ont été remplacés par
des versions signées avec la nouvelle, on livre un GRUB sans l'ancienne.

## Si vous utilisez le TPM

Comme on l'a vu dans la partie 5, ajouter une clé à db suffit à changer le PCR 7, et signer la même image avec une autre clé aussi. Avec l'ordre ci-dessus, la partition de données de chaque machine se
verrouille une fois à l'étape 3 et encore une fois à l'étape 4. Une mise à jour qui touche à db doit donc comporter une étape de nouveau scellement.

- Avant le changement, tant que le volume est encore ouvert, ajouter un emplacement de clé temporaire. La clé temporaire est gardée à un endroit réservé à ce redémarrage, et non sur le disque.
- Après le redémarrage, ouvrir avec la clé temporaire, sceller sur le nouveau PCR 7, puis supprimer l'ancien emplacement TPM et l'emplacement temporaire.
- En cas d'échec, ouvrir avec la clé de récupération.

Il est vrai que la protection est plus faible tant que la clé temporaire existe. systemd-cryptenroll permet aussi de se lier à une politique signée plutôt qu'aux valeurs des PCR elles-mêmes
(`--tpm2-public-key=`), et je vous recommande de l'étudier au moment d'adopter le TPM.

## L'ESP n'a pas de B

La partition de démarrage et la racine ont un A et un B, mais il n'y a qu'une seule ESP, où se trouve GRUB. Si le courant est coupé pendant l'écriture de ce fichier, aucun slot ne démarre. La première règle est
donc de toucher le moins possible au GRUB de l'ESP, et quand il faut vraiment le changer, de procéder ainsi.

```sh
cp BOOTX64.EFI /boot/efi/EFI/BOOT/BOOTX64.NEW
sync -f /boot/efi
sbverify --cert db.crt /boot/efi/EFI/BOOT/BOOTX64.NEW
mv /boot/efi/EFI/BOOT/BOOTX64.NEW /boot/efi/EFI/BOOT/BOOTX64.EFI
sync -f /boot/efi
```

Le nouveau fichier est entièrement écrit et vérifié avant d'être simplement renommé, ce qui rend la période dangereuse très courte. FAT n'a pas de journal, et le risque ne disparaît donc pas complètement. Pour
supprimer même celui-là, on peut avoir deux ESP et alterner entre des entrées de démarrage UEFI. La documentation de RAUC donne un exemple de cette organisation.

## Empêcher le retour aux anciennes versions

Tout ce que nous avons signé un jour reste valide. Même après la livraison d'un noyau corrigé, une personne qui a accès au disque peut remettre une ancienne partition de démarrage et une ancienne racine par
paire, et toutes les signatures passent. Comme indiqué dans la partie 1, nous avons retiré shim, et il n'y a donc pas non plus de SBAT. Voici les moyens disponibles.

| Méthode | Bloque | Coût |
|---|---|---|
| Refuser les versions inférieures dans RAUC | Les anciens bundles qui arrivent par la mise à jour | Presque nul |
| Ajouter à dbx les hashs des anciens noyaux et GRUB | Ces binaires | Une signature de la KEK, un changement du PCR 7 |
| Changer la clé GPG | Tous les anciens slots signés avec elle | Remplacer GRUB, et placer l'ancien GRUB dans dbx |
| Changer la clé db | Tout ce qui est signé avec elle | Toute la procédure ci-dessus |

Il n'est pas nécessaire de révoquer à chaque version. Il faut le faire seulement quand une vulnérabilité est exploitable au démarrage, c'est-à-dire quand la vérification peut être contournée dans GRUB, l'initrd ou
le noyau. Pour le reste, le contrôle de version de RAUC suffit.

## Un remplacement prévu n'est pas une fuite

L'ordre décrit jusqu'ici vaut quand on a du temps. Si une clé a fuité, les priorités changent.

| | Remplacement prévu | Fuite |
|---|---|---|
| But | Changer sans arrêter aucune machine | Rendre l'ancienne clé inutilisable au plus vite |
| Période de double signature | Jusqu'à ce que toutes les machines aient suivi | Aussi courte que possible |
| Machines injoignables | Attendre | Décider d'accepter le risque ou de se déplacer |
| L'ancienne clé | La retirer de db | Ajouter son certificat à dbx |

En cas de fuite, la première chose à faire n'est pas de bloquer l'ancienne clé, mais de s'assurer que la nouvelle est sur toutes les machines. C'est pourquoi il est judicieux de livrer dès le départ avec deux
clés dans db. L'une sert tous les jours, l'autre reste dans un coffre sans jamais servir. L'étape 3 est alors déjà faite quand un incident arrive, et comme db ne change pas, le TPM se verrouille une fois de moins.

## Ce qu'il faut faire à l'usine

Pour finir, voici toute la série sous la forme des étapes que suit une machine avant de quitter l'usine.

1. Mettre le micrologiciel à la version choisie et le passer en Setup Mode.
2. Écrire les partitions ESP, de démarrage et racine.
3. Enregistrer db, KEK et PK dans cet ordre, puis redémarrer. (Partie 2)
4. Vérifier que `SecureBoot=1` et `SetupMode=0`, et qu'une image non signée est refusée.
5. Définir le mot de passe du micrologiciel et désactiver le démarrage par USB.
6. Créer la partition de données, enregistrer et conserver une clé de récupération, sceller avec le TPM, et supprimer le mot de passe temporaire. (Partie 5)
7. Redémarrer encore une fois et vérifier que tout monte jusqu'au bout sans intervention.

Je vous recommande de ne jamais sauter la vérification du refus à l'étape 4. Tout fonctionne aussi bien quand Secure Boot est désactivé, et si l'on n'essaie pas volontairement quelque chose de faux, personne ne
sait s'il est actif.

## Pour conclure la série

En une phrase, les six parties donnent ceci : le micrologiciel vérifie GRUB, GRUB vérifie le noyau et la configuration, le hash de la configuration vérifie la racine, et le TPM n'ouvre les données que si tout cela
est correct. Aucun élément n'est difficile en soi. Le plus délicat est que, s'il manque un maillon, tous les autres perdent leur sens, comme cette ligne `load_env` sans noms de variables qui désactivait la
vérification des signatures.

Plutôt que de tout faire d'un coup, je vous recommande donc d'ajouter les éléments un par un en partant du début, et d'essayer à chaque fois de les casser volontairement. Tous les essais de cette série tournent
dans QEMU : vous pouvez donc tout casser autant que vous voulez, sans risquer de rendre une carte inutilisable.

## Références

- [Spécification UEFI : Secure Boot and Driver Signing](https://uefi.org/specs/UEFI/2.9_A/32_Secure_Boot_and_Driver_Signing.html)
- [UAPI Group : Linux TPM PCR Registry](https://uapi-group.org/specifications/specs/linux_tpm_pcr_registry/)
- [Documentation de RAUC : Integration](https://rauc.readthedocs.io/en/latest/integration.html)
- [Manuel de systemd-cryptenroll](https://www.freedesktop.org/software/systemd/man/systemd-cryptenroll.html)
