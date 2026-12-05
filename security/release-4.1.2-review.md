# Contrôle de sécurité et de confidentialité — Linux 4.1.2

Date du contrôle : 5 décembre 2026. Contrôle des paquets préparés pour la release.

## Versions et contrôles

- 41 dépendances Python verrouillées aux versions stables publiées le 5 décembre 2026 ; interrogation version par version sur OSV.dev : aucun avis associé aux versions vérifiées.
- `cryptography` 51.0.1 inclut le correctif de validation des contraintes DNS des certificats ; `aiohttp` 3.14.5, `Pillow` 13.0.0, `WeasyPrint` 70.0 et les autres composants sont verrouillés dans `packaging/requirements-4.1.2.txt`.
- DOMPurify 3.5.1 intégré, empreinte vérifiée contre le paquet npm officiel ; le manifeste SHA-256 des ressources a été régénéré.
- Source WebKitGTK stable 2.54.4 identifiée, empreinte officielle vérifiée : `de57254e61b024d60f2a17455c7bcee50722a118f2b623afa0ad42ad1d2c0b6d`.
- Tests Linux après mise à jour des ressources : 128 réussis, 1 avertissement WeasyPrint concernant HarfBuzz-Subset requis dans une future version.
- Wheel candidat `Notestr-Linux-4.1.2-py3-none-any.whl`, 1 683 041 octets, SHA-256 `b7aeb440e3bd03ada58b0cf23f6d4c856cf7a00ba231482a20db4dfc73c3e18b`.
- AppImage candidat `Notestr-Linux-4.1.2-x86_64.AppImage`, 151 611 896 octets, SHA-256 `1f3589b6ab7ded64e73e243f1b55736d305717d97452e18078b598c1eee0d6b4` ; runtime AppImage officiel type 2 amd64.
- WebKitGTK/JavaScriptCore 2.54.4 compilés depuis l’archive officielle vérifiée, installés dans un `DESTDIR` temporaire (aucune écriture système). Contrôle embarqué : GTK/WebKit détectés et version 2.54.4 confirmée ; contrôle `--check` de l’AppImage réussi.
- L’AppImage inclut `websockets.asyncio` requis par le client relais. Le paquet a été reconstruit après correction du script de paquetage qui omettait ce sous-module.

## Confidentialité

Contrôle ciblé des 171 fichiers source suivis, des 35 entrées du wheel décompressé et des 4 115 fichiers de l’AppImage extraite : aucun des marqueurs recherchés pour chemin personnel, identité Nostr du propriétaire, clé privée ou jeton n’a été trouvé. Ce contrôle par marqueurs n’est pas une analyse exhaustive de toutes les formes possibles de données personnelles. Le wheel dépend de l’environnement Python/GTK de l’utilisateur ; l’AppImage est le paquet autonome.

L’historique Git contient des entrées d’auteur anciennes distinctes de l’identité générique actuelle du projet. Elles ne sont ni dans le wheel, ni dans l’archive applicative ; l’historique n’a pas été réécrit.

## Éditeur JavaScript — mise à jour différée

La dernière publication npm de TOAST UI Editor vérifiée est 3.2.3. Le bundle local reste basé sur 3.2.2, reconstruit avec DOMPurify 3.5.1 externalisé et les versions corrigées de ProseMirror. Le bundle npm 3.2.3 contient toujours DOMPurify 2.3.3 et déclare d’anciennes plages ProseMirror ; le remplacer tel quel annulerait ces correctifs. La rebase des personnalisations Notestr sur 3.2.3 n’a pas été faite ni validée. Les 11 versions npm examinées (TOAST UI, DOMPurify et ProseMirror) ne présentent pas d’avis OSV correspondant ; cela ne valide pas la compatibilité fonctionnelle du rebasage.

## Tests et limites de l’audit natif

Le contrôle graphique complet de `packaging/test-appimage.py` n’a pas abouti dans l’environnement de compilation : Xvfb est présent, mais ne peut pas ouvrir l’affichage X dans ce bac à sable. Les contrôles sans interface graphique (`--check`, imports GTK/Nostr/chiffrement et version WebKitGTK 2.54.4) passent. L’interface, l’éditeur visuel et les tests PDF ne sont donc pas intégralement validés dans cet environnement.

La revue de la fermeture des dépendances système/native n’est pas exhaustive ; les composants Ubuntu embarqués n’ont pas tous fait l’objet d’une analyse indépendante d’avis de sécurité. Ne pas traiter l’absence d’avis OSV Python comme une preuve d’absence de risque natif. Le build traite la réserve WebKitGTK 2.54.4 ; les personnalisations de TOAST UI Editor restent à rebaser sur une version amont compatible, comme décrit ci-dessus.

## Validation restante

L’utilisateur a confirmé le fonctionnement de la synchronisation Linux ; les contrôles UI/Xvfb et PDF restent des limites documentées. Publication GitHub Linux effectuée le 5 décembre 2026 : commit `43bad9a`, tag `v4.1.2`, [release publique](https://github.com/gerfondev/notestr-linux/releases/tag/v4.1.2). L’AppImage, la wheel et les sommes SHA-256 ont été téléchargées anonymement ; les empreintes publiques correspondent aux paquets contrôlés (AppImage `1f3589b6ab7ded64e73e243f1b55736d305717d97452e18078b598c1eee0d6b4`, wheel `b7aeb440e3bd03ada58b0cf23f6d4c856cf7a00ba231482a20db4dfc73c3e18b`).
