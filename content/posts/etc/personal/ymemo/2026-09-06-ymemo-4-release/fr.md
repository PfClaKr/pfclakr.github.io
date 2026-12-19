+++
title = "Ymemo 4 : la 1.0"
description = "Ce qu'il faut pour que Ymemo soit une application que d'autres peuvent installer : une question au premier lancement qui évite les coffres séparés, un nom de coffre, des notes absentes de la barre des tâches, des widgets d'écran d'accueil qui se vident au verrouillage, une empreinte qui ne peut pas dériver de clé, une synchro qui attend un réseau non limité, un journal qu'on peut joindre, et un ordre qui survit à deux appareils qui rangent en même temps."
tags = ["rust", "flutter", "android", "sync"]
date = 2026-09-06T20:00:00
+++

Ymemo est en 1.0 : des installateurs pour Windows, Debian, Fedora et Android sur une page de versions, et une
application pensée pour être installée par quelqu'un qui n'a jamais entendu parler de Syncthing ni des CRDT. Les
parties précédentes portaient sur un coffre correct ([partie 2](/fr/posts/etc/personal/ymemo/ymemo-2-vault-merge/))
et son fonctionnement sur téléphone ([partie 3](/fr/posts/etc/personal/ymemo/ymemo-3-phone-photos/)). Celle-ci porte
sur ce qui change quand la personne devant l'écran n'est pas celle qui l'a écrit.

![Le bureau : la liste à gauche, trois notes sur le bureau](desktop.webp)

## La première question

Le moment le plus dangereux pour un coffre est le premier lancement, parce qu'un nouvel appareil qui crée son propre
coffre ne pourra jamais fusionner avec les autres (la [partie 2](/fr/posts/etc/personal/ymemo/ymemo-2-vault-merge/)
donne les détails). Le premier écran pose donc une seule question, et consacre ses mots à ce qu'entraîne chaque
réponse :

