# Radar neige

Neige fraîche, prévisions sur 3 jours et danger d'avalanche pour les stations Magic Pass et quelques grandes stations suisses, plus les prévisions pour environ 5 800 lieux de Suisse.

Site : https://tobiasbetrisey.github.io/radar-neige/
Sur iPhone : ouvrir le site dans Safari, bouton Partager, « Sur l'écran d'accueil ». La page s'ouvre alors en plein écran, comme une app.

## Mise à jour

Le workflow `.github/workflows/collecte.yml` refait la collecte et republie le site tous les jours vers 6 h 47, 11 h 47 et 19 h 47 (heure suisse d'hiver ; une heure plus tard en été), ainsi qu'à chaque modification du dépôt. GitHub peut retarder une exécution planifiée de quelques minutes.

Lancer une collecte à la main : onglet Actions, « Collecte et publication », bouton « Run workflow ».

- `radar.py` collecte et contrôle les données (Python standard, aucune dépendance obligatoire).
- `site.py` assemble le site : données valides de la collecte, sinon la version déjà en ligne, plus les fichiers fixes.
- `index.html` est la page ; `regions.json` contient les contours simplifiés des régions d'alerte.

Si une source ne répond pas, ses dernières données valides restent en ligne et l'exécution est marquée en échec : GitHub envoie alors un e-mail.

## Sources

- Prévisions locales : MétéoSuisse, données ouvertes (licence CC BY 4.0). Source : MétéoSuisse.
- Bulletin d'avalanches, mesures des stations et profils de neige : SLF (WSL Institut pour l'étude de la neige et des avalanches), via White Risk. Les fiches de profil restent sur le site du SLF ; la page y renvoie.
- Bulletins d'enneigement des exploitants : search.ch (liens depuis chaque fiche, non recopiés).

Ce site n'est affilié ni à Magic Pass, ni à MétéoSuisse, ni au SLF. Il ne remplace pas le bulletin d'avalanches complet.
