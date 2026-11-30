# BNRR · Battle Nations 资料库（非官方）

由本机安装的游戏客户端文件自动生成的 **Battle Nations**（Madrona Games 重制版）资料库：兵种、技能、状态效果、伤害类型、遭遇战、刷新表、任务、玩家等级与全局参数。页面上的头像、属性与伤害类型图标同样取自游戏客户端。

- 当前阶段：0.1.0，可在本地构建与预览，**尚未发布到任何公开地址**。
- 数据只来自游戏客户端文件，不使用 wiki 或其他网站的资料。
- 与 Madrona Games 无关，未获其认可。

## 查看方式

需要 Python 3.12 或更高版本（本机在 3.14 上验证）。

```bash
pip install -r requirements.txt
python -m bnrr build      # 由 data/builds/ 里最新的快照生成站点到 dist/
python -m bnrr serve      # 在 http://127.0.0.1:8787/ 本地预览（端口被占时加 --port）
```

仓库已含一份快照（Steam 构建 26921030，游戏版本 4.21.0），不装游戏也能构建。

## 内容与边界

| 栏目 | 内容 |
|---|---|
| 兵种 | 各军阶属性与击杀奖励、伤害倍率、晋升所需 SP 与费用、武器与技能、状态免疫、治疗费用、出现于哪些遭遇 |
| 技能 | 伤害类型、攻击力、穿甲、射程、冷却、作用范围、附加状态及概率、按单位的解锁条件 |
| 状态效果 | 持续回合、控制效果、期间受击倍率、施加它的技能、免疫它的单位 |
| 伤害类型 | 全部类型及类别受击倍率表 |
| 遭遇战 | 敌方编成、等级、出现方式、固定奖励、所属刷新表、需要它的任务 |
| 刷新表 | 适用玩家等级、刷新间隔、同时存在上限、遭遇构成 |
| 任务 / 玩家等级 / 全局参数 | 目标与奖励；经验、人口与遭遇数上限；战斗与遭遇的原始参数 |
| 版本对比 | 两个游戏版本之间的数值差异（需要两份快照） |

已知边界：

- 配置文件里没有的内容不会出现：伤害公式的运算顺序、服务端结算的掉落概率、单位的长篇描述都不在客户端配置中。
- 刷新表的 `spawn_percent` 在表内合计不等于 100，页面按原值显示，不换算成概率。
- 游戏自身引用了少量没有对应文本的名称（3 个单位名、104 个任务标题、24 个任务目标文本），页面以编号或键名代替。
- 同一个显示名可能对应多个兵种或遭遇，列表里用编号或键名区分。
- 图标：快照含 830 个游戏精灵（单位、技能、状态效果、遭遇、伤害类型、资源、属性）。配置里没有图标键的 4 个单位、游戏引用了但没有附带图标的 1 个遭遇和“抛射”伤害类型只显示文字；伤害类型的配对依据见伤害类型页的说明。

## 游戏更新后

```bash
python -m bnrr extract   # 只读扫描本机 Steam 安装，生成 data/builds/<游戏版本>-steam-<构建号>/
python -m bnrr build     # 重新生成；版本对比页会列出与上一份快照的数值差异
```

`python -m bnrr check` 校验最新快照的引用完整性，并报告本机游戏是否已与快照不一致。

## 数据行为

生成的站点是纯静态页面：没有 Cookie、统计脚本或对第三方的请求。站内搜索在浏览器内完成，搜索索引在第一次输入时才下载；图标随页面懒加载。

## 开发入口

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

```bash
pip install -r requirements-dev.txt
python -m pytest
```

设计约束见 [AGENTS.md](AGENTS.md)，当前状态见 [project_status.md](project_status.md)，变更记录见 [CHANGELOG.md](CHANGELOG.md)。

## 许可与来源

- 本仓库的代码以 [MIT 许可证](LICENSE) 发布。
- 游戏数据（配置数值、名称与文本）与图标美术归 Madrona Games 所有，此处仅作为非官方参考资料呈现，不主张任何权利。
- Battle Nations 是其各自所有者的商标。

## AI 使用声明

本项目不含任何人类成分。代码、测试与文档由 AI（ZCode）编写；项目所有者提出需求、确定范围与红线，并对成果做验收。

---

# BNRR · Battle Nations Database (unofficial)

A reference database for **Battle Nations** (Madrona Games remake), generated from the locally installed game client: units, abilities, status effects, damage types, encounters, spawn tables, missions, player levels and global settings. The unit, ability, status, damage type, resource and stat icons on these pages come from the game client as well.

- Stage: 0.1.0, builds locally, **not published anywhere yet**.
- All data comes from the game's own client files; no wiki or other website is used.
- Not affiliated with or endorsed by Madrona Games.

```bash
pip install -r requirements.txt
python -m bnrr build
python -m bnrr serve      # http://127.0.0.1:8787/
```

After a game update: `python -m bnrr extract`, then `python -m bnrr build`; the version diff page lists every numeric change against the previous snapshot. `python -m bnrr check` validates a snapshot's references.

Known limits: anything absent from the client configs is absent here (the order of operations in the damage formula, drop probabilities settled by the server, long unit descriptions). `spawn_percent` is shown raw because values in one table do not add up to 100. Entities whose icon the game neither defines nor ships (4 units, 1 encounter, the Projectile damage type) are shown as text only.

The generated site is static: no cookies, no analytics, no third-party requests. Code is MIT-licensed; game data and icon art belong to Madrona Games and are presented as an unofficial reference only.

## AI disclosure

This project contains no human ingredients. Code, tests and documentation were written by AI (ZCode); the project owner sets the scope and constraints and accepts the results.
