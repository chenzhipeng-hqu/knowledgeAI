"""
build_all.py — 一键打包 KnowledgeAI 并生成可分发安装包

步骤：
  1. 构建前端 (npm run build)
  2. 用 PyInstaller 打包后端可执行文件
  3. 组装 release/ 目录（含模型、配置、启动脚本）
  4. 压缩为 .tar.gz（Linux/macOS）或 .zip（Windows）

用法：
  python3 build_all.py              # 完整构建
  python3 build_all.py --skip-frontend   # 跳过前端构建（前端已构建时）
  python3 build_all.py --skip-pyinstaller  # 跳过 PyInstaller（已有可执行文件时）
"""

import argparse
import os
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

# ─── 配置 ────────────────────────────────────────────────────────────────────

APP_NAME = "knowledgeAI"
VERSION = "1.0.0"

ROOT = Path(__file__).parent.resolve()
FRONTEND_DIR = ROOT / "frontend"
DIST_DIR = ROOT / "dist"
RELEASE_DIR = ROOT / "release"
MODEL_SRC = ROOT / "data" / "models"

# 发布包中的 config.ini 会将这些字段置空（避免泄露密钥）
SENSITIVE_KEYS = {"api_key"}

# ─── 工具函数 ─────────────────────────────────────────────────────────────────


def run(cmd: list, cwd=None):
    print(f"\n▶ {' '.join(str(c) for c in cmd)}")
    result = subprocess.run(cmd, cwd=cwd)
    if result.returncode != 0:
        print(f"✗ 命令失败，退出码 {result.returncode}")
        sys.exit(result.returncode)


def sanitize_config(src: Path, dst: Path):
    """复制 config.ini 并清空敏感字段（api_key 等）"""
    import configparser
    cfg = configparser.ConfigParser()
    cfg.read(src, encoding="utf-8")
    for section in cfg.sections():
        for key in list(cfg[section].keys()):
            if key in SENSITIVE_KEYS:
                cfg[section][key] = ""
    dst.parent.mkdir(parents=True, exist_ok=True)
    with open(dst, "w", encoding="utf-8") as f:
        cfg.write(f)
    print(f"  config.ini → {dst}（已清除敏感字段）")


def copy_tree_with_progress(src: Path, dst: Path):
    """递归复制目录，打印进度"""
    total = sum(1 for _ in src.rglob("*") if _.is_file())
    copied = 0
    for item in src.rglob("*"):
        rel = item.relative_to(src)
        target = dst / rel
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)
            copied += 1
            if copied % 50 == 0 or copied == total:
                print(f"  复制模型文件 {copied}/{total} ...", end="\r")
    print()


def write_readme(path: Path):
    is_win = sys.platform == "win32"
    exe = f"{APP_NAME}.exe" if is_win else APP_NAME
    path.write_text(
        f"""KnowledgeAI v{VERSION}
{"=" * 40}

【快速开始】
1. 双击 {exe} 启动程序（或在终端运行 ./{exe}）
2. 浏览器会自动打开 http://localhost:8000
3. 第一次启动会加载 AI 模型，稍等片刻

【配置 LLM】
编辑同目录下的 config.ini，设置你的 LLM 模式：
  - ollama:    本地 Ollama（默认端口 11434）
  - lmstudio:  本地 LM Studio（默认端口 1234）
  - api:       远程 API（填写 api_base_url / api_key / api_model）

【目录说明】
  {exe}         — 主程序
  config.ini       — 配置文件
  data/models/     — AI 嵌入模型（勿删除）
  data/            — 知识库数据库（自动生成）

【系统要求】
  - 操作系统：{"Windows 10+" if is_win else "Linux x86_64 / macOS 12+"}
  - 内存：建议 4GB 以上
  - 磁盘：模型约 1GB，请预留足够空间
  - 无需安装 Python / Node.js

【注意】
  - 请将整个文件夹保持完整，不要单独移动可执行文件
  - 数据库文件存放在 data/knowledge.db，备份此文件即可备份知识库
""",
        encoding="utf-8",
    )


# ─── 主流程 ───────────────────────────────────────────────────────────────────


def step_build_frontend():
    print("\n━━━ [1/4] 构建前端 ━━━")
    run(["npm", "install"], cwd=FRONTEND_DIR)
    run(["npm", "run", "build"], cwd=FRONTEND_DIR)
    dist = FRONTEND_DIR / "dist"
    if not dist.exists():
        print("✗ 前端构建失败：frontend/dist 不存在")
        sys.exit(1)
    print(f"✓ 前端构建完成 → {dist}")


def step_pyinstaller():
    print("\n━━━ [2/4] PyInstaller 打包后端 ━━━")
    run(
        [sys.executable, "-m", "PyInstaller", "build.spec", "--clean", "--noconfirm"],
        cwd=ROOT,
    )
    exe_name = f"{APP_NAME}.exe" if sys.platform == "win32" else APP_NAME
    exe_path = DIST_DIR / exe_name
    if not exe_path.exists():
        print(f"✗ PyInstaller 未生成可执行文件：{exe_path}")
        sys.exit(1)
    print(f"✓ 可执行文件 → {exe_path}")


def step_assemble_release():
    print("\n━━━ [3/4] 组装发布目录 ━━━")

    # 清空并重建
    if RELEASE_DIR.exists():
        shutil.rmtree(RELEASE_DIR)
    RELEASE_DIR.mkdir(parents=True)

    # 1. 可执行文件
    exe_name = f"{APP_NAME}.exe" if sys.platform == "win32" else APP_NAME
    exe_src = DIST_DIR / exe_name
    exe_dst = RELEASE_DIR / exe_name
    shutil.copy2(exe_src, exe_dst)
    if sys.platform != "win32":
        os.chmod(exe_dst, 0o755)
    print(f"  ✓ 可执行文件 → {exe_dst.name}")

    # 2. config.ini（清除密钥）
    sanitize_config(ROOT / "config.ini", RELEASE_DIR / "config.ini")

    # 3. AI 模型（必须随包分发，因为 embedder 使用 local_files_only=True）
    if MODEL_SRC.exists():
        model_dst = RELEASE_DIR / "data" / "models"
        print(f"  复制 AI 模型 {MODEL_SRC} → {model_dst} ...")
        copy_tree_with_progress(MODEL_SRC, model_dst)
        print(f"  ✓ AI 模型已复制")
    else:
        print(f"  ⚠ 未找到模型目录 {MODEL_SRC}，用户首次运行时需联网下载模型")

    # 4. 空数据目录（程序启动时会自动在此创建 knowledge.db）
    (RELEASE_DIR / "data").mkdir(exist_ok=True)

    # 5. 启动脚本（支持退出码 42 重启）
    if sys.platform != "win32":
        launcher = RELEASE_DIR / "启动.sh"
        launcher.write_text(
            f'#!/bin/bash\ncd "$(dirname "$0")"\nwhile true; do\n    ./{APP_NAME} --child\n    [ $? -ne 42 ] && break\ndone\n',
            encoding="utf-8",
        )
        os.chmod(launcher, 0o755)
        print(f"  ✓ 启动脚本 → 启动.sh（支持模型下载后自动重启）")
    else:
        launcher = RELEASE_DIR / "启动.bat"
        launcher.write_text(
            f'@echo off\n:loop\n"{APP_NAME}.exe" --child\nif %errorlevel% equ 42 goto loop\n',
            encoding="utf-8",
        )
        print(f"  ✓ 启动脚本 → 启动.bat（支持模型下载后自动重启）")

    # 6. README
    write_readme(RELEASE_DIR / "README.txt")
    print(f"  ✓ README.txt")

    print(f"\n✓ 发布目录组装完成 → {RELEASE_DIR}")


def step_compress():
    print("\n━━━ [4/4] 压缩打包 ━━━")

    platform_tag = {
        "linux": "linux-x64",
        "darwin": "macos",
        "win32": "windows-x64",
    }.get(sys.platform, sys.platform)

    archive_name = f"{APP_NAME}-v{VERSION}-{platform_tag}"

    if sys.platform == "win32":
        archive_path = ROOT / f"{archive_name}.zip"
        with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for file in RELEASE_DIR.rglob("*"):
                arcname = Path(archive_name) / file.relative_to(RELEASE_DIR)
                zf.write(file, arcname)
        print(f"✓ 安装包 → {archive_path}")
    else:
        archive_path = ROOT / f"{archive_name}.tar.gz"
        with tarfile.open(archive_path, "w:gz") as tf:
            tf.add(RELEASE_DIR, arcname=archive_name)
        print(f"✓ 安装包 → {archive_path}")

    size_mb = archive_path.stat().st_size / 1024 / 1024
    print(f"  文件大小：{size_mb:.1f} MB")
    return archive_path


# ─── 入口 ─────────────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(description="KnowledgeAI 一键打包工具")
    parser.add_argument("--skip-frontend", action="store_true", help="跳过前端构建")
    parser.add_argument("--skip-pyinstaller", action="store_true", help="跳过 PyInstaller 打包")
    args = parser.parse_args()

    print(f"╔══════════════════════════════════════╗")
    print(f"║  KnowledgeAI v{VERSION} 构建工具          ║")
    print(f"╚══════════════════════════════════════╝")
    print(f"平台：{sys.platform}  Python：{sys.version.split()[0]}")

    if not args.skip_frontend:
        step_build_frontend()
    else:
        print("\n[1/4] 跳过前端构建")

    if not args.skip_pyinstaller:
        step_pyinstaller()
    else:
        print("\n[2/4] 跳过 PyInstaller")

    step_assemble_release()
    archive = step_compress()

    print(f"""
╔══════════════════════════════════════╗
║  ✅ 构建完成！                        ║
╚══════════════════════════════════════╝
安装包：{archive}

分发说明：
  将上面的压缩文件发给用户，解压后：
  - Linux/macOS：运行 ./启动.sh 或 ./{APP_NAME}
  - Windows：双击 {APP_NAME}.exe
  用户无需安装 Python、Node.js 等任何环境。
""")


if __name__ == "__main__":
    main()
