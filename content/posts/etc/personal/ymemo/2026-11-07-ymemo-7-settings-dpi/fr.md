+++
title = "Ymemo 7 : des réglages en pages, et des écrans qui changent d'échelle"
description = "Des réglages en menu latéral de pages qui s'enregistrent au fil des changements, et les bugs HiDPI qui n'apparaissent que sur de vrais bureaux Windows : une note qui grandit de moitié à chaque réouverture à 150 %, une nouvelle note cachée sous la barre de titre de sa parente, et toutes les notes dessinées à l'échelle d'un téléphone après une session Bureau à distance. Plus deux courses à l'enregistrement sur le téléphone, et où en est Ymemo."
tags = ["rust", "flutter", "windows", "design"]
date = 2026-11-07T20:00:00
+++

Après la passe de design de la [partie 6](/fr/posts/etc/personal/ymemo/ymemo-6-logs-design/), il reste deux choses que
seul un usage quotidien sur de vraies machines fait apparaître : des réglages qui ont grandi un interrupteur à la fois,
et des écrans dont l'échelle n'est pas celle que croit l'application.

## Des réglages en pages

Les réglages sont un menu latéral de pages (général, notes, synchro, verrouillage et sécurité, données, raccourcis, à
propos) au lieu d'une longue fenêtre à faire défiler, et chaque changement s'applique aussitôt, sans « OK » à oublier.
La page des notes montre un aperçu en direct d'une note avec la couleur, l'opacité et la taille de texte par défaut
choisies, et la page des raccourcis rassemble tous les raccourcis clavier. La page de synchro mène aux appareils liés,
ou dit pourquoi la synchro est coupée et où trouver l'installateur qui l'inclut ; les réglages du téléphone mènent de
la même façon à son écran des appareils.

La vue de lecture qu'utilise une note quand personne n'y tape est partagée avec l'aperçu de l'historique, donc une
version passée ressemble exactement à ce qu'était la note. Les liens prennent la couleur d'encre de la note, avec leur
adresse estompée, et une note dont le texte dépasse la fenêtre s'estompe au bord coupé au lieu de couper une ligne en
deux. `Ctrl+F` place le curseur dans la zone de recherche de la liste.

## Une note qui grandit à chaque réouverture

Sur un écran à 150 %, une note fermée à 300×220 peut revenir à 450×330, puis 675×495 : moitié plus grande à chaque
redémarrage, déverrouillage ou réouverture. La cause est une confusion d'unités qui n'apparaît qu'à une échelle autre
que 100 %.

La position d'une fenêtre ne se donne qu'en pixels physiques, l'unité dans laquelle les écrans sont décrits. La
taille d'une nouvelle fenêtre, elle, se donne avant que la fenêtre existe, et tant que la couche de fenêtrage ne
l'a pas créée, Slint ne connaît aucun facteur d'échelle et lit toute taille à 1,0. Enregistrer la taille en pixels
physiques et la restaurer comme taille logique la multiplie donc par l'échelle à chaque fois. Les tailles sont donc
retenues en pixels logiques et les positions en pixels physiques, ce qui garde aussi une note de la même taille à lire
quand l'échelle change sous elle. Des réglages écrits avant contiennent des tailles que l'ancienne lecture prenait déjà
pour logiques, donc rien ne saute au premier démarrage.

Le même facteur manquant placerait une nouvelle note à 28 pixels physiques de sa parente quelle que soit l'échelle,
moins qu'une barre de titre de 36 pixels à 150 %, et la nouvelle note s'ouvrirait avec sa barre de titre cachée sous
celle de sa parente. L'échelle est donc lue sur la vraie fenêtre avant de placer une nouvelle note ou une boîte de
dialogue.

## Toutes les notes à l'échelle d'un téléphone

Le plus étrange demande un téléphone et le Bureau à distance. On se connecte au poste depuis un téléphone, on revient à
l'écran physique, et Windows remet chaque note à sa place sans envoyer `WM_DPICHANGED`. Les fenêtres sont de nouveau à
100 %, alors que winit, et donc Slint, gardent l'échelle du téléphone : chaque note dessine son texte énorme et coupé.

