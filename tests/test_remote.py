"""An Overleaf project as a git remote, with nothing but git's own commands."""

import os

import pytest
from fake_overleaf import PROJECT

URL = "coleaf::https://www.overleaf.com/project/" + PROJECT


@pytest.fixture(autouse=True)
def merging(home):
    """Git asks everybody to choose between merge and rebase; `git coleaf init` does, plain `git clone` cannot."""
    with (home / "gitconfig").open("a") as f:
        f.write("[pull]\nrebase = false\n")


def commit(git, folder, name, content, **kwargs):
    (folder / name).parent.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(content)
    git("add", "-f", name, cwd=folder)
    git("commit", "-q", "-m", f"change {name}", cwd=folder)


def count(git, what="HEAD", **kwargs):
    return int(git("rev-list", "--count", what, **kwargs).stdout)


def blank(folder, remote="overleaf"):
    path = folder / ".git/info/exclude-remote-branch" / remote / "main/exclude"
    path.parent.mkdir(parents=True)
    path.write_text("")


def test_the_first_pull(git, paper):
    assert (paper / "main.tex").read_bytes() == b"one\n\ntwo\n\nthree\n"
    assert (paper / "fig/a.png").read_bytes() == b"\x89PNG\r\n"
    assert git("status", "-sb").stdout == "## main...origin/main\n"
    assert git("log", "-1", "--format=%an %s").stdout == "Overleaf Changes on Overleaf\n"
    git("fsck", "--strict")


def test_push_and_nothing_to_do(git, fake, paper):
    commit(git, paper, "main.tex", b"mine\n")
    commit(git, paper, "new/deep/b.tex", b"b\n")
    git("rm", "-q", "fig/a.png")
    git("commit", "-q", "-m", "remove")
    push = git("push")
    assert fake.files == {"main.tex": b"mine\n", "new/deep/b.tex": b"b\n"}
    assert "upload main.tex" in push.stderr and "delete fig/a.png" in push.stderr
    assert git("status", "-sb").stdout == "## main...origin/main\n"
    assert "Everything up-to-date" in git("push").stderr
    git("pull")
    assert count(git) == 4  # no snapshot of what we pushed ourselves


def test_both_sides_change_and_git_merges(git, fake, paper):
    fake.files["main.tex"] = b"ONE\n\ntwo\n\nthree\n"
    commit(git, paper, "main.tex", b"one\n\ntwo\n\nTHREE\n")
    refused = git("push", ok=False)
    assert "[rejected]" in refused.stderr and fake.files["main.tex"] == b"ONE\n\ntwo\n\nthree\n"
    git("pull", "--no-edit")
    assert (paper / "main.tex").read_bytes() == b"ONE\n\ntwo\n\nTHREE\n"
    git("push")
    assert fake.files["main.tex"] == b"ONE\n\ntwo\n\nTHREE\n"


def test_a_conflict_is_an_ordinary_one(git, fake, paper):
    fake.files["main.tex"] = b"theirs\n"
    commit(git, paper, "main.tex", b"mine\n")
    assert "CONFLICT" in git("pull", ok=False).stdout
    commit(git, paper, "main.tex", b"both\n")
    git("push")
    assert fake.files["main.tex"] == b"both\n"


def test_rebase_works_too(git, fake, paper):
    fake.files["other.tex"] = b"o\n"
    commit(git, paper, "main.tex", b"mine\n")
    git("pull", "--rebase")
    git("push")
    assert fake.files == {"main.tex": b"mine\n", "other.tex": b"o\n", "fig/a.png": b"\x89PNG\r\n"}


def test_somebody_edits_while_we_push(git, fake, paper):
    commit(git, paper, "main.tex", b"mine\n")
    hook = paper / ".git/hooks/pre-push"
    hook.write_text("#!/bin/sh\nsleep 0.3\n")
    hook.chmod(0o755)
    downloads = []

    def edit(method, path):
        if path.endswith("/download/zip"):
            downloads.append(path)
            if len(downloads) == 2:
                fake.files["main.tex"] = b"theirs\n"

    fake.on_request = edit
    refused = git("push", ok=False)
    assert "fetch first" in refused.stderr and fake.files["main.tex"] == b"theirs\n"


