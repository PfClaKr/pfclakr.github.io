+++
title = "Secure Boot 5 : verrouiller la partition de données avec le TPM"
description = "Confier au TPM une clé de chiffrement de disque sur une machine où personne ne peut taper de mot de passe : ce que mesurent les PCR, quels changements ouvrent ou verrouillent une clé scellée sur le PCR 7, vérifiés avec QEMU et swtpm, et les questions à régler avant de l'adopter."
tags = ["security", "linux", "secure-boot", "tpm", "luks"]
date = 2026-12-22T23:00:00
+++

La chaîne construite jusqu'à la [partie 4](/fr/posts/security/secure-boot/secure-boot-4-dm-verity/) fait que la machine n'exécute que notre logiciel.
Elle ne peut rien contre une personne qui sort le disque et le branche sur un autre ordinateur. La racine ne contient aucun secret et peut donc être lue
sans risque, mais la partition de données contient par exemple des mots de passe Wi-Fi, des clés privées de certificats ou des journaux du site du client,
et cette personne peut non seulement les lire, mais aussi les modifier.

LUKS s'occupe du chiffrement. Le problème est la clé. Personne ne peut la taper à chaque fois, elle doit donc se trouver quelque part dans la machine, et si
elle est sur le disque, elle est volée avec le disque. L'endroit à qui la confier est le TPM.

Tous les résultats de cet article viennent de QEMU et d'un TPM logiciel (swtpm).

## Les PCR : ce qui s'est exécuté jusqu'ici

Un TPM possède des registres appelés PCR (Platform Configuration Register). On ne peut pas y écrire une valeur. On peut seulement dire « ajoute ceci à la
valeur actuelle et recalcule le hash », et l'on n'obtient donc la même valeur que si tout ce qui s'est passé depuis la mise sous tension se reproduit dans le
même ordre. Pendant le démarrage, chaque étape enregistre le hash de la suivante dans un PCR avant de l'exécuter.

| PCR | Ce qui est enregistré |
|---|---|
| 0, 2 | Code du micrologiciel, Option ROM |
| 4 | Exécutables EFI comme le chargeur de démarrage |
| 7 | L'état de Secure Boot : PK, KEK, db, dbx, et le certificat qui a autorisé l'image |
| 8 | Commandes exécutées par GRUB et ligne de commande du noyau |
| 9 | Fichiers lus par GRUB, initrd |

Ce n'est pas le même travail que Secure Boot. Secure Boot empêche l'exécution quand une signature est fausse ; le TPM n'empêche rien et se contente
d'enregistrer. En échange, on peut lui confier un secret avec la condition « ne le rends que si les PCR ont ces valeurs », ce qu'on appelle le scellement. Pour
que le GRUB de la partie 3 enregistre les PCR 8 et 9, il faut ajouter `tpm` aux `--modules` de `grub-mkstandalone`.

## Sceller

`systemd-cryptenroll`, fourni avec systemd, fait cela en une ligne. La commande ajoute à un volume LUKS2 un emplacement de clé supplémentaire, ouvert par le
TPM.

```console
# systemd-cryptenroll --tpm2-device=auto --tpm2-pcrs=7 /dev/vdb
New TPM2 token enrolled as key slot 1.
# systemd-cryptenroll /dev/vdb
SLOT TYPE
   0 password
   1 tpm2
# cryptsetup open --token-only /dev/vdb data
#
```

Une clé générée au hasard est chiffrée par une clé interne au TPM et stockée dans l'en-tête LUKS. Pour ouvrir le volume, le TPM vérifie les PCR, puis la
déchiffre. Le mot de passe d'origine est toujours là, dans l'emplacement 0.

:::tip Dans un initramfs
Les bibliothèques du TPM (`libtss2-esys`, `libtss2-rc`, `libtss2-mu`, `libtss2-tcti-device`) et
`cryptsetup/libcryptsetup-token-systemd-tpm2.so` sont chargées pendant l'exécution, et `ldd` ne les montre donc pas. S'il en manque une, l'ouverture peut
échouer sans aucun message ; `cryptsetup --debug` montre quel fichier était recherché.
:::

## À quels PCR se lier

On pourrait croire que se lier à plus de PCR est plus sûr, mais si une valeur change à chaque mise à jour normale, la machine ne peut plus ouvrir ses propres
données. En changeant une seule condition à la fois, on obtient ceci.

| Ce qui a changé | PCR 4 | PCR 7 | Scellé sur PCR 7 | Scellé sur PCR 4+7 |
|---|---|---|---|---|
| Rien | Identique | Identique | S'ouvre | S'ouvre |
| Nouvelle version de GRUB (signée avec la même clé) | Change | Identique | S'ouvre | Verrouillé |
| Une clé ajoutée à db | Identique | Change | Verrouillé | Verrouillé |
| Le même GRUB signé avec une autre clé de db | Identique | Change | Verrouillé | Verrouillé |
| Secure Boot désactivé | Identique | Change | Verrouillé | Verrouillé |
| Disque déplacé dans une machine avec un autre TPM | Identique | Identique | Verrouillé | Verrouillé |

(Dans la colonne 4+7, les quatre dernières lignes découlent des résultats du PCR 7 ; tout le reste vient de vrais démarrages.) Quand c'est verrouillé, on obtient
ce message.

```text
Failed to unseal secret using TPM2: Operation not permitted
```

Les PCR 8 et 9 changent encore plus souvent. La ligne de commande contient le nom du slot et le hash racine : les valeurs diffèrent donc après une mise à jour,
mais aussi en passant simplement de A à B.

