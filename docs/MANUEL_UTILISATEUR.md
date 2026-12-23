# CERFA Masse - Manuel utilisateur

*Version 1.0.0 - remplissage en masse du CERFA 13948\*06 (1301-SD, attestation simplifiée TVA 10 %)*

## 1. À quoi sert l'application ?

CERFA Masse produit **un PDF CERFA 13948\*06 par ligne d'un fichier Excel** (un client = une ligne). Vous n'avez plus à saisir
chaque attestation à la main : vous préparez un tableau Excel, vous cliquez sur **Lancer**, et les PDF sont créés dans le dossier de votre choix.

- Fonctionne **entièrement sur votre poste**, sans Internet : aucune donnée client n'est envoyée nulle part.
- Un seul fichier `CerfaMasse.exe`, **sans installation**.
- Les lignes erronées ne bloquent jamais le lot : elles sont listées avec le motif exact.

## 2. Démarrage

1. Téléchargez `CerfaMasse.exe` (page « Releases » du dépôt) et placez-le où vous voulez (Bureau, clé USB…).
2. Double-cliquez pour le lancer. Le premier démarrage prend quelques secondes.
3. Si Windows affiche **« Windows a protégé votre ordinateur »** (SmartScreen) : l'exécutable n'est pas signé numériquement.
   Cliquez sur **« Informations complémentaires »**, puis sur **« Exécuter quand même »**.
   Si un antivirus le bloque, ajoutez le fichier aux exceptions ou demandez à votre service informatique.

## 3. L'écran principal

![Écran principal au démarrage](img/01_accueil.png)

L'écran se lit de haut en bas, en 5 étapes :

| Zone | Rôle |
|---|---|
| **1. Fichier Excel** | Choisir le classeur `.xlsx` et l'onglet. Le bouton « Créer un Excel d'exemple… » génère un classeur modèle. |
| **2. Modèle CERFA** | Le CERFA 13948\*06 officiel est déjà intégré. « Remplissage » : *Automatique* (conseillé), *Champs AcroForm uniquement* ou *Coordonnées uniquement* (PDF aplatis). |
| **3. Profil de mapping** | Associe chaque colonne Excel à un champ du CERFA. Un profil par défaut est chargé. |
| **4. Sortie** | Dossier de destination, modèle de nom de fichier, option « Aplatir », option « Écraser ». |
| **5. Aperçu et génération** | Tester une ligne, lancer le lot, suivre la progression, annuler. |
| **Résultat** | Résumé et liste des lignes en erreur. |

## 4. Préparer le fichier Excel

### 4.1 Partir du fichier d'exemple

Cliquez sur **« Créer un Excel d'exemple… »**, enregistrez le fichier, puis répondez *Oui* pour le sélectionner.
Il contient un onglet **Clients** avec toutes les colonnes attendues, trois lignes d'exemple, des listes déroulantes *Oui/Non*
et un format texte pour conserver les zéros initiaux.

### 4.2 Les colonnes

La **première ligne** contient les en-têtes. Leur écriture est tolérante (majuscules, accents et espaces ignorés).
Une colonne par champ du CERFA :

| Cadre | Colonnes |
|---|---|
| ① Identité | Nom, Prénom, Adresse, Code postal, Commune |
| ② Nature du local (une seule case à *Oui*) | Maison ou immeuble individuel, Immeuble collectif, Appartement individuel, Autre local d'habitation (+ *Autre local - précision* si Oui) |
| ② Travaux réalisés dans (une seule) | Local à usage d'habitation, Pièces d'habitation, Parties communes (+ *Millièmes* si Oui), Local transformé en habitation |
| ② Adresse des travaux | Adresse des travaux, Commune des travaux, Code postal des travaux |
| ② Qualité (une seule) | Propriétaire, Locataire, Autre qualité (+ *Autre qualité - précision* si Oui) |
| ③ Nature des travaux | Pas d'impact gros oeuvre, Max 5 éléments second oeuvre, Planchers, Huisseries extérieures, Cloisons intérieures, Installations sanitaires et plomberie, Installations électriques, Système de chauffage (de 0 à 5 à *Oui*), Surface plancher < 10 %, Pas de surélévation, Qualité énergétique, Travaux induits |
| ④ Signature | Lieu, Date |

### 4.3 Règles de saisie

- **Cases à cocher** : une colonne par case, valeurs acceptées *Oui / Non*, *O / N*, *1 / 0*, *X*, *Vrai / Faux*.
- **Dates** : `JJ/MM/AAAA` (ou une vraie date Excel). Si la colonne **Date** est vide, la date du jour est utilisée.
- **Codes postaux et téléphones** : mettez la colonne au format *Texte* pour garder le zéro initial (`01000`). Un code numérique à 4 chiffres est complété automatiquement.
- **Tous les champs sont obligatoires** par défaut, sauf les précisions qui ne le deviennent que si la case associée est cochée.
- La **signature** reste vierge : le client signe le document imprimé.
- La case **« Qualité énergétique »** (taux 5,5 %) ne concerne pas la climatisation / pompe à chaleur air-air : laissez **Non**.

