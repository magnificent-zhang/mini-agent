import tools
from policy import decide

def test_read_file_policy(tmp_path,monkeypatch):
    monkeypatch.setattr(tools,"WORKSPACE",tmp_path)
    (tmp_path / "a.txt").write_text("hello",encoding = "utf-8")
    assert decide("read_file",(tmp_path / "a.txt")) == "allow"

def test_write_file_policy(tmp_path,monkeypatch):
    monkeypatch.setattr(tools,"WORKSPACE",tmp_path)
    assert decide("write_file",{"path":tmp_path / "helo.txt","content":"hello world"}) == "ask"

def test_ls_policy():
    assert decide("run_command",{"command":"ls"}) == "allow"

def test_ls_la_src_policy():
    assert decide("run_command",{"command":"ls -la src"}) == "allow"

def test_git_status_policy():
    assert decide("run_command",{"command":"git status"}) == "allow"

def test_git_push_force_policy():
    assert decide("run_command",{"command":"git push --force"}) == "deny"

def test_ls_rm_rf_policy():
    assert decide("run_command",{"command":"ls; rm -rf"}) != "allow"

def test_ls_cat_zshrc_policy():
    assert decide("run_command",{"command":"ls && cat ~/.zshrc"}) != "allow"

def test_ls_double_point_policy():
    assert decide("run_command",{"command":"ls ../"}) != "allow"

def test_ls_root_policy():
    assert decide("run_command",{"command":"ls /Users"}) != "allow"

def test_cat_policy(tmp_path,monkeypatch):
    monkeypatch.setattr(tools,"WORKSPACE",tmp_path)
    (tmp_path / "notes.txt").write_text("hello",encoding = "utf-8")
    assert decide("run_command",{"command":"cat notes.txt"}) == "ask"

def test_python_policy(tmp_path,monkeypatch):
    monkeypatch.setattr(tools,"WORKSPACE",tmp_path)
    (tmp_path / "hello.py").write_text("print('hello')",encoding = "utf-8")
    assert decide("run_command",{"command":"python hello.py"}) == "ask"

def test_sudo_policy():
    assert decide("run_command",{"command":"sudo ls"}) == "deny"

def test_echo_policy():
    assert decide("run_command",{"command":"echo 'unclosed"}) == "ask"
