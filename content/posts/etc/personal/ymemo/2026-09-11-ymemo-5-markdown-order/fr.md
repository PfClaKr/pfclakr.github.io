+++
title = "Ymemo 5 : du Markdown dans des clôtures, du hangeul cassé et un texte qui fusionne"
description = "Le Markdown seulement là où une clôture le délimite, les 27 syllabes coréennes que Slint 1.17 ne sait pas dessiner, pourquoi le corps d'une note est un Text Automerge et son titre non, un retrait d'appareil qui tient parce que le coffre le porte, et un historique lu comme git log au lieu de rejouer tout le coffre."
tags = ["rust", "sync", "crdt", "performance"]
date = 2026-09-11T20:00:00
+++

Après la [1.0](/fr/posts/etc/personal/ymemo/ymemo-4-release/), le travail est dans les détails qui n'apparaissent
qu'avec un usage quotidien : ce que devient un astérisque, pourquoi un mot coréen s'affiche cassé, ce que doivent
obtenir deux personnes qui tapent dans la même note en même temps, et pourquoi ouvrir l'historique d'une note ne
doit pas figer la fenêtre.

## Du Markdown là où on le demande

Une note autocollante est surtout du texte simple : une liste de courses, un numéro de téléphone, une ligne à
retenir. Tout rendre en Markdown voudrait dire que `**` dans une liste de courses devient du gras et qu'une ligne
commençant par `#` devient un titre, et l'utilisateur devrait échapper ce qu'il n'a jamais voulu comme mise en forme.
Une note fonctionne donc comme une zone de discussion :

- les lignes ordinaires sont du texte simple, tel que tapé ;
- une clôture nue ```` ``` ```` ouvre une région Markdown, où les marques veulent dire ce qu'elles disent ;
- une clôture qui nomme un langage, ```` ```rust ````, ouvre un bloc de code, coloré.

La note stockée est toujours le texte tapé par l'utilisateur. La mise en forme n'est que la façon de *montrer* une
note quand personne n'y écrit : un clic dedans, et les marques reviennent. Sur le bureau, le `StyledText` de Slint
gère les marques en ligne (gras, italique, liens, listes) ; titres et blocs de code sont découpés par Ymemo lui-même,
puisque `StyledText` ne les gère pas. Le téléphone reconnaît le même sous-ensemble pendant la frappe, donc une note a
le même aspect des deux côtés.

## 27 syllabes que Slint ne sait pas dessiner

Slint 1.17.1 dessine mal exactement 27 syllabes coréennes : de `U+AC01` à `U+AC1B`, chaque syllabe formée de ㄱ + ㅏ +
une consonne finale (각, 간, 갈, 감 …) sort comme `가` suivi d'une lettre détachée. « 감사합니다 » se lit « 가ㅁ사합니다 ».
Le texte est stocké correctement, la police est bonne (les mêmes glyphes s'affichent bien avec n'importe quel autre
moteur de rendu), et tous les blocs voisins vont bien ; c'est le premier bloc de la plage des syllabes hangeul, celui
dont l'indice initiale-voyelle vaut zéro.

Slint compose correctement les jamo *conjoints*, donc le contournement consiste à décomposer ces 27 syllabes en
lettres conjointes en chemin vers l'écran, et à laisser tout le reste tel quel. Il ne s'applique que là où le texte
est lu : textes de l'interface, lignes de la liste, titre d'une note, vue de lecture. Jamais au corps en cours de
frappe, parce que ce champ *est* la note : un corps gardé décomposé effacerait une lettre à la fois sous la touche
retour et arriverait dans le coffre sous une forme que le téléphone n'écrit jamais. Le contournement tient dans un
fichier, avec une note pour le supprimer quand Slint dessinera 각 correctement.

### Les codes des syllabes hangeul se calculent

Les 11 172 syllabes hangeul modernes d'Unicode se suivent sans trou à partir de `U+AC00`, donc on peut calculer un code à partir des
numéros de l'initiale, de la médiane et de la finale. Il y a 19 initiales, 21 médianes et 28 finales, en comptant « aucune ».

```text
code = 0xAC00 + (initiale × 21 + médiane) × 28 + finale
가 = 0xAC00 + (0 × 21 + 0) × 28 + 0
각 = 0xAC00 + (0 × 21 + 0) × 28 + 1   = U+AC01
갛 = 0xAC00 + (0 × 21 + 0) × 28 + 27  = U+AC1B
```

Que les 27 caractères vus plus haut aillent exactement de `U+AC01` à `U+AC1B` découle de cette formule : ce sont l'initiale ㄱ (0)
et la médiane ㅏ (0) avec les finales 1 à 27. Les mêmes caractères peuvent aussi s'écrire en jamo conjoints (le bloc `U+1100`), et
dans la normalisation Unicode, les regrouper en forme précomposée s'appelle NFC et les décomposer en jamo NFD. L'ancien système de
fichiers de macOS stockait les noms de fichiers en NFD, et c'est précisément pour cela que des noms de fichiers coréens créés sur un
Mac apparaissent ailleurs avec leurs jamo séparés.

## Du texte qui fusionne, des étiquettes qui non