## 5. Pas à pas : générer vos CERFA

### Étape 1 - Choisir l'Excel

Cliquez sur **Choisir…** (zone 1), sélectionnez votre `.xlsx` puis l'**onglet** à traiter.
L'application indique le nombre de lignes de données et signale en rouge les **colonnes manquantes**.

![Excel chargé](img/02_excel_charge.png)

### Étape 2 - Vérifier le modèle et le profil

Le modèle CERFA 13948\*06 et son profil sont sélectionnés d'office. La ligne grise sous le modèle indique le type de PDF
(ex. *« 36 champs AcroForm détectés »*). Le mode **Automatique** convient dans tous les cas : il remplit les champs du
formulaire s'ils existent, sinon il écrit le texte et les croix à des coordonnées.

> Un autre PDF peut être choisi dans la liste « Modèle » (*Autre PDF…*), par exemple un CERFA aplati.

### Étape 3 - Régler la sortie

- **Dossier** : où seront écrits les PDF (créé s'il n'existe pas).
- **Nom des fichiers** : par défaut `CERFA_13948_{Nom}.pdf`. Entre accolades, vous pouvez utiliser n'importe quel en-tête
  Excel (`{Nom}`, `{Prénom}`, `{Code postal}`) ou `{ligne}` (numéro de ligne Excel).
  Les caractères interdits par Windows (`\ / : * ? " < > |`) sont retirés automatiquement ; deux clients au même nom donnent `_2`, `_3`…
- **Aplatir les PDF en sortie** : rend le PDF **non modifiable** (les champs deviennent du dessin).
  Décochée, le PDF reste un formulaire que l'on peut corriger.
- **Écraser les fichiers existants** : décochée, un fichier existant n'est jamais écrasé (un suffixe est ajouté).

### Étape 4 - Tester sur une ligne (aperçu)

Saisissez le numéro de ligne Excel (par exemple **2**) puis cliquez sur **« Aperçu de cette ligne »**.
Rien n'est écrit sur le disque : le PDF s'affiche dans une fenêtre (pages, zoom, ouverture dans votre lecteur PDF).

![Aperçu de la ligne 2](img/03_apercu.png)

Si la ligne comporte une erreur, un message indique précisément quoi corriger. Si le texte ne tombe pas bien dans les
cases, passez au **calibrage** (§ 7).

### Étape 5 - Lancer la génération

Cliquez sur **« Lancer la génération en masse »**. Avant de démarrer, l'application vous prévient si des colonnes sont
manquantes ou si le modèle de nom contient une variable inconnue.

- La **barre de progression** avance ligne par ligne ; l'application reste utilisable.
- **Annuler** arrête proprement après la ligne en cours ; les PDF déjà créés sont conservés.

### Étape 6 - Lire le résultat

![Résultat avec lignes en erreur](img/06_resultat.png)

La zone **Résultat** donne le bilan (*« 5 PDF généré(s), 6 ligne(s) en erreur sur 11 traitée(s) »*) et chaque erreur avec
son **numéro de ligne Excel**, le **champ** concerné et le **motif**. Deux boutons ouvrent directement **le dossier de sortie**
et **rapport_erreurs.csv**. Corrigez les lignes concernées dans Excel, puis relancez (cochez *Écraser* ou choisissez un
nouveau dossier pour éviter les suffixes `_2`).

## 6. Le rapport d'erreurs

À chaque lot, `rapport_erreurs.csv` est créé dans le dossier de sortie (séparateur `;`, ouvrable directement dans Excel) :

```
ligne;champ;colonne;motif
7;Date (le);Date;Date inexistante « 31/02/2026 »
8;Nom;Nom;Donnée obligatoire absente
9;Nature du local (cadre 2);;2 case(s) cochée(s), exactement 1 attendue(s)
10;Code postal;Code postal;Code postal invalide « 75A11 » (5 chiffres attendus)
```

Motifs fréquents :

| Message | Que faire ? |
|---|---|
| Colonne manquante « X » | L'en-tête « X » est absent de l'onglet : l'ajouter ou corriger son orthographe. |
| Donnée obligatoire absente | Une cellule obligatoire est vide : la remplir. |
| Date inexistante / invalide | Corriger la date (`JJ/MM/AAAA`). |
| Code postal invalide | 5 chiffres exactement. |
| *n* case(s) cochée(s), exactement 1 attendue(s) | Dans un groupe (nature du local, travaux, qualité), mettre *Oui* sur une seule case. |
| Valeur de case invalide | Utiliser Oui/Non, 1/0 ou X. |
| Fichier Excel ouvert / verrouillé | Fermer le classeur dans Excel puis relancer. |

