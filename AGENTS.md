# BNRR 项目规范

本文件放长期有效的约束和真实入口。当前进度、待办与验证边界在 `project_status.md`。

## 定位

BNRR 是由本机游戏客户端文件自动生成的 Battle Nations（Madrona Games 重制版）资料库。对外的描述（README、Release、页面文案）只说它是什么、数据解包自哪个版本和哪天推送的；**不写"不修改、不注入、不自动化游戏"这类话**——资料库本来就不做这些，写出来反而多余（2026-11-30 项目所有者明确要求，`tests/test_release.py` 钉住 README 里的版本号与快照一致）。

## 不可变约束

1. **数据只来自客户端。** 配置表、本地化文本、代码枚举、游戏自带的图标资源是唯一数据源。不引入 wiki、攻略站或社区实测数值；项目所有者明确要求过这一点。
2. **不解释无法从数据确定的东西。** 字段含义不能仅从配置判定时，页面显示原始值并保留字段名，不写成机制结论。已知例子：类别倍率表中的近战/抛射/炮弹三种伤害类型没有任何技能使用；`spawn_percent` 在表内合计不等于 100，因此不换算成概率。
3. **站点自己写的标签必须可辨认。** 枚举成员在游戏内没有显示名时，用站点标签代替并在页面上注明；伤害类型、单位标签、前置条件描述属于这一类。图标配对同理：实体页只用配置里写明的精灵名或同名精灵；代码引用但游戏未附带的精灵（如 `damage_projectile`、`encounter_ridgy_didge_icon`）不显示；靠推断的配对（穿甲→`damage_bullet`、粉碎→`damage_melee`，依据是元数据里的字符串与图案）必须在页面上注明。
4. **快照保真。** `data/builds/*/configs/*.json` 与游戏文件逐字节一致，`.gitattributes` 已关闭这些文件的换行转换。建模层是快照的纯函数，提取器只做搬运。
5. **对游戏目录只读。** 任何命令都不得写入 Steam 安装目录。
6. **只清理自己生成的文件。** 站点输出目录靠 `.build-manifest.json` 识别归属：没有清单的非空目录拒绝写入；完整构建后只删上次清单里列出而本次不再生成的文件；上次构建崩溃时才清扫全部残留。
7. **不擅自发布。** 推送、打标签、建 Release、对外公开，都需要项目所有者明确要求；日常提交不自动推送。2026-11-30 项目所有者要求后已公开：仓库 `deserthouse/BNRR`，站点 `https://deserthouse.github.io/BNRR/`，推送到 `main` 即由 Pages 工作流重新发布——所以推送就等于发布站点。游戏数据与图标美术的权利归 Madrona Games；代码 MIT。

## 命令

```bash
# 环境：项目独立虚拟环境
uv venv .venv --python 3.12      # 3.12 或更高；本机验证环境为 3.14
.venv/Scripts/python -m pip install -r requirements-dev.txt
.venv/Scripts/python -m pip install -r requirements-ci.txt   # 浏览器测试用的（可不装，装了再执行下一行，不装则那组测试跳过）
.venv/Scripts/python -m playwright install --only-shell chromium

python -m bnrr extract            # 快照本机游戏 → data/builds/<版本>-steam-<构建号>/
python -m bnrr check              # 校验最新快照的引用完整性，并比对已安装游戏
python -m bnrr build              # 生成站点 → dist/
python -m bnrr serve --port 8787  # 本地预览
python -m bnrr diff <旧快照目录> <新快照目录>
python -m bnrr update             # 游戏更新后：解包 → 校验 → 构建 → 测试，一步失败即停
python -m pytest                  # 本机约 5 分钟：会完整构建一次站点、爬取全部链接，并在浏览器引擎里跑交互流程和全量比对
```

## 流程要点

- **游戏更新后**：`python -m bnrr update`（= `extract` → `check` → `build` → `pytest`）。测试里钉住了实体数量和若干已知数值（`tests/test_model.py`、`tests/test_site.py`），快照更新导致断言失败时，先核对新数值是否合理，再连同快照一起更新断言，不许为了通过而放宽断言。第一次真实演练（2026-12-01，4.21.0 → 4.21.1）留下的要点：
  - 先确认本机 Steam 已下完新版（`steamapps/appmanifest_251670.acf` 的 `buildid` 与 `StateFlags 4`），`check` 会再核对本机游戏与快照一致。
  - **差异模块只覆盖它列出的表**：`bnrr/diff.py` 的 `RAW_TABLES` / `BATTLE_CONFIG_SECTIONS` 必须跟着站点新增的展示同步加——这次 `battle_config.zones` 不在比较范围内，战区槽位 7 → 10 差点没列出来。每次更新都用脚本对两份快照的全部配置文件、文本、图标逐个比哈希，和 `diff` 的结果交叉核对。
  - 配置包的文件名带内容哈希，每次数据更新都会变：测试里按模式匹配，不写死文件名。
  - 官方更新说明可能晚于构建推送（Steam 新闻接口当时还没有 4.21.1 的帖子）；README 的推送日期以项目所有者的说法和本机更新时间为据，并在汇报里说明依据。
  - 提交拆成三个：`fix`（差异覆盖，先于快照，独立可测）、`data`（快照 + 钉住旧值的断言 + README 版本行）、`chore(release)`。
  - **跟着数据走的数字不止版本行**（第二次真实演练，2026-12-12，4.21.3 → 4.21.4）：同步时改了 README 的版本行和快照行，漏了 README 中英文栏目表和状态文档功能表里的“N 个建筑”，发布前通读才查出来。现在 `tests/test_release.py` 把 README 里写的建筑数、名称数、版本数钉在快照上；状态文档里跟着数据走的数字没有测试（各实体数量、按原文显示的条件处数——数构建产物里的 `<span class="req raw">`，按类型名分，每种语言各数一遍），每次同步后对一遍。写进改动日志的名称用游戏文本里的名称（nanopods 的中文是“能量球”），不带站外的叫法。**站点的 `/changelog/` 是版本对比页，不渲染 `CHANGELOG.md` 的正文**：只改文档的提交之后重建的站点逐文件哈希不变，是正常结果。打标签之前通读一遍改动日志、README 和状态文档——标签指向的那一份，发布之后只能靠新的提交补，改不了。
- **元数据布局**：`bnrr/metadata.py` 只在 IL2CPP 元数据版本 108 上验证过（Unity 6000.6.8f1，Steam 构建 26921030、27031189、27106409 与 27308797）。版本号变化会直接报错；需要重新推导布局，并用合成样本和真实文件两组测试重新钉住。
- **快照里发现游戏数据的悬空引用**（键存在但文本表没有对应条目，或配置/代码指向游戏未附带的图标）属于数据事实：页面兜底显示，`check` 以警告报告，不算项目缺陷。
- **图标导出范围**：只导出 `ICON_CONFIGS`（单位、技能、状态族、遭遇、battle_config、boss_strike_config、compositions、job_info）里 `ICON_KEYS`（icon、ui_icon、effect_icon、reward_image、mission_icon、status_effect_icon）引用到的精灵名，外加小型图标包（`ICON_PACKS`）的全部精灵；大型包（`LARGE_ICON_PACKS`，含界面包 `ui_assets`）按名取用，不全量导出（全量曾是 1543 张、5 分钟）。精灵居中放在 96×96 画布存 WebP（质量 85、method 4）。快照 `icons/` 里新一次提取不再产生的 `*.webp` 会被清掉。视图层向宏 `mac.icon` 传的是**裸精灵名**，只有 `Model.icon()` 和搜索索引条目用站点路径——传错不会报错，只会静默丢图标，`test_every_chip_renders_the_icon_of_its_entity` 钉这一点。`GameFiles._bundle()` 的片段是子串匹配，以 `/` 开头表示锚定文件名开头（`/ui_assets_all_`，否则会同时匹配到 `vectorui_assets`）。
- **建筑数据的三种“列表”别混**：`job_list_config.jobs` 是 `job_info` 里的生产任务编号，`project_list_config.jobs` 是该建筑训练的**单位**编号（同一数字在两张表里都可能存在，只看字段名判断）；建造菜单（`structure_menu`）里列出的才是可建造建筑，`compositions` 里其余 500 多个是升级形态、战利品等内部组合。
- **栏目按组组织**（2026-12-01 项目所有者：“该简洁的地方尽可能简洁，该丰富的地方尽可能丰富”；技能、晋升这类东西不要单列）：顶层导航由 `bnrr/site/__init__.py` 的 `SECTION_GROUPS` 决定（兵种 / 建筑 / 遭遇战 / 任务与等级 / 战斗数据），组内的页面用 `TAB_LABELS` 那一行标签切换，详情页也带。新增页面先归入现有的组，不轻易加顶层项；页面地址保持不变，改组只改导航和标签。
- **技能不是独立页面**（2026-12-01 项目所有者：技能和单位高度绑定，直接做在单位里）：每个技能是一张攻击卡（`templates/ability_card.html`，用 `include`，范围图在 `ability_area.html`），出现在每个使用它的单位页的“武器与技能”里，含仅 PvP 使用的技能；`/abilities/<id>/` 是跳转页（`redirect.html`），指向 `Model.ability_home()` 选出的单位页锚点（有玩家版取编号最小的玩家版，否则取编号最小的使用者）；只有没有任何单位使用的技能才保留独立页。技能总表只是导航。新增技能相关的展示一律改攻击卡，不要另起页面。
- **战场几何以配置为准**：每边 13 格——前排 5、中排 5、后排中间 3 个（`battle_config.layouts` 里值 2 的格子不可用；遭遇里所有站位都落在可用格上，`grid_id // 5` 是行、`% 5` 是列，编号 0 起的那行是前排，阻挡型单位集中在那里）。两边格子形状相同；突袭布局（layout 1）是 3/3/3。
- **可交互战场与沙盘**（2026-12-01 项目所有者选了方案 A、B，C 模拟器不做）：数据由 `bnrr/site/battle.py` 生成——单位页内联一份 `field_data`（用 `|safe` 原样嵌进 `<script type="application/json">`，autoescape 会把引号变成实体导致 JSON 解析失败；`</` 要替换掉），沙盘页按语言懒加载 `data/<lang>/battle-*.json`（每语言要用各自的 Formatter 生成）。逻辑在 `static/battle.js`（无依赖、ES5 风格）。没有 JavaScript 时单位页保留服务器画的静态图，攻击卡不再带图（无主技能页除外）。预期伤害只给“基础伤害 × 比例”，不引入任何命中率或伤害公式。遭遇里没标波次编号的单位在沙盘里单独成组，与遭遇页的未标注波次一致。
- **战场几何只有一份**（2026-12-05；外部审查发现交互图把 141 个技能的方向画反了，静态图却是对的）：`battle.coverage(area, side, row, col, landing, grid)` 是基准，`views.battlefield` 的静态图就是它在前排正中、默认落点下的结果排成行列，`battle.js` 的 `attack()` 逐句对照它。改几何的顺序：先改 `coverage`，再逐句改 `attack()`，再跑 `test_the_script_and_the_server_agree_on_what_every_attack_covers`（588 个技能 × 双方 × 每个格子 × 每个落点，275,872 种情形，脚本在浏览器引擎或 node 里跑）。`coverage` 的约定：格子的 (x, y) 沿用配置原值，y 是远离攻击者的行数（依据：固定区域技能的格子 y 全为负、越靠近攻击者伤害越高；目标居中的范围若反向读会落到攻击者自己那一排）；敌方攻击者前后、左右都对调——x 的方向在配置里看不出来，28 个左右不对称的技能受影响，页面上注明这是本站的处理；`type == 1` 是固定区域（锚定攻击者，没有落点），`dir == 2` 是后向（没有行，只画形状，配置也没说它相对哪一格摆放）；默认落点是能打到的、离敌方中排最近的一行（并列时前排在前）的第 3 列。
- **交互控件的行为约定**（2026-12-05，逐条对应外部审查的复现步骤）：单位与落点既响应点击也响应拖动——指针移动不足 6 像素算点击，超出才算拖动，按下和松开落在同一个可移动格上不算拖放；不存在的角格（`.cell.void`）不画边框、不接受放置；格子可聚焦，回车 / 空格等于点击，方向键逐格移动；行名始终是上方敌方、下方己方，敌方单位固定站在上方；军阶降到当前技能的解锁军阶以下时换成已解锁的技能并在提示里说明，未解锁的芯片写“R4 解锁”且不可点；沙盘的分享链接总是写上双方（空的一方也写），剪贴板写入失败时给出可手动复制的链接。
- **攻击范围图的画法**（2026-12-01 项目所有者两次打回：“参考 wiki，格子画得一团糟”；“要一张图：单位站在第一排正中间，画出可释放范围、命中后的伤害范围和每格伤害，要一眼看懂，不要专门说明怎么读”）：`views.battlefield` 画完整战场（己方三行在下、敌方三行在上，各 5 列，来自 `battle_config.layouts`），单位图标在己方前排正中；能打到的敌方格描边、最小射程以内的格画斜纹、波及的格黄色并标伤害比例、落点红色；图下只留一行图例，说明段落一律进折叠区（射程表按攻击者所在行、距离与伤害的关系、射击方法的依据）。目标居中的范围落在能打到的、离敌方中排最近的一行；多格范围各带溅射时溅射画成小图，因为配置里没有多格溅射如何叠加的字段。命中顺序等原始字段只进折叠的“每格的原始数据”表，页面上不出现字段名。依据是游戏自己的选目标画面（Fandom 用的就是这些截图）和 bn-db 的雷达图；bn-db 的 4 列底图与它自己的 5/5/3 编阵页不一致，不采用。改模板前先用字符画核对坐标（y 越小越远离攻击者）。
- **武器射击方法（line_of_fire）与名称的对应是推断**：证据写在 `bnrr/model.py` 的 `LINE_OF_FIRE_KEYS` 注释里（各编码下技能的名称特征、最小射程分布、游戏文本里恰有四个名称），并由 `tests/test_attack_card.py` 钉住；改映射先改证据，页面上必须保留“本站推断”的说明。
- **include 模板的变量**：被包含的模板用 `is defined` 判断可选变量（`unlock_req`、`hide_head`、`collapse_pictures`），因为环境是 StrictUndefined，直接访问未定义变量会在构建时报错。
- **长页面的写法**：小节写成 `<section id="…">`，页首用 `mac.toc([(id, 标题), …])` 生成本页目录；链接爬虫把纯 `#锚点` 链接的目标视为当前页。
- **可读性是硬约束，有测试把关**：`tests/test_site.py` 断言每个文字/背景配对 ≥ 4.5:1、两套深色变量一致、没有小于 13px 的字号。改样式前先对照这些；依据（WCAG 2.2、W3C 中文排版需求、Carbon 数据表规范、斑马纹对照实验）记在 `project_status.md`。
- **视觉改动**：模板或样式有变化时，必须本地构建后用浏览器截图复核桌面与窄屏两种宽度。内置浏览器的整页截图和裁剪截图会拼接错乱，只能用普通视口截图；精确文本以 DOM 为准，截图只用来判断版式。页面图标是懒加载，内置浏览器离屏时渲染帧被节流、懒加载不会触发，截图前要把视口附近的 `img.loading` 改成 `eager` 并等 `complete`，否则会误判成图标缺失。窄屏复核要查页面级横向溢出（`document.documentElement.scrollWidth`），长键名和不换行的芯片会把网格撑开；中英文都要看（英文更长，见下面“窄屏要中英文各量一遍”）。README 的界面预览截图（`docs/screenshots/`）跟着页面走：1264×860 视口、深色主题、`/units/299/` 与 `/boss-strike/3/` 的首屏，视口截图；页面明显变了就重截（0.2.0 的截图到 0.7.0 才换）。
- **验证可交互控件必须走完整的指针序列**（2026-12-05）：Playwright 的 `page.mouse.down / move / up`、`tap`、`press`，或逐个派发 `pointerdown / pointermove / pointerup`。`el.click()` 只派发 click、不经过指针事件——0.5.0 的“点击换位从未生效”就是这样漏掉的，当时所有测试都是绿的。本机的浏览器自动化用 pytest-playwright（装 `requirements-ci.txt`，再 `python -m playwright install --only-shell chromium`，引擎在 `%LOCALAPPDATA%\ms-playwright`，装好后约 300 MB）：浏览器测试模块从 `tests/browser_support.py` 取共用的部分（本地服务 `site_url`、引擎检查、页面错误守卫、手机与无脚本上下文的标记），用插件自带的 `page` 夹具并申请 `need_chromium`（本机没装引擎就跳过，CI 上不跳）；插件启动后不能再自己开 `sync_playwright()`（“Sync API inside the asyncio loop”），一次性脚本要在任何插件夹具运行之前起自己的引擎；`page.evaluate` 返回大对象会冲掉执行上下文，要返回 `JSON.stringify` 的文本并分批（一次 150 个技能）；剪贴板是异步写入，断言前用 `wait_for_function` 等提示文字变化。手机宽度的截图用视口截图并把目标滚到页头下方——固定页头比元素截图留出的空间高，拼接会把它叠进图中间。
- **页头与锚点**（2026-12-05，外部审查 04）：`base.html` 里 `<head>` 的一段内联脚本在首帧前给 `<html>` 打两个标记——窄屏（`max-width: 640px`）的 `compact` 和有脚本的 `js`；`app.js` 负责让标记跟着窗口变、量页头高度写进 `--header-h`、开关菜单（`header.top.open`，Esc 收起并把焦点还给按钮，点别处收起）。样式只对 `html.compact.js` 生效：没有脚本时页头完整保留，手机上不固定（`position: static`），不挡内容。`[id] { scroll-margin-top: calc(var(--header-h) + 0.6rem) }` 让锚点落在页头下方，`--header-h` 的回退值是带标签行的桌面页头；带 `#锚点` 的地址在 `load` 和字体就绪后各复核一次，高度变了才重新落位（`back_forward` 进入的页面保留浏览器记住的位置）。**测试 通过 ≠ 没问题**：`--header-h` 是向上取整的整数（`Math.ceil`），别拿它和 `getBoundingClientRect().height` 的小数比。改页头结构后要重跑 `tests/test_query_browser.py` 里的页头与锚点各条。
- **搜索与筛选的行为**（2026-12-05，外部审查 05）：排名在 `app.js` 的 `score()` 里——查询是编号且条目有这个编号（`i` 或 `ids`）为 0，标题完全相同 1，另一语言的名称完全相同 2，标题以查询开头 3，标题包含 4，否则 5；并列时按类别（单位、技能、状态、建筑、遭遇……）再按编号。索引条目带 `ids`（同名版本共用一个条目）时，按编号搜到的链接加 `#v<编号>`，两三个版本并列写编号，更多写“N 个版本”。类别名称来自每页 `<div class="search" data-kind-labels='…'>`，不让 `unit` 这类键名出现在页面上。**索引加载失败绝不能报“没有匹配的结果”**：下拉框进 `failed` 状态给“重试”，搜索页显示 `#search-error`；用 `page.route("**/search-index.json", abort)` 可以复现。列表筛选在 `pageshow`（0 / 100 / 400 / 1200 毫秒各一次）、`focusin`、点击和页面重新可见时重跑——浏览器把输入框的内容放回去时不发事件。
- **条件文案怎么来**（2026-12-05，外部审查 06）：`Formatter._prereq`（`bnrr/site/labels.py`）按配置的**类型名和字段名**转写——`complete_any_mission_prereq_config` → “完成以下任一任务：”加任务链接，`collect_job_prereq_config` → “收取以下生产的产出：”加生产任务名，以此类推；实体地址由 `SiteBuilder.entity_href` 提供（带站点前缀和语言，`formatter.site` 钩子）。三条纪律：一个只叫 `count` 的数字，类型名没说明它数的是次数还是数量时，原样写在名称后面（“（count=3）”），`has_composition` 这类“拥有几个”才写成“需拥有 2 个：”；站点没有页面的组合（如 #255）保留编号，不丢（例子要挑确实没有页面的：#254 在 4.21.4 进入建造菜单后有了页面，条件文案里就带名字了）；读不出类型的条件按原文显示（`<span class="req raw">`）。每个芯片的 `title` 是配置原文，页面下方有一行 `prereq_note` 说明文字是本站转写的。新增一种类型 = 在 `_prereq` 加分支、在 `UI` 加文案、在 `tests/test_query.py` 加断言；`project_status.md` 记着还剩哪些类型没读。
- **手机上的表格**（2026-12-05；2026-12-12 扩到全部列表）：六列的表在 390px 里会把弹性的一列压到一枚芯片宽（名字一字一行）。**页面不横向溢出 ≠ 表格能读**：表格放在 `.table-wrap` 里横滚，`document.documentElement.scrollWidth` 的检查永远是绿的，而只要不含标签的列加起来超过屏宽，浏览器就把标签列压成一个字宽、逐字竖排——0.2.0 至 0.7.0 的八个列表页和建筑、Boss Strike 的详情页都是这样（2026-12-11 的外部视觉审查 V01 查出，我自己的测试没发现；清点每种页面最大的几页才看清范围）。现在三层：①通用的“一条记录一个块”——表格带 `records` 类，`≤ 640px` 时 `thead` 不显示，`tr` 是换行的 flex 容器：第一行是行头（名称），紧跟它的 `td.lead` 留在行尾（晋升的“R1 → R2”、Boss 档位的所需积分），编号列（`td.id`）也在行尾、显示成 `#编号`（有编号列的表把行头的 `flex-basis` 设成 0，长名称在自己的位置里换行，编号留在第一行）；`tr::before` 是一个零高的整行项，事实一律从名称下面起排，不往第一行的空位里挤——放得下就挤上去的排法，同一种表里中文挤得下、英文挤不下，逐行不一样，2026-12-12 看截图后改掉；`td.fact` 是“列名 值”的短字段，一条记录的事实排在名称下面成行流动，不论它们在表里隔着几列；其余单元格（标签组、长文字）先写列名再写内容；只装着一个“—”的单元格按事实排，空单元格不显示列名；`tr.cont` 是同一单位续下来的行（虚线分隔、行头为空）。列名来自每个单元格的 `data-label`，模板顶部用一个 `h` 列表写一次（表头和 `data-label` 同源）；`td` 上原有的 `num`（列内右对齐）要保留。改这段样式时先算优先级：`:not()` 抬高选择器的优先级（`td:not(.lead):not(.fact)::before` 是 0,3,4），短横单元格和编号的两条规则要盖过它，选择器得同样具体并排在后面——给通条规则多加一个 `:not(.id)`，这两处各坏过一次（“前置条件”下面另起一行才是“—”；编号显示成“Id 1”），截图复核才看出来。②保留列的表（单位页的军阶表、晋升表、设置页、刷怪表详情等）在 `.table-wrap` 里横滚，芯片不再断行（`.chip:not(.req)` 保持一行；`.chip.req` 本来就是句子）。③遭遇表 `.encounter-table` 和版本对比表 `table.changes` 是各自独立的排法（0.6.0）：遭遇表编号与等级一行、单位列表占满宽度、末两列的列名用 `data-label` 以 `::before` 带在单元格前；对比表是三列网格（字段 / 旧值 / 新值），实体名独占一行，新值前加“→”。**`tr` 改成 flex 或 block 之后，浏览器给 `[hidden]` 的 `display: none` 就输了**——筛选靠 `row.hidden` 隐藏行，必须有 `tr[hidden] { display: none }`，并在手机宽度实测筛选。把关的测试：`tests/test_site.py::test_every_list_is_a_stack_of_records_on_a_phone_and_no_column_is_lost`（每格的 `data-label` 与同一张表的表头逐格相等、行里的格数等于列数、这些页面恰好一个 `<h1>`）、`tests/test_records_browser.py`（八个列表在 390 / 320 × 中英文是记录块、不横滚、每个值写着列名、筛选仍然生效；全站 21 种页面在手机上没有任何表格里的标签高过两行）。CSS 生成的文字（`::before`）不在 `inner_text()` 里，要用 `getComputedStyle(el, "::before").content` 断言。
- **重写模板后要和改动前的构建比对**（2026-12-12）：把八个列表模板改成记录块时，玩家等级列表的 `<h1>` 被整行漏掉，构建、链接爬取和全部旧测试都是绿的（没有测试钉着每个页面的标题），几处 `num` 类也丢了；是和改动前的构建逐页比对——表格以外的内容逐字节相同，表头（含类名）、行的属性和每格文字相同——才查出来的。做法：改模板前先把 `dist/` 留一份，改完用脚本比（一次性版本在 `%TEMP%\bnrr-eval\compare_desktop.py`）。模板里列名集中在 `h` 列表时，`{#- … -#}` 会吃掉前一个标签后面的换行，要得到逐字节相同的输出就把 `set` 放在原本只有块标签的位置。
- **波次、沙盘的选中面板、图中版本**（2026-12-12，外部视觉审查 V02–V04）：①遭遇的波次——模板里每波是 `.chips.wave`，单位包在 `.wave-units` 里（宽屏 `display: contents`，排法和以前一样：编号、单位、行尾的“在沙盘查看”）；手机上是两列网格，编号在左、入口在右同一行，单位另起一行（两者同色，此前排在单位末尾的入口读起来像下一波的编号）。②沙盘——手机上点选场上的单位后 `Sandbox.reveal()` 把 `.sb-selected` 滚进屏幕（`scrollIntoView({block: 'nearest'})`，只滚需要的量，战场留在它上面）；844 高的屏幕上中英文都能同屏，640 高的英文放不下战场加面板，面板完整可见。桌面不滚。③图中版本——`select.battle-variant` 有宽度上限（宽屏 16rem、手机 12rem），选项里重复单位名时大多数单位页的选项被截断（中文 566 / 888、英文 746 / 888；桌面同样截断，报告只看了手机）。现在单位名只写在标签里（`<span class="battle-variant-name">`，`battle.js` 填），选项是 `#506 (遭遇等级 1–45)`；手机（`≤ 600px`）上这个控件独占一行、下拉框占满。所有同名版本的名称相同，这是这样做的前提。量法：把下拉框的 `max-width` 临时去掉量它本来的宽度，和现在的宽度比。**本机字体放得下 ≠ 别的字体放得下**（0.8.0 第一次推送后 CI 在 Linux 上失败）：全站最宽的选项（`#94 (Encounter level 100–100)`）在本机字体下 251.78 像素，Linux 运行器的字体宽约一成，共用的 16rem 上限就差了几个像素。现在这个下拉框有自己的上限（24rem，`.battle-ctl select.battle-variant`），`≤ 359px` 时用小一号的字（320 宽下较宽的字体差 3.75 像素）；测试在本机字体和 Verdana（较宽，Windows 都有，Linux 回退到 DejaVu Sans）下各量一遍（单位 506、100 和 94），手机上另断言下拉框占满一行。上限规则是两个类名，手机那条“占满一行”的规则要三个才压得过它：`.battle-ctl.battle-variant-ctl select.battle-variant`——标签同时带这两个类名，中间**不能有空格**（写成后代选择器就匹配不上，下拉框缩回内容宽，而“不截断”的断言照样是绿的）。标签里“图中版本 · 名称”包在同一个 `<span class="battle-variant-caption">` 里，标签允许换行（`flex-wrap: wrap`）：窄窗口里下拉框整体落到文字下面，长名称作为一段文字换行，不会出现行首的“·”或挤成两个窄条。查法的脚本在 `%TEMP%\bnrr-eval`（可能被清理）：`variant_widths.py`（从各页的 battle-data 取全部选项文字，量最宽的）、`variant_phone.py`（各手机宽度下本机字体与较宽字体的余量）、`narrow_desktop_check.py`（601–1280 每个宽度上页面横滚、标签出界、选项被截多少像素）。
- **筛选器的选项必须真的能选中**（2026-12-05，0.7.0 给筛选框起名时查出）：兵种列表的“阵营”、技能总表的“伤害类型”、晋升总表的“晋升到”三个筛选器从 0.2.0 起选了没有任何效果——选项的值和行上的 `data-*` 标记不是同一种东西（名称对编号、枚举名对编号、值与文字互换），而测试只断言了 `data-key` 存在。规矩（`mac.filters` 的调用方）：选项的值就是行上标记里按空格切开后的一个完整记号（`app.js` 的规则），只提供至少匹配一行的选项；`tests/test_site.py::test_every_filter_option_matches_a_row_and_says_what_it_filters` 对构建产物逐个数，`tests/test_layout_browser.py` 在浏览器里把每个列表的每个选项选一遍、核对行数与行数提示。新增一个筛选器，两个测试自动覆盖。同类问题的查法：拿脚本的匹配规则对构建产物逐个数，就是那条静态测试做的事，写成一次性脚本可以一次看完全站哪些选项是死的。按族筛选的东西（状态）选项是族的编号与族名，不是每个变体。
- **折叠面板的标题别放进会被隐藏的 `<summary>` 里**：0.7.0 的沙盘面板改成 `<details class="sb-panel"><summary><h2>`，桌面端把 `summary` 设成 `display: none` 时里面的 `<h2>` 一起没了，两个面板没了标题，截图复核才发现。现在桌面端 `summary` 是标题本身（`display: block; list-style: none; pointer-events: none`），`≤ 900px` 才是带三角的手柄（`pointer-events: auto`，`min-height: 44px`）；`battle.js` 在桌面端把两个面板打开，`toggle` 事件里被键盘关掉的再打开。`<summary>` 设成 `inline-flex` 后它的子元素各是一个 flex item：结尾的空格会被吃掉（“☰Menu”，改用 `margin-right`），`inner_text()` 会在子元素之间换行（断言前 `" ".join(text.split())`）；折叠起来的面板里的元素 `inner_text()` 是空的，用 `text_content()`。
- **窄屏要中英文各量一遍**：英文比中文长。320 宽下 “Status immunities: all” “Damage type: all” 在半宽的下拉框里被截断，英文单位名里的 “Malfunctioning” 把表格撑出屏幕——只看中文的截图发现不了。量法：canvas `measureText` 量每个下拉框最长的选项，和框内宽度（`clientWidth` 减内边距和箭头）比；放不下就让它独占一行（`≤ 359px` 时筛选框全部单列，“更多筛选”里的下拉框在手机上始终单列）。表格里的长单词用 `overflow-wrap: anywhere`（它决定最小宽度，`break-word` 不决定）加 `hyphens: auto`（有断词字典的浏览器会带连字符）；`inline-flex` 的 `.name-cell` 不要开 `flex-wrap: wrap`（按 max-content 换行，图标会被挤到单独一行），给包着文字的那一项 `min-width: 0`，让文字在图标旁边换行。窄列用 `width: 1%` 收到最小宽度，余下的留给名称。
- **MarkupSafe 的反射加法**：`escape()` 返回 `Markup`，而 `Markup` 是 `str` 的子类并定义了 `__radd__`，所以 `普通字符串 + Markup` 和 `普通字符串 += Markup` 都会把**左边**的字符串转义——`"前缀" + escape(x)` 得到的是 `Markup`，里面的链接全成了 `&lt;a href=…`。拼 HTML 只用普通字符串：`str(escape(x))`，最后再包 `Markup(...)`。0.6.0 里同一处 bug 犯了两次（第二次是给尾部补字段时 `piece += escape(...)`）。
- **本地测试服务的端口**：交给系统随机分配时可能落在 Chromium 拒绝的“不安全端口”上（遇到过 1720：`net::ERR_UNSAFE_PORT`，整个浏览器测试模块全挂），`browser_support._listen` 从 18080 起逐个试。
- **提交**：阶段性功能通过自测后做原子提交，语义化提交信息（`type(scope): …`，与项目所有者的其他仓库一致）；不夹带无关改动，不自动推送。**提交信息一律经 `git commit -F <文件>` 传递**：2026-12-01 在双引号里用反引号写命令名，shell 当场执行了那条 `bnrr update`，输出被塞进提交信息（事后 amend 修正）。
- **CI 与站点发布都在 Linux 运行器上跑**（`.github/workflows/ci.yml`、`pages.yml`）：模块顶层不得导入 Windows 专有模块（首次发布时 `import winreg` 让两个工作流一启动就失败，本机是 Windows 所以从未暴露）；本机复现的办法是 `sys.modules['winreg'] = None` 后再跑 `check` / `build` / `pytest`。文件名大小写错误在本机（不区分大小写）会被掩盖，由 Linux 上的 CI 链接爬取兜底。CI 的 3.12 一轮另装 `requirements-ci.txt` 和 Chromium 无头内核，浏览器流程测试和“交互图 = 静态图”的全量比对在那里跑；3.14 一轮用 node 跑同一个比对（`tests/js/coverage.js`），本机没有 node 时语法检查那条跳过。站点基路径取自仓库名（`--url-prefix /BNRR`），仓库改名即自动跟随。
- **发布后核验不以“工作流没报错”为准**：下载本次运行的 `github-pages` 产物与本机构建逐文件比哈希；线上抽样请求与产物比字节；再用浏览器打开线上地址看渲染和搜索。
- **Git Bash 下验证子路径**：`--url-prefix /BNRR` 会被 shell 转换成 `C:/Program Files/Git/BNRR`。本地验证时用 `MSYS_NO_PATHCONV=1`，此时 `--out` 必须写显式 Windows 路径，否则输出会落到 `C:\c\…`。GitHub Actions 上没有这个问题。

## 文件拓扑

```
bnrr/gamefiles.py        Steam 库发现、资源包、PlayerSettings 与图标精灵读取
bnrr/metadata.py         IL2CPP 元数据 v108 读取器（枚举）
bnrr/extract.py          快照提取
bnrr/model.py            实体、反向索引、校验、图标配对表
bnrr/diff.py             快照差异
bnrr/site/               站点生成：views.py（行列构造）、labels.py（界面文案与格式化）、templates/、static/
bnrr/cli.py              命令行
data/builds/<build>/     快照：meta.json、configs/、localization/、enums.json、icons/
tests/                   pytest
```

状态入口：`project_status.md`。变更记录：`CHANGELOG.md`。