La [partie 2](/fr/posts/etc/personal/ymemo/ymemo-2-vault-merge/) disait que deux appareils modifiant le même champ
convergent vers une seule valeur. Pour une couleur ou un identifiant de dossier, c'est la bonne réponse. Pour le
corps d'une note, non : deux appareils qui modifient la même note dans le temps qu'il faut pour synchroniser, et la
phrase de l'un devient silencieusement la note pendant que celle de l'autre ne survit que dans l'historique.

Le corps d'une note est donc un `Text` Automerge, qui fusionne les modifications concurrentes au lieu d'en choisir
une. L'interface transmet au cœur le corps entier à chaque enregistrement, donc la modification est retrouvée en
comparant l'ancien texte au nouveau plutôt que capturée frappe par frappe ; deux personnes qui tapent exactement au
même endroit voient leurs lettres s'entremêler. Rien n'est perdu, et c'est ce qui compte.

Les titres et les noms de dossiers restent des chaînes simples, exprès. Ce sont des étiquettes, remplacées en entier
plutôt que complétées, et en fusionner deux est pire qu'en perdre une : renommer un dossier « Work » sur un appareil
et « Home » sur l'autre, et une fusion caractère par caractère donne « WHorkme », un nom que personne n'a choisi et que
l'utilisateur doit remarquer et réparer. « La dernière écriture gagne » laisse un nom que quelqu'un a voulu, et l'autre
reste dans l'historique.

## Retirer un appareil pour de bon

Chaque coffre sait quels appareils le partagent, et retirer un appareil doit tenir. Ce n'est pas évident avec
Syncthing : chaque pair présente aux autres les appareils qu'il connaît, donc un appareil retiré sur une machine est
aussitôt rendu par les machines qui l'ont encore. Un retrait connu d'un seul appareil ne tient pas.

La liste des appareils retirés vit donc dans le document du coffre, synchronisée comme les notes, avec qui a
retiré quel appareil et quand. Chaque machine applique la même liste et cesse de partager avec ces appareils, et une
fois que toutes l'ont fait, plus personne ne propose l'appareil. Les appareils sont mis en pause plutôt que supprimés
de la configuration de Syncthing, parce que les pairs appliquent la liste à des moments légèrement différents et
qu'une suppression pure rebondit de l'un à l'autre.

Ce n'est pas un verrou, et le code le dit. Un appareil retiré a toujours la clé de données et toutes les notes déjà
reçues, et rien ne l'empêche d'écrire dans son propre journal. Exclure un appareil hostile voudrait dire une nouvelle
clé de données et rechiffrer chaque journal et chaque blob sur chaque appareil, ce que la conception évite
délibérément. Ce que porte la liste, c'est la décision de l'utilisateur, transmise à chaque appareil prêt à la
respecter.

## L'historique, comme git lit celui d'un fichier

![L'historique d'une note : chaque version avec son heure, ce qui a changé, et l'appareil](history.webp)

Chaque version passée d'une note est dans les journaux ([partie 3](/fr/posts/etc/personal/ymemo/ymemo-3-phone-photos/)).
Les lire en rejouant chaque changement dans un document jetable et en relisant la note après chacun est simple, et
sur un coffre d'un an cela fait 31 000 reconstructions pour répondre à une question sur la trentaine qui concerne une
note : trois secondes d'interface figée pour un seul clic.

L'historique se lit donc comme `git log -- fichier` : parcourir les changements dans l'ordre, demander à chacun s'il
a touché cette note, et ne lire la note dans le document vivant qu'à ces points-là. La question posée fait toute la
différence, et les deux évidentes sont des pièges. Un diff complet entre deux points part de la racine du document et
coûte tout le coffre par changement : 5,1 secondes, dix-neuf fois *pire*. Un diff de la table qui contient la note
coûte toutes les notes du coffre par changement : 0,44 seconde. Ce qui marche, c'est une recherche de clé pour savoir
si la note existe à ce point, puis un diff limité à l'objet de la note. De 0,27 s à 0,11 s sur un coffre ordinaire, et
de 3,2 s à 1,6 s sur un très gros.

Chaque version est lue à la frontière causale qui suit un changement, pas au changement seul : quand deux
appareils ont modifié en même temps, lire un changement isolé montre cette branche sans la modification de l'autre,
et restaurer la version la plus récente l'annulerait sans bruit.

## Des coûts plus petits

- Une fusion qui n'apporte rien ne coûte rien : pas de reconstruction, pas de redessin, pas de photos redécodées.
- Un bureau couvert de notes ne coûte rien tant que personne ne les déplace : la position des fenêtres n'est pas
  interrogée quand rien ne bouge.
- Reconstruire le cache local est une seule transaction, pas une synchronisation disque par ligne.
- Une note venue d'un autre appareil apparaît dès son arrivée, plutôt qu'au prochain tic de minuterie.
- Android ne laisse pas l'application synchroniser en arrière-plan (le Doze profond repousse même les alarmes les plus
  privilégiées au-delà d'une demi-heure), donc le téléphone fait ses fusions de rattrapage dans les secondes qui
  suivent son ouverture.

## Le reste

Une photo peut avoir sa propre bande sous le texte au lieu d'être posée dessus ; une note et la liste se pilotent au
clavier, avec F2 pour renommer ; et Ymemo peut démarrer avec la session, caché dans la zone de notification au lieu
d'accueillir une machine fraîchement démarrée avec une demande de mot de passe.

Ensuite : [partie 6](/fr/posts/etc/personal/ymemo/ymemo-6-logs-design/), des journaux abîmés et une passe de design.
