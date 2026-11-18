---
name: regional-sales-dashboard
description: 把管家婆/进销存导出的销售发（退）货明细（.xls/.xlsx，可多文件）+ 产品价格总表，一键生成自包含、可离线双击打开的区域销售数据看板（单文件 HTML + ECharts）。看板内置全国省市识别（34 省级 / 372 个市级单位 / 区县归位）、四层目标（公司/区域/业务员/城市）在线设定、业务区域三级挂靠自由组合、模块拖拽布局与本地保存、筛选全局联动、点击下钻、气泡框选、省份地图。用于周会/月度复盘、区域业绩同比与目标缺口跟踪、客户与型号结构分析。当用户要求做销售数据看板、销售业绩分析页、区域/城市销售同比、目标完成率看板，或提供销售明细 Excel 要求"做成看板/做成网页"时使用。
---

# 区域销售数据看板（单文件 HTML + ECharts）

**输出必须由脚本渲染生成，不要手写或改写 HTML。** 模板、配色、模块顺序、交互逻辑全部固化在 `assets/template.html`，同一份数据在任何平台（Codex / 豆包工作 / WorkBuddy / 本地脚本）跑出来的页面完全一致。

## 一、准备输入

| 输入 | 必需 | 说明 |
|---|---|---|
| 销售发（退）货明细 | 是 | `.xls` / `.xlsx` / `.csv`，可多个文件；管家婆导出表头通常在第 4 行，脚本自动定位 |
| 产品价格总表 | 建议 | 含"型号 → 系列"，用于系列归并和已下架标注；缺省时系列显示"未匹配" |
| 自定义规则 | 可选 | `assets/rules.json` 的副本，改剔除客户 / 客户合并写法 |
| 自定义初始配置 | 可选 | `assets/default_config.json` 的副本，改区域、业务员、初始目标 |

列名按语义识别，不要求与导出文件完全同名，识别范围见 `references/rules.md` 第 2 节。

## 二、构建

在技能目录下执行（Windows 用 `python`，macOS/Linux 用 `python3`）：

```bash
pip install openpyxl xlrd --quiet
python3 scripts/build.py \
  --data "明细1-9月.xls" "明细10月.xlsx" \
  --price "产品价格总表.xlsx" \
  --out "./看板输出" \
  --title "区域销售数据看板"
```

常用参数：
- `--config my.json` 用自定义区域/目标/布局初始化（配置里已有的会优先于默认）
- `--rules my_rules.json` 用自定义清洗规则
- `--password 4030` 进入密码，默认 4030
- `--year 2026` 指定主年度，默认取数据中最大年份
- `--keep-json` 额外输出 `看板数据.json` 便于核对

产出（在 `--out` 目录）：
- `区域销售数据看板.html`——唯一交付物，双击即开，断网可用
- `数据体检报告.md`——分文件金额勾稽、去重、剔除客户影响、未识别地区、未匹配型号

命令行会打印：总额、本年、同比、客户数、型号数、城市数、未识别地区数、未匹配型号数。

## 三、必做的三件事

1. **读体检报告**，把"未识别地区""未匹配型号""剔除客户影响"三类问题向用户说明，不要静默忽略。
2. **核对勾稽**：控制台输出与报告里的"分文件金额之和 = 合计"必须成立；进货退货负数已冲减。
3. **交付前自检**（有 Node 时）：

```bash
python3 scripts/validate.py "./看板输出/区域销售数据看板.html"
```

它会抽取内嵌脚本做语法检查，并校验行数、金额勾稽、索引越界。

## 四、交付

- 只交付 `.html`，不要附源码片段或截图替代。
- 向用户说明：密码、数据截止时间、目标口径、区域挂靠的初始值，以及需要他确认的调整项（目标、区域归属）。
- 用户要改目标/区域/布局时，优先让其在看板内改（改动存浏览器本地并可导出 JSON），不要改模板。

## 五、数据更新

同一口径的新数据到来时，重跑一次 `build.py`（换 `--data`），覆盖同名 HTML 即可。看板配置存在浏览器本地，数据替换后目标与区域挂靠不丢；跨设备用「导出配置 / 导入配置」迁移。

## 六、常见调整

| 需求 | 做法 |
|---|---|
| 改剔除客户、合并客户写法 | 复制 `assets/rules.json` 改完用 `--rules` 传入 |
| 改初始区域划分/业务员/目标 | 复制 `assets/default_config.json` 改完用 `--config` 传入 |
| 想加/减模块 | 改 `assets/template.html` 的 `MODULES` 与渲染函数，同时保持 `build.py` 占位符不变 |
| 换地图数据 | 覆盖 `assets/geo/china.json` |
| 换了行业、要改品类规则 | 改 `scripts/pipeline.py` 的 `classify()` 与 `extract_model()`，规则见 `references/rules.md` 第 4、5 节 |

## 七、文件说明

```
regional-sales-dashboard/
├── SKILL.md
├── scripts/
│   ├── build.py        # 入口：读表 → 清洗 → 生成 HTML 与体检报告
│   ├── pipeline.py     # 列名识别、去重、剔除、品类分类、型号提取、系列匹配
│   ├── geo.py          # 省市识别与区县归位
│   └── validate.py     # 产物自检
├── references/
│   ├── rules.md        # 完整业务口径（分类优先级、板块、目标、验收标准）
│   ├── config.md       # 配置 JSON 字段说明与优先级规则
│   └── troubleshooting.md
└── assets/
    ├── template.html   # 固定页面模板（含全部交互与样式）
    ├── echarts.min.js  # 离线图表库
    ├── geo/china.json  # 中国省级边界
    ├── cn_regions.json # 34 省 + 372 市级 + 区县归位 + 城市坐标
    ├── default_config.json
    └── rules.json
```

依赖仅 Python 标准库 + `openpyxl`（读 xlsx）+ `xlrd`（读 xls），运行期不联网。
