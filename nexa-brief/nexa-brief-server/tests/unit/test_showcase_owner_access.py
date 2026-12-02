from src.adapters.showcase.owner_access import _add_user, _bits


def test_granting_owner_does_not_unmask_other_principals():
    acl = '\n'.join(['user::rw-', 'user:2001:rwx', 'group::rw-',
                     'group:3001:rwx', 'mask::r--', 'other::---'])
    result = dict((tag + ':' + name, _bits(mode)) for tag, name, mode in
                  (line.split(':') for line in _add_user(acl, 1000, 6).splitlines()))
    assert result['user:1000'] == 6
    assert result['mask:'] == 6
    assert result['user:2001'] == 4
    assert result['group:3001'] == 4
    assert result['group:'] == 4


def test_grant_handles_acl_without_named_entries():
    result = _add_user('user::rwx\ngroup::r-x\nother::---', 1000, 7)
    assert 'user:1000:rwx' in result
    assert 'group::r-x' in result
    assert 'mask::rwx' in result


def test_metadata_replacement_preserves_existing_access(tmp_path):
    import os
    import stat
    from src.adapters.showcase.production import _write_owned
    path = tmp_path / 'info.json'
    path.write_text('{"before": true}')
    path.chmod(0o644)
    _write_owned(path, {'after': True}, [os.geteuid(), 6])
    assert stat.S_IMODE(path.stat().st_mode) == 0o644
    assert '"after": true' in path.read_text()


def test_failed_acl_preparation_does_not_replace_metadata(tmp_path, monkeypatch):
    import os
    import pytest
    import src.adapters.showcase.owner_access as access
    from src.adapters.showcase.production import _write_owned
    path = tmp_path / 'info.json'
    path.write_text('original')
    def fail(*args):
        raise OSError('acl unavailable')
    monkeypatch.setattr(access, 'copy_access', fail)
    with pytest.raises(OSError, match='acl unavailable'):
        _write_owned(path, {'after': True}, [os.geteuid(), 6])
    assert path.read_text() == 'original'
