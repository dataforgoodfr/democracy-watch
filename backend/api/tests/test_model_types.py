"""Les types générés de l'API valident une ligne telle que lue en base."""

from backend.api.app import model_types


def test_row_type_validates_a_database_row():
    row = model_types.DossiersRow.model_validate(
        dict.fromkeys(model_types.DossiersRow.model_fields)
        | {"id": 1, "code_dossier": "SENAT-x", "titre": "x", "statut": "en_cours",
           "created_at": "2025-01-01T00:00:00Z", "updated_at": "2025-01-01T00:00:00Z"}
    )  # fmt: skip
    assert row.statut is model_types.StatutDossier.EN_COURS
