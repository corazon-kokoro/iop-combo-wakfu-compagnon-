# Compagnon de combos Iop

Petit compagnon Windows pour afficher les combos configurés, suivre les sorts repérés dans le journal WAKFU et proposer les suites possibles.

## Lancer le compagnon

1. Installe Python 3.10 ou plus récent.
2. Double-clique sur **Lancer le compagnon (logo).lnk** dans le dossier, ou sur le raccourci **Compagnon de combos Iop** du Bureau, pour utiliser l’icône personnalisée. Le fichier **Lancer le compagnon.bat** reste le script de lancement; il installe les dépendances Python nécessaires si PySide6 n’est pas présent, puis ferme sa fenêtre de commande après le démarrage. Si tu déplaces le dossier, lance directement le fichier `.bat`.
3. Dans l’application, ouvre les paramètres avec l’icône ⚙ pour choisir `wakfu.log`, saisir le nom exact du personnage à suivre et régler les ressources. Ce nom peut être remplacé à tout moment pour utiliser l’application avec un autre personnage.

Le bouton ⚙ ouvre les paramètres du journal, du nom du personnage suivi, des ressources PA/PM/PW, des sorts cochés dans la barre d’action, des éléments à privilégier (Terre, Feu, Air) et du passif Mini-Bond. Les sorts cochés sont enregistrés dans `iop_spells.json`; les autres préférences sont enregistrées dans `config.json`. Les sorts des éléments cochés sont affichés ensemble avec leurs icônes et leurs noms dans les étapes des combos, et apparaissent en premier dans les suggestions; les autres choix restent disponibles dans l’infobulle. La zone « Sorts possibles pour la suite » présente les sorts de départ ou de continuation avec leur nom et leur icône. La liste met en évidence les combos en cours, affiche les sorts déjà joués et distingue clairement l’étape suivante; les combos qui ne correspondent pas à la séquence active sont assombris. Les choix multiples de sorts sont affichés dans des cartes plus grandes. La section « Enchaînements de combos » montre les suites possibles; ses cartes défilent horizontalement si nécessaire. Le fond utilise l’illustration `assets/iop_companion_background.jpg`, assombrie pour garder les panneaux et les textes lisibles; le calque SVG géométrique fixe et les lueurs discrètes complètent l’ambiance sans animation. Les panneaux restent sombres et contrastés. L’intitulé « COMBOS • PUISSANCE • HONNEUR » est conservé. Le compagnon commence à lire le journal à partir de la fin du fichier : les anciennes lignes ne sont pas rejouées. À la fin du tour où le Iop a lancé un sort, il efface la progression des combos à partir du message du journal indiquant les secondes reportées pour le tour suivant; une séquence ne peut donc pas se poursuivre sur le tour suivant. Il lit le journal en lecture seule et n’interagit pas avec le client du jeu, ses fichiers ou sa mémoire. Seuls les événements de combat du personnage indiqué, avec un nom de sort exact, sont comptés; les noms similaires des ennemis, comme « Charge Cornue », sont ignorés.

La section « Enchaînements de combos » conserve les relais entre deux combos et affiche aussi les suites complètes de trois combos ou plus lorsqu’elles sont possibles. Les boucles ne sont pas répétées à l’infini : chaque suite affichée ne reprend pas un combo déjà parcouru. Les cartes des cinq combos principaux utilisent leurs emblèmes illustrés dans `assets/combo_badges`. Le bouton « Badge » de l’application permet de choisir si le badge flottant semi-transparent est affiché. Le petit cadenas voisin verrouille ou déverrouille son déplacement; sa position et l’état du verrou sont mémorisés dans `config.json`. Activé, il reste visible même hors combat pour pouvoir être placé; pendant un combo, il n’affiche qu’un combo à la fois et propose l’étape suivante de celui-ci. Le combo suivant n’est proposé qu’une fois le relais atteint. Le badge se déplace par glisser-déposer lorsqu’il est déverrouillé et revient à l’état d’attente à la fin du tour ou du combat. Le calque géométrique statique du fond est défini dans `assets/quantum_background.svg`.

## Modifier les combos et les sorts

Dans la liste des combos, ✓ ou ✕ indique si les étapes restantes peuvent être terminées avec les PA/PM/PW restants et les sorts équipés. Le calcul tient compte du coût complet des sorts. Les sorts reconnus dans le journal déduisent automatiquement leurs coûts; les valeurs configurées dans les paramètres sont restaurées à la fin du tour suivi et au terme du combat. Charge conserve son coût de base, car son coût réel dépend de la distance, et les remboursements conditionnels ne sont pas suivis.

- `combos_iop.json` contient les noms et les étapes des combos. Une étape peut être définie par son coût (`cost_steps`) ou par le nom du sort (`steps`). Les étapes nommées sont plus précises.
- `iop_spells.json` contient les sorts, leurs coûts, leurs icônes, leur présence dans la barre d’action et leur éligibilité aux combos; utilise les paramètres pour cocher les sorts actuellement équipés.
- Les sorts marqués `combo_eligible: false` restent visibles dans la séquence des sorts détectés, mais ne sont pas proposés et ne font pas avancer un combo.
- Les icônes de sorts sont conservées dans `assets/spells`; le logo du compagnon est `assets/iop_companion_logo.png` et son icône Windows est `assets/iop_companion_icon.ico`. Les icônes de Duel, Posture, Vertu, Focus, Amplification, Heure de gloire et Maîtrise d'Armes sont incluses dans les ressources du logiciel. Si une autre icône manque, l’application affiche une initiale à la place.

Pour comparer les étapes de coût, le compagnon utilise le coût principal du sort : PA s’il en coûte, sinon PM, sinon PW. Ainsi, un sort à `3 PA + 1 PW` correspond à `3PA`; le PW supplémentaire ne crée pas une étape `1PW`.

Les combos peuvent s’enchaîner de façon générique : le compagnon compare la fin de la séquence à toutes les premières étapes configurées. Dès qu’un sort correspond, il peut terminer un combo et commencer le suivant; l’effacement automatique conserve la séquence tant qu’un relais est en cours.

Les coûts de lancement de base des sorts recoupés ont été vérifiés avec [la fiche Iop de Stratfu](https://stratfu.fr/classes/iop/). Pour comparer les combos, le logiciel retient le coût principal (PA, sinon PM, sinon PW) : un sort coûtant `2 PA + 1 PW` compte donc comme `2 PA`. Si Mini-Bond est coché, Bond passe de `4 PA` à `2 PA + 1 PW`. Le coût variable de Charge dépend de la distance et reste au coût de base dans le compagnon; les remboursements conditionnels de PA ne sont pas suivis. La page ne précise pas la date de version du jeu. Vérifie les valeurs en jeu; les suggestions ne vérifient pas les contraintes de portée, de cible ou les autres règles de combat.

## Vérification

Depuis ce dossier, lance les tests avec :

```powershell
py -3 -m unittest
```
