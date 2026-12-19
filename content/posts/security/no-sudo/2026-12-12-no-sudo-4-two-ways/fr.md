+++
title = "Se passer de sudo 4 : des règles sur les actions existantes ou un démon root"
description = "Deux façons de remplacer sudo par polkit : écrire des règles pour les actions des services qui interrogent déjà polkit, comme systemd et logind, ou construire son propre démon D-Bus root qui n'expose que les tâches nécessaires. Un exemple de chaque, les pièges, et une comparaison."
tags = ["security", "linux", "polkit", "dbus"]
date = 2026-12-12T20:00:00
+++

La [partie 3](/fr/posts/security/no-sudo/no-sudo-3-polkit/) s'est terminée sur « une règle ne peut décider que sur ce
que le service a transmis dans ses details ». Pour faire passer le travail de sudo à polkit, il y a donc deux chemins :
répondre aux questions que posent déjà des services existants, ou construire un service qui pose les questions qu'on
veut.

Voici ce pour quoi le compte du technicien (groupe `maint`) et l'HMI utilisaient sudo :

| Tâche | Jusqu'ici | Action polkit existante |
|---|---|---|
| Redémarrer l'HMI | `sudo systemctl restart hmi.service` | `org.freedesktop.systemd1.manage-units` (details `unit`, `verb`) |
| Redémarrer le robot | `sudo reboot` | La famille `org.freedesktop.login1.reboot` |
| Collecter les logs | `sudo /usr/local/bin/collect-logs` | Aucune |
| Installer une mise à jour | `sudo rauc install …` | Aucune |

## Façon A : des règles sur les actions existantes

systemd et logind interrogent déjà polkit, donc un seul fichier de règles couvre les deux premières lignes.

```js
// /usr/share/polkit-1/rules.d/60-maint.rules
polkit.addRule(function (action, subject) {
    if (!subject.isInGroup("maint")) {
        return polkit.Result.NOT_HANDLED;
    }
    if (action.id == "org.freedesktop.systemd1.manage-units" &&
        action.lookup("unit") == "hmi.service" &&
        action.lookup("verb") == "restart") {
        return polkit.Result.YES;
    }
    if (action.id == "org.freedesktop.login1.reboot" ||
        action.id == "org.freedesktop.login1.reboot-multiple-sessions") {
        return polkit.Result.YES;
    }
    return polkit.Result.NOT_HANDLED;
});
```

Un technicien connecté en `maint` lance désormais `systemctl restart hmi.service` et `systemctl reboot` sans sudo. Pas
une ligne de nouveau code root : polkitd décide, et le travail est fait par systemd et logind, qui le faisaient déjà.
Le fichier de règles est dans `/usr`, donc seules les mises à jour le modifient.

### Piège : les actions sont plus larges qu'il n'y paraît

Plus la règle est courte, plus il est facile d'oublier une condition.

- Ignorer les details, c'est tout autoriser. Ne vérifier que
  `action.id == "org.freedesktop.systemd1.manage-units"` autorise tous les verbes sur toutes les unités. La permission
  donnée pour redémarrer l'HMI pourrait faire `stop` sur un service lié à la sécurité ou `start` sur `rescue.target`.
  Il faut vérifier `unit` et `verb`.
- Certaines actions n'ont pas de details. Ce que chaque service transmet varie. Le
  `org.freedesktop.NetworkManager.settings.modify.system` de NetworkManager donne le droit de changer toute la
  configuration réseau système ; impossible de le restreindre à « juste ce Wi-Fi ». Le `set-time` de timedated autorise
  n'importe quelle heure, ce qui n'est pas anodin sur un robot dont la validité des certificats et l'ordre des logs
  dépendent de l'horloge.
- Des actions différentes aux noms proches. En plus de `reboot`, logind a `reboot-ignore-inhibit` : redémarrer en
  ignorant les verrous d'inhibition pris, par exemple, pendant que le robot se déplace. Une regex qui autorise toute
  action contenant `reboot` donne aussi celle-là.
- Les actions sont l'API de chaque service. Les noms et les details évoluent d'une version à l'autre. Quand une
  mise à jour apporte un nouveau systemd, il faut relire les règles.

### Limite : les tâches sans action

Les deux dernières lignes sont hors de portée de la façon A. La collecte de logs est un script du fabricant qui lit
les logs et les core dumps des autres services, et aucun service ne le fait à votre place. RAUC a une interface D-Bus
mais n'interroge pas polkit, donc tout ce qu'on peut dire, c'est « ce groupe peut envoyer des messages à RAUC » dans la
politique du bus. La façon A ne couvre que les tâches pour lesquelles quelqu'un a déjà écrit un service qui utilise
polkit.

## Façon B : un démon root

C'est la façon de devenir ce quelqu'un. On écrit un petit démon root qui rejoint le bus système sous le nom
`com.example.Robot1` et n'expose que les tâches nécessaires, sous forme de méthodes.

```mermaid
sequenceDiagram
  participant M as maint (uid 1001)
  participant D as robotd (root)
  participant P as polkitd
  M->>D: InstallUpdate("/data/update/incoming.raucb")
  D->>P: CheckAuthorization(system-bus-name=sender,<br/>"com.example.robot.install-update", {})
  P-->>D: autorisé
  D->>D: vérifie le chemin, rauc install
  D-->>M: résultat
```

