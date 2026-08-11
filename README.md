# mail-parse：运营商邮件解析 Skill

把一封运营商（联通/移动/电信等）发来的**商品上下架邮件**，解析成可直接提交的**入参表格**和一份可追溯的**解析报告**。

输入一个邮件文件夹（html 正文 / eml 源文件 / 正文截图 + 附件），输出：

- 每个上架商品一张 `上架入参_<商品简称>.xlsx`（17 字段）
- 每个下架商品一张 `下架入参_<商品简称>.xlsx`（9 字段 + 溯源 sheet）
- 一份 `解析报告.md`：意图判定依据、商品拆分、逐字段溯源、需人工复核清单、转人工清单
- 三个归因锚点：`正文.txt`、`spec.json`、`manifest.json`

这是一个 [Agent Skill](https://docs.claude.com/en/docs/claude-code/skills)——一份写给模型看的作业规程 + 四个确定性脚本。判断由模型做，产表由脚本做，两段之间用 `spec.json` 隔开，所以结果可复核、可复刻。

## 能做什么 / 不做什么

| 能做 | 不做（一律转人工） |
|---|---|
| 流量商品**上架（引入）**入参反写 | 修改类需求（详情/规则/文案/佣金/结算/留存率更新）——只识别意图，不产表 |
| 流量商品**下架**入参反写（永久/临时、有无替代品） | 技术配置类（验证码、接口、编码） |
| 一封邮件多意图、多商品的拆分（上架+下架同邮件的替代品联动） | 涉及投放的需求（展示位、素材、授权标识） |
| 多次转发链定位 + 回溯补齐字段 | 实收类修改、批量业务统一调整 |
| 附件 xlsx 标黄/标蓝范围识别 | 商品拿不到任何唯一映射标识的 |

「不确定就转人工，不猜」是这个 skill 的硬规则——判不出来的会明确写进报告的「转人工」节，而不是编一个值填上。

## 安装

需要 `python3` 和 `openpyxl`：

```bash
pip install openpyxl
```

**Claude Code**——把 skill 目录放到全局或项目的 skills 目录下：

```bash
git clone git@github.com:chicguy-yan/email-parse-skill.git
mkdir -p ~/.claude/skills && cp -R email-parse-skill/mail-parse ~/.claude/skills/
# 或只对某个项目生效：cp -R email-parse-skill/mail-parse <你的项目>/.claude/skills/
```

装好后新开一个会话，直接说「解析这封邮件：<邮件文件夹路径>」即可触发。

**其他 Agent 框架**——这个 skill 不依赖 Claude Code 的任何私有能力，只需要「能读写文件 + 能跑 shell + 能读图」的 agent：

1. 把 `mail-parse/SKILL.md` 的正文喂进系统提示词（或作为首条指令），
2. 让 agent 能读到 `mail-parse/references/*.md` 和 `mail-parse/scripts/*.py`，
3. 提示词里把 `scripts/xxx.py` 的相对路径替换成你本地的实际路径。

## 输入怎么准备

支持三种形态，混合也可以（比如正文是截图、附件是 xlsx）：

**A. html 正文 + 附件**（推荐）

```
某封邮件/
├── 邮件内容.html        # 文件名不必叫这个，目录下第一个 *.html 也认
└── 附件/
    ├── 产品规则表.xlsx
    └── 说明.docx
```

**B. `.eml` 源文件**——附件内嵌在 eml 里，先拆包再解析：

```bash
python3 mail-parse/scripts/unpack_eml.py "某封邮件.eml" "某封邮件/"
# 产出 某封邮件/{邮件内容.html, 邮件原文.eml, 附件/*}
```

直接把 `.eml` 路径丢给 agent 也能读正文，但**附件会漏掉**，有附件时务必先 unpack。

**C. 正文截图（png/jpg）**——脚本提取不了，由模型直接读图转写成 `正文.txt`。SKILL.md 里规定了转写口径：原文照抄不概括、表格按「字段：值」逐行写、看不清的写 `待确认:<读数>`；截图来源的字段会**全部**进「需人工复核」清单。

## 用法

对 agent 说一句话就行：

```
解析这封邮件：/path/to/某封邮件
```

它会按 SKILL.md 的六步走：提正文 → 识意图 → 拆商品 → 汇成 spec.json → 产 xlsx + 报告 → 生成 manifest。

想指定输出位置：`解析这封邮件：/path/to/某封邮件，输出到 /path/to/out`。默认写在 `<邮件文件夹>/解析输出/`。

## 输出长什么样

见 [`examples/示例邮件_上架下架同邮件/`](examples/示例邮件_上架下架同邮件/)——一封虚构的「新老流量包更替」邮件（2 个上架 + 2 个下架），以及它跑出来的完整 `解析输出/`。这个例子演示的是最容易出错的一条规则：**上架和下架同邮件时，每个下架品的替代品要把本邮件全部上架品全量填入，不自行匹配「谁替代谁」**。

## 为什么结果可复刻

链路以 `spec.json` 为界分成两段：

- **以下是确定性的**：`build_param_xlsx.py spec.json <输出目录>` 能重建全部 xlsx，值、标黄、标红完全一致（比对用 cell 级，别用文件哈希——xlsx 内嵌时间戳每次都不同）。
- **以上是模型判断**：意图判定、字段抽取、截图转写。复刻 = 对同一邮件重跑，然后 **diff 两次的 `spec.json`**。`manifest.json` 记了规则文件和脚本的 sha256——skill 哈希一致而 spec.json 不一致，就是模型判断漂移，说明规则条目约束不够，该去补 SKILL.md。

归因分三层：字段级看报告的「字段溯源」节和下架表的「溯源与标注」sheet；规则级——报告里每个判定都要能指回 SKILL.md/references 的具体条目；过程级看 `manifest.json`。

## 目录结构

```
mail-parse/
├── SKILL.md                    # 主规程：输入形态、六步工作流、意图表、转人工硬性清单
├── references/
│   ├── 上架拆解.md              # 17 字段填写口径、原表解析要点（含模板示例列剔除）
│   └── 下架拆解.md              # 9 字段口径、替代品三态、多替代品规则、标黄标红约定
└── scripts/
    ├── unpack_eml.py           # .eml → 邮件文件夹（正文 + 附件）
    ├── extract_body.py         # 邮件文件夹 → 正文.txt（确定性，无语义处理）
    ├── inspect_xlsx.py         # 盘点附件 xlsx 结构 + 底纹标注单元格
    ├── build_param_xlsx.py     # spec.json → 入参 xlsx（自动标黄/标红）
    └── build_manifest.py       # 生成 manifest.json（规则版本 + 输入 + 产物哈希）
examples/                       # 虚构脱敏样例及其完整输出
```

## 改成你自己的口径

这个 skill 的字段清单和填写口径是按某一套内部入参模板定的，换一套模板改三个地方：

1. **字段清单**：`scripts/build_param_xlsx.py` 顶部的 `UP_FIELDS` / `DOWN_FIELDS`。
2. **填写口径**：`references/上架拆解.md`、`references/下架拆解.md` 的字段表。
3. **业务规则**：`SKILL.md` 的意图表和「转人工硬性清单」——这里每加一条，模型判断的漂移就少一分。

标黄/标红规则也在 `build_param_xlsx.py` 里：值以「待确认」开头 → 标黄；永久下架且填了下架时间 → 时间标红。

## 数据说明

仓库里**不含任何真实邮件、商品或商务数据**。`examples/` 下的运营商名、商品名、编码、佣金率全部虚构。用它处理真实邮件时，产出物同样含商业敏感信息，注意别提交到公开仓库。

## 状态

初稿 v0.1，字段口径和意图分类仍在迭代。欢迎提 issue 说明你的邮件形态跑挂在哪一步。
