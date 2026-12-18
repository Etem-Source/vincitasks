# Rapport de TP – CI/CD M1

Nom(s) : Etem SUNGUR
(-- TP 4 --)
Nom(s) 2 : Ben YOUCEF https://github.com/Kisat0/
Nom(s) 3 : Serunthi https://github.com/serunthiS
(-- TP 4 --)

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

### 1. Image Docker

| Choix dans le Dockerfile | Raison |
|---|---|
| Construction multi-stage | Les dépendances sont installées dans une étape `build`. L'image finale ne copie que le résultat. |
| `python:3.12-slim` | Image plus légère, avec moins de paquets inutiles. |
| Utilisateur non root (UID 10001) | Limite les dégâts si l'application est compromise. |
| `gunicorn` | Serveur prévu pour la production, contrairement au serveur de développement de Flask. |
| `requirements.txt` copié avant le code | Si seul le code change, Docker réutilise la couche des dépendances. |
| `HEALTHCHECK` sur `/health` | Docker sait si l'application répond, pas seulement si le conteneur tourne. |

**Test local** : `/health` renvoie la bonne version et le conteneur tourne avec `uid=10001`.

![Test local](docs/jour2/test-local.png)

**Comparaison des tailles**

| Image de base | Taille sur le disque | Taille compressée |
|---|---|---|
| `python:3.12` | 1,64 Go | 422 Mo |
| `python:3.12-slim` | 196 Mo | 47,4 Mo |

L'image `slim` est environ 8 fois plus légère. Elle se télécharge plus vite à chaque déploiement et réduit la surface d'attaque.

![Tailles des images](docs/jour2/tailles-images.png)

### 2. Publication sur GHCR

Chaque fusion dans `main` publie une image avec un tag `sha-xxxxxxx`. Un tag Git `vX.Y.Z` ajoute le numéro de version. Le cache de build (`type=gha`) évite de reconstruire les couches qui n'ont pas changé.