Il faut trois fichiers.

1. La politique du bus : seul root possède `com.example.Robot1`, seul le groupe `maint` peut lui écrire. Le même
   fichier que dans la [partie 2](/fr/posts/security/no-sudo/no-sudo-2-dbus/#la-politique-du-bus).
2. Les actions polkit : une par tâche, toutes les valeurs par défaut à `no`.

   ```xml
   <!-- /usr/share/polkit-1/actions/com.example.robot.policy -->
   <policyconfig>
     <action id="com.example.robot.install-update">
       <description>Install a robot update bundle</description>
       <defaults>
         <allow_any>no</allow_any>
         <allow_inactive>no</allow_inactive>
         <allow_active>no</allow_active>
       </defaults>
     </action>
     <!-- restart-hmi, reboot, collect-logs sur le même modèle -->
   </policyconfig>
   ```

3. Une règle : `YES` pour `maint` sur les actions qui commencent par `com.example.robot.`.

Le cœur de la décision du démon est une méthode de polkitd :

```text
org.freedesktop.PolicyKit1.Authority.CheckAuthorization(
    (sa{sv}) subject,          # ("system-bus-name", {"name": <":1.42">})
    s        action_id,        # "com.example.robot.install-update"
    a{ss}    details,          # informations supplémentaires pour les règles
    u        flags,            # 0 : ne pas demander à un humain
    s        cancellation_id)
  → (b is_authorized, b is_challenge, a{ss} details)
```

Ce qu'il faut réussir en l'écrivant soi-même :

- Construire le sujet à partir du `sender` du message. Ne jamais faire confiance à un PID ou un UID passé en
  argument par le client.
- Valider les arguments dans le code, même après l'autorisation. Un chemin ne doit pas sortir de son répertoire, un nom
  doit figurer dans la liste autorisée.
- Mettre le démon dans une sandbox systemd, comme dans la partie 9. Être root ne veut pas dire avoir besoin de tout.
- Le lancer par activation D-Bus (`SystemdService=`), pour qu'il ne tourne que lorsqu'on l'appelle au lieu d'être un
  processus root permanent.

Ainsi, l'unité de permission a exactement la forme voulue. Le technicien reçoit « installer une mise à jour », pas
« `rauc` avec n'importe quels arguments », et il n'y a qu'un démon à auditer. Le prix, c'est du nouveau code root :
gestion du bus, appels à polkit, validation des arguments, gestion des erreurs, le tout écrit, testé, empaqueté et
corrigé quand une vulnérabilité apparaît. Rappelons que la CVE-2021-3560 de la partie 3 était un bug dans polkitd
lui-même ; rien ne garantit que votre propre démon ne fera pas le même genre d'erreur.

## Ce qu'il faut tester dans les deux cas

Qu'on choisisse A ou B, le test qui vérifie que « seul ce que j'ai autorisé fonctionne » a la même forme. Une règle trop large ne se
remarque pas au quotidien, il est donc important de mettre exprès dans les tests les cas qui doivent être refusés.

| Qui | Fait quoi | Résultat attendu |
|---|---|---|
| Compte technicien | La tâche autorisée | Succès |
| Compte technicien | Une autre tâche (autre unité, autre méthode) | Refus |
| Compte technicien | La tâche autorisée avec des arguments bizarres (vide, chemin avec `../`, chaîne très longue) | Refus |
| Autre compte ordinaire | La tâche autorisée | Refus |
| Compte technicien, par un autre chemin que SSH | La tâche autorisée | Succès ou refus selon la politique |

Faire tourner ce tableau automatiquement dans une VM après chaque construction d'image attrape les régressions avant la version :
une action amont modifiée par une mise à jour Debian (A), ou une vérification d'argument perdue en modifiant le démon (B). Ne
regardez pas seulement succès contre refus : vérifiez aussi qu'un refus laisse dans les journaux qui a tenté quoi.

## Comparaison

| | A : actions existantes + règles | B : démon root maison |
|---|---|---|
| Nouveau code root | Aucun | Tout le démon |
| Unité de permission | Actions et details définis par le service | Méthodes et arguments que vous définissez |
| Tâches couvertes | Seulement celles qui ont un service utilisant polkit | Toutes |
| Vérification des arguments | Autant que les details le permettent | Autant que vous la codez |
| Où auditer | Fichier de règles + logs de chaque service | Un seul démon |
| Aux mises à jour | Vérifier si les actions amont ont changé | Tester et publier votre code |
| En cas d'erreur | Une règle plus large que prévu | Un bug dans un processus root |

A n'a pas de code mais reste limité à la taille des questions des autres ; B permet de définir les questions mais rend
responsable du code root qui y répond. Plutôt que de choisir l'un des deux, on peut répartir ce qu'on prend à chacun :
laisser la décision à une porte déjà éprouvée, et garder le travail root en un seul endroit qu'on a écrit. Mais cet
endroit doit-il forcément être un démon D-Bus ?

Suite : [partie 5](/fr/posts/security/no-sudo/no-sudo-5-choice/), une seule unité modèle systemd pour tout.
