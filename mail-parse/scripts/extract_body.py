#!/usr/bin/env python3
"""从邮件文件夹提取纯文本正文（可复刻的确定性步骤）。

用法：
    python3 extract_body.py <邮件文件夹|xxx.eml|xxx.html> [输出目录]

行为：
    - 输入是文件夹时按此优先级找正文：邮件内容.html > 任意 *.html/*.htm >
      邮件原文.eml > 任意 *.eml；输入是单个 .eml/.html 文件时直接解析该文件。
    - html 剥离 style/script，块级标签转换行；eml 取 text/html 或 text/plain 部分。
    - 纯文本打印到 stdout；若给了 [输出目录]，同时写入 <输出目录>/正文.txt。
    - 文件夹里只有正文截图（png/jpg）没有 html/eml 时，本脚本退出并提示——
      截图需要由模型多模态转写，见 SKILL.md「输入形态」。
    - 不做转发链切分、不做任何语义处理——只负责"同一输入永远得到同一文本"。
"""
import re
import sys
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path

BLOCK_TAGS = {"br", "p", "div", "tr", "li", "h1", "h2", "h3", "h4", "table"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.out = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"):
            self.skip += 1
        if tag in BLOCK_TAGS:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_to_text(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(html)
    text = "".join(parser.out)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def eml_to_text(eml_path: Path) -> str:
    msg = BytesParser(policy=policy.default).parse(eml_path.open("rb"))
    part = msg.get_body(preferencelist=("html", "plain"))
    if part is None:
        sys.exit(f"eml 中未找到 text/html 或 text/plain 部分：{eml_path}")
    content = part.get_content()
    if part.get_content_type() == "text/html":
        return html_to_text(content)
    return content


def pick_source(folder: Path) -> Path:
    """在邮件文件夹里挑正文文件：优先约定文件名，其次任意 html，最后任意 eml。"""
    named = [folder / "邮件内容.html", folder / "邮件原文.eml"]
    for path in named:
        if path.exists():
            return path
    for pattern in ("*.html", "*.htm", "*.eml"):
        hits = sorted(p for p in folder.glob(pattern) if p.is_file())
        if hits:
            return hits[0]
    images = sorted(p for p in folder.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)
    if images:
        sys.exit(
            f"{folder} 下没有 html/eml，只有正文截图："
            + "、".join(p.name for p in images)
            + "\n截图请由模型直接读图转写为 <输出目录>/正文.txt，首行写"
            "「[来源：正文截图 <文件名>]」，并在解析报告的『需人工复核』中列出。"
        )
    sys.exit(f"未找到正文文件（*.html / *.eml）：{folder}")


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    target = Path(sys.argv[1])
    source = pick_source(target) if target.is_dir() else target
    if source.suffix.lower() == ".eml":
        text = eml_to_text(source)
    else:
        text = html_to_text(source.read_text(encoding="utf-8", errors="replace"))

    sys.stdout.write(text)
    if len(sys.argv) == 3:
        outdir = Path(sys.argv[2])
        outdir.mkdir(parents=True, exist_ok=True)
        out = outdir / "正文.txt"
        out.write_text(f"[来源：{source.name}]\n\n{text}", encoding="utf-8")
        print(f"\nwritten: {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