![Tags de l'image sur GHCR](docs/jour2/ghcr-tags.png)

**Digest de l'image 1.0.0** : `sha256:fe9d0340853c561f65f14222d84a1ebae22f59bd56e7bc91aa6debc49bcf2615`

![Digest de l'image 1.0.0](docs/jour2/ghcr-digest.png)

**Tag et digest.** Un tag est un nom lisible, comme `1.0.0`, qui peut être déplacé vers une autre image. Un digest est l'empreinte du contenu de l'image : il désigne toujours exactement la même, c'est pourquoi le pipeline déploie par digest.

### 3. Permissions des jobs

| Job | Permissions | Raison |
|---|---|---|
| `image` | `contents: read`, `packages: write` | Lire le code et publier l'image |
| `deploy-recette`, `deploy-production`, `rollback` | `contents: read`, `packages: read` | Lire les scripts et télécharger l'image |
| `release` | `contents: write` | Créer la release |

Aucun secret n'est écrit dans les workflows : la connexion à GHCR utilise `GITHUB_TOKEN`, un jeton temporaire fourni par GitHub à chaque exécution.

### 4. Déploiement en recette puis en production

La même image, désignée par son digest, passe en recette puis en production. Après chaque déploiement, un test de fumée vérifie que `/health` répond avec la version attendue. La production attend une approbation.

Je suis seul sur le dépôt : je suis donc mon propre approbateur et `Prevent self-review` est désactivé. En équipe, il faudrait l'activer pour qu'une autre personne valide.

![Attente d'approbation](docs/jour2/attente-approbation.png)

![Approbation du déploiement](docs/jour2/approbation.png)

![Résumé du déploiement](docs/jour2/resume-deploiement.png)

### 5. Release v1.1.0

La release est créée par le pipeline, après le déploiement en production.

![Pipeline de la version 1.1.0](docs/jour2/pipeline-v1.1.0.png)

![Release v1.1.0](docs/jour2/release-v1.1.0.png)

**Pourquoi un incrément mineur ?** En versionnement sémantique, on augmente le numéro mineur quand on ajoute une fonctionnalité sans casser l'existant. C'est le cas du champ `priorite` : il est facultatif et vaut `normale` par défaut, donc un client qui ne l'envoie pas continue de fonctionner. Un correctif aurait donné 1.0.1, et une rupture de compatibilité 2.0.0.

**Remarque.** Dans mon dépôt, `priorite` était déjà présent dans la 1.0.0, car j'ai créé ce tag après le Jour 1. Entre la 1.0.0 et la 1.1.0, les changements portent sur le déploiement continu, la release et le retour arrière (PR #14 et #15).

### 6. Exercice d'incident : retour de la 1.1.0 à la 1.0.0

| Mesure | Valeur |
|---|---|
| Heure de la décision | 14:34:54 |
| Heure du test de fumée réussi | 14:35:45 |
| Durée totale du workflow, attente comprise | 42 s |
| dont exécution du job | 16 s |
| dont attente, surtout l'approbation | environ 26 s |

![Lancement du retour arrière](docs/jour2/rollback-lancement.png)

![Attente d'approbation du retour arrière](docs/jour2/rollback-attente.png)

![Retour arrière réussi](docs/jour2/rollback-succes.png)

**Analyse.** Le retour arrière est rapide, car il ne reconstruit rien : il reprend une image déjà publiée et testée. Plus de la moitié du temps vient de l'attente, pas de la technique. Dans un cas réel, où l'approbateur n'est pas devant son écran, cette part serait bien plus longue.

**Deux idées pour réduire ce temps**

1. **Accélérer l'approbation** : désigner plusieurs approbateurs d'astreinte et les alerter automatiquement, ou dispenser d'approbation le retour vers une version déjà validée en production.
2. **Automatiser le retour arrière** : redéployer la version précédente dès que le test de fumée ou la supervision détecte un problème, sans attendre une décision humaine.

### 7. Difficultés rencontrées

- **Production déployée sans approbation** : lors de la première exécution, l'approbation obligatoire n'était pas active sur l'environnement `production`. Après correction, j'ai relancé le pipeline et il s'est bien mis en attente.
- **Erreur d'indentation dans `cd.yml`** : la CI était au vert alors que le fichier était invalide, car elle ne teste que le code Python. Ajouter un outil comme `actionlint` à la CI permettrait de la détecter.
- **`/health` sans réponse au premier essai local** : la requête est partie avant que gunicorn soit prêt. C'est pour cela que le test de fumée fait plusieurs tentatives.

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

### 1. Inventaire des secrets

Outils lancés : `gitleaks git -v` (avec Docker) et `bandit -r app wsgi.py`.

| Fichier et ligne | Règle gitleaks | Vrai secret ou faux positif ? | Justification |
|---|---|---|---|
| `app/config.py`, ligne 8 (`SECRET_KEY`) | aucune (bandit : B105) | Vrai secret | Clé de signature de l'application, écrite en clair. Facile à deviner, en plus. |
| `app/config.py`, ligne 9 (`STORAGE_ACCESS_KEY_ID`) | `aws-access-token`, en CI seulement | Vrai secret | Identifiant au format AWS, qui forme une paire avec la ligne 10. |
| `app/config.py`, ligne 10 (`STORAGE_SECRET_ACCESS_KEY`) | `generic-api-key` (bandit : B105) | Vrai secret | Clé aléatoire donnant accès au stockage. |

Ces valeurs sont fictives, mais je les ai traitées comme de vrais secrets exposés, car le dépôt est public.

![Résultat de gitleaks](docs/jour3/gitleaks-inventaire.png)

![Alertes B105 de bandit](docs/jour3/bandit-b105.png)

**Les deux outils trouvent-ils la même chose ?** Non.

- **gitleaks** cherche des valeurs qui ressemblent à des clés (format, caractère aléatoire), dans tout l'historique Git.
- **bandit** se fie surtout au nom des variables, et seulement dans le code Python actuel.

**La version compte aussi.** Sur mon poste, la dernière version de gitleaks ignorait la ligne 9. La version 8.24.3 utilisée par la CI l'a signalée, car sa règle AWS est plus large. Aucun outil ne suffit donc à lui seul.

### 2. Procédure de remédiation

Si ces secrets étaient réels, l'équipe appliquerait cette procédure :

1. **Révoquer immédiatement**, sous 24 h au plus (règle R1). Tant que le secret est valide, n'importe qui peut l'utiliser, même s'il a été retiré du code.
2. **Prévenir** le RSSI, le responsable du service concerné et l'équipe. Si des données personnelles ont pu être consultées, prévenir aussi le DPO.
3. **Créer un nouveau secret** avec des droits minimaux, stocké dans un gestionnaire de secrets, puis redéployer.
4. **Chercher un usage frauduleux** : examiner les journaux d'accès entre la date du commit et la révocation (adresses IP, horaires et actions inhabituels).
5. **Retirer le secret du code** et vérifier avec gitleaks.
6. **Faire un retour d'expérience** et ajouter un contrôle automatique.

**Faut-il réécrire l'historique Git ?**

| Avantages | Risques | Ce que cela ne résout pas |
|---|---|---|
| Le secret n'apparaît plus dans le dépôt. | Il faut un push forcé, interdit sur `main`. Les identifiants des commits changent, ce qui perturbe les PR ouvertes et les copies locales. | Le secret reste dans les clones, les forks et les caches. Sur un dépôt public, il faut le considérer comme volé. |

**Choix retenu** : révoquer et ne pas réécrire l'historique. Les empreintes des secrets révoqués sont déclarées dans `.gitleaksignore`.

### 3. Secrets externalisés

`app/config.py` lit maintenant les valeurs dans des variables d'environnement. `SECRET_KEY` est un secret de l'environnement GitHub `production`. Il est transmis au conteneur par `scripts/deploy.sh`, uniquement à l'étape de déploiement.

### 4. gitleaks en CI et avant chaque commit

**Le job échoue-t-il alors que les secrets sont retirés ?** Oui, dès que l'historique complet est analysé : le secret est toujours dans le premier commit.

![gitleaks trouve encore le secret dans l'historique](docs/jour3/gitleaks-historique.png)

Après l'ajout de l'empreinte dans `.gitleaksignore`, l'analyse locale passe :

![gitleaks après déclaration de l'empreinte](docs/jour3/gitleaks-apres-ignore.png)

Sur une PR, l'action gitleaks n'analyse que les commits de la PR. L'historique complet est analysé chaque lundi ou à la demande. C'est ce lancement manuel qui a révélé la clé de la ligne 9 :

![Échec de gitleaks en CI sur l'historique complet](docs/jour3/gitleaks-ci-echec.png)

J'ai ajouté cette seconde empreinte, et l'analyse complète passe désormais (voir partie 9).

**Avant le commit** : un faux jeton `ghp_` est refusé par le hook pre-commit.

![Commit du faux jeton refusé](docs/jour3/faux-jeton-refuse.png)

**Au moment du push** : Secret Protection et Push protection sont actifs sur le dépôt (ils l'étaient déjà par défaut). GitHub peut ainsi bloquer un secret reconnu, même si le hook local a été contourné.

![Secret Protection et Push protection activés](docs/jour3/push-protection.png)

### 5. Durcissement des workflows

| Mesure | Risque couvert |
|---|---|
| `permissions: {}` par défaut, puis droits job par job | Un job compromis ne peut faire que ce qui lui est permis. |
| `persist-credentials: false` | Le jeton GitHub ne reste pas sur la machine après le `checkout`. |
| Toutes les actions épinglées par SHA | Un tag peut être déplacé vers du code malveillant, pas un SHA. |
| Aucun `${{ github.event... }}` dans les `run:` | Évite l'injection de commandes, par exemple via un titre de PR. |
| Dependabot chaque semaine, avec un délai de 7 jours | Les mises à jour sont proposées, sans adopter une version publiée la veille et peut-être piégée. |

L'épinglage n'est pas théorique : en mars 2026, la plupart des tags de l'action Trivy ont été détournés vers un logiciel voleur d'identifiants (CVE-2026-33634).

### 6. Pipeline de sécurité

| Job | Outil | Bloquant |
|---|---|---|
| `Secrets (gitleaks)` | gitleaks | Oui |
| `SAST (Semgrep)` | Semgrep, résultats dans Code scanning | Non |
| `Bandit` | Bandit, à partir de la sévérité moyenne | Oui |
| `Dépendances (pip-audit et Trivy)` | pip-audit et Trivy | Oui |
| `Image (Trivy et SBOM)` | Trivy, et SBOM CycloneDX conservé 90 jours | Oui |

![Contrôles obligatoires sur main](docs/jour3/checks-obligatoires.png)

![SBOM archivé](docs/jour3/sbom.png)

### 7. Problèmes détectés sur le code de départ

Le pipeline échoue, comme attendu. J'ai fusionné cette PR avant de rendre les contrôles obligatoires, pour pouvoir les activer sur `main`.

![Pipeline en échec sur le code de départ](docs/jour3/pr29-echec.png)

**Dans le code**

| Outil et règle | Fichier | Sévérité | Problème |
|---|---|---|---|
| Bandit B608, Semgrep `tainted-sql-string` | `app/routes.py`, ligne 69 | Moyenne (Semgrep : Error) | Injection SQL dans la recherche |
| Bandit B506, Semgrep `avoid-pyyaml-load` | `app/routes.py`, ligne 77 | Moyenne (Semgrep : Error) | Import YAML permettant d'exécuter du code |
| Bandit B104, Semgrep `avoid_app_run_with_bad_host` | `wsgi.py`, ligne 6 | Moyenne (Semgrep : Warning) | Serveur de développement ouvert sur toutes les interfaces |

En relisant `wsgi.py`, j'ai aussi corrigé `debug=True` sur la même ligne, que ces deux outils n'ont pas signalé.

**Dans les dépendances** (`requirements.txt`, pip-audit : 14 vulnérabilités distinctes)

| Bibliothèque | Version | Identifiants | Corrigé à partir de |
|---|---|---|---|
| Werkzeug | 3.0.3 | PYSEC-2026-1860, 2044, 2045, 2046, 2320, 3417, 4312 | 3.1.9 |
| Jinja2 | 3.1.4 | PYSEC-2026-1471, 1472, 1475 | 3.1.6 |
| requests | 2.31.0 | PYSEC-2026-1872, 1873, 2275 | 2.33.0 |
| Flask | 3.0.3 | PYSEC-2026-2151 | 3.1.3 |

pip-audit n'affiche pas la sévérité. Trivy, limité aux failles hautes et critiques, n'a rien signalé sur ces fichiers : c'est pourquoi les deux outils se complètent.

**Dans l'image** (Trivy : 11 signalements de sévérité haute, aucun critique)

Ils viennent tous des paquets Debian de l'image de base, pas de mon code. Exemples : CVE-2026-136270 (`libc-bin`), CVE-2026-124709 (OpenSSL), CVE-2026-150246 (`passwd`).

**Dans la configuration** (Semgrep : 11 avertissements)

- 8 actions référencées par un tag au lieu d'un SHA
- 3 entrées Dependabot sans délai d'attente (*cooldown*)

<details>
<summary>Captures des résultats détaillés</summary>

![Bandit](docs/jour3/ci-bandit.png)

![pip-audit](docs/jour3/ci-pip-audit.png)

![Trivy sur l'image, début](docs/jour3/ci-trivy-image-1.png)

![Trivy sur l'image, fin](docs/jour3/ci-trivy-image-2.png)

![Alertes Semgrep, début](docs/jour3/semgrep-1.png)

![Alertes Semgrep, fin](docs/jour3/semgrep-2.png)

</details>

### 8. Corrections et tests de non-régression

J'ai écrit les tests d'abord (commit `61fec7b`), constaté leur échec, puis corrigé le code (commit `09420bc`).

| Faille | Danger | Correction | Test |
|---|---|---|---|
| Injection SQL | Le texte recherché est exécuté comme du SQL et permet de lire toute la table. | Requête paramétrée avec `?` | `test_recherche_injection_sql` |
| Import YAML | Un document piégé peut lancer des commandes sur le serveur. | `yaml.safe_load`, et réponse 400 si le document est refusé | `test_import_yaml_dangereux_refuse` |
| Serveur de développement | `debug=True` peut permettre d'exécuter du code, et `0.0.0.0` l'expose au réseau. | Pas de debug, écoute sur `127.0.0.1` | `test_serveur_de_developpement` |

Un quatrième test, `test_import_yaml_valide`, vérifie que l'import normal fonctionne toujours.

**Avant correction : 3 échecs**

![Tests en échec sur l'ancien code](docs/jour3/tests-avant.png)

**Après correction : 12 tests réussis, plus aucune alerte Bandit**

![Tests réussis sur le nouveau code](docs/jour3/tests-apres.png)

![Bandit sans alerte](docs/jour3/bandit-apres.png)

### 9. Mise à jour des dépendances et de l'image

Flask 3.1.3, Werkzeug 3.1.9, Jinja2 3.1.6, PyYAML 6.0.4 et requests 2.34.2. Dans le Dockerfile, `apt-get upgrade` installe les correctifs des paquets Debian.

![pip-audit sans vulnérabilité](docs/jour3/pip-audit-apres.png)

**Résultat** : tous les contrôles passent sur la PR, l'analyse complète de `main` aussi, et les 14 alertes Semgrep sont fermées.

![PR de correction au vert](docs/jour3/pr-securite-verte.png)

![Analyse complète de main au vert](docs/jour3/scan-complet-vert.png)

![Alertes Semgrep résolues](docs/jour3/semgrep-apres.png)

### 10. Exception documentée

Il ne reste aucune vulnérabilité bloquante. `.trivyignore` contient donc une exception **fictive**, pour montrer le format : identifiant, justification, validation et expiration au 2027-01-16, soit 30 jours (règle R8). Après cette date, Trivy n'en tient plus compte.

### 11. Matrice de conformité PSSI

| Règle | Contrôle automatisé | Où dans le pipeline | Preuve produite | Limite ou risque résiduel |
|---|---|---|---|---|
| **R1** Aucun secret | gitleaks, Push protection de GitHub | Hook pre-commit, push, job `Secrets` | Log du job, `gitleaks-results.sarif`, capture du commit refusé | Les anciens secrets restent dans l'historique. Le hook local peut être contourné. La révocation sous 24 h reste manuelle. |
| **R2** Revue et approbation | **Partiellement couverte** : PR obligatoire, approbation de la production | Ruleset de `main`, environnement `production` | Historique des PR et des déploiements | Seul sur le dépôt, je suis auteur et approbateur : la règle de la personne distincte n'est pas respectée. *Proposition* : un second membre, 1 approbation obligatoire et `Prevent self-review`. |
| **R3** Pas de faille haute ou critique corrigible | pip-audit, Trivy, Dependabot | Jobs `Dépendances` et `Image` | Logs, PR Dependabot | Une faille publiée après le déploiement n'est vue qu'au prochain scan (hebdomadaire). |
| **R4** Analyse à chaque modification | Bandit (bloquant), Semgrep (rapport) | Jobs `Bandit` et `SAST` | Logs, onglet Code scanning | Semgrep n'est pas bloquant. *Proposition* : bloquer sur ses alertes de niveau Error. |
| **R5** Image minimale, non root et analysée | **Partiellement couverte** : `python:3.12-slim`, UID 10001, Trivy | Dockerfile, job `Image` | Log Trivy | L'image analysée n'est pas celle qui est publiée : `cd.yml` la reconstruit, avec un cache qui peut garder d'anciens paquets. *Proposition* : lancer Trivy dans `cd.yml`, avant la publication. |
| **R6** SBOM par version | **Partiellement couverte** : SBOM CycloneDX | Job `Image` | Artefact `sbom` (90 jours) | Généré sur les PR et sur `main`, pas sur les tags de version. *Proposition* : le générer dans `cd.yml` et le joindre à la release. |
| **R7** Moindre privilège et coffre à secrets | `permissions: {}`, droits par job, secret d'environnement | Tous les workflows | Fichiers de workflow | Les droits ne sont pas vérifiés automatiquement. GitHub Secrets n'offre pas de rotation automatique. |
| **R8** Dérogations limitées à 30 jours | Date `exp:` dans `.trivyignore` | Jobs `Dépendances` et `Image` | Fichier versionné, revu en PR | La durée de 30 jours et l'accord du RSSI ne sont pas contrôlés automatiquement. |
| **R9** Tests dynamiques en recette | **Non couverte au Jour 3** (voir la mise à jour au Jour 4) | – | – | Seul un test de fumée vérifie la recette. *Proposition* : un scan DAST (OWASP ZAP) entre la recette et la production, prévu au Jour 4. |
| **R10** Preuves conservées 90 jours | `retention-days: 90` pour le SBOM, rétention GitHub pour les logs | `security.yml`, réglages du dépôt | Artefacts et logs | Tout est supprimé ensuite. *Proposition* : exporter les preuves vers un stockage externe. |

**Bilan** : R1, R3, R4, R7, R8 et R10 sont couvertes avec des limites, R2, R5 et R6 le sont partiellement, et R9 n'est pas encore couverte.

### 12. Difficultés rencontrées

- **Résultats différents entre mon poste et la CI** : les deux versions de gitleaks n'ont pas la même règle AWS. Il faut fixer les versions et croiser les outils.
- **Erreurs dans les fichiers YAML** (`permissions` mal écrit, job mal aligné) : la CI ne les détecte pas. Un contrôle `actionlint` serait utile.
- **Failles venant de l'image de base** : même avec un code corrigé, l'image restait vulnérable à cause des paquets Debian.

## Jour 4 – DAST, non-régression, performance du pipeline

### 1. DAST avec OWASP ZAP

Le workflow `dast.yml` se lance après chaque CD réussi (`workflow_run`), ou à la main. Il construit et démarre l'application sur le runner (recette simulée), crée une tâche de test, lance le scan ZAP *baseline*, puis archive les rapports HTML et JSON 90 jours (règle R10).

Si le CD n'a pas réussi, le job est ignoré : c'est ce qui s'est passé pour DAST #2 et #4, déclenchés par des CD annulés.

**Premier scan** : 1 alerte FAIL et 3 WARN, le job échoue.

![Scan ZAP en échec](docs/jour4/zap-avant-job.png)

![Alertes du premier scan](docs/jour4/zap-avant-log.png)

**Décisions dans `zap-rules.tsv`**

| Alerte ZAP | Règle | Décision | Justification |
|---|---|---|---|
| X-Content-Type-Options manquant | 10021 | FAIL | Sans `nosniff`, un navigateur peut interpréter une réponse JSON comme du HTML ou du script. Faille facile à corriger : la règle R3 interdit de livrer une faille corrigeable. |
| Content Security Policy absente | 10038 | FAIL (au lieu de WARN) | Pour une API qui ne renvoie que du JSON, `default-src 'none'` ne casse rien et bloque tout contenu actif. Gratuit à corriger, donc bloquant. |
| Permissions-Policy absente | 10063 | WARN | Concerne surtout les pages HTML (caméra, micro). Risque faible pour une API JSON : corrigé, sans bloquer. |
| Cross-Origin-Resource-Policy absente | 90004 | WARN | Empêche un autre site de lire les réponses. Risque faible ici : corrigé, sans bloquer. |
| Contenu stockable en cache | 10049 | IGNORE | Les réponses sont en `Cache-Control: no-store` après correction. |

### 2. Corrections et test de non-régression

Une fonction `@app.after_request` dans `app/__init__.py` ajoute à toutes les réponses : `X-Content-Type-Options`, `Content-Security-Policy`, `Cache-Control`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy` et `Cross-Origin-Resource-Policy`.

`tests/test_en_tetes.py` vérifie ces en-têtes sur 5 routes, dont une route inexistante (erreur 404). Sans la correction, les 5 tests échouent ; avec, ils passent.

**Après correction** : `FAIL-NEW: 0`, et le job réussit.

![Scan ZAP réussi après correction](docs/jour4/zap-apres-log.png)

Il reste un avertissement accepté : 10055 (directive CSP sans valeur de repli), relevé sur des pages 404 qui n'existent pas dans l'API. Risque faible, il ne bloque pas.

### 3. IAST pédagogique

**Fonctionnement**
1. **Puits instrumenté** : la connexion SQL est remplacée par une sonde qui observe chaque appel à `execute()`.
2. **Marqueur** : le test envoie une valeur reconnaissable, `ZZTAINTZZ`, dans les entrées (titre, recherche, import).
3. **Flux** : si ce marqueur apparaît dans le *texte* de la requête SQL, l'entrée y a été collée sans paramétrage.
4. Dans une requête paramétrée, il reste dans les paramètres, et la sonde ne voit rien.
5. Sur le code de départ, seule la recherche échoue : c'est l'injection SQL corrigée au Jour 3.

**Sur le code de départ (commit `59dfe93`) : 1 échec.** La requête fautive est visible : `WHERE title LIKE '%ZZTAINTZZ%'`.

![Test IAST en échec sur le code de départ](docs/jour4/iast-avant.png)

**Sur le code corrigé : 3 réussites.**

![Test IAST réussi sur le code corrigé](docs/jour4/iast-apres.png)

**Ce que ce test ne peut pas détecter**
- **L'import YAML dangereux** : le danger est dans `yaml.load`, pas dans une requête SQL. Le marqueur arrive bien en paramètre, donc le test passait alors que la faille existait.
- **La configuration** : `debug=True`, l'écoute sur `0.0.0.0` et les en-têtes manquants ne passent par aucune requête SQL.
- **Les secrets** dans le code et les **dépendances vulnérables**.
- **Le code non exercé** : seules 3 routes sont appelées, et seul `execute()` est instrumenté.

C'est la limite de l'IAST : il ne voit que le code exercé par les tests, et seulement les points sensibles instrumentés. D'où l'intérêt de le combiner au SAST, au DAST et à la SCA.

### 4. Performance du pipeline

| Workflow | Durée avant | Optimisation | Durée après |
|---|---|---|---|
| CI | 55 s | `timeout-minutes` sur chaque job (`concurrency` existait déjà) | 41 s (CI #77) |
| Sécurité | 51 s | `concurrency` sur les PR, `timeout-minutes` sur chaque job | 47 s |
| CD | 1 min 43 s | aucune | 1 min 32 s |
| DAST | 1 min 41 s | `concurrency` et `timeout-minutes`, présents dès sa création | 1 min 34 s |

Pour le CI « après », je prends le CI #77 (sur une PR), car le CI #70 sur `main` est resté bloqué puis a été annulé.

**Analyse.** Les écarts de quelques secondes viennent surtout des variations entre les machines de GitHub, pas des optimisations. Leur vrai gain est ailleurs :
- **`concurrency`** : un nouveau push sur une PR annule les exécutions devenues inutiles. Lors du test, Sécurité #49 et CI #76 ont été arrêtés après 28 s et 13 s, ce qui a libéré les runners. Sur `main`, rien n'est annulé, pour toujours garder un scan complet.
- **`timeout-minutes`** : un job bloqué s'arrête de lui-même au lieu de tourner jusqu'à 6 heures. Le CI #70, resté bloqué 5 min 34 s malgré trois annulations, montre que ce risque est réel.

**Pourquoi pas `paths-ignore` ?** Les checks de CI et de Sécurité sont obligatoires sur `main`. Une PR qui ne modifie que la documentation ne les déclencherait pas, et ne pourrait donc jamais être fusionnée.

![Durées avant optimisation](docs/jour4/durees-avant.png)

![Exécutions annulées par concurrency](docs/jour4/concurrency-annulation.png)

<details>
<summary>Captures des durées après optimisation</summary>

![Durées après optimisation](docs/jour4/durees-apres-1.png)

![Durées après optimisation, suite](docs/jour4/durees-apres-2.png)

</details>

### 5. Indicateurs DORA et SLO

Sortie de `python scripts/dora.py --jours 7` :

```
=== Indicateurs DORA sur 7 jours ===
Fréquence de déploiement : 12, soit 1.71 par jour
Délai de mise en production : médiane 4.6 min
Taux d'échec des changements : 29 % (2 rollback(s))
Temps de restauration (rollback) : médiane 0.7 min

=== Performance de la CI (79 exécutions) ===
Durée médiane : 0.6 min, p95 : 1.1 min
Taux de succès : 90 %
SLO 95 % des CI < 10 min : respecté
```

**Critique des hypothèses**

| Indicateur | Hypothèse du script | Pourquoi ce n'est pas réaliste ici |
|---|---|---|
| Fréquence (1,71 par jour) | Un déploiement = un CD réussi | Chaque fusion compte, même un rapport en Markdown, et une relance (*Re-run*) compte deux fois. On compte des exécutions, pas des mises en production utiles. |
| Délai (4,6 min) | Date du commit → fin du CD | Pour une fusion, le commit est créé au moment de la fusion. Le temps de développement et de revue de la PR n'est pas compté : le délai réel est sous-estimé. |
| Taux d'échec (29 %) | Un échec = un CD en échec ou un rollback | Mes 2 exécutions de rollback étaient des exercices, pas des incidents. Et un CD en échec signifie que le changement n'a pas été livré : ce n'est pas un échec en production au sens de DORA. À l'inverse, un bug découvert en production sans rollback ne serait pas compté. Les rollbacks sont aussi ajoutés au numérateur sans l'être au dénominateur. |
| Restauration (0,7 min) | Durée du workflow de rollback | La détection et la décision ne sont pas comptées. Lors de l'exercice du Jour 2, 51 s se sont écoulées entre la décision et le test réussi, dont une bonne part d'attente d'approbation. |
| Taux de succès de la CI (90 %) | Tout ce qui n'est pas un succès est un échec | Il inclut des échecs **volontaires** (test cassé du Jour 1) et des exécutions **annulées** par `concurrency`, qui ne sont pas des défaillances. |

**Pour une vraie équipe**
- Compter un déploiement à partir des déploiements réellement faits en production (API Deployments de GitHub), et non des exécutions du workflow.
- Mesurer le délai depuis le **premier commit** de la PR.
- Relier les échecs aux **incidents réels** (outil de supervision ou d'astreinte), et exclure les exercices.
- Mesurer la restauration depuis le **début de l'incident**, détection comprise.
- Calculer sur au moins 90 jours, avec plusieurs personnes : 7 jours d'un projet seul ne sont pas représentatifs.

**SLO du pipeline** : 95 % des CI en moins de 10 minutes, respecté largement (p95 = 1,1 min). Le taux de succès hors échecs légitimes n'est pas calculé par le script, car il ne distingue pas les échecs volontaires.

### 6. Analyse de cause d'un échec

**1. Symptôme**

Workflow **Sécurité #14**, lancé à la main sur `main` (17 décembre). Job **Secrets (gitleaks)**, étape gitleaks : « Gitleaks detected secrets », règle `aws-access-token`, commit `59dfe93`, fichier `app/config.py`, ligne 9.

![Échec de gitleaks sur l'historique complet](docs/jour3/gitleaks-ci-echec.png)

Le même jour, sur mon poste, `gitleaks git -v` affichait `no leaks found`.

**2. Composant défaillant**

**Outil et configuration** : pas le code actuel. Le secret avait déjà été retiré du code.

**3. Les cinq pourquoi**

1. *Pourquoi le job a-t-il échoué ?* Parce que gitleaks a trouvé une clé au format AWS dans l'historique.
2. *Pourquoi la trouvait-il alors qu'elle n'était plus dans le code ?* Parce que le scan complet lit tout l'historique Git, et que la clé est restée dans le premier commit.
3. *Pourquoi n'était-elle pas déclarée comme révoquée dans `.gitleaksignore` ?* Parce que mon analyse locale ne l'avait pas détectée, donc je n'avais déclaré que la clé de la ligne 10.
4. *Pourquoi l'analyse locale ne l'a-t-elle pas détectée ?* Parce que j'utilisais la dernière version de gitleaks (image Docker `latest`), alors que l'action GitHub utilisait la 8.24.3. Leurs règles AWS diffèrent : la plus récente ignore les clés contenant `0` ou `1`, comme la clé fictive de la ligne 9.
5. *Pourquoi deux versions différentes ?* **Cause principale** : la version de gitleaks n'était pas fixée de façon identique sur le poste et dans la CI. Une image `latest` change sans prévenir.

**4. Correction et contrôle ajouté**

- **Correction** : j'ai traité la clé de la ligne 9 comme un secret exposé (révocation, selon la procédure du Jour 3) et ajouté son empreinte dans `.gitleaksignore`. Le scan complet est revenu au vert (Sécurité #25).
- **Contrôle ajouté** : le hook pre-commit utilise une version fixée (`v8.30.1`), et le scan complet de l'historique tourne chaque semaine et à la demande, ce qui a permis de détecter l'écart.
- **À faire** : utiliser la même version partout, en remplaçant `latest` par une version précise dans la commande Docker, et aligner la version de l'action GitHub sur celle du hook.

### 7. Mise à jour de la matrice PSSI

La règle **R9** (tests dynamiques en recette) est désormais **partiellement couverte** :
- **Contrôle** : scan ZAP *baseline*, avec des règles FAIL, WARN ou IGNORE justifiées.
- **Preuve** : rapports HTML et JSON archivés 90 jours.
- **Limite** : comme demandé dans le TP, le DAST tourne **après** le workflow CD, donc après la production approuvée. Il ne bloque pas une mise en production, il la signale. *Proposition* : lancer ZAP dans `cd.yml`, entre `deploy-recette` et `deploy-production`, pour qu'un échec empêche la production. Le *full scan* (attaques actives) pourrait aussi être planifié la nuit en recette.

**Nouveau bilan** : R1, R3, R4, R7, R8 et R10 sont couvertes avec des limites, et R2, R5, R6 et R9 le sont partiellement.

### 8. Difficultés rencontrées

- **Approbation de production impossible** : le bouton *Review deployments* n'apparaissait plus après la modification des approbateurs pendant une exécution. Annuler puis relancer le CD a corrigé le problème.
- **Exécution bloquée** : le CI #70 est resté en cours malgré trois annulations, d'où l'intérêt de `timeout-minutes`.
- **File d'attente des runners** : avec les PR Dependabot, les checks ont parfois attendu plusieurs minutes avant de démarrer.
- **Fichier de règles ZAP** : le format exige de vraies tabulations, qu'un copier-coller remplace souvent par des espaces.
