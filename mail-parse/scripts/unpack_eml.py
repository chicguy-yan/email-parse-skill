#!/usr/bin/env python3
"""把一个 .eml 源文件拆成本 skill 约定的邮件文件夹结构。

用法：
    python3 unpack_eml.py <xxx.eml> [邮件文件夹]        # 省略则用 eml 同名目录

产出：
    <邮件文件夹>/邮件内容.html      正文（html 优先，纯文本邮件则写 邮件内容.txt）
    <邮件文件夹>/邮件原文.eml       原始 eml 副本（保留邮件头，供回溯转发链）
    <邮件文件夹>/附件/*             所有带文件名的附件（正文内嵌图片放 附件/内嵌图片/）
    stdout 打印 主题/发件人/日期/附件清单

文件名做了安全处理：去掉路径分隔符、重名自动加序号。
"""
import shutil
import sys
from email import policy
from email.parser import BytesParser
from pathlib import Path

INLINE_DIR = "内嵌图片"


def safe_name(name: str, index: int) -> str:
    name = (name or f"附件{index}").replace("/", "_").replace("\\", "_").strip()
    return name or f"附件{index}"


def unique(path: Path) -> Path:
    if not path.exists():
        return path
    stem, suffix, n = path.stem, path.suffix, 1
    while True:
        candidate = path.with_name(f"{stem}_{n}{suffix}")
        if not candidate.exists():
            return candidate
        n += 1


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    eml = Path(sys.argv[1])
    if not eml.is_file():
        sys.exit(f"不是文件：{eml}")
    outdir = Path(sys.argv[2]) if len(sys.argv) == 3 else eml.with_suffix("")
    att_dir = outdir / "附件"
    outdir.mkdir(parents=True, exist_ok=True)

    msg = BytesParser(policy=policy.default).parse(eml.open("rb"))
    body = msg.get_body(preferencelist=("html", "plain"))
    if body is not None:
        name = "邮件内容.html" if body.get_content_type() == "text/html" else "邮件内容.txt"
        (outdir / name).write_text(body.get_content(), encoding="utf-8")
        print(f"正文: {name}")
    else:
        print("警告: 未找到 text/html 或 text/plain 正文", file=sys.stderr)

    copy = outdir / "邮件原文.eml"
    if eml.resolve() != copy.resolve():
        shutil.copy2(eml, copy)

    saved = []
    for i, part in enumerate(msg.iter_attachments(), 1):
        filename = part.get_filename()
        inline = part.get_content_disposition() == "inline" or (
            not filename and part.get_content_maintype() == "image"
        )
        target_dir = att_dir / INLINE_DIR if inline else att_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        payload = part.get_payload(decode=True)
        if payload is None:
            continue
        path = unique(target_dir / safe_name(filename, i))
        path.write_bytes(payload)
        saved.append(path.relative_to(outdir))

    print(f"主题: {msg.get('Subject', '')}")
    print(f"发件人: {msg.get('From', '')}")
    print(f"日期: {msg.get('Date', '')}")
    print(f"附件 {len(saved)} 个:")
    for rel in saved:
        print(f"  {rel}")
    print(f"\n已写入: {outdir}")


if __name__ == "__main__":
    main()
