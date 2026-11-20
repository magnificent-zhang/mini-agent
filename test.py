import uuid

from sandbox import DockerSandbox
from tools import WORKSPACE


sandbox = DockerSandbox(WORKSPACE, uuid.uuid4().hex[:8])

try:
    sandbox.start()
    print(sandbox.run_command("pwd"))
    print(sandbox.run_command("python --version"))
    print(sandbox.run_command("printf 'first\\n'; printf 'second\\n'"))
finally:
    sandbox.close()