## 7. Ajuster les positions : le calibrage

Le calibrage sert quand le texte ne tombe pas exactement dans les cases (PDF aplati ou nouvelle version du formulaire).
Il se règle **sans recompiler** l'application.

![Fenêtre de calibrage](img/05_calibrage.png)

Cliquez sur **« Calibrage… »** (zone 3) :

- La page s'affiche avec une **grille** (traits fins tous les 10 points, repères tous les 50) et le cadre de chaque champ
  (bleu = texte, vert = case à cocher, **rouge = champ sélectionné**).
- **Sélectionner** : cliquez sur un champ dans la liste de gauche ou directement sur son cadre.
- **Déplacer** : glissez le cadre, cliquez dans le vide pour y placer le champ, ou utilisez les **flèches du clavier**
  (Maj = pas ×5) / les boutons ▲ ◀ ▼ ▶ avec un pas de 0,1 à 5 points.
- **Valeurs précises** : saisissez X, Y, Larg., Haut. et Taille (police) puis **Appliquer**.
- **« Aperçu du texte / des croix »** : dessine les valeurs de votre ligne de test (ou des valeurs factices) pour juger le résultat.

Ensuite, cliquez sur **« Enregistrer sous… »** (zone 3) pour conserver le profil ajusté : la mention « (modifié, non enregistré) » apparaît dans la ligne du profil tant que ce n'est pas fait. Vous pourrez le recharger avec **« Charger… »**.

## 8. Le profil JSON (mapping)

Le profil décrit, champ par champ, la colonne Excel utilisée, le type de donnée, le caractère obligatoire et la position
dans le PDF. **« Éditer (JSON)… »** l'ouvre dans un éditeur intégré (**Valider**, **Appliquer et fermer**, **Enregistrer sous…**).

![Éditeur du profil JSON](img/04_editeur_json.png)

Exemple de champ :

```json
{ "id": "nom", "label": "Nom", "type": "text", "column": "Nom", "required": true,
  "acro": "a1", "page": 0, "rect": [77.84, 164.6, 269.42, 177.7] }
```

| Clé | Signification |
|---|---|
| `column` | En-tête de la colonne Excel. |
| `fixed` | Valeur fixe, sans colonne (ex. `"fixed": true` pour une case toujours cochée). |
| `default` | Valeur si la cellule est vide (`"today"` pour une date). |
| `required` / `required_if` | Obligatoire ; ou obligatoire seulement si une case donnée est cochée. |
| `type` | `text`, `zip`, `phone`, `date`, `checkbox`. |
| `acro`, `acro_on` | Nom du champ de formulaire PDF et valeur « cochée ». |
| `page`, `rect` | Page (0 = première) et cadre `[x0, y0, x1, y1]` en points, origine en haut à gauche. |

Les boutons **« Profil par défaut »** (retour au mapping d'origine) et **« Dossier perso »** (modèles personnels) complètent la zone 3.

## 9. Ajouter un autre CERFA

Cliquez sur **« Dossier perso »** : le dossier `%APPDATA%\CerfaMasse\catalogue` s'ouvre. Créez-y un sous-dossier
contenant le PDF, son profil et un petit fichier `cerfa.json` :

```json
{ "id": "mon_cerfa", "label": "Mon CERFA", "pdf": "cerfa.pdf", "profile": "profil.json" }
```

Au prochain démarrage, il apparaît dans la liste « Modèle ».

## 10. Questions fréquentes

**Le texte est décalé ou sort des cases.** Utilisez le calibrage (§ 7), enregistrez le profil, puis rechargez-le à chaque session.

**Le zéro de mon code postal disparaît.** Mettez la colonne au format *Texte* dans Excel avant la saisie.

**« Excel illisible » / fichier verrouillé.** Fermez le classeur dans Excel, vérifiez qu'il s'agit d'un `.xlsx`/`.xlsm` valide.

**Dois-je aplatir les PDF ?** Oui pour des documents à archiver ou envoyer (non modifiables) ; non si vous devez encore les retoucher.

**Mes données sont-elles envoyées sur Internet ?** Non. L'application n'effectue aucun appel réseau. Elle mémorise seulement
vos derniers réglages (dossiers, modèle de nom) dans `%APPDATA%\CerfaMasse\settings.json`.

**Qui est responsable du contenu de l'attestation ?** Le signataire. L'application ne vérifie pas l'éligibilité fiscale des travaux.
