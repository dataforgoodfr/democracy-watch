import duckdb
import pytest

from backend.api.app.core.config import Settings
from backend.api.scripts import check_connections
from backend.api.tests.conftest import model_file


def settings(**values):
    defaults = {"DATA_PATH": None}
    return Settings.model_validate({**defaults, **values})


@pytest.fixture(autouse=True)
def no_env_file(monkeypatch):
    """Sans .env : un développeur y met l'accès au vrai lac."""
    monkeypatch.setitem(Settings.model_config, "env_file", None)


@pytest.fixture
def data_file(tmp_path, compiled_model):
    """Petite base locale : aucun accès aux vraies données."""
    return model_file(
        tmp_path / "clair.duckdb",
        compiled_model,
        "INSERT INTO dossiers (id, code_dossier, titre, statut) "
        "SELECT range, 'DLR5L17N' || range, 'x', 'en_cours' FROM range(3)",
    )


def test_data_check_counts_dossiers(data_file):
    path = data_file
    assert check_connections.check_data(settings(DATA_PATH=path)) == (
        f"{path} (DuckDB {duckdb.__version__}, 3 dossiers)"
    )


def test_data_check_requires_path():
    with pytest.raises(ValueError, match="DATA_PATH"):
        check_connections.check_data(settings())


async def test_run_reports_each_failure(capsys):
    config = settings(DATA_PATH="/chemin/absent.duckdb")
    assert await check_connections.run(config) == 1
    errors = capsys.readouterr().err
    assert "Données : ÉCHEC, IOException" in errors


async def test_run_succeeds_when_data_answers(capsys, data_file):
    assert await check_connections.run(settings(DATA_PATH=data_file)) == 0
    assert "Données : OK" in capsys.readouterr().out
