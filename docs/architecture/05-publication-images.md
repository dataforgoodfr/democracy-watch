# 5. Publication des images

[← Structure du repo](04-structure-repo.md) · [Déploiement](02-deploiement.md)

**Ce qu'il faut retenir**

- Deux workflows GitHub Actions (`publish-frontend.yml`, `publish-backend.yml`) buildent et
  poussent les images Docker sur **ghcr.io** (`ghcr.io/dataforgoodfr/democracy-watch/frontend`
  et `/backend`, publics car le repo est public).
- **À chaque merge sur `main`** qui touche `frontend/` (ou `backend/`, `pyproject.toml`,
  `uv.lock` pour le back), l'image correspondante est publiée avec deux tags :
  le **SHA complet du commit** et **`prod-latest`**. Un merge qui ne touche que le front ne
  reconstruit pas le back.
- **Run manuel sur une branche** (une fois le workflow présent sur `main`, condition requise
  par GitHub pour `workflow_dispatch`) : onglet Actions → *Run workflow* en choisissant la
  branche, ou en CLI :

  ```bash
  gh workflow run publish-frontend.yml --ref ma-branche
  ```

  Un run manuel ne pousse que le tag `{sha}` (jamais `prod-latest`).
- **Déploiement** : Argo CD Image Updater (côté plateforme) suit le tag SHA complet et met à
  jour le Deployment correspondant — voir [Déploiement](02-deploiement.md). À noter : un build
  manuel porte lui aussi un tag SHA, il peut donc être pris en compte par l'updater.
