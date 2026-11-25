"""The help for people: every step that the guide tells is done here, on a fresh git configuration."""

import re

from fake_overleaf import PROJECT

from coleaf import explain


def save(git, folder, name, text, message="m"):
    (folder / name).parent.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(text)
    git("add", ".", cwd=folder)
    git("commit", "-m", message, cwd=folder)


def begin(git, tmp_path):
    git("coleaf", "init", "Paper", "paper", cwd=tmp_path)
    git("coleaf", "exclude", "--suggested")
    git("pull")
    return tmp_path / "paper"


def say(git, **kwargs):
    return git("coleaf", "status", **kwargs).stdout


def test_start_and_daily(git, fake, tmp_path):
    assert "not a git repository" in say(git, cwd=tmp_path)
    git("coleaf", "init", "Paper", "paper", cwd=tmp_path)
    git("coleaf", "exclude", "--suggested")
    assert "Nothing has been downloaded" in say(git)
    git("pull")
    paper = tmp_path / "paper"
    assert "the same" in say(git) and "Next: nothing" in say(git)
    (paper / "main.tex").write_text("one\n\ntwo\n\nTHREE\n")
    (paper / "new.tex").write_text("n\n")
    assert "1 change not committed" in say(git) and "1 new file that git does not track" in say(git)
    git("add", ".")
    git("commit", "-m", "mine")
    assert "1 commit of yours not sent" in say(git) and "Next: git push overleaf HEAD:main" in say(git)
    fake.files["main.tex"] = b"ONE\n\ntwo\n\nthree\n"  # they and I: no setting for pull is needed
    pulled = git("pull", "--no-edit")
    assert "1 file changed on Overleaf" in pulled.stderr and "M main.tex" in pulled.stderr
    assert "sent 2 files" in git("push").stderr
    assert fake.files["main.tex"] == b"ONE\n\ntwo\n\nTHREE\n" and "the same" in say(git)
    fake.files["main.tex"] = b"look first\n"
    git("fetch", "overleaf")
    assert "look first" in git("log", "-p", "main..overleaf/main").stdout
    assert "On Overleaf, and not in your branch main" in say(git) and "Next: git pull overleaf main" in say(git)
    git("merge", "overleaf/main")
    assert "coleaf:" not in git("fetch", "-q", "overleaf").stderr
    out = git("fetch", "overleaf").stderr
    assert "nothing has changed on Overleaf" in out and "no download is needed" in out
    out = git("-c", "coleaf.full=true", "fetch", "overleaf").stderr
    assert "downloading" in out and "3 files, " in out and "nothing has changed on Overleaf" in out


def test_conflicts(git, fake, tmp_path):
    paper = begin(git, tmp_path)
    fake.files["main.tex"] = b"theirs\n"
    save(git, paper, "main.tex", "mine\n")
    assert "rejected" in git("push", ok=False).stderr
    git("pull", ok=False)
    assert "in the middle of a merge" in say(git)
    git("merge", "--abort")
    git("pull", ok=False)
    (paper / "main.tex").write_text("both\n")
    git("add", "main.tex")
    git("commit", "--no-edit")
    git("push")
    assert fake.files["main.tex"] == b"both\n"


def test_ignoring(git, fake, tmp_path):
    paper = begin(git, tmp_path)
    save(git, paper, "private.txt", "p\n")
    git("push")
    assert "private.txt" in fake.files
    git("rm", "--cached", "private.txt")
    (paper / ".git/info/exclude").write_text("private.txt\n")
    git("commit", "-m", "not tracked")
    git("push")
    assert "private.txt" not in fake.files and (paper / "private.txt").exists()


def test_branches_and_a_second_remote(git, fake, tmp_path):
    paper = begin(git, tmp_path)
    git("init", "--bare", "-q", "-b", "main", "hub.git", cwd=tmp_path)
    git("remote", "add", "origin", str(tmp_path / "hub.git"))
    git("push", "origin", "--all")
    git("switch", "-c", "new-section")
    save(git, paper, "s.tex", "s\n")
    git("switch", "main")
    git("pull")
    assert "s.tex" not in fake.files
    git("merge", "new-section")
    git("push")
    assert "s.tex" in fake.files
    # somebody merges a pull request on the hub
    git("clone", "-q", "hub.git", "their", cwd=tmp_path)
    save(git, tmp_path / "their", "pr.tex", "p\n")
    git("push", cwd=tmp_path / "their")
    fake.files["o.tex"] = b"o\n"
    git("pull", "--no-edit", "origin", "main")
    git("pull", "--no-edit", "overleaf", "main")
    git("push", "overleaf")
    git("push", "origin", "main")
    assert {"pr.tex", "o.tex"} <= set(fake.files)
    assert "o.tex" in git("ls-tree", "--name-only", "main", cwd=tmp_path / "hub.git").stdout


def test_existing(git, fake, tmp_path):
    repo = tmp_path / "old"
    git("init", "-q", "-b", "main", str(repo), cwd=tmp_path)
    save(git, repo, "mine.tex", "m\n")
    assert "not connected" in say(git, cwd=repo)
    assert "guide existing" in git("coleaf", "init", PROJECT, cwd=repo).stdout
    git("coleaf", "exclude", "--suggested", cwd=repo)
    git("fetch", "overleaf", cwd=repo)
    assert "no common past" in say(git, cwd=repo)
    git("pull", "--no-edit", "--allow-unrelated-histories", "overleaf", "main", cwd=repo)
    assert "would upload mine.tex" in git("push", "--dry-run", "overleaf", cwd=repo).stderr


def test_undo(git, fake, tmp_path):
    paper = begin(git, tmp_path)
    old = fake.files["main.tex"]
    save(git, paper, "main.tex", "wrong\n")
    git("push")
    git("revert", "--no-edit", "HEAD")
    git("push")
    assert fake.files["main.tex"] == old
    fake.files["main.tex"] = b"theirs\n"
    save(git, paper, "main.tex", "mine\n")
    git("push", "--force")
    assert PROJECT in say(git)
    log = git("reflog", "show", "refs/coleaf/" + PROJECT).stdout
    assert "snapshot" in log
    last = git("log", "-g", "--format=%H", "refs/coleaf/" + PROJECT).stdout.split()[1]
    assert "theirs" in git("diff", last, "main").stdout


def test_a_detached_head_and_odd_names_in_status(git, fake, tmp_path):
    paper = begin(git, tmp_path)
    save(git, paper, "ü b.tex", "x\n")
    git("switch", "--detach")
    assert "ü b.tex" in say(git)


def test_every_topic_is_shown_and_every_command_of_the_guide_exists(git, home):
    listed = git("coleaf", "guide", cwd=home).stdout
    commands = set(re.findall(r"^  (?:  )?  ?(\w+) ", git("coleaf", "help", cwd=home).stdout, re.MULTILINE))
    for topic, (title, path) in explain.topics().items():
        assert title in listed and title.startswith(topic + ": ")
        text = git("coleaf", "guide", topic, cwd=home).stdout
        for named in re.findall(r"git coleaf guide (\w+)", text):
            assert named in explain.topics()
        for used in re.findall(r"`git coleaf (\w+)", text):
            assert used in commands, (topic, used, commands)
    assert "Topics: start, daily" in git("coleaf", "guide", "nope", cwd=home, ok=False).stderr


def test_no_command_and_doctor(git, home, paper):
    assert "guide start" in git("coleaf").stdout
    out = git("coleaf", "doctor", ok=None).stdout
    assert "login: " + str(home) in out and "remote origin: project" in out
