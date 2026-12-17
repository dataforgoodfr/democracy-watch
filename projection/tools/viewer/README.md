# Visionneuse de l'évaluation

Page web pour voir, article par article, ce que chaque algorithme de projection prédit, comparé
au texte d'entrée et au texte officiel. Jeu de développement seulement.

## Lancer

Depuis la racine du repo :

```bash
uv sync
uv run python -m scripts.eval_corpus download   # une fois : le split dev depuis Hugging Face
uv run uvicorn projection.tools.viewer.app:app --port 8766
```

Puis ouvrir http://localhost:8766 (ou http://localhost:8766/simple pour la vue simple en trois
colonnes : texte de loi, amendement et sous-amendement éventuel, texte prédit). Si le jeu de
données est privé, se connecter d'abord avec `uv run hf auth login`.

## Ce qu'on y voit

- **Textes** : chaque étape du corpus (commission ou séance), avec la part d'articles exacts.
- **Article** : ce que l'algorithme a changé, ce qui a changé en réalité, et l'écart restant.
- **Amendement** : l'effet de cet amendement appliqué seul, compté comme adopté quel que soit
  son sort (un sous-amendement est appliqué avec son parent).
- **Comparer les algorithmes** : les scores moyens de chaque algorithme.
- **Vue simple (`/simple`)** : uniquement l'article d'entrée (suppressions en rouge), l'amendement
  et son sous-amendement éventuel, et l'article prédit (ajouts en vert), alinéas numérotés.

La première ouverture d'un algorithme est lente : ses prédictions sont calculées à la demande,
puis gardées en mémoire tant que le serveur tourne.

Pour les scores seuls, sans la visionneuse : `uv run python -m projection.eval.run`.
