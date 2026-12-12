# NEMESIS — interface React de développement

Interface de test séparée de l'application Android. Elle utilise la passerelle locale décrite dans `../web-runtime/README.md` : le moteur Python et TokenHarbor sont reliés pour les essais, mais pas NemApi ni les ponts Android. Ce n'est pas une APK et aucun assemblage Android n'est effectué par le build Vite.

```sh
npm ci
npm run dev
npm run build
node --test tests/*.test.js
```

Les discussions, projets, mémoire et profil de l'aperçu sont stockés par le serveur de test ; le modèle choisi et certaines préférences visuelles sont conservés dans le navigateur. La clé TokenHarbor est uniquement dans la mémoire du processus serveur, perdue à son redémarrage. L'aperçu expose un shell non confiné, sans authentification ; ne pas partager son URL. Les pièces jointes de message, OAuth et les environnements Android ne sont pas reliés. Voir la passerelle pour les limitations et avertissements.

Les logos de marques sont des représentations obtenues via les collections Iconify `logos`, `thesvg-color` et `selfhst`, ou Simple Icons (`public/plugins/`). Les marques appartiennent à leurs propriétaires ; leur présence n'indique ni affiliation ni connecteur opérationnel. Avant distribution, vérifier les licences des collections et les règles d'utilisation de chaque marque.

Le workflow `android-ci.yml` compile l’interface React embarquée et l’APK signée de test, puis tente un lancement hors ligne sur émulateur Android. Les résultats et limites de chaque exécution doivent être vérifiés avant distribution.