def test_an_upload_that_breaks_off(git, fake, paper):
    commit(git, paper, "a.tex", b"a\n")
    commit(git, paper, "b.tex", b"b\n")
    fake.refuse = {"b.tex"}
    failed = git("push", ok=False)
    assert "invalid_filename" in failed.stderr and "a.tex" in fake.files and "b.tex" not in fake.files
    fake.refuse = set()
    git("pull", "--no-edit")
    git("push")
    assert fake.files["b.tex"] == b"b\n"
    assert git("status", "-sb").stdout == "## main...origin/main\n"


def test_force_overwrites_what_is_there(git, fake, paper):
    fake.files["main.tex"] = b"theirs\n"
    commit(git, paper, "main.tex", b"mine\n")
    git("push", "--force")
    assert fake.files["main.tex"] == b"mine\n"
    old = git("reflog", "show", "--format=%H", "refs/coleaf/" + PROJECT).stdout.split()[1]
    assert git("show", old + ":main.tex").stdout == "theirs\n"  # still in the reflog


def test_dry_run_sends_nothing(git, fake, paper):
    commit(git, paper, "main.tex", b"mine\n")
    out = git("push", "--dry-run")
    assert "would upload main.tex" in out.stderr and fake.files["main.tex"] == b"one\n\ntwo\n\nthree\n"
    assert not [p for m, p in fake.log if p.endswith("/upload")]
    git("push")
    assert fake.files["main.tex"] == b"mine\n"


def test_only_main_and_no_tags(git, fake, paper):
    git("switch", "-q", "-c", "topic")
    git("tag", "v1")
    assert "only the branch main, no other branches" in git("push", "origin", "topic", ok=False).stderr
    assert "no tags" in git("push", "origin", "v1", ok=False).stderr
    assert "cannot be deleted" in git("push", "origin", ":main", ok=False).stderr
    commit(git, paper, "main.tex", b"topic\n")
    git("push", "origin", "topic:main")  # any local branch may become main
    assert fake.files["main.tex"] == b"topic\n"
    assert git("ls-remote", "--heads", "origin").stdout.endswith("\trefs/heads/main\n")


def test_ignored_files_stay_where_they_are(git, fake, paper):
    commit(git, paper, ".gitignore", b"*.aux\n!keep.aux\n/build/\n")
    (paper / ".git/info/exclude").write_text("*.private\n")
    git("push")
    assert fake.files[".gitignore"] == b"*.aux\n!keep.aux\n/build/\n"
    fake.files |= {"x.aux": b"1", "keep.aux": b"2", "build/out": b"3", "sub/y.private": b"4", "z.tex": b"5\n"}
    git("pull")
    assert not (paper / "x.aux").exists() and not (paper / "build").exists() and not (paper / "sub").exists()
    assert (paper / "keep.aux").exists() and (paper / "z.tex").exists()
    commit(git, paper, "z.tex", b"mine\n")
    git("push")
    assert fake.files["x.aux"] == b"1" and fake.files["sub/y.private"] == b"4" and fake.files["z.tex"] == b"mine\n"


def test_untracked_files_are_never_sent(git, fake, paper):
    (paper / "notes.txt").write_text("private")
    commit(git, paper, "main.tex", b"mine\n")
    git("push")
    assert "notes.txt" not in fake.files


def test_a_tracked_file_that_matches_an_ignore_rule_is_followed(git, fake, paper):
    commit(git, paper, "main.aux", b"tracked\n")
    commit(git, paper, ".gitignore", b"*.aux\n")
    git("push")
    fake.files["main.aux"] = b"edited\n"
    git("pull")
    assert (paper / "main.aux").read_bytes() == b"edited\n"


