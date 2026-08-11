#!/usr/bin/env python3
"""从 JSON 生成上架/下架入参 xlsx（格式对齐评测集标准答案）。

用法：
    python3 build_param_xlsx.py <spec.json> <输出目录>

spec.json 结构（一个文件可含多个商品）：
{
  "cases": [
    {
      "type": "上架",                       # 上架 | 下架
      "filename": "上架入参_3元2GB4小时包.xlsx",
      "fields": {"产品名称": "...", "供应商名称": "...", ...},   # 键见下方字段清单，缺键=留空
      "trace": {                             # 仅下架必需；上架的溯源写入解析报告
        "meta":   [["case_id", "..."], ["来源邮件文件夹", "..."], ...],
        "fields": [["供应商侧商品id", "正文", "备注..."], ...]
      }
    }
  ]
}

规则：值以「待确认」开头 → 标黄；下架类型为永久且填了下架时间 → 时间单元格标红。
"""
import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

YELLOW = PatternFill("solid", start_color="FFFF00")
RED_FONT = Font(color="FF0000", bold=True)
WRAP = Alignment(wrap_text=True, vertical="top")

# (分组, 字段) —— 与《商品引入必填字段》/上架评测集标准答案一致
UP_FIELDS = [
    ("基础信息", "产品名称"),
    ("", "供应商名称"),
    ("", "供应商侧商品id"),
    ("", "类型：次包、月包、权益、定向"),
    ("", "生效时间（次包必填）"),
    ("", "有效期（次包必填）"),
    ("", "产品原价格"),
    ("", "是否可重复订购"),
    ("佣金信息", "佣金"),
    ("", "是否有激励/达量奖励/业务积分"),
    ("", "折损率"),
    ("", "结算次数"),
    ("", "结算周期及条件（务必明确结算比例）"),
    ("权益商品必填", "权益内容"),
    ("", "是否自动下发"),
    ("", "是否有领取链接"),
    ("", "是否在微信内有闭环链接"),
]

# 与《商品下架必填字段》/下架评测集模板一致
DOWN_FIELDS = [
    "供应商侧商品id（必填）",
    "产品名称（辅助定位）",
    "分公司/分省（辅助定位）",
    "运营商（辅助定位）",
    "下架类型（必填）",
    "供应商侧要求下架时间（永久下架必填）",
    "替代品状态（选填）",
    "替代品名称（选填）",
    "下架原因（选填）",
]


def _mark_pending(cell):
    if isinstance(cell.value, str) and cell.value.startswith("待确认"):
        cell.fill = YELLOW


def build_up(case, outdir: Path):
    fields = case["fields"]
    wb = Workbook()
    ws = wb.active
    ws.title = "工作表1"
    for i, (group, name) in enumerate(UP_FIELDS, start=1):
        ws.cell(row=i, column=1, value=group or None)
        ws.cell(row=i, column=2, value=name)
        c = ws.cell(row=i, column=3, value=fields.get(name, "") or "")
        c.alignment = WRAP
        _mark_pending(c)
    ws.column_dimensions["A"].width = 14
    ws.column_dimensions["B"].width = 34
    ws.column_dimensions["C"].width = 60
    path = outdir / case["filename"]
    wb.save(path)
    return path


def build_down(case, outdir: Path):
    fields = case["fields"]
    wb = Workbook()
    ws = wb.active
    ws.title = "下架入参"
    ws.append(["字段", "值"])
    permanent = "永久" in str(fields.get("下架类型（必填）", ""))
    for name in DOWN_FIELDS:
        ws.append([name, fields.get(name, "") or ""])
        c = ws.cell(row=ws.max_row, column=2)
        c.alignment = WRAP
        _mark_pending(c)
        if name.startswith("供应商侧要求下架时间") and permanent and c.value:
            c.font = RED_FONT
    ws.column_dimensions["A"].width = 36
    ws.column_dimensions["B"].width = 55

    trace = case.get("trace", {})
    ws2 = wb.create_sheet("溯源与标注")
    ws2.append(["项", "内容"])
    for row in trace.get("meta", []):
        ws2.append(row)
    ws2.append([])
    ws2.append(["字段", "字段来源", "备注"])
    for row in trace.get("fields", []):
        ws2.append(row)
    ws2.column_dimensions["A"].width = 24
    ws2.column_dimensions["B"].width = 40
    ws2.column_dimensions["C"].width = 60
    path = outdir / case["filename"]
    wb.save(path)
    return path


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    spec = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    outdir = Path(sys.argv[2])
    outdir.mkdir(parents=True, exist_ok=True)
    for case in spec["cases"]:
        builder = build_up if case["type"] == "上架" else build_down
        print("written:", builder(case, outdir))


if __name__ == "__main__":
    main()
