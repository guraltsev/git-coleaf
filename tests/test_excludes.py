"""Files held back from one remote: .git/info/exclude-remote-branch/<remote>/<branch>/exclude."""

import pytest
from fake_overleaf import PROJECT


@pytest.fixture
def paper(git, tmp_path):
    git("coleaf", "init", "Paper", "paper", cwd=tmp_path)
    git("coleaf", "exclude", "--suggested")
    git("pull")
    return tmp_path / "paper"


def exclude(paper, *lines, name="overleaf"):
    path = paper / ".git/info/exclude-remote-branch" / name / "main/exclude"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(line + "\n" for line in lines))
    return path


def save(git, paper, **files):
    for name, text in files.items():
        path = paper / name.replace("__", "/").replace("_", ".")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    git("add", "-A")
    git("commit", "-q", "-m", "m")


def in_step(git):
    return (
        git("status", "-sb").stdout == "## main...overleaf/main\n" and git("diff", "main", "overleaf/main").stdout == ""
    )


def test_tracked_files_are_held_back_and_other_remotes_get_them(git, fake, paper, tmp_path):
    assert "CLAUDE.md" in (paper / ".git/info/exclude-remote-branch/overleaf/main/exclude").read_text()
    save(git, paper, CLAUDE_md="c\n", sub__CLAUDE_md="c\n", new_tex="n\n")
    assert "Held back from overleaf" in git("coleaf", "status").stdout
    assert "CLAUDE.md" not in git("push", "--dry-run").stderr
    git("push")
    assert set(fake.files) == {"main.tex", "fig/a.png", "new.tex"} and in_step(git)
    fake.files["new.tex"] = b"theirs\n"
    git("pull")
    assert (paper / "CLAUDE.md").read_text() == "c\n" and (paper / "new.tex").read_text() == "theirs\n"
    save(git, paper, CLAUDE_md="more\n")  # only a held-back file changes
    assert "no file differs" in git("push").stderr
    git("rm", "-q", "CLAUDE.md")
    git("commit", "-q", "-m", "m")
    git("push")
    git("pull")
    assert in_step(git) and not (paper / "CLAUDE.md").exists()
    git("init", "-q", "--bare", "-b", "main", "hub.git", cwd=tmp_path)
    git("remote", "add", "origin", str(tmp_path / "hub.git"))
    git("push", "-q", "origin", "main")
    assert "sub/CLAUDE.md" in git("ls-tree", "-r", "--name-only", "main", cwd=tmp_path / "hub.git").stdout


def test_what_is_on_overleaf_is_neither_fetched_nor_deleted(git, fake, paper):
    exclude(paper, "/private/", "*.bak")
    fake.files |= {"private/x.txt": b"theirs", "sub/y.bak": b"b"}
    save(git, paper, private__x_txt="mine\n", z_tex="z\n")
    git("push")
    git("pull")
    assert fake.files["private/x.txt"] == b"theirs" and fake.files["sub/y.bak"] == b"b"
    assert (paper / "private/x.txt").read_text() == "mine\n" and not (paper / "sub").exists() and in_step(git)


def test_removing_a_pattern_is_no_deletion_and_sends_the_file(git, fake, paper):
    exclude(paper, "notes.txt")
    save(git, paper, notes_txt="n\n")
    git("push")
    assert "notes.txt" not in fake.files
    exclude(paper)
    git("pull")
    assert (paper / "notes.txt").exists()
    git("fetch")
    assert (paper / "notes.txt").exists() and in_step(git)
    save(git, paper, other_tex="o\n")
    git("push")
    assert fake.files["notes.txt"] == b"n\n"
    del fake.files["notes.txt"]  # now it is an ordinary file, and a deletion is one
    git("pull")
    assert not (paper / "notes.txt").exists()


def test_removing_a_pattern_when_overleaf_has_another_version(git, fake, paper):
    exclude(paper, "notes.txt")
    fake.files["notes.txt"] = b"theirs\n"
    save(git, paper, notes_txt="mine\n")
    git("push")
    exclude(paper)
    git("pull")
    assert (paper / "notes.txt").read_text() == "mine\n"
    save(git, paper, other_tex="o\n")
    assert "notes.txt" in git("push", ok=False).stderr and fake.files["notes.txt"] == b"theirs\n"
    git("push", "--force")
    assert fake.files["notes.txt"] == b"mine\n"
    git("pull")
    assert in_step(git)


def test_adding_a_pattern_for_a_file_that_was_sent(git, fake, paper):
    save(git, paper, notes_txt="1\n")
    git("push")
    exclude(paper, "notes.txt")
    save(git, paper, notes_txt="2\n")
    git("push")
    assert fake.files["notes.txt"] == b"1\n"  # stays as it is there
    fake.files["notes.txt"] = b"theirs\n"
    git("pull")
    assert (paper / "notes.txt").read_text() == "2\n" and in_step(git)


