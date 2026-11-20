import subprocess
from pathlib import Path

def truncate_tail(text,limit=2000):
    if len(text) <= limit:
        return text
    return f"前面{len(text) - limit}个字符被省略\n" + text[-limit:]

class DockerSandbox:
    def __init__(self,workspace,session_id,image = "python:3.12-slim"):
        self.workspace = Path(workspace).resolve()
        self.container_name = f"mini-agent-{session_id}"
        self.image = image
        self.started = False

    def start(self):
        if self.started:
            return "容器已经在运行，无需重复运行"

        self.workspace.mkdir(parents = True,exist_ok = True)

        completed = subprocess.run(
            [
                "docker","run",
                "-d",
                "--rm",
                "--pull=never",
                "--network","none",
                "--volume",f"{self.workspace}:/workspace",
                "--workdir","/workspace",
                "--name",self.container_name,
                self.image,
                "sleep","infinity"
            ],
            capture_output = True,
            text = True,
            check = True
        )

        self.started = True
        return completed.stdout.strip()

    def run_command(self,command):
        if not self.started:
            raise RuntimeError("执行环境未启动，请重启容器")

        try:
            completed = subprocess.run(
                [
                    "docker","exec",
                    "--workdir","/workspace",
                    self.container_name,
                    "sh","-c",command
                ],
                capture_output = True,
                text = True,
                timeout = 30
            )
        except subprocess.TimeoutExpired as exc:
            self.close()
            raise RuntimeError(
                "命令执行超时，容器已关，请重启容器"
            )from exc

        status = "运行成功" if completed.returncode == 0 else "运行失败"
        return (
            f"{status},退出码：{completed.returncode}\n"
            f"stdout:\n{truncate_tail(completed.stdout)}\n"
            f"stderr:\n{truncate_tail(completed.stderr)}\n"
        )

    def close(self):
        if not self.started:
            return

        subprocess.run(
            ["docker","rm","-f",self.container_name],
            capture_output = True,
            text = True,
            check = True,
            timeout = 10
        )

        self.started = False