Il n'y a aucun événement auquel réagir, donc l'application surveille. Pendant un moment après un changement d'écrans
(le temps que Windows finisse de remettre les fenêtres, ce qui prend plusieurs secondes après un changement de session ;
le journal montre des écrans qui se stabilisent à dix-sept secondes d'écart au retour d'un Bureau à distance), l'échelle
de dessin de chaque fenêtre est comparée à celle de son écran. Une fenêtre en désaccord est légèrement déplacée pour que
Windows renvoie son DPI. Le nombre de déplacements par fenêtre est plafonné : une fenêtre toujours en désaccord après
quelques essais est à cheval sur deux écrans exprès, et l'agiter serait le bug.

Les fenêtres de verrouillage, de réglages, de sécurité, d'historique et d'approbation reçoivent le même sauvetage,
puisque la fenêtre de verrouillage est souvent la toute première à l'écran au retour au bureau. Et les boutons de la
barre de titre d'une note, ajustés à sa largeur logique, sont réajustés quand l'échelle change même si aucun
redimensionnement ne suit, parce qu'après un Bureau à distance il peut n'y en avoir aucun.

### Comment Windows gère la mise à l'échelle

Sous Windows, 100 % correspond à 96 DPI et 150 % à 144 DPI, et une application déclare ce qu'elle sait de cette valeur par son
« niveau de prise en charge DPI ».

| Niveau | Comportement |
|---|---|
| Non pris en charge | L'application dessine toujours à 96 DPI et Windows étire l'image, qui paraît floue |
| Système | Dessine au DPI du démarrage ; Windows l'étire sur un écran d'une autre échelle |
| Par écran (v1) | Reçoit `WM_DPICHANGED` quand l'écran change et se redessine elle-même |
| Par écran v2 | Comme v1, et Windows met en plus à l'échelle barres de titre, barres de défilement, boîtes de dialogue et fenêtres enfants |

La plupart des boîtes à outils d'interface récentes fonctionnent en mode par écran v2 et dépendent donc beaucoup d'un seul
`WM_DPICHANGED` au moment où l'échelle change. Ce message transmet le nouveau DPI avec un rectangle suggéré, « déplace-toi à cette
taille et à cette position », et quand il n'arrive pas, comme plus haut, l'échelle que garde l'application et l'écran réel se
décalent. Le Bureau à distance change le DPI de la session pour l'adapter à l'écran de l'appareil qui se connecte, ce qui en fait un
environnement où ce décalage apparaît particulièrement souvent.

## Deux courses sur le téléphone

Les deux concernent quelque chose qui finit plus tard qu'on ne l'a demandé.

Enregistrer pendant la frappe. L'éditeur écrit une note de façon asynchrone. Considérer comme enregistré ce que
contient le champ *après* le retour de l'écriture marquerait comme enregistrées des lettres tapées pendant l'écriture
sans qu'elles aient jamais été écrites ; chaque enregistrement suivant ne trouverait rien de changé, et ces lettres
seraient perdues à la fermeture de l'application. Ce qui est considéré comme enregistré est donc ce qui a été pris avant
le début de l'écriture.

Des résultats de recherche dans le désordre. La liste se recharge depuis plusieurs endroits à la fois (la minuterie
de fusion, la surveillance du journal, le rattrapage au retour, chaque frappe d'une recherche), et chaque rechargement
est une série d'appels au cœur qui peuvent finir dans n'importe quel ordre. Un rechargement plus ancien et plus lent
pourrait arriver en dernier, laissant à l'écran les résultats de « br » sous « bre ». Chaque rechargement porte donc un
numéro, et seul le plus récent atteint l'écran.

Des corrections plus petites sur le téléphone : une photo dans le texte se place selon la mise en page du champ
lui-même, donc la taille de texte du système ne la décale pas ; les liens d'une région Markdown sont soulignés avec
leur adresse estompée, comme sur le bureau ; un échec montre son message plutôt que l'exception qui l'enveloppait.

## Où en est Ymemo

La version 1.5.1 tourne sous Windows, Debian, Fedora et Android, à partir d'un cœur Rust d'environ 22 000 lignes, de
6 000 lignes de Slint pour le bureau et de 7 500 de Dart pour le téléphone. Ce qu'avait posé la
[partie 1](/fr/posts/etc/personal/ymemo/ymemo-1-architecture/) tient toujours : chaque appareil a le coffre entier, les
changements voyagent en journaux chiffrés qui ne font que grandir, Syncthing les transporte sans qu'on lui fasse
confiance, et aucun serveur de qui que ce soit ne se tient entre les deux. Tout ce qui a suivi portait sur ce à quoi
ressemble cette conception pour quelqu'un qui veut simplement ses notes sur ses deux écrans.
