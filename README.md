# 区域销售数据看板（Regional Sales Dashboard）

把管家婆 / 进销存导出的销售发（退）货明细，一键生成**自包含、可离线双击打开**的区域销售数据看板（单文件 HTML + ECharts）。

不是"AI 帮你写一个网页"——所有清洗口径、页面结构、交互逻辑都固化在脚本与模板里，**同一份数据在任何平台跑出来都是同一个页面**。

![preview](docs/preview.png)

## 能做什么

- **全国地区识别**：34 个省级、372 个市级单位、2934 个区县自动归位。写"山东 青岛""沈阳""北京市朝阳区"都能落到地级市；识别不了的进"未识别地区"清单，可在看板里手工指着改，改完保存不再重复处理。
- **四层目标在线设定**：公司 / 业务区域 / 业务员 / 城市目标全部在看板里改，改完存本地，也能导出 JSON 给同事。
- **区域挂靠自由组合**：省 → 城市 → 客户 三级挂靠，可新增/删除区域、改负责人与颜色，业务员榜单和筛选跟着变。
- **模块自由摆放**：17 个模块可拖动换位、折叠、切全宽/半宽/三分之一，布局随配置保存。
- **全局联动与下钻**：年月、省份、城市、区域、业务员、客户任一筛选，所有图表与表格同步；点品类看型号构成，点客户看型号明细，气泡图可框选。
- **自动体检**：分文件金额勾稽、重复行去重、剔除客户影响、未匹配型号、未识别地区，生成 `数据体检报告.md`。

## 快速开始

```bash
pip install openpyxl xlrd
python3 scripts/build.py \
  --data "明细1-9月.xls" "明细10月.xlsx" \
  --price "产品价格总表.xlsx" \
  --out "./看板输出"
```

输出 `看板输出/区域销售数据看板.html`，双击打开，默认密码 `4030`（`--password` 可改，传空串不加密）。

自检：

```bash
python3 scripts/validate.py "./看板输出/区域销售数据看板.html"
```

## 安装成 Agent 技能

本仓库根目录就是标准技能包（`SKILL.md` + `scripts/` + `references/` + `assets/`）。

| 平台 | 安装方式 |
|---|---|
| 豆包工作 / WorkBuddy | 把整个仓库放进 `workspace/.user_skills/regional-sales-dashboard/` |
| Codex / Claude Code 等 | 放进 `~/.codex/skills/` 或对应平台的 skills 目录 |
| 纯手工 | 不需要技能，直接跑 `scripts/build.py` 就行 |

放入后，用户说"把这份销售明细做成看板"，Agent 会读 `SKILL.md` 按流程执行。

## 目录

```
├── SKILL.md                  # 技能入口（何时用、怎么用）
├── scripts/
│   ├── build.py              # 入口：读表 → 清洗 → 渲染 HTML + 体检报告
│   ├── pipeline.py           # 列名识别、去重、剔除、品类分类、型号提取、系列匹配
│   ├── geo.py                # 省市识别与区县归位
│   └── validate.py           # 产物自检（脚本语法 + 金额勾稽 + 索引越界）
├── references/
│   ├── rules.md              # 完整业务口径
│   ├── config.md             # 配置字段与优先级
│   └── troubleshooting.md
└── assets/
    ├── template.html         # 固定页面模板（全部交互与样式）
    ├── echarts.min.js        # 离线图表库（ECharts 5.5.0）
    ├── geo/china.json        # 中国省级边界（DataV）
    ├── cn_regions.json       # 省市县对照 + 城市坐标
    ├── default_config.json   # 初始区域/目标/布局
    └── rules.json            # 初始清洗规则
```

运行期不联网，全部资源内置。

## 已知边界

- 只处理 Excel/CSV 明细；不做 ERP 直连。
- 配置存浏览器 localStorage，清除缓存或换机器会丢，请用「导出配置」备份。
- 省份边界用 DataV 公开数据，地图仅用于省级着色与城市点位展示。
- 品类分类规则针对五金/家居五金行业写死（铰链、滑轨、拉篮、升降机、水槽等），换行业要改 `scripts/pipeline.py` 的 `classify()`。

## License

MIT
