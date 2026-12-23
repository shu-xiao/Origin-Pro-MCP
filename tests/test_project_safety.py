"""N5 (data destruction): save_project must never let an EMPTY project overwrite
a real .opju, must keep a pre-overwrite .bak, and load_project must keep a
pre-load .bak (o.Load is read-only, but the backup is the recovery net)."""
import pytest


def _make_empty(fake):
    fake.books = []
    fake.graphs = []
    fake.matrices = []


def test_save_project_refuses_empty_over_real_file(fake_origin, tmp_path):
    from origin_pro_mcp.tools.project import save_project
    _make_empty(fake_origin)                     # 0 windows (e.g. after flaky load)
    real = tmp_path / "study.opju"
    real.write_bytes(b"REALPROJECT" * 500)       # ~5.5 KB "real" project
    before = real.read_bytes()
    with pytest.raises(ValueError, match="Refusing to save"):
        save_project(str(real))
    assert real.read_bytes() == before           # untouched
    assert fake_origin.saved_paths == []         # Origin.Save never called


def test_save_project_no_path_refuses_when_empty(fake_origin):
    from origin_pro_mcp.tools.project import save_project
    _make_empty(fake_origin)
    with pytest.raises(ValueError, match="Refusing to save"):
        save_project()                            # save-to-current with empty project
    assert fake_origin.saved_paths == []


def test_save_project_backs_up_before_overwrite(fake_origin, tmp_path):
    from origin_pro_mcp.tools.project import save_project
    real = tmp_path / "study.opju"
    real.write_bytes(b"OLD" * 1000)               # existing project to be overwritten
    out = save_project(str(real))                 # non-empty fake -> saves + backs up
    assert (tmp_path / "study.opju.bak").exists()
    assert (tmp_path / "study.opju.bak").read_bytes() == b"OLD" * 1000
    assert "backup" in out
    assert str(real) in fake_origin.saved_paths


def test_save_project_no_backup_for_new_file(fake_origin, tmp_path):
    from origin_pro_mcp.tools.project import save_project
    target = tmp_path / "brand_new.opju"          # does not exist yet
    save_project(str(target))
    assert not (tmp_path / "brand_new.opju.bak").exists()


def test_load_project_backs_up_target(fake_origin, tmp_path):
    from origin_pro_mcp.tools.project import load_project
    real = tmp_path / "study.opju"
    real.write_bytes(b"DATA" * 1000)
    load_project(str(real))                       # non-empty fake -> load succeeds
    assert (tmp_path / "study.opju.bak").exists()
    assert (tmp_path / "study.opju.bak").read_bytes() == b"DATA" * 1000


# --- 2026-11-23: load -> save() -> save(path) used to overwrite the .bak ------ #


def test_in_place_save_uses_full_path_not_empty_string(fake_origin, tmp_path):
    from origin_pro_mcp.tools.project import load_project, save_project
    real = tmp_path / "study.opju"
    real.write_bytes(b"ORIG" * 1000)
    load_project(str(real))
    out = save_project()
    assert fake_origin.saved_paths == [str(real)]   # never Save("")
    assert str(real) in out


def test_in_place_save_false_but_file_written_counts_as_saved(fake_origin, tmp_path):
    # Origin 2018: Save() writes the file yet returns False.
    from origin_pro_mcp.tools.project import load_project, save_project
    real = tmp_path / "study.opju"
    real.write_bytes(b"ORIG" * 1000)
    load_project(str(real))

    def writes_but_says_no(path):
        fake_origin.saved_paths.append(path)
        with open(path, "wb") as fh:
            fh.write(b"EDITED" * 1000)
        return False

    fake_origin.Save = writes_but_says_no
    out = save_project()
    assert "saved" in out.lower()


def test_in_place_save_reports_real_failure(fake_origin, tmp_path):
    from origin_pro_mcp.tools.project import load_project, save_project
    real = tmp_path / "study.opju"
    real.write_bytes(b"ORIG" * 1000)
    load_project(str(real))
    fake_origin.save_result = False                 # nothing written
    with pytest.raises(ValueError, match="could not save"):
        save_project()


def test_backup_keeps_original_across_repeated_saves(fake_origin, tmp_path):
    from origin_pro_mcp.tools.project import load_project, save_project
    real = tmp_path / "study.opju"
    bak = tmp_path / "study.opju.bak"
    real.write_bytes(b"ORIG" * 1000)
    load_project(str(real))                          # .bak = original
    real.write_bytes(b"EDITED" * 1000)               # first save wrote edits
    save_project()
    save_project(str(real))                          # the call that used to clobber
    assert bak.read_bytes() == b"ORIG" * 1000


def test_new_project_starts_a_new_backup_cycle(fake_origin, tmp_path):
    from origin_pro_mcp.tools.project import load_project, new_project, save_project
    real = tmp_path / "study.opju"
    bak = tmp_path / "study.opju.bak"
    real.write_bytes(b"V1" * 1000)
    load_project(str(real))
    real.write_bytes(b"V2" * 1000)
    fake_origin.NewProject = lambda: True
    new_project()
    save_project(str(real))
    assert bak.read_bytes() == b"V2" * 1000


