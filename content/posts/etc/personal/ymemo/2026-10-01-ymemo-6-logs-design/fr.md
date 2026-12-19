+++
title = "Ymemo 6 : des journaux qui survivent à une coupure, des photos dans le texte, et une passe de design"
description = "Ce qu'un plantage ou une coupure de courant laisse à la fin d'un journal en ajout seul, et comment Ymemo garde chaque enregistrement encore lisible ; des petits fichiers écrits d'un bloc ; un appel REST qui ne peut pas figer l'application ; des photos placées entre les lignes d'une note ; et une passe de design : Pretendard, une nouvelle icône, le mode sombre, l'export, le partage et des extraits de recherche."
tags = ["rust", "sync", "design"]
date = 2026-10-01T20:00:00
+++

Un journal en ajout seul est un format de fichier simple, et un format simple s'abîme facilement à un seul
endroit : la fin. Cette partie commence là, avec ce que laissent réellement plantages et coupures de courant, puis
passe à l'autre moitié de ces semaines : l'apparence et la sensation de Ymemo.

## Ce que laisse une coupure de courant

Chaque enregistrement d'un journal est une longueur suivie d'autant d'octets chiffrés
([partie 2](/fr/posts/etc/personal/ymemo/ymemo-2-vault-merge/)). Trois choses peuvent mal tourner, et chacune demande
une réponse différente.

Une fin déchirée. L'application est tuée pendant l'écriture d'un enregistrement, et le fichier s'arrête au milieu.
Sur le journal de cet appareil, le demi-enregistrement est coupé à la prochaine ouverture du coffre : il n'a jamais été
écrit, donc le retirer ne perd rien, et le prochain ajout repart sur une frontière propre. Sur le journal d'un autre
appareil, la même chose signifie en général que Syncthing est en train de livrer le fichier, et ce journal n'est pas
à nous : la lecture s'arrête au dernier enregistrement complet et reprend la suite plus tard.

Une suite de zéros. Une coupure peut laisser un fichier dont la taille a grandi mais dont les données n'ont jamais
été écrites, et le système de fichiers renvoie des zéros. Des zéros se lisent comme une longueur nulle, qui ressemble
à un enregistrement vide parfaitement délimité, et quand il échouait au déchiffrement il pouvait emporter toutes les
notes du journal. Un enregistrement plus court que le plus petit que puisse écrire `append` (un nonce et une étiquette
d'authentification autour d'un clair vide) n'est donc pas considéré comme un enregistrement.

Un enregistrement abîmé au milieu. Quand la structure d'un enregistrement semble saine mais qu'il ne se déchiffre
pas, le lecteur n'abandonne pas le journal. Il cherche le prochain endroit où un enregistrement commence vraiment et ne
fait confiance qu'à celui qui se déchiffre : l'étiquette d'authentification rend un faux départ pratiquement
impossible, et une longueur brouillée n'est jamais suivie aveuglément.

```text
[len][record] [len][record] [0000000000000] [len][record] [len][rec…
   s'ouvre       s'ouvre      ignoré :           s'ouvre     fin déchirée :
                               trop court                     coupée sur notre journal
```

Une distinction garde tout cela sûr. Si *aucun* enregistrement d'un journal ne se déchiffre, ce n'est pas un dommage ;
c'est une autre clé (le coffre divergent de la partie 2), et l'appelant doit l'apprendre comme une erreur plutôt que
voir un journal vide. Et quand le coffre vérifie à quelle clé appartient un journal, pour réparer un coffre divergent,
il utilise une lecture stricte où le moindre échec compte, pour qu'un journal qui s'ouvre à moitié avec la nouvelle clé
soit rechiffré au lieu de voir ses anciens enregistrements ignorés pour toujours.

## De petits fichiers, écrits d'un bloc

`vault.json`, les réglages et le fichier de session sont petits et réécrits sur place. Une écriture simple vide
d'abord le fichier puis écrit le nouveau contenu, donc un plantage entre les deux laisse un fichier vide ou à moitié
écrit que le démarrage suivant ne sait pas lire. Ces fichiers sont écrits dans un fichier temporaire à côté de la
cible puis renommés par-dessus : un plantage laisse l'ancien contenu ou le nouveau, jamais un entre-deux.

### Renommer suffit-il ?

Écrire dans un fichier temporaire puis le renommer résiste aux plantages, mais survivre à une coupure de courant demande aussi de
s'occuper de l'ordre dans lequel les choses atteignent réellement le disque. Le système d'exploitation regroupe les écritures dans son
cache et les vide plus tard : si le renommage atteint le disque en premier et que le courant tombe avant le contenu, un fichier vide
peut rester sous le nouveau nom. L'ordre habituel sur les systèmes POSIX est le suivant :

