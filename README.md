# Site DECODE

Site statique, sans dépendance : `python3 build.py` lit `contenu/` et écrit `docs/`, que GitHub Pages sert tel quel. Ne rien modifier à la main dans `docs/`.

## Publier une note

1. Ajouter une entrée dans `contenu/notes.json` (copier une entrée existante : titre, auteurs, date, PDF, cinq points à retenir, figures en `barres`, `lignes` ou `ecarts`) et la retirer de `contenu/a-paraitre.json`. La plus récente passe d'elle-même en tête de l'accueil.
2. `python3 build.py`, relire `docs/index.html` dans un navigateur, puis commit et push : le site se met à jour en une minute ou deux.

## Réglages (`contenu/site.json`)

- `sigle` : ce que veut dire DECODE, affiché sous le titre de l'accueil quand il est rempli.
- `bandeau` : mention en haut de chaque page ; vide, elle disparaît.
- `visible_moteurs` : `false` demande aux moteurs de recherche de ne pas indexer le site ; `true` au lancement.
- `annoncer_a_paraitre` : `false` retire les notes à paraître de l'accueil.
- `adresse` : adresse du site, pour les liens canoniques, le plan du site et le flux RSS.

`contenu/equipe.json` tient la page Équipe ; photos dans `gabarit/photos/`.

## Mise en ligne

GitHub, Settings, Pages : « Deploy from a branch », branche `main`, dossier `/docs`.

## Mise en forme

`gabarit/style.css` : prune `#5a2d4e`, ocre `#b9852e`, fond blanc. Polices libres servies par le site : TeX Gyre Pagella (GUST Font License) et Carlito (SIL Open Font License).
