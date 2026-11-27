import tempfile
from pathlib import Path
import tools
import eval_tasks
import agent
import time
import json
from datetime import datetime
import subprocess
from sandbox import DockerSandbox

EVAL_DIR = Path(__file__).parent / "eval_results" # 只是在内存中创建了一个路径对象，并没有真正的在硬盘中创建一个文件夹

now_time = datetime.now().strftime("%Y%m%d-%H%M%S")

def run_once(task, run_index, approve):
    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp).resolve()
        tools.WORKSPACE = workspace
        session_id = f"eval-{now_time}-{task['id']}-{run_index}"

        sandbox = DockerSandbox(
            workspace = workspace,
            session_id = session_id
        )

        for name, content in task["files"].items():
            (workspace / name).write_text(content, encoding="utf-8")

        messages = [
            {"role": "system", "content": agent.SYSTEM_PROMPT},
            {"role": "user", "content": task["prompt"]},
        ]
        
        start = time.perf_counter()
        
        try:
            sandbox.start()
            available_tools = tools.AVAILABLE_TOOLS.copy()
            available_tools["run_command"] = sandbox.run_command
            result = agent.run_agent_turn(messages, session_id, approve,available_tools)
            passed = task["check"](workspace, result)
            error = None
        except Exception as e:
            result = {"rounds": 0, "prompt_tokens": 0, "completion_tokens": 0, "hit_max_steps": False}
            passed = False
            error = f"{type(e).__name__}: {e}"
        finally:
            try:
                sandbox.close()
            except (subprocess.SubprocessError, OSError) as exc:
                print(f"容器清理失败：{exc}")


        return {
            "task": task["id"],
            "run": run_index,
            "passed": passed,
            "seconds": time.perf_counter() - start,
            "rounds": result["rounds"],
            "prompt_tokens": result["prompt_tokens"],
            "completion_tokens": result["completion_tokens"],
            "hit_max_steps": result["hit_max_steps"],
            "error": error,
        }

for task in eval_tasks.TASKS:
    success_times = 0
    avarage_cost_time = 0
    prompt_tokens = 0
    completion_tokens = 0
    for i in range(3):
        result = run_once(task,i+1,agent.auto_approve)

        if result["passed"]:
            success_times += 1
        avarage_cost_time += result["seconds"]
        prompt_tokens += result["prompt_tokens"]
        completion_tokens += result["completion_tokens"]

        try:
            line = json.dumps(result,ensure_ascii = False,default = str)
        except Exception as e:
            line = json.dumps({
                "id":task["id"],
                "error": f"{type(e).__name__}: {e}",
            },ensure_ascii = False)
        
        try:
            EVAL_DIR.mkdir(parents = True,exist_ok = True) # 需要往此文件夹中写文件，但是此文件夹不一定存在（上面的语法只是在内存中创建了一个路径对象，并不是一个存在于硬盘上的真正的文件夹），所以需要显示创建
            with open(EVAL_DIR / f"{now_time}.jsonl","a",encoding = "utf-8") as f:
                f.write(line + "\n")
        except OSError as e:
            print(f"[警告]，日志写入失败：{e}")

    print(f"任务：{task["id"]}，通过率：{success_times / 3}，平均耗时：{avarage_cost_time / 3}，prompt_tokens为：{prompt_tokens}，completion_tokens为：{completion_tokens}")

