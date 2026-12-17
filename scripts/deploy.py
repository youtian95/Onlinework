# VS Code 调用本脚本，通过 SSH 检查或部署系统，不上传本地作业。
# 读取 .vscode/deploy.local.json，传入 --check 时仅检查，输出远端日志和退出码。
import argparse
import json
import shlex
import subprocess
from pathlib import Path

# 第一个参数为模式，其余参数为各班项目目录。先检查全部目录，再逐个部署。
REMOTE = """
set -e
mode=$1
shift
for dir in "$@"; do
    echo "检查 $dir"
    cd -- "$dir"
    test "$(git branch --show-current)" = main || { echo '请切换到 main 分支'; exit 1; }
    docker compose config --quiet
    git fetch origin main
    git log -1 --oneline FETCH_HEAD
    # 两边都改过配置时停止，避免覆盖各班端口。
    if ! git diff --quiet HEAD -- docker-compose.yml && ! git diff --quiet HEAD FETCH_HEAD -- docker-compose.yml; then
        echo '请先手动合并 docker-compose.yml'
        exit 1
    fi
done
if [ "$mode" = check ]; then exit 0; fi
for dir in "$@"; do
    echo "部署 $dir"
    cd -- "$dir"
    git merge --ff-only --no-overwrite-ignore FETCH_HEAD
    docker compose up -d --build
done
"""

if __name__ == "__main__":
    # 读取任务选项和本机 SSH 配置。
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="仅检查部署环境")
    mode = "check" if parser.parse_args().check else "deploy"
    config = json.loads((Path(__file__).resolve().parents[1] / ".vscode/deploy.local.json").read_text(encoding="utf-8-sig"))
    key = ["-i", str(Path(config["identity_file"]).expanduser())] if config.get("identity_file") else []
    # 一次 SSH 会话处理所有目录，远端失败时直接返回错误码。
    command = shlex.join(["bash", "-s", "--", mode, *config["directories"]])
    raise SystemExit(subprocess.run(["ssh", "-T", *key, "--", config["host"], command], input=REMOTE.encode()).returncode)
