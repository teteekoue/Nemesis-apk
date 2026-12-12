# Passerelle web de développement

Le serveur `server.py` réutilise `mobile_agent`, `tokenharbor_turn` et le transport TokenHarbor existants. Il expose le shell réel de la machine, **sans confinement et sans authentification**, avec les droits du compte du serveur. **Toute personne pouvant accéder à l'URL de prévisualisation peut utiliser les fonctions, accéder aux discussions et faire exécuter des commandes.** Ne pas partager l'URL. Ne convient pas à la production.

Démarrer `python3 web-runtime/server.py`, puis `npm run dev` dans `web-ui`. Le backend écoute sur 127.0.0.1:8765 ; Vite transmet `/api`. Les contrôles Origin protègent contre certaines requêtes intersites, mais ne sont pas une authentification.

La clé TokenHarbor reste en mémoire du processus, et est perdue à son redémarrage. Ce n'est pas un coffre-fort : le shell non isolé peut accéder aux données et aux processus du même compte. Les discussions sont enregistrées dans `~/.nemesis-web-test`. Les projets web, leurs instructions et leurs fichiers (4 Mio par import) sont partagés entre les discussions liées. Les espaces de discussion sont distincts. Les fichiers créés avant cette version hors des espaces web ne sont pas automatiquement importés. NemApi, les pièces jointes de message, les connecteurs et les composants Android ne sont pas encore reliés. L’aperçu HTML est statique : scripts et ressources externes sont bloqués.

Validation hors réseau fournisseur : `python3 web-runtime/test_server.py`.
