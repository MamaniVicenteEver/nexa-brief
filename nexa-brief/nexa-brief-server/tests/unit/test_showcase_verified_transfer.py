import os
import shutil
from pathlib import Path

import pytest

from src.adapters.showcase.filesystem import _write
from src.adapters.showcase.verified_transfer import (
    _paths, finish_copy, prepare_copy, rollback_copy, verify_held_copy,
)
from src.core.design_production import ProductionConflict


@pytest.fixture
def project(tmp_path):
    source = tmp_path / 'sandbox' / 'economy' / 'demo'
    target = tmp_path / 'templates' / 'politics' / 'demo'
    (source / 'assets').mkdir(parents=True)
    (source / 'work' / 'production').mkdir(parents=True)
    (target.parent).mkdir(parents=True)
    (source / 'assets' / 'audio').write_bytes(b'important original media')
    (source / 'assets' / 'extra').write_bytes(b'another file')
    os.link(source / 'assets' / 'audio', source / 'assets' / 'same-audio')
    transaction = 'a' * 32
    _write(source / 'work' / 'production' / 'transaction.json', {'id': transaction})
    return source, target, transaction


def test_verified_copy_preserves_content_and_hardlinks(project):
    source, target, transaction = project
    digest = prepare_copy(source, target, transaction)
    assert not source.exists()
    assert (target / 'assets/audio').read_bytes() == b'important original media'
    assert os.path.samefile(target / 'assets/audio', target / 'assets/same-audio')
    verify_held_copy(source, target, transaction, digest)
    finish_copy(source, target, transaction)
    assert (target / 'assets/extra').read_bytes() == b'another file'
    assert not any(p.exists() for p in _paths(source, target, transaction))
    finish_copy(source, target, transaction)  # recovery is idempotent


def test_corrupted_stage_is_rejected_and_original_retained(project, monkeypatch):
    source, target, transaction = project
    real = shutil.copytree
    def corrupt(*args, **kwargs):
        result = real(*args, **kwargs)
        if Path(args[0]) == source:
            (Path(args[1]) / 'assets/extra').write_bytes(b'corrupt')
        return result
    monkeypatch.setattr(shutil, 'copytree', corrupt)
    with pytest.raises(ProductionConflict, match='no coincide'):
        prepare_copy(source, target, transaction)
    rollback_copy(source, target, transaction)
    assert (source / 'assets/extra').read_bytes() == b'another file'
    assert not target.exists()
    assert not any(p.exists() for p in _paths(source, target, transaction))


def test_registration_failure_restores_original_before_removing_copy(project):
    source, target, transaction = project
    prepare_copy(source, target, transaction)
    (target / 'assets/extra').write_bytes(b'changed by registration')
    rollback_copy(source, target, transaction)
    assert (source / 'assets/extra').read_bytes() == b'another file'
    assert not target.exists()


def test_changed_held_original_is_never_deleted(project):
    source, target, transaction = project
    digest = prepare_copy(source, target, transaction)
    _, hold, _ = _paths(source, target, transaction)
    (hold / 'assets/extra').write_bytes(b'external edit')
    with pytest.raises(ProductionConflict, match='cambi'):
        verify_held_copy(source, target, transaction, digest)
    rollback_copy(source, target, transaction)
    assert (source / 'assets/extra').read_bytes() == b'external edit'


def test_symlink_is_not_followed_or_promoted(project):
    source, target, transaction = project
    (source / 'assets/link').symlink_to('/tmp')
    with pytest.raises(ProductionConflict, match='enlaces'):
        prepare_copy(source, target, transaction)
    rollback_copy(source, target, transaction)
    assert (source / 'assets/link').is_symlink()
    assert not target.exists()


def test_cleanup_can_resume_after_partial_removal(project, monkeypatch):
    source, target, transaction = project
    digest = prepare_copy(source, target, transaction)
    verify_held_copy(source, target, transaction, digest)
    _, hold, _ = _paths(source, target, transaction)
    real = shutil.rmtree
    def interrupted(path):
        assert path == hold
        (hold / 'assets/extra').unlink()
        raise OSError('simulated interruption')
    interrupted.avoids_symlink_attacks = True
    monkeypatch.setattr(shutil, 'rmtree', interrupted)
    with pytest.raises(OSError, match='interruption'):
        finish_copy(source, target, transaction)
    monkeypatch.setattr(shutil, 'rmtree', real)
    finish_copy(source, target, transaction)
    assert not hold.exists()
    assert (target / 'assets/extra').read_bytes() == b'another file'


def test_unowned_target_is_never_removed(project):
    source, target, transaction = project
    target.mkdir()
    (target / 'other').write_bytes(b'not ours')
    with pytest.raises(ProductionConflict, match='no se sobrescribe'):
        prepare_copy(source, target, transaction)
    rollback_copy(source, target, transaction)
    assert (target / 'other').read_bytes() == b'not ours'
    assert source.is_dir()


def test_missing_cleanup_permission_fails_before_creating_a_copy(project, monkeypatch):
    source, target, transaction = project
    real_access = os.access
    monkeypatch.setattr(os, 'access', lambda path, mode: False
                        if Path(path) == source / 'assets' else real_access(path, mode))
    with pytest.raises(ProductionConflict, match='no puede limpiar'):
        prepare_copy(source, target, transaction)
    assert (source / 'assets/audio').read_bytes() == b'important original media'
    assert not target.exists()
    assert not any(path.exists() for path in _paths(source, target, transaction))


@pytest.mark.asyncio
async def test_cancellation_waits_for_copy_before_rollback(monkeypatch):
    import asyncio
    from src.adapters.showcase.production import _run_transfer
    started, release = asyncio.Event(), asyncio.Event()
    finished = []
    async def fake_thread(function, *args):
        started.set()
        await release.wait()
        return function(*args)
    monkeypatch.setattr(asyncio, 'to_thread', fake_thread)
    runner = asyncio.create_task(_run_transfer(lambda: finished.append(True)))
    await started.wait()
    runner.cancel()
    await asyncio.sleep(0)
    assert not runner.done()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await runner
    assert finished == [True]
