+++
title = "Cybersécurité des robots 7 : l'acte délégué RED et l'EN 18031"
description = "Pourquoi un robot avec une carte Wi-Fi a des exigences de cybersécurité depuis le 1er août 2025, lesquels des trois articles RED s'appliquent quand il ne traite aucune donnée personnelle, comment l'EN 18031-1 procède par actifs, mécanismes et arbres de décision, la restriction sur les mots de passe par défaut, et pourquoi le travail sert encore quand le CRA prend le relais en décembre 2027."
tags = ["security", "robotics", "regulation"]
date = 2026-11-15T20:00:00
+++

De tous les textes de cette série, l'acte délégué RED est celui qui s'applique déjà aux produits mis sur le
marché aujourd'hui, et celui qui a la vie la plus courte. Un robot avec une carte Wi-Fi y est soumis depuis le
1er août 2025, et il sera abrogé le 11 décembre 2027, quand le
[CRA](/fr/posts/security/robotics/robot-sec-2-cra-scope/) prendra le relais. Entre les deux, c'est l'exigence
de cybersécurité que le marquage CE doit couvrir.

## Pourquoi un robot est un équipement radio

La directive RED, 2014/53/UE, s'applique à tout produit qui émet ou reçoit intentionnellement des ondes radio
pour communiquer. Une carte Wi-Fi fait du robot entier un équipement radio, pas seulement de la carte : les
exigences essentielles de la directive s'appliquent au produit mis sur le marché. Acheter un module Wi-Fi
lui-même conforme à la RED aide pour la partie radio (spectre, CEM, sécurité électrique), mais les exigences
de cybersécurité portent sur ce que l'hôte fait de la connexion : quels services il expose, comment il
authentifie, comment il se met à jour. Un module ne peut pas répondre du logiciel du robot.

L'article 3, paragraphe 3, de la directive a toujours contenu des exigences essentielles optionnelles que la
Commission pouvait activer par catégorie d'équipement. Le règlement délégué (UE) 2022/30 en a activé trois,
applicables depuis le 1er août 2025 :

| Article 3(3) | Exigence | S'applique à |
|---|---|---|
| (d) | Ne pas nuire au réseau ni à son fonctionnement, ni utiliser abusivement ses ressources | Équipements radio capables de communiquer sur internet, directement ou via un autre équipement |
| (e) | Protéger les données personnelles et la vie privée | Équipements capables d'aller sur internet qui traitent des données personnelles, jouets, puériculture, objets portés |
| (f) | Contribuer à la protection contre la fraude | Équipements capables d'aller sur internet qui permettent des transferts d'argent ou de monnaie virtuelle |

Le robot auquel je reviens sans cesse ne parle qu'au réseau du client, mais un appareil doté d'une pile IP sur
un réseau Wi-Fi est en général considéré comme capable d'atteindre internet à travers lui, donc (d)
s'applique. Il ne traite aucune donnée personnelle (pas de caméra qui filme des personnes, pas d'identité
d'opérateur dans ses journaux), donc (e) ne s'applique pas, et il ne déplace pas d'argent, donc (f) non plus.
Il reste une exigence et une norme : l'EN 18031-1.

## Comment procède l'EN 18031-1

Les trois normes harmonisées, EN 18031-1, -2 et -3, suivent (d), (e) et (f). Elles ont été citées au Journal
officiel en janvier 2025 par la décision d'exécution (UE) 2025/138, avec des restrictions. Toutes trois
partagent la même méthode, plus proche d'une argumentation structurée que d'une liste de contrôle :

1. Lister les actifs. Les actifs de sécurité sont ce qui protège l'appareil : identifiants, clés, le
   micrologiciel lui-même. Les actifs réseau sont ce que l'appareil peut faire au réseau : ses interfaces et
   les fonctions qu'elles exposent.
2. Passer les mécanismes en revue. La norme définit un ensemble de mécanismes de sécurité, chacun avec ses
   exigences :

| Mécanisme | Ce qu'il couvre | Sur ce robot |
|---|---|---|
| ACM, contrôle d'accès | Qui peut atteindre quel actif | Rôles de l'IHM, accès technicien, services locaux uniquement |
| AUM, authentification | Comment les identités sont vérifiées, règles de mot de passe | Mots de passe de l'IHM, clés SSH pour Ansible |
| SUM, mise à jour sûre | Mises à jour authentiques et vérifiées | Bundles RAUC signés |
| SSM, stockage sûr | Protection des actifs de sécurité stockés | Identifiants Wi-Fi et clés stockés sur le robot |
| SCM, communication sûre | Intégrité, authenticité, confidentialité en transit | TLS quand l'IHM sort du robot ; la sécurité Wi-Fi WPA2/WPA3 du site |
| RLM, résilience | Survivre au déni de service | Services qui se dégradent, sécurité indépendante de Linux |
| NMM, TCM | Surveillance du réseau, contrôle du trafic | Surtout pour les équipements réseau ; non applicable ici |
| CCK, CRY | Clés confidentielles, cryptographie de l'état de l'art | Pas de crypto maison, clés propres à chaque appareil |
| GEC | Capacités générales : logiciel à jour, interfaces documentées, pas de service inutile | Le processus SBOM de la [partie 5](/fr/posts/security/robotics/robot-sec-5-sbom-cve/), les sockets en écoute de la [partie 3](/fr/posts/security/robotics/robot-sec-3-cra-requirements/) |