Pour ce genre de machine, le PCR 7 est donc le choix réaliste, et c'est aussi la valeur par défaut de systemd-cryptenroll. La condition signifie « Secure Boot est
actif, les clés enregistrées n'ont pas changé, et ce qui a démarré était signé avec cette clé ». Tant qu'on signe avec la même clé, le volume continue donc de
s'ouvrir après les mises à jour de GRUB ou du noyau.

## Là où ses propres clés prennent tout leur sens

Vous avez peut-être entendu dire que se lier seulement au PCR 7 est faible. Dans la configuration par défaut d'une distribution, c'est vrai. Avec la clé de
Microsoft dans db et un shim qui fait confiance à tout ce que la distribution a signé, démarrer l'installateur de la même distribution depuis une clé USB peut
donner le même PCR 7. Le TPM pourrait alors aussi rendre la clé à la clé USB d'un attaquant.

Avec ses propres clés, la situation change. Seul ce que nous avons signé peut démarrer, c'est-à-dire le GRUB de la partie 3, et ce GRUB ne lance qu'un noyau et un
initrd signés, et la racine de la partie 4. Au final, un PCR 7 correct signifie que c'est notre logiciel qui tourne. C'est aussi pourquoi il est naturel d'ajouter le
TPM une fois les quatre premières parties en place. En commençant par le TPM, on obtient une serrure qui s'ouvre pour tout le monde.

Pour la même raison, les anciennes versions que nous avons signées remplissent aussi la condition. Remettre un ancien GRUB ou un ancien noyau vulnérable ne change pas
le PCR 7. Ce qui bloque cela n'est pas le TPM, mais dbx et le changement de clés, traités dans la partie 6.

## Ce que le TPM ne peut pas empêcher

- Un système en marche : une fois le démarrage terminé, la partition de données est ouverte. Un attaquant entré par un service vulnérable peut simplement la lire.
- L'écoute du bus : si le TPM est une puce séparée sur la carte mère, on peut observer les signaux entre elle et le processeur. Une démonstration bien connue extrait
  une clé BitLocker en moins d'une minute avec une carte à quelques dollars. Il faut vérifier si la session utilisée chiffre les échanges, ou s'il vaut mieux un TPM
  intégré au processeur (fTPM). Ajouter un code PIN est une autre solution, mais elle ne convient pas à une machine qui doit démarrer seule.
- La panne : le TPM est lié à la carte mère, et remplacer la carte fait donc perdre la clé avec elle.

## Une clé de récupération dès le début

À cause de ce dernier point, un moyen de récupération n'est pas facultatif. Un événement qui change le PCR 7 arrivera un jour, que ce soit un remplacement de carte mère,
une réinitialisation du micrologiciel ou un changement imprévu de db, et s'il n'y a alors qu'un seul moyen d'ouvrir les données, elles sont perdues.

```sh
systemd-cryptenroll --recovery-key /dev/disk/by-partlabel/data
```

Conservez la clé de récupération affichée dans un endroit sûr de l'entreprise, avec le numéro de série de la machine, et n'utilisez pas la même valeur partout. Ensuite,
supprimez l'emplacement du mot de passe initial avec `--wipe-slot=password`. Si un mot de passe commun utilisé à l'usine reste dans l'emplacement 0, le TPM n'est plus
qu'un décor.

On peut aussi voir les choses dans l'autre sens. Si la partition de données ne contient que des réglages et des journaux qu'on peut recréer à tout moment, l'effacer et
repartir de zéro peut être plus simple et plus sûr que de la récupérer.

## Ce qu'il faut décider avant de l'adopter

Voici les questions auxquelles il faut répondre avant de mettre cela dans une vraie machine.

| Question | Pourquoi |
|---|---|
| Le TPM de la carte est-il une puce séparée ou un fTPM ? | Cela change la réponse à l'écoute du bus et au remplacement de la carte mère |
| Les mises à jour du micrologiciel changent-elles le PCR 7 ? | Si le fabricant touche aux listes de clés, toutes les machines se verrouillent |
| Quand scelle-t-on la clé ? | Après avoir enregistré nos propres clés et redémarré. Avant, le PCR 7 a une autre valeur |
| Que fait la machine quand elle est verrouillée ? | Démarrer avec des fonctions minimales et sans données, ou s'arrêter et appeler un technicien |
| Qui sort la clé de récupération, et d'où ? | Elle doit être utilisable au moment où l'on en a besoin sur le terrain |
| Comment migrer les machines déjà livrées ? | Passer d'une partition en clair à une partition chiffrée demande sa propre procédure |

La troisième question est particulièrement facile à oublier. Comme on l'a vu dans la partie 2, `SecureBoot=0` est encore vrai pendant le démarrage où l'on enregistre les
clés. Si l'on scelle à ce moment-là, le volume ne s'ouvrira pas au démarrage suivant.

Cela commence à faire beaucoup de clés : PK, KEK, db, la clé GPG, la clé RAUC, et une clé de récupération différente par machine. Et comme le montre le tableau, le TPM se
verrouille dès qu'on change la clé db. Le dernier article, la [partie 6](/fr/posts/security/secure-boot/secure-boot-6-key-management/), explique où garder ces clés et dans
quel ordre les changer.

## Références

- [UAPI Group : Linux TPM PCR Registry](https://uapi-group.org/specifications/specs/linux_tpm_pcr_registry/)
- [Manuel de systemd-cryptenroll](https://www.freedesktop.org/software/systemd/man/systemd-cryptenroll.html)
- [Hackaday : Beating BitLocker in 43 seconds](https://hackaday.com/2024/02/06/beating-bitlocker-in-43-seconds)
- [Dell : réponse aux recherches sur l'écoute du bus du TPM](https://dell.com/support/kbdoc/en-ca/000222428/dell-response-to-tpm-interposer-bitlocker-research)