def test_a_held_back_gitignore_still_rules(git, fake, paper):
    save(git, paper, _gitignore="*.aux\n")
    git("push")
    assert ".gitignore" not in fake.files
    fake.files["x.aux"] = b"a"
    git("pull")
    assert not (paper / "x.aux").exists()


def test_the_commit_of_another_computer_is_recognised(git, fake, paper, tmp_path):
    save(git, paper, CLAUDE_md="c\n", a_tex="a\n")
    git("push")
    git("clone", "-q", str(paper), "other", cwd=tmp_path)
    other = tmp_path / "other"
    git("coleaf", "init", PROJECT, cwd=other)
    git("coleaf", "exclude", "--suggested", cwd=other)
    git("fetch", "overleaf", cwd=other)
    assert git("rev-parse", "overleaf/main", cwd=other).stdout == git("rev-parse", "main").stdout


def test_a_renamed_remote_and_an_address_do_not_leak(git, fake, paper):
    save(git, paper, CLAUDE_md="c\n", a_tex="a\n")
    git("push", "coleaf::" + PROJECT, "main")  # without the name of the remote
    assert "a.tex" in fake.files and "CLAUDE.md" not in fake.files
    git("remote", "rename", "overleaf", "ol")
    save(git, paper, b_tex="b\n")
    assert "has no exclude file" in git("push", "ol", "main:main", ok=False).stderr and "b.tex" not in fake.files
    assert "belongs to no remote" in git("coleaf", "doctor", ok=False).stdout
    folder = paper / ".git/info/exclude-remote-branch"
    (folder / "overleaf").rename(folder / "ol")
    git("push", "ol", "main:main")
    assert "b.tex" in fake.files and "CLAUDE.md" not in fake.files


def test_links_may_be_held_back_and_worktrees_share_the_file(git, fake, paper, tmp_path):
    exclude(paper, "link")
    (paper / "link").symlink_to("main.tex")
    save(git, paper, a_tex="a\n")
    git("worktree", "add", "-q", str(tmp_path / "linked"), "-b", "side")
    git("push", "overleaf", "side:main", cwd=tmp_path / "linked")
    assert "link" not in fake.files and "a.tex" in fake.files
    git("pull", "overleaf", "main")
    assert (paper / "link").is_symlink()


def test_an_upload_that_breaks_off(git, fake, paper):
    exclude(paper, "notes.txt")
    save(git, paper, notes_txt="n\n", a_tex="a\n", b_tex="b\n")
    fake.refuse = {"b.tex"}
    git("push", ok=False)
    fake.refuse = set()
    git("pull", "--no-edit")
    git("push")
    git("pull")
    assert fake.files["b.tex"] == b"b\n" and "notes.txt" not in fake.files
    assert (paper / "notes.txt").exists() and in_step(git)


def test_without_an_exclude_file_nothing_works_and_overleaf_is_not_asked(git, fake, paper):
    path = exclude(paper)
    path.unlink()
    save(git, paper, a_tex="a\n")
    before = list(fake.log)
    for args in (["fetch"], ["pull"], ["push"], ["push", "--force"], ["ls-remote", "overleaf"]):
        assert "has no exclude file" in git(*args, ok=False).stderr
    assert "with an exclude file" in git("push", "coleaf::" + PROJECT, "main", ok=False).stderr
    assert fake.log == before and "git coleaf exclude --suggested" in git("coleaf", "status").stdout
    assert "no exclude file" in git("coleaf", "doctor", ok=False).stdout
    path.write_text("")
    git("push")
    assert "a.tex" in fake.files


def test_the_file_is_made_only_when_asked(git, paper, tmp_path):
    assert "CLAUDE.md" in git("coleaf", "exclude").stdout
    assert "there already" in git("coleaf", "exclude", "--blank", ok=False).stderr
    path = exclude(paper)
    path.unlink()
    assert "--suggested" in git("coleaf", "exclude", ok=False).stderr and not path.exists()
    assert "(blank" in git("coleaf", "exclude", "--blank").stdout and path.read_text() == ""
    assert "not an Overleaf project" in git("coleaf", "exclude", "--remote", "nope", ok=False).stderr
    made = git("coleaf", "init", PROJECT, "fresh", cwd=tmp_path).stdout
    assert "git coleaf exclude --suggested" in made
    assert not (tmp_path / "fresh/.git/info/exclude-remote-branch").exists()


def test_git_clone_points_to_init(git, fake, home, tmp_path):
    before = list(fake.log)
    refused = git("clone", "coleaf::" + PROJECT, "x", cwd=tmp_path, ok=False)
    assert "git coleaf init " + PROJECT in refused.stderr and fake.log == before