3. Parcourir les arbres de décision. Pour chaque exigence, un arbre de questions mène à l'un de trois
   résultats : *non applicable* (avec la raison), *réussi* ou *échec*. La trace de ces parcours, par actif et
   par mécanisme, est le cœur de la documentation technique.

## La restriction sur les mots de passe par défaut

La citation au Journal officiel est assortie d'un avis à lire avant de concevoir la connexion à l'IHM. Les
clauses 6.2.5.1 et 6.2.5.2 des normes permettent, sous conditions, à un utilisateur de ne pas définir ou
utiliser de mot de passe. Si le produit utilise cette possibilité, la norme ne donne pas de présomption de
conformité, et le fabricant doit passer par un organisme notifié.

Pour un robot avec un mot de passe partagé par rôle, la conclusion est simple et rejoint ce que demande de
toute façon le CRA : un mot de passe doit exister et être défini, et une valeur d'usine commune à tous les
robots n'en est pas un. Une valeur propre à chaque robot, ou à changer obligatoirement à la mise en service,
garde ouverte la voie de l'auto-évaluation.

## Procédure d'évaluation

Si l'EN 18031-1 est appliquée entièrement et qu'aucune de ses restrictions n'est en jeu, le fabricant peut
évaluer la conformité seul (module A, contrôle interne de la production) et la déclarer dans la déclaration UE
de conformité avec les autres articles de la RED. Sinon, un examen UE de type par un organisme notifié est
nécessaire. Pour un robot qui ne relève que du (d), l'auto-évaluation est réaliste, pourvu que la question du
mot de passe soit réglée.

## Des comptes rendus d'essai à côté de l'arbre de décision

Un « réussi » dans l'arbre de décision est une affirmation, et dans la documentation technique elle devient convaincante quand un
compte rendu d'essai l'étaye. L'EN 18031-1 distingue l'évaluation conceptuelle, l'évaluation de la complétude fonctionnelle et, si
besoin, des essais du comportement réel, et pour un robot l'essentiel tient en quelques commandes courtes.

| Affirmation | Essai | À conserver |
|---|---|---|
| Aucun service non documenté n'est ouvert | Scanner l'interface côté Wi-Fi depuis une autre machine avec `nmap -sS -sU -p-` | Le résultat du scan comparé à la liste des services documentés |
| Le mot de passe d'usine ne permet pas d'entrer | Essayer la valeur par défaut sur un robot réinitialisé | Le refus, ou l'écran qui impose un changement |
| Les tentatives répétées sont freinées | Saisir plusieurs mauvais mots de passe d'affilée | Le moment où un délai ou un blocage s'applique |
| Une mise à jour modifiée n'est pas installée | Changer un octet d'un bundle signé puis l'installer | Le message d'échec de la vérification de signature |
| Les identifiants Wi-Fi stockés ne sont pas lisibles par un utilisateur ordinaire | Tenter de lire le fichier de configuration depuis un compte sans privilège | Le refus d'accès |
| La fonction de sécurité tient sous charge | Tester l'arrêt pendant qu'on inonde le côté réseau | Le temps d'arrêt mesuré |

Il vaut la peine d'en faire des scripts qui tournent à chaque version, ce qui fournit aussi de quoi montrer le « maintien de la
conformité pendant la durée de vie du produit » que demande le CRA.

## Vingt-huit mois, puis le CRA

Le règlement délégué (UE) 2026/339 abroge le 2022/30 à partir du 11 décembre 2027, le jour où le CRA
s'applique entièrement, pour que les équipements radio ne soient pas soumis à deux régimes de cybersécurité qui
se recouvrent. Les robots mis sur le marché avant cette date restent soumis aux exigences RED au regard
desquelles ils ont été évalués.

L'EN 18031 a donc l'air d'un effort perdu ; ce n'en est pas un. Ses mécanismes recoupent de près l'annexe I du
CRA : contrôle d'accès et authentification avec (d), stockage et communication sûrs avec (e) et (f), mise à
jour sûre avec (c), capacités générales avec (a) et (j). Une liste d'actifs, une conception d'authentification
documentée et une mise à jour sûre qui fonctionne sont exactement ce que la documentation technique du CRA
demandera dans un an, sous une autre forme.

Ensuite : [partie 8](/fr/posts/security/robotics/robot-sec-8-iec-62443/), l'IEC 62443 appliquée à un robot.
