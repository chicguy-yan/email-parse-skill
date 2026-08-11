#!/usr/bin/env python3
"""生成解析产物的 manifest.json（归因锚点：当时按哪版规则、对哪些输入解析的）。

用法：
    python3 build_manifest.py <邮件文件夹> <解析输出目录>

写入 <解析输出目录>/manifest.json，内容：
    - skill：SKILL.md、references/*、scripts/* 的 sha256（判定规则版本归因）
    - input：邮件正文文件（html/eml/txt/正文截图）与 附件/ 下所有文件的大小 + sha256（输入归因）
    - output：解析输出目录中除 manifest.json 外的产物清单 + sha256（产物完整性）
复刻校验：两次运行若 input 与 skill 哈希一致，diff spec.json 即可定位模型判断差异。
"""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
# 正文可能是 html / eml / 截图，附件目录名也可能不叫「附件」——都收进输入归因
INPUT_PATTERNS = [
    "*.html", "*.htm", "*.eml", "*.txt",
    "*.png", "*.jpg", "*.jpeg", "*.webp",
    "附件/**/*", "attachments/**/*",
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def entry(path: Path, base: Path) -> dict:
    return {"file": str(path.relative_to(base)), "size": path.stat().st_size, "sha256": sha256(path)}


def collect(base: Path, patterns) -> list:
    files = []
    for pat in patterns:
        files += [p for p in sorted(base.glob(pat)) if p.is_file()]
    return [entry(p, base) for p in files]


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    mail_dir, outdir = Path(sys.argv[1]), Path(sys.argv[2])
    manifest = {
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "mail_dir": str(mail_dir.resolve()),
        "skill_root": str(SKILL_ROOT),
        "skill": collect(SKILL_ROOT, ["SKILL.md", "references/*", "scripts/*"]),
        "input": collect(mail_dir, INPUT_PATTERNS),
        "output": [e for e in collect(outdir, ["**/*"]) if e["file"] != "manifest.json"],
    }
    out = outdir / "manifest.json"
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"written: {out}")


if __name__ == "__main__":
    main()
