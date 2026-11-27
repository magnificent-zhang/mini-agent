import os
import json
from openai import OpenAI
from sandbox import DockerSandbox
from tools import TOOLS, AVAILABLE_TOOLS, safe_path,WORKSPACE
from context import compact_tool_results
from logger import log_event
import uuid
import time
import subprocess
from policy import decide


client = OpenAI(
    api_key = os.environ["DEEPSEEK_API_KEY"],
    base_url = "https://api.deepseek.com",
)

MODEL = "deepseek-flash"
SYSTEM_PROMPT = "你是一个说话简洁但精准的助手，修改已有文件时只用 edit_file。edit_file 失败时，先用 read_file 查看原文，再提供更精确的 old_text 重试，不要改用 write_file 重写整个文件。环境为：Python 3.12"

def auto_approve(name, args):
    return True

def ask_approval(name, args):
    print(f"\n[需要审批] 工具：{name}")
    if name == "write_file":
        path = args.get("path")
        full = safe_path(path)
        if full.exists():
            print("将覆盖已有文件")
    if name == "edit_file":
        old_text = args.get("old_text")
        new_text = args.get("new_text")
        print(f"被修改的文本为：{old_text}\n修改后的文本为：{new_text}")
    if name == "run_command":
        command = args.get("command")
        print(f"运行的命令是：{command}")
    answer = input("是否允许？(y/n) ")
    return answer.strip().lower() == "y"

def run_agent_turn(messages,session_id,approve,available_tools):
    i = 0
    final_answer = ""
    prompt_tokens_count = 0
    completion_tokens_count = 0
    isHitMaxSteps = False
    while True:
        if i >= 20:
            print("超过最大轮数！")
            isHitMaxSteps = True
            messages.append({"role":"assistant","content":"[任务未能在限定步数内完成]"})
            log_event(session_id,"max_steps",warning = "超过最大轮数限制")
            break
        i = i + 1
        compact_tool_results(messages)
        pre_time = time.perf_counter()
        response = client.chat.completions.create(
            model = MODEL,
            messages = messages,
            tools = TOOLS,
        )
        next_time = time.perf_counter()
        msg = response.choices[0].message
        usage = response.usage
        prompt_tokens_count += usage.prompt_tokens
        completion_tokens_count += usage.completion_tokens
        log_event(session_id,"model_call",round = i,prompt_tokens = usage.prompt_tokens,completion_tokens = usage.completion_tokens,seconds = next_time - pre_time,isUseTools = True if msg.tool_calls else False)
        if msg.tool_calls:
            messages.append(msg)
            for call in msg.tool_calls:
                decision = None
                result = "用户拒绝了本次工具调用，未执行。"
                name = call.function.name
                args = {}
                cost_time = 0
                isApproval = None
                isError = False
                if name not in available_tools: 
                    result = f"错误：工具 {name} 不存在。可用的工具有：{list(available_tools.keys())}"
                else:
                    try:
                        args = json.loads(call.function.arguments)
                        decision = decide(name,args)
                        if decision == "deny":
                            result = f"错误：本次执行了危险命令，已自动拒绝。"
                        elif decision == "ask":
                            isApproval = approve(name,args)
                        if isApproval == True or decision == "allow":
                            pre_time = time.perf_counter()
                            result = str(available_tools[name](**args))
                            next_time = time.perf_counter()
                            cost_time = next_time - pre_time
                    except Exception as e:
                        isError = True
                        result = f"工具执行出错：{type(e).__name__}:{e}"
                log_event(session_id,"tool_call",name = name,arguments = call.function.arguments,approved = isApproval ,result = result,seconds = cost_time,isError = isError,decision = decision)
                messages.append({
                    "role":"tool",
                    "tool_call_id":call.id,
                    "content":result,
                })
        else:
            final_answer = msg.content
            messages.append({"role":"assistant","content":msg.content})
            log_event(session_id,"final_answer",content = msg.content)
            break
    return {
        "final_answer": final_answer,
        "rounds": i,
        "prompt_tokens": prompt_tokens_count,
        "completion_tokens": completion_tokens_count,
        "hit_max_steps": isHitMaxSteps,
    }


def main():
    session_id = uuid.uuid4().hex[:8]
    messages = [{"role": "system","content": SYSTEM_PROMPT}]

    sandbox = DockerSandbox(
        workspace = WORKSPACE,
        session_id = session_id
    )

    try:
        sandbox.start()
        available_tools = AVAILABLE_TOOLS.copy()
        available_tools["run_command"] = sandbox.run_command
        while True:
            user_input = input("User:")
            if user_input.lower() in ["exit","quit"]:
                print("see you later")
                break
            if user_input == "":
                continue

            messages.append({"role":"user","content":user_input})
            log_event(session_id,"user_message",content = user_input)

            result = run_agent_turn(messages,session_id, approve = ask_approval,available_tools = available_tools)
            answer = (result["final_answer"] or "").strip()
            print("model:",answer if answer else "[模型返回了空内容]")

    except (KeyboardInterrupt, EOFError): # 用户中止当前运行的程序，调用input()时遇到文件结束符（适用于用户用快捷键结束输入流的场景）
        print("\n会话结束")

    except subprocess.CalledProcessError as exc: # 适用subprocess.run()时返回了非0退出码
        print(f"Docker 操作失败：{exc.stderr or exc}")

    except OSError as exc: # 由操作系统或者底层调用引发的错误，例如找不到可执行文件等
        print(f"执行环境错误：{exc}")

    finally:
        try:
            sandbox.close()
        except (subprocess.SubprocessError, OSError) as exc:
            print(f"容器清理失败：{exc}")
        

if __name__ == "__main__":
    main()