def test_in_place_save_without_file_location_does_not_call_save(fake_origin):
    from origin_pro_mcp.tools.project import save_project
    with pytest.raises(ValueError, match="no file location"):
        save_project()
    assert fake_origin.saved_paths == []


# --- the remembered path goes stale when another project is opened ------------ #


def _open_by_hand(fake, folder, name):
    """Another project opened in Origin itself: the server is not told."""
    registers = {"%X": str(folder), "%G": name}
    fake.LTStr = lambda var: registers.get(var, "")


def test_in_place_save_follows_the_project_that_is_open(fake_origin, tmp_path):
    from origin_pro_mcp.tools.project import load_project, save_project
    a, b = tmp_path / "a.opju", tmp_path / "b.opju"
    a.write_bytes(b"A" * 4000)
    b.write_bytes(b"B" * 4000)
    load_project(str(a))
    _open_by_hand(fake_origin, tmp_path, "b")
    save_project()
    assert fake_origin.saved_paths == [str(b)]      # never over a.opju


def test_in_place_save_refuses_when_the_open_project_was_never_saved(fake_origin, tmp_path):
    from origin_pro_mcp.tools.project import load_project, save_project
    a = tmp_path / "a.opju"
    a.write_bytes(b"A" * 4000)
    load_project(str(a))
    _open_by_hand(fake_origin, tmp_path, "UNTITLED")
    with pytest.raises(ValueError, match="no file location"):
        save_project()
    assert fake_origin.saved_paths == []


def test_in_place_save_does_not_guess_between_opj_and_opju(fake_origin, tmp_path):
    from origin_pro_mcp.tools.project import load_project, save_project
    opj, opju = tmp_path / "s.opj", tmp_path / "s.opju"
    opj.write_bytes(b"1" * 4000)
    opju.write_bytes(b"2" * 4000)
    _open_by_hand(fake_origin, tmp_path, "s")
    with pytest.raises(ValueError, match="cannot be determined"):
        save_project()
    load_project(str(opj))                           # now the extension is known
    save_project()
    assert fake_origin.saved_paths == [str(opj)]


def test_autosave_follows_the_project_that_is_open(fake_origin, tmp_path):
    from origin_pro_mcp.autosave import save_in_place
    from origin_pro_mcp.tools.project import load_project
    a, b = tmp_path / "a.opju", tmp_path / "b.opju"
    a.write_bytes(b"A" * 4000)
    b.write_bytes(b"B" * 4000)
    load_project(str(a))
    _open_by_hand(fake_origin, tmp_path, "b")
    save_in_place(fake_origin, str(a))
    assert fake_origin.saved_paths == [str(b)]
    _open_by_hand(fake_origin, tmp_path, "UNTITLED")
    save_in_place(fake_origin, str(a))
    assert fake_origin.saved_paths == [str(b)]      # no file of its own: not saved


def test_same_file_name_in_another_folder_is_another_project(fake_origin, tmp_path):
    from origin_pro_mcp.tools.project import load_project, save_project
    for sub in ("one", "two"):
        (tmp_path / sub).mkdir()
        (tmp_path / sub / "s.opju").write_bytes(b"x" * 4000)
    _open_by_hand(fake_origin, tmp_path / "one", "s")
    load_project(str(tmp_path / "one" / "s.opju"))
    _open_by_hand(fake_origin, tmp_path / "two", "s")
    save_project()
    assert fake_origin.saved_paths == [str(tmp_path / "two" / "s.opju")]


def test_load_that_leaves_an_empty_project_forgets_the_old_path(fake_origin, tmp_path):
    from origin_pro_mcp.origin_connection import get_remembered_project_path
    from origin_pro_mcp.tools.project import load_project
    a, b = tmp_path / "a.opju", tmp_path / "b.opju"
    a.write_bytes(b"A" * 4000)
    b.write_bytes(b"B" * 4000)
    load_project(str(a))
    _make_empty(fake_origin)
    with pytest.raises(ValueError, match="empty"):
        load_project(str(b))
    assert get_remembered_project_path() is None


def _no_backups(monkeypatch):
    from origin_pro_mcp.tools import project

    def refuse(*_a):
        raise PermissionError("locked")

    monkeypatch.setattr(project.shutil, "copy2", refuse)


def test_save_says_when_there_is_no_backup(fake_origin, tmp_path, monkeypatch):
    from origin_pro_mcp.tools.project import load_project, save_project
    real = tmp_path / "study.opju"
    real.write_bytes(b"ORIG" * 1000)
    _no_backups(monkeypatch)
    load_project(str(real))
    assert "could NOT be backed up" in save_project()
    assert "could NOT be backed up" in save_project(str(real))
    assert "WARNING" not in save_project(str(tmp_path / "new.opju"))


def test_other_projects_file_is_not_overwritten_without_backup(
        fake_origin, tmp_path, monkeypatch):
    from origin_pro_mcp.tools.project import save_project
    other = tmp_path / "other.opju"
    other.write_bytes(b"OTHER" * 1000)
    _no_backups(monkeypatch)
    with pytest.raises(ValueError, match="could not be backed up"):
        save_project(str(other))
    assert fake_origin.saved_paths == []
