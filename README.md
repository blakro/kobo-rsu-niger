# kobo-rsu-niger

> Voir aussi [`rsu-dedup-django`](https://github.com/blakro/rsu-dedup-django) :
> la déduplication d'identité de ce dépôt reprise en application Django, avec
> écran d'arbitrage des paires suspectes.

Chaîne complète de collecte ménage sous **KoBoToolbox**, conçue pour un
Registre Social Unifié en contexte nigérien : formulaire XLSForm, extraction
par l'API v2, contrôles qualité quotidiens et déduplication d'identité adaptée
aux formes onomastiques sahéliennes.

Le dépôt est autonome : la déduplication tourne sur un jeu d'essai intégré,
sans compte KoBo ni jeton d'API. Python 3.11 ou plus récent.

```bash
pip install -r requirements.txt
python scripts/build_xlsform.py      # produit form/rsu_menage_niger.xlsx
python scripts/build_communes.py     # produit data/communes.csv
python scripts/dedup_menages.py --demo
```

## Ce que couvre le formulaire

125 lignes de questionnaire, 9 sections, 228 modalités de réponse.

| Section | Contenu |
|---|---|
| 0 | Code agent, consentement éclairé, sortie propre en cas de refus |
| 1 | Cascade région → département → commune, village, grappe, GPS |
| 2 | Chef de ménage : état civil, pièce d'identité, téléphone, clé de rapprochement |
| 3 | Roster des membres en groupe *repeat*, œdèmes pour les moins de 5 ans, PB de 6 à 59 mois |
| 4 | Statut de résidence : PDI, réfugié, retourné, ménage hôte |
| 5 | Habitat, WASH, biens durables, cheptel converti en UBT |
| 6 | Sources de revenu, stock céréalier, repas de la veille, stratégies d'adaptation |
| 7 | Trois besoins prioritaires, accès au *mobile money* |
| 8 | Score de vulnérabilité provisoire et validation par l'agent |

Le formulaire compile sans erreur sous `pyxform` / ODK Validate. Les tests le
jouent aussi du début à la fin dans JavaRosa, le moteur d'ODK Collect et de
KoboCollect : cascade administrative, sortie sur refus, valeurs refusées,
dépistage nutritionnel, score.

## Les choix qui comptent

**Cascade administrative en deux temps.** Les 8 régions, les 63 départements et
les 4 villes à statut particulier (Niamey, Maradi, Tahoua, Zinder) sont dans la
feuille `choices`. Les 266 communes passent par un fichier média externe
(`select_one_from_file communes.csv`) : le référentiel communal bouge, et il ne
doit pas obliger à redéployer le formulaire à chaque correction.

**Un seul référentiel, avec les codes officiels.** Formulaire et fichier média
sont générés depuis
[`data/referentiel_administratif.csv`](data/referentiel_administratif.csv) : ils
ne peuvent pas se contredire. Les codes sont les *P-codes* d'OCHA (`NE006` →
`NE006008` → `NE006008004`), ceux des jeux de données humanitaires sur le Niger.
Une enquête se croise donc directement avec la pluviométrie ou les dégâts
d'inondation par département, par exemple ceux de
[`niger-flood-early-warning`](https://github.com/blakro/niger-flood-early-warning).

**Agrégats calculés par indicateurs, pas par prédicats.** Les expressions du
type `count(${membres}[${m_age} < 5])` fonctionnent dans Enketo et cassent dans
ODK Collect. Chaque agrégat repose ici sur un indicateur binaire calculé dans le
*repeat*, puis sommé — plus verbeux, mais identique sur les deux moteurs.

**Contraintes calées sur le terrain, pas sur la théorie.** Taille de ménage
plafonnée à 40 avec message invitant l'agent à vérifier s'il n'a pas devant lui
une concession regroupant plusieurs ménages. Périmètre brachial borné à
60-250 mm, seuil MAS à 115 mm déclenchant une note de référencement CRENAS. Il
n'est mesuré que de 6 à 59 mois, la tranche d'âge où ce seuil est défini : un
nourrisson de deux mois en bonne santé est souvent en dessous. « Aucun » ne peut
pas être coché avec une autre réponse.
Numéros de téléphone à 8 chiffres commençant par 7, 8 ou 9. Âge du chef de
ménage à partir de 12 ans, parce que les ménages dirigés par un mineur existent
et qu'une borne à 18 ans les effacerait des données.

**Date de naissance conditionnelle.** Une grande partie des répondants ne
connaît pas sa date de naissance exacte. Le formulaire demande d'abord si elle
est connue, puis bascule vers l'âge déclaré. L'âge sert ensuite au
rapprochement avec une tolérance de ±3 ans, précisément parce qu'il est estimé.

**Score affiché mais explicitement provisoire.** Voir
[`docs/scoring.md`](docs/scoring.md) : l'indice implémenté est additif et
transparent, ce n'est pas un PMT. Un PMT opérationnel se dérive d'une régression
sur données de consommation (ECVMA / EHCVM, INS Niger), et le score définitif
doit être recalculé au niveau central, jamais sur le terminal de l'agent.

## Extraction et contrôle qualité

`kobo_export.py` interroge l'API v2 (`/api/v2/assets/{uid}/data/`), suit la
pagination, réessaie après une coupure réseau, sépare la table ménage de la table
membres, écrit en CSV et en SQLite. Il produit aussi un fichier `rsu_dedup_*.csv`
que la commande `importer_kobo` de
[`rsu-dedup-django`](https://github.com/blakro/rsu-dedup-django) lit tel quel.

> Les exports contiennent des noms, des téléphones et des positions GPS. Le
> dossier `exports/` est exclu du dépôt par `.gitignore` : il doit le rester.

Configuration par variables d'environnement, jamais de jeton en dur :

```bash
export KOBO_SERVEUR="https://eu.kobotoolbox.org"   # ou https://kf.kobotoolbox.org
export KOBO_TOKEN="..."
export KOBO_ASSET_UID="aXXXXXXXXXXXXXXXXXXXXX"
python scripts/kobo_export.py --depuis 2026-08-01
```

Le serveur UE succède à `kobo.humanitarianresponse.info`, transféré par OCHA
en 2023. L'API v1 a été supprimée en juin 2026.

Cinq contrôles tournent à chaque extraction : clés ménage en collision, écart
entre taille déclarée et nombre de membres saisis, téléphones partagés entre
ménages, entretiens bouclés en moins de dix minutes ventilés par agent, cas de
MAS à rapprocher des fiches de référencement. Les refus de consentement en sont
exclus : une fiche vide de deux minutes n'est pas une anomalie.

## Déduplication d'identité

Le vrai risque n'est pas la duplication technique — KoBo gère les identifiants
de soumission — mais le même ménage enrôlé deux fois, par deux agents, sous deux
orthographes.

`dedup_menages.py` normalise (variantes de transcription Mohamed / Mahamadou /
Mahamane, particules Ag et Ould, apostrophes, consonnes géminées, accents
perdus), puis compare les fiches en deux passes :

1. même commune, même sexe, nom proche à l'oreille ;
2. même téléphone ou même pièce d'identité, quelle que soit la commune, pour les
   ménages déplacés enrôlés à deux endroits.

Chaque paire reçoit un score et ses motifs ; celles qui dépassent 55 forment la
liste à arbitrer.

| Jeu d'essai | Score |
|---|---|
| Même ménage, deux orthographes, deux agents | 100, signalé |
| Deux coépouses déclarées séparément | 98, signalé |
| Ménage déplacé, enrôlé à Bosso puis à Diffa | 66, signalé par le téléphone |
| Frères de même patronyme, même village | 26, écarté |
| Homonyme dans une autre région | jamais comparé |

**Aucune fusion automatique.** Une fusion erronée exclut un ayant droit d'un
transfert monétaire. Le script signale, l'arbitrage reste humain.

## Structure

```
form/rsu_menage_niger.xlsx           XLSForm prêt à téléverser
data/referentiel_administratif.csv   régions, départements et communes, codes officiels
data/communes.csv                    fichier média du formulaire, généré
scripts/referentiel.py               lecture et vérification du référentiel
scripts/build_xlsform.py             génère le XLSForm (le classeur n'est pas édité à la main)
scripts/build_communes.py            génère le fichier média communal
scripts/kobo_export.py               extraction API v2 + contrôles qualité
scripts/dedup_menages.py             déduplication d'identité
docs/scoring.md                      note méthodologique : score et pondérations
tests/                               tests automatiques
```

Le classeur Excel n'est jamais modifié directement : il est généré par script.
Un XLSForm édité à la main devient en trois semaines un fichier dont personne
ne sait quelle version est déployée.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

Cent tests environ : référentiel, formulaire, extraction, déduplication. L'API
KoBo y est simulée, avec des réponses en texte comme celles du vrai serveur. Les
deux tests qui jouent le formulaire demandent un JDK 11 ou plus récent et sont
ignorés sans lui. Ils tournent aussi sur GitHub à chaque modification, avec une
vérification que le classeur et `communes.csv` livrés correspondent bien à ce que
les scripts génèrent.

## Déploiement

1. Sur KoBoToolbox : **Nouveau projet → Téléverser un XLSForm**, choisir
   `form/rsu_menage_niger.xlsx`.
2. Dans **Paramètres → Fichiers média**, ajouter `data/communes.csv`.
   Sans ce fichier, la question « Commune » reste vide.
3. Déployer, puis tester le formulaire web avant toute formation d'agents.
4. Vérifier sur un terminal Android réel avec ODK Collect : le comportement des
   groupes *repeat* et de la géolocalisation diffère du navigateur.

## Limites assumées

- **Version monolingue française.** Les colonnes `label::Haoussa (ha)` et
  `label::Zarma (dje)` sont la première chose à ajouter, mais une traduction de
  questionnaire se fait avec les agents en atelier, pas au bureau. Une
  traduction approximative des modalités de sécurité alimentaire produit des
  données inexploitables.
- **Découpage administratif** issu de la loi de 2011, repris des limites
  administratives publiées par OCHA
  ([HDX](https://data.humdata.org/dataset/niger-administrative-boundaries)), à
  revalider contre le référentiel officiel de l'INS avant un déploiement.
- **Pondérations du score** provisoires et documentées comme telles.
- **Doublons encore invisibles** : ceux de deux communes différentes sans
  téléphone ni pièce d'identité en commun, et les fiches où l'agent a inversé le
  nom et le prénom.
