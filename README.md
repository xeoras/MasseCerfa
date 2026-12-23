# CERFA Masse - remplissage en masse du CERFA 13948 (1301-SD)

Application Windows **autonome** (un seul `CerfaMasse.exe`, aucun prérequis) qui génère **un PDF CERFA 13948\*06
par ligne d'un fichier Excel** (attestation simplifiée TVA 10 % - travaux, ex. climatisation).
100 % local et hors ligne : aucune donnée ne quitte le poste (RGPD), aucun appel réseau.

![Écran principal de CERFA Masse](docs/img/06_resultat.png)

📘 **[Manuel utilisateur détaillé](docs/MANUEL_UTILISATEUR.md)** (avec captures) - également en PDF dans les
[releases](https://github.com/xeoras/MasseCerfa/releases/latest) (`CerfaMasse_Manuel_Utilisateur.pdf`).

## Utilisation (opérateur)

1. **Excel** : « Choisir… » puis l'onglet. « Créer un Excel d'exemple… » génère un classeur prêt à remplir
   (colonnes du profil, listes Oui/Non, codes postaux en texte).
2. **Modèle CERFA** : le CERFA 13948\*06 officiel est intégré. Le mode « Automatique » remplit les champs AcroForm
   s'ils existent, sinon dessine texte/croix aux coordonnées (PDF aplatis). « Autre PDF… » permet d'utiliser un autre PDF.
3. **Profil** : le mapping par défaut est chargé. « Charger… », « Éditer (JSON)… », « Enregistrer sous… »,
   « Profil par défaut », et **« Calibrage… »** pour ajuster les positions.
4. **Sortie** : dossier, modèle de nom (`CERFA_13948_{Nom}.pdf` ; `{Prénom}`, `{ligne}`, tout en-tête Excel ou id de champ),
   option « Aplatir » (PDF non modifiable), option « Écraser » (sinon `_2`, `_3`… sur doublon).
5. **Aperçu** d'une ligne (ex. 2) puis **Lancer** : barre de progression, **Annuler**, résultat et lignes en erreur
   dans l'IHM + `rapport_erreurs.csv` dans le dossier de sortie.

## Colonnes Excel attendues (profil par défaut)

Les en-têtes sont reconnus sans tenir compte de la casse, des accents, des espaces ni de `_`.
Les cases à cocher se renseignent par **une colonne Oui/Non** (acceptés : Oui/Non, O/N, 1/0, X, Vrai/Faux).
Tout est **obligatoire** par défaut (sauf `required: false` dans le profil).

| Cadre | Colonnes |
|---|---|
| ① Identité | Nom, Prénom, Adresse, Code postal, Commune |
| ② Nature du local (1 seule case à Oui) | Maison ou immeuble individuel, Immeuble collectif, Appartement individuel, Autre local d'habitation (+ **Autre local - précision** si Oui) |
| ② Travaux réalisés dans (1 seule) | Local à usage d'habitation, Pièces d'habitation, Parties communes (+ **Millièmes** si Oui), Local transformé en habitation |
| ② Adresse des travaux | Adresse des travaux, Commune des travaux, Code postal des travaux |
| ② Qualité (1 seule) | Propriétaire, Locataire, Autre qualité (+ **Autre qualité - précision** si Oui) |
| ③ Nature des travaux | Pas d'impact gros oeuvre, Max 5 éléments second oeuvre, Planchers, Huisseries extérieures, Cloisons intérieures, Installations sanitaires et plomberie, Installations électriques, Système de chauffage (0 à 5 à Oui), Surface plancher < 10 %, Pas de surélévation, Qualité énergétique, Travaux induits |
| ④ Signature | Lieu, Date (vide = date du jour ; format JJ/MM/AAAA ; signature laissée vierge) |

Remarques :
- Seules les pages 1-2 du CERFA sont produites (pages 3-4 = notice).
- La case « Qualité énergétique » (taux 5,5 %) **ne concerne pas** la climatisation/PAC air-air : mettre `Non`.
- Les champs « adresse des travaux » sont obligatoires ; pour les rendre facultatifs, mettre `"required": false` dans le profil.
- Codes postaux et téléphones sont lus comme texte : zéros initiaux conservés (un code à 4 chiffres numériques est complété à 5).

## Rapport d'erreurs

Une ligne en erreur **ne bloque jamais le lot**. `rapport_erreurs.csv` (séparateur `;`, UTF-8 avec BOM, ouvrable dans Excel) :
`ligne;champ;colonne;motif` (une ligne par problème : colonne manquante, date invalide, donnée obligatoire absente,
plusieurs cases cochées, etc.). Le fichier est créé à chaque lot (vide d'erreurs si tout est bon).

## Format du profil JSON

Voir [`profil_13948.json`](profil_13948.json) (copie de l'exemple intégré). Chaque champ :

```json
{ "id": "nom", "label": "Nom", "type": "text", "column": "Nom", "required": true,
  "acro": "a1", "page": 0, "rect": [77.84, 164.6, 269.42, 177.7] }
```

- `type` : `text`, `zip`, `phone`, `date`, `checkbox`.
- `column` : en-tête Excel. `fixed` : valeur fixe (colonne ignorée, ex. `"fixed": true` pour une case toujours cochée).
  `default` : valeur si la cellule est vide (`"today"` pour une date).
- `required_if` : id d'une case ; le champ n'est obligatoire que si elle est cochée. `max_len` : longueur max.
- `group` : groupe de cases (`groups` : `min`/`max` cases à Oui).
- `acro` / `acro_on` : nom du widget AcroForm et état « coché » (boutons radio). `page` + `rect` = [x0, y0, x1, y1] en
  **points PDF, origine en haut à gauche** (utilisés pour les PDF aplatis).
- Police : Helvetica ; `style.font_size` (10 par défaut), `size` par champ ; le texte est réduit pour tenir dans le cadre.

**Valeurs fixes par défaut** (ex. toujours « climatisation / ancienneté > 2 ans ») : ajouter `"fixed": true` au champ
concerné, ou bien renseigner la colonne avec `Oui`.

## Calibrage des coordonnées (sans recompiler)

« Calibrage… » ouvre le PDF avec une grille (10 pt / 50 pt) et tous les cadres de champs.
- Clic sur un cadre : sélection ; clic dans le vide : déplace le champ sélectionné ; glisser : déplace.
- Flèches du clavier (Maj ×5) ou boutons ▲◀▼▶ avec pas 0,1 / 0,5 / 1 / 5 pt ; saisie directe X/Y/Larg./Haut./Taille.
- « Aperçu du texte » dessine les valeurs de la ligne de test (ou des valeurs factices) en mode coordonnées.
- Enregistrer ensuite le profil (« Enregistrer sous… »). Un profil se recharge à tout moment.

## Ajouter un autre CERFA

Créer `%APPDATA%\CerfaMasse\catalogue\<mon_cerfa>\` (bouton « Dossier perso ») contenant `cerfa.pdf`, `profil.json` et
`cerfa.json` (`{"id": "...", "label": "...", "pdf": "cerfa.pdf", "profile": "profil.json"}`). Il apparaît dans la liste au
redémarrage. Voir `cerfa_catalog\13948_06` pour un exemple.

## Développement

Pré-requis : Python 3.12 (x64).

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python main.py                                  # lancer l'application
.\.venv\Scripts\python -m pytest tests -q                       # tests
.\.venv\Scripts\python tools\make_test_data.py                  # jeu de test -> jeu_de_test\
.\.venv\Scripts\python tools\generate_default_profile.py        # régénère le profil depuis le PDF officiel
.\.venv\Scripts\python tools\make_screenshots.py                # régénère les captures docs\img (Windows, écran réel)
.\.venv\Scripts\python tools\build_manual.py                    # manuel PDF depuis docs\MANUEL_UTILISATEUR.md
```

**Jeu de test** (`jeu_de_test\`) : `clients_test.xlsx` (5 lignes valides dont un doublon de nom et un nom à caractères
interdits, 6 lignes volontairement en erreur) et `cerfa_13948_aplati.pdf` (CERFA sans champs, pour tester le mode
coordonnées). Résultat attendu : 5 PDF, 6 erreurs listées dans `rapport_erreurs.csv`.

## Compilation de l'exécutable

```powershell
powershell -ExecutionPolicy Bypass -File .\build_exe.ps1
```

Le script crée le venv si besoin, installe les dépendances, lance les tests, puis PyInstaller
(`--onefile --noconsole --collect-data customtkinter --add-data cerfa_catalog`). Résultat : `dist\CerfaMasse.exe`
(Windows x64, ~80 Mo, SHA-256 affiché). Les réglages sont conservés dans `%APPDATA%\CerfaMasse\settings.json`.

## SmartScreen et antivirus (limites)

- L'exécutable **n'est pas signé** : Windows SmartScreen affiche « Windows a protégé votre ordinateur ».
  Cliquer **« Informations complémentaires » → « Exécuter quand même »**. Un fichier téléchargé peut aussi être
  débloqué via Propriétés → « Débloquer ».
- Les exécutables PyInstaller `--onefile` (auto-extraction dans `%TEMP%`) déclenchent parfois des **faux positifs**
  antivirus. Pour les réduire : signer l'exe avec un certificat de signature de code (idéalement EV), compiler soi-même
  depuis les sources, soumettre le fichier comme faux positif à l'éditeur de l'antivirus, ou déployer le mode
  `--onedir` (dossier) en alternative. Vérifier l'intégrité avec le SHA-256 fourni par `build_exe.ps1`.
- Le premier lancement est un peu lent (décompression).

## Arborescence et choix techniques

```
main.py                    point d'entrée
cerfa_masse/               logique métier (sans dépendance UI) + ui/
  profile.py transform.py  schéma/validation du profil ; conversions (dates, cases, zéros initiaux)
  excel_reader.py          lecture openpyxl (en-têtes normalisés)
  pdf_engine.py            PyMuPDF : AcroForm, superposition, aplatissement, rendu PNG
  batch.py                 validation ligne par ligne, noms de fichiers, rapport CSV
  catalog.py sample.py     modèles prédisponibles (+ dossier utilisateur), Excel d'exemple
  ui/                      CustomTkinter : app, preview, json_editor, calibration
cerfa_catalog/13948_06/    PDF officiel + profil par défaut (embarqués dans l'exe)
tools/ tests/              génération de profil / jeu de test ; tests pytest
```

- Le cœur est séparé de l'UI : testable sans interface, et la génération tourne dans un thread (UI jamais figée, annulation propre).
- Le PDF officiel contient des champs AcroForm ; le profil porte donc **à la fois** le nom du champ et ses coordonnées :
  remplissage fiable si les champs existent, repli par coordonnées pour les PDF aplatis (modes forçables).
- Les modèles et profils vivent hors du code : ajout/ajustement sans recompiler.
- Dépendances minimales (customtkinter, openpyxl, pymupdf, pillow), aucun accès réseau.
- Pas de vérification de l'éligibilité fiscale : le document reste sous la responsabilité de son signataire.