def test_line_ends_converge(git, fake, paper):
    git("config", "core.autocrlf", "false")
    commit(git, paper, "main.tex", b"a\r\nb\r\n")
    git("push")
    git("pull")
    assert (paper / "main.tex").read_bytes() == b"a\nb\n"
    git("push")
    assert git("status", "-sb").stdout == "## main...origin/main\n"


def test_windows_line_ends_in_the_working_tree_do_not_reach_overleaf(git, fake, paper):
    git("config", "core.autocrlf", "true")
    commit(git, paper, "main.tex", b"a\r\nb\r\n")
    git("push")
    assert fake.files["main.tex"] == b"a\nb\n"
    git("pull")
    assert count(git) == 2


@pytest.mark.skipif(os.name == "nt", reason="executable bit and links")
def test_executable_bit_links_and_submodules(git, fake, paper):
    (paper / "run.sh").write_text("x\n")
    (paper / "run.sh").chmod(0o755)
    git("add", "run.sh")
    git("commit", "-q", "-m", "x")
    git("push")
    git("pull")
    assert git("ls-files", "-s", "run.sh").stdout.startswith("100755") and count(git) == 2
    (paper / "link").symlink_to("main.tex")
    git("add", "link")
    git("commit", "-q", "-m", "link")
    assert "no symbolic links" in git("push", ok=False).stderr and "link" not in fake.files


def test_an_existing_repository(git, fake, tmp_path):
    repo = tmp_path / "old"
    git("init", "-q", "-b", "main", str(repo), cwd=tmp_path)
    commit(git, repo, "mine.tex", b"m\n")
    git("remote", "add", "overleaf", URL, cwd=repo)
    blank(repo)
    git("fetch", "overleaf", cwd=repo)
    assert "unrelated histories" in git("merge", "overleaf/main", cwd=repo, ok=False).stderr
    git("pull", "--no-edit", "--allow-unrelated-histories", "overleaf", "main", cwd=repo)
    git("push", "overleaf", "main", cwd=repo)
    assert set(fake.files) == {"main.tex", "fig/a.png", "mine.tex"}


def test_a_repository_the_project_was_made_from(git, fake, tmp_path):
    repo = tmp_path / "old"
    git("init", "-q", "-b", "main", str(repo), cwd=tmp_path)
    commit(git, repo, "main.tex", b"one\n\ntwo\n\nthree\n")
    commit(git, repo, "fig/a.png", b"\x89PNG\r\n")
    same = git("rev-parse", "HEAD", cwd=repo).stdout
    commit(git, repo, "later.tex", b"l\n")
    git("remote", "add", "overleaf", URL, cwd=repo)
    blank(repo)
    git("fetch", "overleaf", cwd=repo)
    assert git("rev-parse", "overleaf/main", cwd=repo).stdout == same  # recognised by its files
    git("push", "overleaf", "main", cwd=repo)
    assert fake.files["later.tex"] == b"l\n"


def test_git_coleaf_base(git, fake, tmp_path):
    repo = tmp_path / "old"
    git("init", "-q", "-b", "main", str(repo), cwd=tmp_path)
    commit(git, repo, "main.tex", b"one\n\ntwo\n\nthree\n")
    git("coleaf", "init", PROJECT, cwd=repo)
    git("coleaf", "exclude", "--blank", cwd=repo)
    git("coleaf", "base", "HEAD", cwd=repo)
    git("pull", "overleaf", "main", cwd=repo)
    assert (repo / "fig/a.png").exists() and count(git, cwd=repo) == 2


def test_two_computers_with_a_common_origin(git, fake, paper, tmp_path):
    git("remote", "rename", "origin", "overleaf")
    blank(paper)
    git("init", "-q", "--bare", "-b", "main", "hub.git", cwd=tmp_path)
    git("remote", "add", "hub", str(tmp_path / "hub.git"))
    git("push", "-q", "hub", "main")
    git("clone", "-q", "hub.git", "other", cwd=tmp_path)
    other = tmp_path / "other"
    git("remote", "add", "overleaf", URL, cwd=other)
    blank(other)
    git("fetch", "overleaf", cwd=other)
    commit(git, paper, "main.tex", b"from the first\n")
    git("push", "overleaf", "main")
    git("push", "-q", "hub", "main")
    git("pull", "-q", cwd=other)
    git("pull", "overleaf", "main", cwd=other)
    assert count(git, "--all", cwd=other) == 2  # recognised, no snapshot of the other computer's commit


