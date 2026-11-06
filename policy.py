import shlex

SHELL_OPERATORS = [";", "&&", "||", "|", "`", "$(", ">", "<"]
DENY_PATTERNS = ["sudo", "rm -rf", "git push --force", "mkfs"]
SAFE_COMMANDS = {
    ("ls",), ("pwd",),
    ("git", "status"), ("git", "diff"), ("git", "log"),
}
ALWAYS_ALLOW_TOOLS = {"get_current_time", "read_file", "list_files"}


def decide(name, args):
    if name in ALWAYS_ALLOW_TOOLS:
        return "allow"
    if name != "run_command":
        return "ask"
    return decide_command(args.get("command", ""))


def decide_command(command):
    #1. 危险模式
    for dp in DENY_PATTERNS:
        if dp in command.lower():
            return "deny"
    # 2. shell元字符
    for op in SHELL_OPERATORS:
        if op in command:
            return "ask"
    # 3. 拆分
    try:
        args = shlex.split(command)
    except ValueError:
        return "ask"
    if not args:
        return "ask"
    # 4. 安全命令
    hit = _match_safe_prefix(args)
    if hit is None:
        return "ask"
    n,spec = hit
    # 其余参数安全
    return "allow" if _rest_is_safe(args[n:]) else "ask"


def _match_safe_prefix(args):
    best = None
    for s in SAFE_COMMANDS:
        n = len(s)
        if len(s) >= n and tuple(args[:n]) == s:
            if best is None or n > best[0]:
                best = (n,s)
    return best

def _rest_is_safe(rest):
    return all(_arg_is_safe(a) for a in rest)

def _arg_is_safe(a):
    if not a:
        return False
    if a.startswith("/") or a.startswith("~"):
        return False
    if ".." in a.split("/"):
        return False
    return True

print(decide("run_command",{"command":"ls"}))