![L'écran du premier lancement : repartir de zéro, ou se connecter à un autre appareil](setup.webp)

« Repartir de zéro » est pour un premier appareil : choisir un mot de passe, recevoir un code de récupération,
commencer à écrire. « Se connecter à un autre appareil » ramène un coffre existant, et l'écran dit clairement
pourquoi appuyer d'abord sur l'autre bouton serait une erreur. Expliquer la conséquence fonctionne mieux que
n'importe quelle boîte d'avertissement.

Un coffre peut aussi recevoir un nom. Il est stocké dans le coffre lui-même, donc chaque appareil connecté affiche
le même nom en titre, ce qui aide quand une personne se retrouve avec un coffre professionnel et un coffre
personnel.

## Des notes qui se comportent comme des notes

Un bureau avec huit notes n'est pas huit applications, donc les notes restent hors de la barre des tâches, et elles
se placent parmi les autres fenêtres plutôt que toujours au-dessus, puisqu'une note qu'il faut déplacer pour lire ce
qu'il y a dessous gêne. Une épingle dans la barre de titre place au-dessus de tout celle qu'on veut garder sous
les yeux ; la zone de notification ramène les autres au premier plan. Retirer des fenêtres de la barre des tâches
demande Windows ou X11 : une session Wayland native n'a aucun moyen de le demander, donc les notes y gardent leur
bouton.

L'opacité d'une note se lève pendant qu'on y écrit et revient quand le focus la quitte, pour qu'on ne lise jamais sa
propre phrase à travers le bureau.

## Sur le téléphone et son écran d'accueil

![Le téléphone : la liste des notes, et une note ouverte dans l'éditeur](mobile.webp)

Le téléphone a les mêmes notes, dossiers et photos, et y ajoute trois widgets : une barre d'écriture qui ouvre
directement une nouvelle note (ou le sélecteur de photos), une note autocollante qui garde une note sur l'écran
d'accueil dans sa couleur, et une liste des dossiers et des notes récentes. Deux raccourcis se trouvent derrière un
appui long sur l'icône. Tous se vident dès que l'application se verrouille, puisqu'un écran d'accueil qui montre ce
que le mot de passe cache rend le mot de passe inutile.

## Une empreinte ne dérive pas de clé

Déverrouiller par empreinte ressemble à un petit confort et c'est un vrai compromis. Toutes les autres façons
d'entrer dans le coffre dérivent une clé de quelque chose que l'utilisateur sait, mais une empreinte ne donne à
l'application rien d'où dériver une clé : le système répond seulement « oui, c'est le propriétaire ». L'activer
stocke donc une seconde copie de la clé de données dans un stockage chiffré par l'Android Keystore, sans expiration,
et l'invite biométrique du système en garde la lecture. Elle ne s'active que depuis l'application déverrouillée, le
seul moment où la clé existe, et le réglage dit ce qu'il échange. Si la clé stockée n'ouvre plus le coffre, elle est
abandonnée et le mot de passe reprend la main.

## La vitesse de synchro, et les réseaux qui coûtent

Deux appareils voient leurs changements une fois que l'observateur de fichiers de l'appareil émetteur a remarqué le
changement et que l'appareil récepteur regarde à nouveau. Avec les réglages par défaut, cela fait une vingtaine de
secondes, et les réglages avancés échangent batterie contre vitesse dans les deux sens.

Sur un téléphone, la synchro s'interrompt tant que le réseau est limité et rattrape son retard dès qu'il redevient
illimité. La question posée à Android est « ce réseau est-il illimité ? », pas « est-ce du Wi-Fi ? » : un point
d'accès Wi-Fi partagé depuis un autre téléphone est justement le cas à éviter. Les rapports de plantage de Syncthing
sont désactivés, puisque tout le principe est que rien ne part ailleurs que vers les appareils appairés.

### Comment Android décide qu'un réseau est facturé à l'usage

Android attribue à chaque réseau une capacité « non facturé à l'usage » (`NET_CAPABILITY_NOT_METERED`), et l'approche recommandée est
que les applications regardent cette capacité plutôt que le type de connexion. Les données mobiles sont facturées à l'usage par défaut
et le Wi-Fi est considéré comme illimité par défaut, avec des exceptions.

- Le point d'accès d'un autre téléphone Android : le téléphone qui partage sa connexion marque ses réponses DHCP, si bien que le
  téléphone qui s'y connecte traite automatiquement ce Wi-Fi comme facturé à l'usage.
- Le choix de l'utilisateur : chaque réseau Wi-Fi enregistré a un réglage pour le traiter comme facturé à l'usage, qu'on peut activer
  ou désactiver.
- L'économiseur de données : quand il est activé, les données en arrière-plan sur les réseaux facturés à l'usage sont limitées tout
  court.

Pour un travail en arrière-plan, une approche courante est une contrainte WorkManager `NetworkType.UNMETERED`, pour que le système
lance lui-même le travail quand la condition est remplie. Une application qui veut surveiller directement enregistre un rappel réseau
auprès de `ConnectivityManager` et est prévenue dès que les capacités changent.

## Un journal qu'on peut joindre

Une version Windows n'a pas de console, et sur Android la sortie d'erreur d'un processus ne va nulle part : sur les
deux plateformes réellement utilisées, chaque message expliquant pourquoi la synchro n'a pas démarré disparaîtrait.
Les diagnostics vont donc dans un petit fichier tournant à côté du coffre : quelques centaines de kilo-octets
d'horodatages et de messages d'erreur, écrits pour ne jamais contenir le texte d'une note et pouvoir être joints à
un rapport de bug sans être relus.

## Un ordre qui survit à deux appareils

Les notes gardent l'ordre dans lequel on les a mises : on en glisse une entre deux lignes pour la placer, sur un
dossier pour l'y ranger. L'ordre est propre à chaque dossier, et il se synchronise, ce qui est plus difficile qu'il
n'y paraît. Un numéro de position ne survit pas à deux appareils qui réorganisent le même dossier : déplacer une note
renumérote toutes celles qui suivent, donc deux appareils écrivent des numéros contradictoires pour des notes que ni
l'un ni l'autre n'a touchées, et un des rangements disparaît sans bruit.

L'ordre est donc un index fractionnaire : chaque note a une clé, une chaîne comparée alphabétiquement, et il y a
toujours de la place pour une autre clé entre deux. Déplacer une note n'écrit qu'une nouvelle clé, pour cette note
seule. Deux appareils qui déposent quelque chose dans le même intervalle produisent deux clés différentes, les deux
survivent, et tous les appareils s'accordent sur le résultat ; quand deux clés sont égales, l'identifiant de la note
départage, pour qu'elles n'échangent pas leur place d'un appareil à l'autre.

## Livrer

La vérification de mise à jour, toujours la seule requête vers le serveur de qui que ce soit, nomme le fichier dont
la machine a besoin (le `.deb`, le `.rpm`, l'installateur ou l'APK) au lieu de renvoyer vers une page à sept
téléchargements. Le README commence par ce que fait l'application et la montre en train de synchroniser :

![Une note tapée sur un appareil qui apparaît sur l'autre](sync.gif)

Ensuite : [partie 5](/fr/posts/etc/personal/ymemo/ymemo-5-markdown-order/), Markdown, polices et une fusion plus
rapide.
