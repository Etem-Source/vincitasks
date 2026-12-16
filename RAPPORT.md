# Rapport de TP – CI/CD M1

Nom(s) : Etem SUNGUR
Dépôt : https://github.com/Etem-Source/vincitasks

## Jour 1 – Contrôle des changements et premier pipeline

### 1. Règles de protection choisies et justification

Ruleset « Main Protection », statut Active, appliqué à la branche par défaut (`main`).

| Règle activée | Risque couvert |
|---|---|
| Pull Request obligatoire | Empêche de publier directement sur `main` du code que personne n'a vu, la cause des deux incidents de production. |
| 0 approbation obligatoire | Je suis seul sur le dépôt et GitHub interdit d'approuver sa propre PR. La limite : la relecture n'est pas imposée par l'outil. |
| Annulation des approbations après un nouveau commit | Évite qu'une modification ajoutée après la relecture soit fusionnée sans être revue. |
| Résolution des conversations obligatoire | Évite de fusionner en oubliant une remarque du relecteur. |
| Suppression de la branche interdite | Évite de perdre la branche de référence, par erreur ou par malveillance. |
| Push forcé interdit | Empêche de réécrire l'historique et garde la trace de chaque changement. |
| Checks CI obligatoires (`Lint (ruff)`, `Tests (Python 3.11)`, `Tests (Python 3.12)`) | Empêche de fusionner du code qui ne passe pas les tests. |
| Branche à jour avant fusion | Évite de fusionner du code testé sur une version périmée de `main`. |
| Liste de contournement vide | Personne n'échappe aux règles, même l'administrateur du dépôt. |

La revue par les Code Owners n'est pas obligatoire, car je suis le seul propriétaire déclaré dans `CODEOWNERS`.

### 2. Preuve du refus de push direct

Un push direct sur `main` est refusé avec l'erreur `GH013: Repository rule violations` : les changements doivent passer par une Pull Request.

![Refus du push direct](docs/jour1/refus-push.png)

### 3. Pipeline mis en place

- Un job `Lint (ruff)`, puis un job de tests qui en dépend (`needs: lint`) : si le style est incorrect, les tests ne sont pas lancés.
- Une matrice Python 3.11 et 3.12, pour vérifier que l'application fonctionne sur les deux versions.
- Des permissions minimales (`contents: read`) : le pipeline peut lire le code, pas le modifier.
- Le rapport JUnit archivé même en cas d'échec (`if: always()`), car c'est là qu'il est le plus utile.
- Un bloc `concurrency` qui annule une exécution devenue obsolète après un nouveau push.

![Job Lint](docs/jour1/job-lint.png)

![Matrice Python 3.11 et 3.12](docs/jour1/matrice-python.png)

### 4. Durée du pipeline avant / après cache

Mesures relevées sur le job en Python 3.12.

| Mesure | Exécution | `pip install` | Job complet |
|---|---|---|---|
| Sans cache | CI #1 | 2 s | 9 s |
| Avec cache, 1er passage | CI #9 | 4 s | 18 s |
| Avec cache, 2e passage | CI #11 | 2 s | 12 s |

**Analyse.** Entre les deux passages avec cache, `pip install` passe de 4 s à 2 s. Mais c'est la même durée que sans cache : sur ce projet, le cache n'apporte pas de gain mesurable. Il y a peu de dépendances et elles se téléchargent très vite. L'écart d'une ou deux secondes peut aussi venir des variations entre les machines de GitHub.

Le cache a également un coût : au premier passage, l'étape `Post Run actions/setup-python` prend 2 s, contre 0 s sans cache. Il deviendrait rentable avec des dépendances plus nombreuses ou plus lourdes. Les durées totales ne sont pas directement comparables, car le job a changé entre CI #1 et CI #9 (ruff déplacé, archivage du rapport ajouté).

<details>
<summary>Captures des trois mesures</summary>

![Sans cache, CI #1](docs/jour1/pip-sans-cache.png)

![Avec cache, 1er passage, CI #9](docs/jour1/pip-cache-passage-1.png)

![Avec cache, 2e passage, CI #11](docs/jour1/pip-cache-passage-2.png)

</details>

### 5. Analyse de l'échec volontaire

J'ai modifié `test_health` pour attendre `"ko"` au lieu de `"ok"`.

- **Cause lue dans les logs** : `AssertionError: assert 'ok' == 'ko'`, dans `tests/test_tasks.py`, ligne 4. Les 7 autres tests passent.
- **Temps de détection** : environ 22 s, la durée de l'exécution CI #7.

**Pourquoi cette durée est importante.** Elle permet de détecter un test en échec tout de suite, plutôt qu'après plusieurs jours, quand il faut chercher quel push a créé le problème. Le développeur a encore son changement en tête et corrige plus vite. Un pipeline lent bloquerait les PR et pousserait l'équipe à le contourner.

![Log de l'échec](docs/jour1/echec-log-pytest.png)

![Durée de l'exécution en échec](docs/jour1/echec-duree.png)

### 6. Preuve du blocage d'une PR en échec

Les deux jobs de tests échouent, ils sont obligatoires (`Required`) et le bouton de fusion est grisé.

![PR bloquée](docs/jour1/pr-bloquee.png)

### 7. Difficultés rencontrées

- **Push SSH refusé** (`Permission denied (publickey)`) : GitHub ne reconnaissait aucune clé SSH de mon poste. J'ai basculé le dépôt distant en HTTPS.
- **Ruleset créé mais inactif** : mes deux premiers push directs sur `main` sont passés, car le statut était resté sur `Disabled`. Je l'ai passé sur `Active`. Une règle doit donc être testée, pas seulement configurée.
- **Régression pendant l'ajout du champ `priorite`** : la vérification du titre vide ne fonctionnait plus. Le test `test_title_required` l'a détectée avant la fusion.

## Jour 2 – Build, versionnement et déploiement continu

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline
