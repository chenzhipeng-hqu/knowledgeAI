"""构建跨平台可执行文件脚本"""
import subprocess
import shutil
import sys
from pathlib import Path


def build():
    # 1. 构建前端
    frontend = Path("frontend")
    if frontend.exists():
        print("Building frontend...")
        subprocess.run(["npm", "run", "build"], cwd=frontend, check=True)

    # 2. 打包后端
    print("Packaging backend with PyInstaller...")
    subprocess.run(["pyinstaller", "build.spec", "--clean"], check=True)

    # 3. 整理发布目录
    dist_dir = Path("release")
    if dist_dir.exists():
        shutil.rmtree(dist_dir)
    dist_dir.mkdir()

    exe_name = "knowledgeAI.exe" if sys.platform == "win32" else "knowledgeAI"
    exe_path = Path("dist") / exe_name
    if exe_path.exists():
        shutil.copy(exe_path, dist_dir / exe_name)
    shutil.copy("config.ini", dist_dir / "config.ini")

    print(f"Build complete. Output: {dist_dir}/")


if __name__ == "__main__":
    build()
