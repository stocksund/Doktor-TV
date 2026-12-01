import sqlite3
from pathlib import Path

import pytest

from hutcam.storage import Store


def test_rejected_insert_rolls_back_record_and_removes_file(tmp_path):
    store = Store(tmp_path)
    try:
        store.db.execute("CREATE TRIGGER reject_photo AFTER INSERT ON moments BEGIN SELECT RAISE(FAIL, 'synthetic failure'); END")
        with pytest.raises(sqlite3.IntegrityError):
            store.add_moment(b'photo', 'jpg', 'blink')
        assert not store.db.in_transaction
        store.save_settings(store.settings() | {'caption': 'Still usable'})
        assert store.moments() == []
        assert list(store.media.iterdir()) == []
    finally:
        store.close()


def test_partial_file_write_is_cleaned_up(tmp_path, monkeypatch):
    store = Store(tmp_path)
    write_bytes = Path.write_bytes

    def failed_write(path, data):
        write_bytes(path, data[:2])
        raise OSError('synthetic disk failure')

    try:
        monkeypatch.setattr(Path, 'write_bytes', failed_write)
        with pytest.raises(OSError):
            store.add_moment(b'photo', 'jpg', 'blink')
        assert store.moments() == []
        assert list(store.media.iterdir()) == []
    finally:
        store.close()


def test_gallery_capacity_and_deletion_release_space(tmp_path):
    store = Store(tmp_path)
    try:
        assert store.moment_count() == 0
        ident = None
        for _ in range(100):
            ident = store.add_moment(b'photo', 'jpg', 'blink')
        with pytest.raises(ValueError, match='Galerie ist voll'):
            store.add_moment(b'photo', 'jpg', 'blink')
        assert store.moment_count() == 100
        assert store.delete_moment(ident)
        assert store.moment_count() == 99
        store.add_moment(b'photo', 'jpg', 'blink')
        assert store.moment_count() == len(store.moments()) == 100
    finally:
        store.close()
