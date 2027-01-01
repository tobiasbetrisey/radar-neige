# Radar neige

Neige fraîche, prévisions sur 3 jours et danger d'avalanche pour les stations Magic Pass et quelques grandes stations suisses, plus les prévisions pour environ 5 800 lieux de Suisse.

Site : https://tobiasbetrisey.github.io/radar-neige/
Sur iPhone : ouvrir le site dans Safari, bouton Partager, « Sur l'écran d'accueil ». La page s'ouvre alors en plein écran, comme une app.

## Mise à jour

Le workflow `.github/workflows/collecte.yml` republie le site environ chaque heure de 5 h à 22 h (prévisions MétéoSuisse, neige et bulletin SLF), et fait une collecte complète (aussi exploitants et écart aux normales) vers 6 h 47, 11 h 47 et 19 h 47 (heure suisse d'hiver), ainsi qu'à chaque modification du dépôt. GitHub retarde souvent une exécution planifiée de 30 à 50 minutes et peut en sauter une. Les mesures « En ce moment » des fiches sont lues par le téléphone, en direct : fichier VQHA80 de MétéoSuisse (10 minutes ; stations dans `mesures.json`) et stations IMIS du SLF (30 minutes).

Lancer une collecte à la main : onglet Actions, « Collecte et publication », bouton « Run workflow ».

- `radar.py` collecte et contrôle les données (Python standard, aucune dépendance obligatoire).
- `site.py` assemble le site : données valides de la collecte, sinon la version déjà en ligne, plus les fichiers fixes.
- `index.html` est la page ; `regions.json` contient les contours simplifiés des régions d'alerte.

Si une source ne répond pas, ses dernières données valides restent en ligne et l'exécution est marquée en échec : GitHub envoie alors un e-mail.

## Thermiques pour le vol libre

`para.py` calcule deux fois par jour (vers 6 h et 21 h) la force et le sommet des thermiques de toute la Suisse sur une grille de 100 m, pour cinq jours, en huit régions qui se chevauchent un peu (liste `ZONES` ; la page en affiche une à la fois) : relief swissALTIRegio de swisstopo (moyenné à 100 m, `para.py relief-regio`), prévisions ICON-CH1 (1 km, jusqu'à 33 heures) puis ICON-CH2 (2 km) de MétéoSuisse. Le flux de travail `thermiques.yml` sauvegarde le résultat dans la branche `para-donnees`, puis republie le site (onglet « Vol »). Modèle expérimental, pas encore comparé à des vols réels.

## Avis des skieurs

Chaque fiche de station reçoit les avis des visiteurs : note de 1 à 5, neige sur les pistes et en hors-piste, attente, commentaire et pseudo. Ils sont stockés dans le projet Supabase « radar-neige » (Zurich, offre gratuite), que la page lit et écrit directement avec la clé publique. La structure, les droits et les règles sont dans `supabase/avis.sql` : un avis par station, par jour et par appareil, l'identifiant d'appareil n'est jamais lisible, un avis signalé trois fois est masqué. La note affichée est la moyenne des 3 derniers jours ; les avis sont gardés toute la saison (dès le 1er septembre) pour les commentaires et le bilan. La collecte interroge la base à chaque passage, ce qui l'empêche d'être mise en pause pour inactivité. Pour supprimer un avis : tableau de bord Supabase, Table Editor, table `avis`.

## Sources

- Prévisions locales : MétéoSuisse, données ouvertes (licence CC BY 4.0). Source : MétéoSuisse.
- Bulletin d'avalanches, mesures des stations et profils de neige : SLF (WSL Institut pour l'étude de la neige et des avalanches), via White Risk. Les fiches de profil restent sur le site du SLF ; la page y renvoie.
- Écart aux normales (`climat.py`) : mesures mensuelles des stations automatiques de MétéoSuisse (données ouvertes) ; la moyenne 1991–2020 est calculée à partir de ces mesures.
- Thermiques : modèles ICON-CH1-EPS et ICON-CH2-EPS de MétéoSuisse (données ouvertes, CC BY 4.0) et modèle de terrain DHM25/200 de swisstopo.
- Bulletins d'enneigement des exploitants : search.ch (installations et pistes ouvertes, neige annoncée ; lien vers le bulletin depuis chaque fiche).

Ce site n'est affilié ni à Magic Pass, ni à MétéoSuisse, ni au SLF. Il ne remplace pas le bulletin d'avalanches complet.

## Carte 3D et risque d'avalanche (onglet Ski de rando)

Indice experimental, jamais valide par un nivologue. `avalanche/avalanche.py` le calcule pour toute la Suisse a 10 m
(bulletin et neige SLF, previsions MeteoSuisse, vent des stations IMIS, relief swissALTIRegio, foret ESA WorldCover),
avec les formules et seuils du prototype du Valais du 30.12.2026, inchanges. `.github/workflows/avalanches.yml` tourne
deux fois par jour (8 h 20 et 17 h 20 en hiver, environ 20 minutes), depose le resultat sur la branche
`avalanche-donnees`, garde les donnees d'entree dans une release mensuelle (`avalanche-AAAA-MM`), puis lance
`publication.yml`. `avalanche/carte.js` est la carte 3D ; `three.min.js` (0.128) et `geotiff.js` (2.1.3) sont des copies
des bibliotheques publiques (licence MIT).

Itineraire : `avalanche/itineraire.js` (worker) reprend `model.js` du prototype sans changer formules ni couts. Il recalcule
le risque a 10 m dans le telephone, cherche le passage le moins expose, puis l'affine sur swissALTI3D a 2 m, lu directement
chez swisstopo (environ 1 Mo par km2). La limite de pente (40, 35 ou 30 degres selon le degre regional) est verifiee a 2 m ;
si aucun passage ne la respecte, le trace est recalcule ou refuse. L'indice de risque reste a 10 m : ses seuils ont ete
regles a cette maille. Ajouts par rapport au prototype : aucun itineraire au degre 4 ou plus ni avec un bulletin perime,
avertissement a accepter avant le premier trace, controle des zones de protection de la faune (service OFEV).
`avalanche/fond.py` et `relief.yml` preparent une seule fois le relief 10 m, les parcours connus et la liste des carres a
2 m (branche `relief-donnees`, 290 Mo).

Fond « satellite hiver » : `avalanche/satellite.py` et `satellite.yml` assemblent une seule fois les images Sentinel-2 des 4 et
6 mars 2025 (swissEO S2-SR, swisstopo) sur la branche `satellite-donnees`. De pres, le relief a 2 m ajoute le detail.