def test_failures_change_nothing(git, fake, paper):
    before = git("for-each-ref").stdout
    fake.files["new.tex"] = b"n\n"
    fake.drop_from_zip = {"fig/a.png"}
    assert "missing in the download: fig/a.png" in git("fetch", ok=False).stderr
    fake.drop_from_zip = set()
    fake.logged_in = False
    assert "git coleaf login" in git("fetch", ok=False).stderr
    fake.logged_in = True
    fake.files, kept = {}, fake.files
    assert "empty on Overleaf" in git("fetch", ok=False).stderr
    assert git("for-each-ref").stdout == before
    fake.files = kept
    git("pull")
    assert (paper / "new.tex").exists()


def test_temporary_failures_and_the_csrf_token(git, fake, paper):
    commit(git, paper, "main.tex", b"mine\n")
    fake.fail_next = [503, 429]
    out = git("push").stderr
    assert "HTTP 503; trying again" in out and "(try 3 of 4)" in out and "upload main.tex (1 of 1, 5 bytes)" in out
    assert fake.files["main.tex"] == b"mine\n"


def test_a_worktree_and_a_bad_address(git, fake, paper, tmp_path):
    git("worktree", "add", "-q", str(tmp_path / "linked"), "-b", "side")
    fake.files["x.tex"] = b"x\n"
    git("pull", "origin", "main", cwd=tmp_path / "linked")
    assert (tmp_path / "linked/x.tex").exists()
    git("remote", "add", "bad", "coleaf::nothing")
    assert "is not an Overleaf project" in git("fetch", "bad", ok=False).stderr


def test_odd_names(git, fake, paper):
    commit(git, paper, "a b/ü 'x\".tex", "ü\n".encode())
    git("push")
    assert fake.files["a b/ü 'x\".tex"] == "ü\n".encode()
    fake.files["é/ñ.tex"] = b"x\n"
    git("pull")
    assert (paper / "é/ñ.tex").exists()
    commit(git, paper, "bad*.tex", b"x\n")
    assert "does not allow the name" in git("push", ok=False).stderr


def test_a_file_that_git_ignores_on_overleaf_and_tracks_here(git, fake, paper):
    (paper / ".git/info/exclude").write_text("*.aux\n")
    fake.files["x.aux"] = b"theirs\n"
    commit(git, paper, "x.aux", b"mine\n")
    git("fetch")
    assert "git ignores these files there" in git("push", ok=False).stderr and fake.files["x.aux"] == b"theirs\n"
    git("push", "--force")
    assert fake.files["x.aux"] == b"mine\n"


def test_a_slow_answer_is_no_silence():
    import time

    from coleaf import helper

    said = []
    with helper.patience(said.append, lambda: "0.5 MB received", every=0.05):
        time.sleep(0.3)
    count = len(said)
    time.sleep(0.15)
    assert "still waiting for Overleaf" in said[0] and "0.5 MB received" in said[0] and len(said) == count


def test_the_client_says_what_it_waits_for(fake):
    from coleaf import client

    states = []

    class Watched(client.Client):
        def __setattr__(self, name, value):
            super().__setattr__(name, value)
            if name == "state":
                states.append(value)

    fake.files["big.png"] = bytes(range(256)) * 4000
    original, client.BASE_URL = client.BASE_URL, fake.url
    try:
        assert len(Watched("c", "token").download_project(PROJECT)) > 1_000_000
    finally:
        client.BASE_URL = original
    assert states[:3] == ["", "no answer yet", "answered, no data yet"] and states[-1] == ""
    assert "0.1 MB received" in states and "1.0 MB received" in states
