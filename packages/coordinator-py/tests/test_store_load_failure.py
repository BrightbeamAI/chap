"""
A coordinator whose store cannot be read does not start.

Up to 0.3.5 it started with no workspaces and reported nothing, so a store
that was down looked like a new system: work the store held was answered
with "Unknown workspace".
"""
from __future__ import annotations

import sqlite3

import pytest

from chap_coordinator import Coordinator, CoordinatorOptions
from chap_coordinator.storage.sqlite import SqliteStore
from chap_coordinator.storage.store import MemoryStore, StoreLoadError


class UnreadableStore(MemoryStore):
    def load(self):
        raise OSError("disk I/O error")


def test_a_store_that_cannot_be_read_stops_the_coordinator():
    with pytest.raises(StoreLoadError) as caught:
        Coordinator(CoordinatorOptions(store=UnreadableStore()))
    assert "did not start: disk I/O error" in str(caught.value)
    assert isinstance(caught.value.__cause__, OSError)


def test_a_closed_database_stops_the_coordinator(tmp_path):
    path = str(tmp_path / "chap.db")
    first = Coordinator(CoordinatorOptions(store=SqliteStore(path)))
    first.dispatch({"jsonrpc": "2.0", "id": "1", "method": "workspace.create",
                    "params": {"workspace": "wsp_line"}})
    first.dispatch({"jsonrpc": "2.0", "id": "2", "method": "participant.join",
                    "params": {"workspace": "wsp_line", "from": "human:lead@example.org",
                               "type": "human"}})
    store = SqliteStore(path)
    store.close()
    with pytest.raises(StoreLoadError):
        Coordinator(CoordinatorOptions(store=store))
    # What the store holds is untouched, and the next start reads it.
    again = Coordinator(CoordinatorOptions(store=SqliteStore(path)))
    assert list(again.workspaces) == ["wsp_line"]


def test_an_empty_store_still_starts_an_empty_coordinator():
    assert Coordinator(CoordinatorOptions(store=MemoryStore())).workspaces == {}


# -- the commands, on a database that opens and cannot be read ----------------

@pytest.fixture
def unreadable_db(tmp_path):
    """A table of the right name and the wrong shape: it opens, and the read fails."""
    path = tmp_path / "chap.db"
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE chap_meta (workspace TEXT PRIMARY KEY)")
    db.commit()
    db.close()
    return str(path)


def test_the_desk_command_says_so_and_stops(unreadable_db, tmp_path, capsys):
    from chap_coordinator.server import load_config, serve

    config_path = tmp_path / "chap.config.json"
    config_path.write_text('{"workspace": "wsp_line", "profiles": ["core/1.0"], "port": 0}')
    config = load_config(config_path)
    config["store"] = unreadable_db
    assert serve(config) == 1
    assert f"The store at {unreadable_db} could not be read: no such column" in capsys.readouterr().err


def test_the_mcp_command_says_so_and_stops(unreadable_db, capsys):
    main = pytest.importorskip("chap_coordinator.transports.mcp_cli").main
    assert main(["--db", unreadable_db]) == 1
    assert f"The SQLite store at {unreadable_db} could not be read: no such column" in capsys.readouterr().err


def test_the_a2a_command_says_so_and_stops(unreadable_db, capsys):
    main = pytest.importorskip("chap_coordinator.transports.a2a_cli").main
    assert main(["--db", unreadable_db]) == 1
    assert f"The SQLite store at {unreadable_db} could not be read: no such column" in capsys.readouterr().err
