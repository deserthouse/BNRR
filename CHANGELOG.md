# 变更日志

本文件记录 BNRR 的版本变化，格式参照 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号参照 [语义化版本](https://semver.org/lang/zh-CN/)。

## [Unreleased]

## [0.1.0] - 2026-11-30

### 新增

- 快照提取：只读扫描本机 Steam 安装，按游戏版本归档配置原文、配置引用到的英/简中本地化文本、代码枚举与来源文件指纹。首个快照为 `4.21.0-steam-26921030`。
- 静态站点（简中 / English）：兵种、技能、状态效果、伤害类型与类别倍率表、遭遇战、刷新表、任务、玩家等级、全局参数，附站内搜索与列表筛选。
- 版本对比：`python -m bnrr diff` 与站点上的版本对比页，列出两份快照之间的数值差异。
- 引用完整性校验（`python -m bnrr check`）与 36 个测试。
