import subprocess
from unittest.mock import patch

from sandbox import DockerSandbox

def test_command_is_passed_to_container_shell(tmp_path):
    sandbox = DockerSandbox(tmp_path,"test_session")
    command = "cwd;print('hello')"

    completed = subprocess.CompletedProcess(
        args = [],
        returncode = 0,
        stdout = "ok",
        stderr = ""
    )

    with patch(
        "sandbox.subprocess.run",
        return_value = completed
    ) as mock_run:
        sandbox.start()
        mock_run.reset_mock() # 清空之前的调用记录，让后面的断言只关注run_command调用结果

        sandbox.run_command(command)

        mock_run.assert_called_once()
        args = mock_run.call_args.args[0] # 位置参数，即第一个参数，此时就是执行命令的数组。
        kwargs = mock_run.call_args.kwargs # 关键字参数

        assert args == [
            "docker","exec",
            "--workdir","/workspace",
            sandbox.container_name,
            "sh","-c",command
        ]
        assert kwargs.get("shell",False) is False


def test_run_command_to_get_API_KEY(tmp_path,monkeypatch):
    sandbox = DockerSandbox(tmp_path,"test_session")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-secret") # 在这个测试函数运行期间，临时改动某个变量或者环境；这个测试一跑完，立刻恢复原样。
    try:
        sandbox.start()
        result = sandbox.run_command("echo $DEEPSEEK_API_KEY")
        sandbox.close()
        assert "test-secret" not in result
    finally:
        sandbox.close()
    