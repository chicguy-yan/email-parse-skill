#!/usr/bin/env python3
"""盘点 xlsx：打印各 sheet 结构，并报告有底纹标注（标黄/标蓝/标红等）的单元格。

用法：
    python3 inspect_xlsx.py <文件.xlsx> [最大行数，默认60]

输出：
    1. 每个 sheet 的维度与前 N 行内容（制表符分隔）
    2. 所有带填充色的单元格：sheet!坐标 颜色 值 —— 运营商常用底纹标注本次需求范围，
       发现标注即在解析报告中提示人工确认。
"""
import sys

from openpyxl import load_workbook

NAMED = {"FFFF00": "标黄", "00B0F0": "标蓝", "FF0000": "标红", "FFC000": "标橙"}


def color_name(rgb: str) -> str:
    """rgb 可能是 FFFFFF00 也可能是 00FFFF00（前两位是 alpha），取后 6 位比对。"""
    return NAMED.get(rgb[-6:].upper(), rgb)


def main():
    path = sys.argv[1]
    maxr = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    wb = load_workbook(path, data_only=True)
    marked = []
    for ws in wb:
        print(f"== SHEET: {ws.title} {ws.dimensions}")
        for row in ws.iter_rows(max_row=maxr):
            vals = ["" if c.value is None else str(c.value).replace("\n", "\\n")[:40] for c in row]
            if any(vals):
                print("\t".join(vals))
            for c in row:
                fill = c.fill
                if fill and fill.fill_type == "solid":
                    rgb = getattr(fill.start_color, "rgb", None)
                    if isinstance(rgb, str) and rgb not in ("00000000", "FFFFFFFF"):
                        marked.append((ws.title, c.coordinate, color_name(rgb), c.value))
    print("\n== 底纹标注单元格 ==")
    if not marked:
        print("(无)")
    for sheet, coord, color, value in marked:
        print(f"{sheet}!{coord}\t{color}\t{value}")


if __name__ == "__main__":
    main()
