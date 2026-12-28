"""Build the source distribution with an explicit allowlist. No runtime or vendor assets."""

import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import launch

NAME = "RiSen-物流应用-v1.1.1-源码与启动包.zip"


def build():
    launch.pack()
    folder = ROOT / "deliverables"
    folder.mkdir(exist_ok=True)
    target = folder / NAME
    patterns = [
        "README.md",
        ".gitignore",
        "requirements.txt",
        "requirements-dev.txt",
        "ENTERPRISE-LICENSE.md",
        "licenses/Octop-MIT.txt",
        "docs/screenshots/risen-logistics-workbench.png",
        "docs/screenshots/risen-experts-demo.png",
        "docs/screenshots/risen-automation-demo.png",
        "scripts/check_repo_privacy.py",
        "launch.py",
        "启动RiSen物流应用.cmd",
        "启动RiSen测试应用.cmd",
        "启动原版Octop物流插件.cmd",
        "启动物流工作台.cmd",
        "启动物流业务库.cmd",
        "停止物流服务.cmd",
        "freight/*.py",
        "freight/web/*.html",
        "freight/web/*.js",
        "freight/web/*.css",
        "plugin/main.py",
        "plugin/plugin.yaml",
        "build/freight-1.0.0.zip",
        "samples/tms_payload.py",
        "samples/轨迹导入模板.csv",
        "samples/轨迹导入示例.json",
        "samples/客户自提须知.md",
        "docs/实施与接入.md",
        "docs/验证记录.md",
        "tools/*.py",
        "tests/*.py",
        "tests/*.cjs",
    ]
    paths = []
    for pattern in patterns:
        matches = sorted(ROOT.glob(pattern))
        if not matches:
            raise FileNotFoundError(pattern)
        for path in matches:
            if (
                path.is_symlink()
                or not path.resolve().is_relative_to(ROOT)
                or not path.is_file()
            ):
                raise ValueError(path)
            paths.append(path)
    with ZipFile(target, "w", ZIP_DEFLATED) as out:
        for path in paths:
            out.write(path, path.relative_to(ROOT).as_posix())
    with ZipFile(target) as check:
        assert check.testzip() is None
        assert not any(
            n.startswith(".runtime")
            or n.endswith((".key", ".sqlite", ".db", ".log", ".env"))
            for n in check.namelist()
        )
    print(target.name, len(paths), "files", target.stat().st_size, "bytes")
    return target


if __name__ == "__main__":
    build()
