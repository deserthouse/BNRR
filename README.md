<div align="center">

[简体中文](README.md) · [English](README_EN.md)

# BNRR

由游戏客户端文件自动生成的 Battle Nations（Madrona Games 重制版）非官方资料库。

[![Website](https://img.shields.io/badge/Website-deserthouse.github.io%2FBNRR-1f5fbf.svg)](https://deserthouse.github.io/BNRR/)
[![Release](https://img.shields.io/github/v/release/deserthouse/BNRR)](https://github.com/deserthouse/BNRR/releases)
[![CI](https://github.com/deserthouse/BNRR/actions/workflows/ci.yml/badge.svg)](https://github.com/deserthouse/BNRR/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[在线站点](https://deserthouse.github.io/BNRR/) · [界面预览](#-界面预览) · [内容](#-内容) · [本地构建](#-本地构建) · [已知边界](#-已知边界)

</div>

这里的全部内容解包自最新版本的游戏文件：**4.21.0**（Steam 构建 26921030，2026-11-26 推送），于 2026-11-30 提取。兵种、技能、状态效果、伤害类型、遭遇战、刷新表、任务、玩家等级与全局参数，配游戏自带的图标；游戏更新后重新解包即可同步。

## 📸 界面预览

| 兵种页：版本切换、本页目录与各阶属性 | Boss Strike 页：各档奖励 |
|---|---|
| ![兵种页](docs/screenshots/unit.png) | ![Boss Strike 页](docs/screenshots/boss-strike.png) |

## ✨ 内容

- **数据只来自游戏客户端**：配置表、本地化文本、代码枚举与图标资源，不使用 wiki 或其他网站的资料。
- **简体中文 / English 双语**，名称取自游戏自带的文本。
- **站内搜索与列表筛选**在浏览器内完成，搜索索引在第一次输入时才下载。
- **同名的单位版本归在一起**：494 个名称、932 个版本（玩家版与按遭遇等级分档的敌方版本）并排对比。
- **浅色 / 深色主题**跟随系统，也可以手动选择。
- **版本对比**：游戏更新后重新提取，即可列出两个版本之间的数值差异。
- 生成的站点是纯静态页面：没有 Cookie、统计脚本或对第三方的请求。

| 栏目 | 内容 |
|---|---|
| 兵种 | 各军阶属性与击杀奖励、伤害倍率、晋升所需 SP 与费用、武器与技能、状态免疫、训练与治疗费用、训练建筑、出现于哪些遭遇；同名版本并排对比 |
| 技能 | 伤害类型、攻击力、穿甲、射程、冷却、作用范围、附加状态及概率、按单位的解锁条件 |
| 状态效果 | 持续回合、控制效果、期间受击倍率、施加它的技能、免疫它的单位 |
| 伤害类型 | 全部类型及类别受击倍率表 |
| 遭遇战 | 敌方编成（多波次按波次列出）、等级、出现方式、固定奖励、所属刷新表、需要它的任务 |
| 刷新表 | 适用玩家等级、刷新间隔、同时存在上限、遭遇构成 |
| 任务 / 玩家等级 / 全局参数 | 目标与奖励；经验、人口与遭遇数上限；战斗与遭遇的原始参数 |
| 建筑 | 225 个建筑的介绍、造价、占地、升级表、收税、生产任务与训练的单位 |
| Boss Strike | 每期各档的积分要求、奖励与进度点数成本 |
| 晋升 | 全部晋升的 SP、费用、时间、奖励与前置条件，可跨单位比较 |
| 版本对比 | 两个游戏版本之间的数值差异（需要两份快照） |

## 🚀 本地构建

需要 Python 3.12 或更高版本（本机在 3.14 上验证）。

```bash
git clone https://github.com/deserthouse/BNRR.git
cd BNRR
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt   # macOS / Linux: .venv/bin/pip
python -m bnrr build      # 由 data/builds/ 里最新的快照生成站点到 dist/
python -m bnrr serve      # 在 http://127.0.0.1:8787/ 本地预览（端口被占时加 --port）
```

仓库已含一份快照（Steam 构建 26921030，游戏版本 4.21.0），不装游戏也能构建。

## ❓ 已知边界

- 配置文件里没有的内容不会出现：伤害公式的运算顺序、服务端结算的掉落概率、单位的长篇描述都不在客户端配置中。
- 刷新表的 `spawn_percent` 在表内合计不等于 100，页面按原值显示，不换算成概率。
- 游戏自身引用了少量没有对应文本的名称（3 个单位名、104 个任务的标题、24 个任务目标文本），页面以编号或键名代替。
- 同一个显示名可能对应多个兵种或遭遇，列表里用编号或键名区分。
- 图标：快照含 1,515 个游戏精灵。配置里没有图标键的 4 个单位、游戏引用了但没有附带图标的 1 个遭遇和“抛射”伤害类型只显示文字；伤害类型的配对依据见站内伤害类型页的说明。
- 伤害数值：游戏里显示的最小–最大伤害由公式算出，公式不在客户端配置里，站点只给出配置中的基础值，不计算期望伤害。
- 字段含义无法仅从数据确定时，页面只显示原始数值并保留字段名，不写成机制结论。

## 🔄 游戏更新后

```bash
python -m bnrr update   # 游戏更新后一键完成下面四步（解包 → 校验 → 构建 → 测试），任何一步失败即停

python -m bnrr extract   # 只读扫描本机 Steam 安装，生成 data/builds/<游戏版本>-steam-<构建号>/
python -m bnrr check     # 校验最新快照的引用完整性，并报告本机游戏是否已与快照不一致
python -m bnrr build     # 重新生成；版本对比页会列出与上一份快照的数值差异
python -m pytest         # 约 4 分钟：会完整构建一次站点并爬取全部链接
```

## 🛠️ 工作原理

```
游戏安装目录 ──extract──▶ data/builds/<build>/ ──model──▶ 实体 + 反向索引 ──site──▶ dist/*.html
（只读）                    配置原文 / 本地化子集 / 枚举 / 图标 / 指纹
```

- 提取器只搬运：配置资产逐字节保存，本地化保存配置引用到的键，枚举取自 IL2CPP 元数据，图标精灵存为 96×96 WebP。
- 单位的伤害倍率含义（`damage_mods` 作用于生命、`armor_damage_mods` 作用于装甲，都是承受伤害的比例）依据官方 v4.21.0 更新说明，页面上已注明。
- 建模层是快照的纯函数：实体、反向索引与引用完整性校验。
- 站点由 Jinja2 模板生成，一份样式表和一份脚本，无外部依赖；同一份快照总是得到相同的页面。

```
bnrr/
  gamefiles.py   定位 Steam 安装目录，读取资源包与图标精灵（只读）
  metadata.py    读取 IL2CPP 元数据（版本 108）中的枚举
  extract.py     快照提取：配置原文、引用到的本地化文本、枚举、图标、来源文件指纹
  model.py       快照 → 实体与反向索引，附引用完整性校验
  diff.py        两个快照之间的数值差异
  site/          站点生成：视图、模板、样式、脚本
tests/           pytest；site 相关测试会完整构建一次站点并爬取全部链接
data/builds/     每个游戏版本一份快照（configs/、localization/、enums.json、icons/）
```

设计约束见 [AGENTS.md](AGENTS.md)，当前状态见 [project_status.md](project_status.md)，变更记录见 [CHANGELOG.md](CHANGELOG.md)。

## 🤖 AI 使用声明

本项目不含任何人类成分。代码、测试与文档由 AI（ZCode）编写；维护者负责提出需求、确定范围与红线，并验收成果。游戏数据与图标素材保留原署名。

## ⚠️ 免责声明

> 本项目为**兴趣使然的个人作品**，按“现状”提供，不含任何明示或默示的担保。
>
> - **非官方、无关联**：本项目与 Madrona Games 无隶属关系，未获其认可；Battle Nations 及相关商标归其各自所有者所有。
> - **不保证准确或及时**：内容是某一个游戏构建的客户端数据快照（版本号见每页页脚），游戏更新后可能与实际不符；客户端配置里没有的内容这里也没有。
> - **无开发承诺**：维护者不对后续的更新、排期或是否继续维护作任何承诺。
> - **风险自担**：对这里内容的使用及其后果，维护者不承担责任。
> - **用途自决**：项目用途由使用者自行决定，维护者不对任何滥用行为负责。

## 📄 版权声明

- 游戏数据（配置数值、名称与文本）与图标美术归 Madrona Games 所有，此处仅作为非官方参考资料呈现，不主张任何权利。
- 本项目是非商业的粉丝参考资料，不包含游戏本体或任何可执行文件。
- 如权利所有者认为本仓库有不妥之处，请提 Issue 或联系维护者，将及时处理。

## ⚖️ 开源协议

本仓库的代码以 [MIT 许可证](LICENSE) 发布；游戏数据与图标不适用该许可，权利归其所有者。

---

<div align="center">

如果这个项目对你有帮助，欢迎 ⭐ Star 支持

</div>