1. Écrire le fichier temporaire et faire un `fsync` dessus, pour que son contenu atteigne le disque en premier.
2. Le `rename` par-dessus le nom cible. Au sein d'un même système de fichiers, cette étape est atomique.
3. Faire un `fsync` du répertoire qui contient le fichier, pour que le renommage lui-même soit sur le disque.

ext4 repère parfois le motif du renommage par-dessus et vide les données en premier, mais ce comportement n'est pas garanti, et
d'autres systèmes de fichiers ne le font même pas. Windows n'a pas de notion de `fsync` sur un répertoire ; à la place, une API qui
remplace la cible avec un indicateur demandant d'écrire directement sur le disque joue le même rôle.

## Un démon qui ne répond plus

Certains appels à l'API REST de Syncthing tournent sur le fil de l'interface du bureau, comme l'application de la
liste des appareils retirés pendant une fusion. Le client HTTP n'a par défaut aucun délai d'expiration, donc un démon
qui cesse de répondre figerait toute l'application tant qu'il reste bloqué. Chaque appel a une limite de dix secondes :
large pour un démon en local, assez courte pour qu'un blocage soit un hoquet plutôt qu'un gel.

Les paniques vont aussi dans le journal de diagnostic, avec une précaution : la bibliothèque standard cite dans
certains messages la chaîne qu'elle traitait, qui pourrait être le texte d'une note ; les passages cités ne survivent
donc que s'ils ressemblent à du code, et tout ce qui n'est pas ASCII devient `?`.

## Des photos dans le texte

Une photo peut être posée sur une note, occuper une bande sous le texte, ou se tenir *dans* le texte, entre deux
paragraphes, en bougeant avec eux. L'obstacle, c'est qu'une note est une seule zone de texte, et qu'une zone de texte ne
peut pas avoir de trou. Elle peut avoir des lignes vides, en revanche, et celles-ci bougent avec le texte comme
n'importe quoi de tapé. Placer une photo dans le texte insère donc des lignes vides dans le corps, et la photo est
dessinée par-dessus, ancrée à la ligne qui la précède. Écrire un autre paragraphe au-dessus, et l'image reste après les
mêmes mots. L'espace appartient à l'utilisateur : supprimer les lignes vides, et la photo est de nouveau posée sur le
texte.

Une image glissée depuis un gestionnaire de fichiers sur une note en devient partie de la même façon.

## Une passe de design

Le reste de ces semaines est allé à l'apparence de l'application, sur les deux plateformes à la fois :

- Pretendard sur le bureau et le téléphone, pour que le coréen et le latin partagent une même police bien dessinée
  plutôt que le repli choisi par chaque système.
- Une nouvelle icône, deux notes autocollantes or et bleue, dessinée une fois à partir d'un seul jeu de
  coordonnées et utilisée par la zone de notification, les fenêtres, les installateurs et le lanceur.
- Le mode sombre, qui suit le système, les notes gardant la couleur de leur papier au lieu d'être inversées.
- L'or pour les actions principales, des interrupteurs pour les réglages oui/non, les boutons principaux à droite
  partout, et un premier écran qui accueille au lieu d'interroger.
- La liste montre un aperçu de chaque note et son heure, et la recherche montre le passage qui correspond,
  commençant sur un mot et sans les clôtures de code.
- Le bureau dit si la synchro atteint quelqu'un, ou qu'elle est coupée ; un nouveau mot de passe demande huit
  caractères ; une note peut se supprimer depuis elle-même.

## Sortir les notes, et en faire entrer

Les réglages exportent toutes les notes en un zip de fichiers Markdown, dans leurs dossiers, avec leurs photos,
lisibles sans Ymemo. Sur le téléphone, un texte ou une image partagés depuis une autre application deviennent une
nouvelle note, et une note se partage vers l'extérieur de la même façon.

## Sous le plancher

Le cœur est découpé par préoccupation (le coffre et le démon de synchro chacun dans leurs modules), le bureau est
câblé une petite fonction à la fois au lieu de deux géantes, et les écrans du téléphone vivent dans leurs propres
fichiers. Les appels FFI, utilitaires, chaînes et ressources inutilisés ont disparu. Rien de tout cela ne se voit, et
tout rend le prochain changement plus petit.

Ensuite : [partie 7](/fr/posts/etc/personal/ymemo/ymemo-7-settings-dpi/), des réglages en pages et des écrans qui
changent d'échelle.
