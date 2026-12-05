"""UI strings, field labels and value formatting for the generated site.

Names in the data (units, abilities, classes, resources, ...) come from the game's own localization
tables through the model. The strings here are only the site's own chrome and the labels of raw
config fields, written for the two site languages.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple

from markupsafe import Markup, escape

from ..model import Model

LANG_CODE = {"zh-hans": "zh-Hans", "en": "en"}

UI: Dict[str, Dict[str, str]] = {
    "site_title": {"zh-hans": "Battle Nations 资料库", "en": "Battle Nations Database"},
    "site_tagline": {
        "zh-hans": "由游戏客户端文件自动生成的非官方资料库",
        "en": "Unofficial reference generated from the game's client files",
    },
    "nav_home": {"zh-hans": "首页", "en": "Home"},
    "nav_units": {"zh-hans": "兵种", "en": "Units"},
    "nav_abilities": {"zh-hans": "技能", "en": "Abilities"},
    "nav_status": {"zh-hans": "状态效果", "en": "Status effects"},
    "nav_damage": {"zh-hans": "伤害类型", "en": "Damage types"},
    "nav_encounters": {"zh-hans": "遭遇战", "en": "Encounters"},
    "nav_tables": {"zh-hans": "刷新表", "en": "Spawn tables"},
    "nav_levels": {"zh-hans": "玩家等级", "en": "Player levels"},
    "nav_missions": {"zh-hans": "任务", "en": "Missions"},
    "nav_settings": {"zh-hans": "全局参数", "en": "Global settings"},
    "nav_buildings": {"zh-hans": "建筑", "en": "Buildings"},
    "nav_boss_strike": {"zh-hans": "Boss Strike", "en": "Boss Strike"},
    "nav_missions_levels": {"zh-hans": "任务与等级", "en": "Missions & levels"},
    "nav_combat_data": {"zh-hans": "战斗数据", "en": "Combat data"},
    "section_tabs_label": {"zh-hans": "本栏目的页面", "en": "Pages in this section"},
    "tab_units": {"zh-hans": "单位", "en": "Units"},
    "tab_abilities": {"zh-hans": "技能总表", "en": "Abilities"},
    "tab_promotions": {"zh-hans": "晋升总表", "en": "Promotions"},
    "tab_encounters": {"zh-hans": "遭遇", "en": "Encounters"},
    # the interactive battlefield (unit pages) and the lineup sandbox
    "tab_battle": {"zh-hans": "阵容沙盘", "en": "Lineup sandbox"},
    "battle_abilities": {"zh-hans": "技能", "en": "Abilities"},
    "battle_rank": {"zh-hans": "军阶", "en": "Rank"},
    "battle_variant": {"zh-hans": "图中版本", "en": "Unit in the picture"},
    "battle_facing_note": {
        "zh-hans": "敌方单位攻击时，范围按它的朝向转过来：前后对调，左右也对调。配置里没有写攻击者的“右”在棋盘上是哪一边，这一步是本站的处理；左右对称的技能不受影响。",
        "en": "When an enemy unit attacks, its area is turned around with its facing: the rows swap, and so do left and right. The configs do not say which way an attacker's right lies on the board, so this turn is this site's own reading; areas that are symmetric in x are not affected.",
    },
    "battle_show_pct": {"zh-hans": "伤害比例", "en": "Damage share"},
    "battle_show_dmg": {"zh-hans": "基础伤害", "en": "Base damage"},
    "battle_damage_note": {
        "zh-hans": "基础伤害 = 武器配置的最小–最大伤害 × 该格的伤害比例。不含命中率、军阶加成和目标的减免；这些的公式不在客户端配置里。",
        "en": "Base damage = the weapon's configured min–max damage × the cell's share of it. It leaves out hit chance, rank bonuses and the target's resistances: their formulas are not in the client configs.",
    },
    "sb_count": {"zh-hans": "{units} 个单位版本 · {encounters} 个能读到站位的遭遇", "en": "{units} unit versions · {encounters} encounters with their cells known"},
    "sb_intro": {
        "zh-hans": "把任意单位摆到双方场地上，选中它看每个技能能打到哪里、每格多少伤害；或者载入游戏里遭遇的预设阵容（按波次）。在单位页也能就单个单位试摆。",
        "en": "Place any unit on either side and pick it to see where each ability reaches and what each cell takes; or load the preset lineup of an encounter from the game, wave by wave. Unit pages offer the same field for one unit.",
    },
    "sb_need_js": {"zh-hans": "这个页面需要启用 JavaScript。", "en": "This page needs JavaScript."},
    "sb_units_title": {"zh-hans": "单位", "en": "Units"},
    "sb_presets_title": {"zh-hans": "预设阵容", "en": "Preset lineups"},
    "sb_search_units": {"zh-hans": "搜索单位名称或编号…", "en": "Search units by name or id…"},
    "sb_search_encounters": {"zh-hans": "搜索遭遇名称或编号…", "en": "Search encounters by name or id…"},
    "sb_pick_encounter": {"zh-hans": "载入游戏里遭遇的敌方站位。没标波次编号的单位排在最前，其余按波次切换。", "en": "Load where an encounter in the game places its enemies. Units listed without a wave number come first; the waves can be switched."},
    "sb_wave": {"zh-hans": "波次", "en": "Wave"},
    "sb_clear": {"zh-hans": "清空双方", "en": "Clear both sides"},
    "sb_share": {"zh-hans": "复制分享链接", "en": "Copy a link to these lineups"},
    "sb_share_link": {"zh-hans": "分享链接", "en": "Link to these lineups"},
    "sb_retry": {"zh-hans": "重试", "en": "Retry"},
    "nav_promotions": {"zh-hans": "晋升", "en": "Promotions"},
    "promotions_title": {"zh-hans": "晋升总表", "en": "Promotions across units"},
    "promotions_note": {"zh-hans": "游戏里每一次晋升一行：所需 SP、费用、时间、奖励与前置条件，可在所有单位之间横向比较。筛选“晋升到”可只看某一次晋升。", "en": "One row per rank-up in the game: SP, cost, time, rewards and requirements, comparable across units. Filter by the target rank to see one promotion only."},
    "col_promotion": {"zh-hans": "晋升", "en": "Promotion"},
    "col_promote_to": {"zh-hans": "晋升到", "en": "Promote to"},
    "filter_status": {"zh-hans": "施加状态", "en": "Applies status"},
    "filter_immunity": {"zh-hans": "免疫", "en": "Immune to"},
    "col_min_drop_level": {"zh-hans": "最低掉落玩家等级", "en": "Min drop level"},
    "nav_changelog": {"zh-hans": "版本对比", "en": "Version diff"},
    "nav_about": {"zh-hans": "关于", "en": "About"},
    "search_placeholder": {"zh-hans": "搜索名称或编号…", "en": "Search names or ids…"},
    "search_none": {"zh-hans": "没有匹配的结果", "en": "No matches"},
    "search_more": {"zh-hans": "查看全部结果", "en": "Show all results"},
    "search_results_for": {"zh-hans": "“{q}”的搜索结果", "en": "Results for “{q}”"},
    "switch_lang": {"zh-hans": "English", "en": "简体中文"},
    "theme": {"zh-hans": "主题", "en": "Theme"},
    "theme_auto": {"zh-hans": "跟随系统", "en": "Auto"},
    "theme_light": {"zh-hans": "浅色", "en": "Light"},
    "theme_dark": {"zh-hans": "深色", "en": "Dark"},
    "theme_toggle_label": {"zh-hans": "切换主题（当前：{mode}）", "en": "Switch theme (now: {mode})"},
    "toc_title": {"zh-hans": "本页目录", "en": "On this page"},
    "filter_placeholder": {"zh-hans": "筛选…", "en": "Filter…"},
    "filter_all": {"zh-hans": "全部", "en": "All"},
    "rows_shown": {"zh-hans": "显示 {n} / {total} 行", "en": "Showing {n} of {total}"},
    "col_name": {"zh-hans": "名称", "en": "Name"},
    "col_id": {"zh-hans": "编号", "en": "Id"},
    "col_class": {"zh-hans": "类别", "en": "Class"},
    "col_side": {"zh-hans": "阵营", "en": "Side"},
    "col_ranks": {"zh-hans": "阶数", "en": "Ranks"},
    "col_tags": {"zh-hans": "标签", "en": "Tags"},
    "col_level": {"zh-hans": "等级", "en": "Level"},
    "col_value": {"zh-hans": "数值", "en": "Value"},
    "col_field": {"zh-hans": "字段", "en": "Field"},
    "col_count": {"zh-hans": "数量", "en": "Count"},
    "col_type": {"zh-hans": "类型", "en": "Type"},
    "col_duration": {"zh-hans": "持续回合", "en": "Duration"},
    "col_damage_type": {"zh-hans": "伤害类型", "en": "Damage type"},
    "col_attack": {"zh-hans": "攻击力", "en": "Attack"},
    "col_range": {"zh-hans": "射程", "en": "Range"},
    "col_cooldown": {"zh-hans": "冷却", "en": "Cooldown"},
    "col_status": {"zh-hans": "附加状态", "en": "Status effects"},
    "col_used_by": {"zh-hans": "使用单位", "en": "Used by"},
    "col_applied_by": {"zh-hans": "施加技能", "en": "Applied by"},
    "col_variants": {"zh-hans": "变体数", "en": "Variants"},
    "col_placements": {"zh-hans": "出现方式", "en": "Placement"},
    "col_tables": {"zh-hans": "刷新表", "en": "Spawn tables"},
    "col_missions": {"zh-hans": "关联任务", "en": "Missions"},
    "col_enemies": {"zh-hans": "敌方编成", "en": "Enemy units"},
    "col_rewards": {"zh-hans": "固定奖励", "en": "Fixed rewards"},
    "col_unit": {"zh-hans": "单位", "en": "Unit"},
    "col_requirement": {"zh-hans": "条件", "en": "Requirement"},
    "col_time": {"zh-hans": "时间", "en": "Time"},
    "col_cost": {"zh-hans": "费用", "en": "Cost"},
    "col_bonus": {"zh-hans": "加成", "en": "Bonus"},
    "col_chance": {"zh-hans": "概率", "en": "Chance"},
    "side_Player": {"zh-hans": "玩家", "en": "Player"},
    "side_Hostile": {"zh-hans": "敌对", "en": "Hostile"},
    "side_Neutral": {"zh-hans": "中立", "en": "Neutral"},
    "side_Hero": {"zh-hans": "英雄", "en": "Hero"},
    "side_Villain": {"zh-hans": "反派", "en": "Villain"},
    "side_Test": {"zh-hans": "测试", "en": "Test"},
    "def_style_Passive": {"zh-hans": "被动", "en": "Passive"},
    "def_style_Active": {"zh-hans": "主动", "en": "Active"},
    "def_style_None": {"zh-hans": "无", "en": "—"},
    "weapon_type_Primary": {"zh-hans": "主武器", "en": "Primary"},
    "weapon_type_Secondary": {"zh-hans": "副武器", "en": "Secondary"},
    "weapon_type_Special": {"zh-hans": "特殊", "en": "Special"},
    "weapon_type_Melee": {"zh-hans": "近战", "en": "Melee"},
    "status_type_Dot": {"zh-hans": "持续伤害", "en": "Damage over time"},
    "status_type_Stun": {"zh-hans": "控制", "en": "Control"},
    "placement_random": {"zh-hans": "随机出现", "en": "Random"},
    "placement_location": {"zh-hans": "固定地点", "en": "Fixed location"},
    "placement_building": {"zh-hans": "由建筑生成", "en": "From building"},
    "dir_Front": {"zh-hans": "正面", "en": "Front"},
    "dir_Back": {"zh-hans": "背面", "en": "Back"},
    "stat_hp": {"zh-hans": "生命值", "en": "HP"},
    "stat_armor_hp": {"zh-hans": "护甲值", "en": "Armor"},
    "stat_pv": {"zh-hans": "PV", "en": "PV"},
    "stat_ability_slots": {"zh-hans": "技能槽", "en": "Ability slots"},
    "stat_armor_def_style": {"zh-hans": "防御方式", "en": "Defense style"},
    "stat_blocking": {"zh-hans": "阻挡", "en": "Blocking"},
    "stat_level_cutoff": {"zh-hans": "晋升所需 SP", "en": "SP to rank up"},
    "stat_level_up_cost": {"zh-hans": "晋升费用", "en": "Rank-up cost"},
    "stat_level_up_time": {"zh-hans": "晋升时间", "en": "Rank-up time"},
    "stat_level_up_rewards": {"zh-hans": "晋升奖励", "en": "Rank-up reward"},
    "stat_rewards": {"zh-hans": "击杀奖励", "en": "Kill rewards"},
    "stat_min_drop_level": {"zh-hans": "最低掉落玩家等级", "en": "Min drop player level"},
    "stat_prereqs_for_level": {"zh-hans": "前置条件", "en": "Prerequisites"},
    "stat_immunities": {"zh-hans": "状态免疫", "en": "Status immunities"},
    "unit_ranks_title": {"zh-hans": "属性（按军阶）", "en": "Stats by rank"},
    "unit_pvp_ranks_title": {"zh-hans": "PvP 属性", "en": "PvP stats"},
    "unit_mods_title": {"zh-hans": "伤害倍率", "en": "Damage modifiers"},
    # Meaning per the developer's v4.21.0 release notes: "Damage mods are how much of each damage type
    # a unit takes (1.0 = full damage)"; damage_mods apply to HP, armor_damage_mods to the armor.
    "unit_mods_hp": {"zh-hans": "受到的伤害 · 生命（damage_mods）", "en": "Damage taken · HP (damage_mods)"},
    "unit_mods_armor": {"zh-hans": "受到的伤害 · 装甲（armor_damage_mods）", "en": "Damage taken · Armor (armor_damage_mods)"},
    "unit_mods_note": {
        "zh-hans": "数值为倍率，表示单位承受每种伤害的比例：1.0 为全额，低于 1 为减免，高于 1 为易伤（含义依据官方 v4.21.0 更新说明）。来自单位配置的 damage_mods（作用于生命）与 armor_damage_mods（作用于装甲）字段。",
        "en": "Values are multipliers for how much of each damage type the unit takes: 1.0 is full damage, below 1 is resistance, above 1 is vulnerability (meaning per the developer's v4.21.0 release notes). From the unit config's damage_mods (HP) and armor_damage_mods (armor).",
    },
    "unit_mods_same_ranks": {"zh-hans": "所有军阶相同", "en": "Same at every rank"},
    "unit_index_count": {"zh-hans": "{names} 个名称 · {units} 个单位", "en": "{names} names · {units} units"},
    "unit_variants_title": {"zh-hans": "版本", "en": "Versions"},
    "unit_versions_count": {"zh-hans": "{n} 个版本", "en": "{n} versions"},
    "unit_group_link": {"zh-hans": "对比全部版本", "en": "Compare all versions"},
    "unit_group_note": {
        "zh-hans": "同名单位在游戏里是不同的配置：玩家版可训练、按军阶成长；敌方版本固定为一阶，并按遭遇等级分档（见“遭遇等级”列）。点版本名查看完整属性。",
        "en": "Units that share a name are separate configs: the player version is trainable and grows by rank; enemy versions are fixed at one rank and tiered by encounter level (see that column). Open a version for its full stats.",
    },
    "col_variant": {"zh-hans": "版本", "en": "Version"},
    "col_encounter_level": {"zh-hans": "遭遇等级", "en": "Encounter level"},
    "wave_label": {"zh-hans": "第 {n} 波", "en": "Wave {n}"},
    "wave_unlabelled": {"zh-hans": "未标注波次", "en": "No wave number"},
    "col_waves": {"zh-hans": "波次", "en": "Waves"},
    "status_mod_hp": {"zh-hans": "对生命值", "en": "To HP"},
    "status_mod_armor": {"zh-hans": "对护甲", "en": "To armor"},
    "status_mods_note": {
        "zh-hans": "数值为倍率：1.0 为标准，低于 1 为减免，高于 1 为易伤。来自状态效果配置的 stun_damage_mods / stun_armor_damage_mods 字段。",
        "en": "Values are multipliers: 1.0 is normal, below 1 is resistance, above 1 is vulnerability. From the status effect config's stun_damage_mods / stun_armor_damage_mods.",
    },
    "test_data": {"zh-hans": "测试数据", "en": "Test data"},
    "unit_promotion_title": {"zh-hans": "晋升", "en": "Rank-up"},
    "unit_weapons_title": {"zh-hans": "武器与技能", "en": "Weapons and abilities"},
    "unit_obtain_title": {"zh-hans": "获得与治疗", "en": "Obtaining and healing"},
    "unit_build_time": {"zh-hans": "训练时间", "en": "Training time"},
    "unit_building_level": {"zh-hans": "所需建筑等级", "en": "Required building level"},
    "unit_heal_cost": {"zh-hans": "治疗费用", "en": "Healing cost"},
    "unit_heal_time": {"zh-hans": "治疗时间", "en": "Healing time"},
    "unit_encounters_title": {"zh-hans": "出现于遭遇战", "en": "Appears in encounters"},
    "unit_missions_title": {"zh-hans": "作为任务奖励", "en": "Granted by missions"},
    "unit_other_title": {"zh-hans": "其他配置", "en": "Other config"},
    "unit_death_spawn": {"zh-hans": "死亡时生成", "en": "Spawns on death"},
    "unit_transformation": {"zh-hans": "转化表", "en": "Transformation table"},
    "unit_unlock": {"zh-hans": "解锁条件", "en": "Unlock"},
    "none": {"zh-hans": "无", "en": "—"},
    "not_applicable": {"zh-hans": "—", "en": "—"},
    "ability_stats_title": {"zh-hans": "技能参数", "en": "Ability stats"},
    "ability_target_area": {"zh-hans": "目标范围", "en": "Target area"},
    "ability_damage_area": {"zh-hans": "伤害分布", "en": "Damage distribution"},
    "ability_area_note": {
        "zh-hans": "以目标格为中心的相对位置。单元格内为 damage_percent；带 weight 的为随机落点的权重。",
        "en": "Positions relative to the target tile. Cells show damage_percent; cells with a weight are random drop positions.",
    },
    "ability_raw_title": {"zh-hans": "其他原始参数", "en": "Other raw parameters"},
    "ability_unlock_title": {"zh-hans": "解锁条件（按单位）", "en": "Unlock requirements (by unit)"},
    "ability_users_title": {"zh-hans": "使用该技能的单位", "en": "Units using this ability"},
    "crit_vs_tags": {"zh-hans": "对以下标签的目标额外暴击", "en": "Extra crit chance against tagged targets"},
    "target_tags": {"zh-hans": "限定目标标签", "en": "Restricted to target tags"},
    "status_family": {"zh-hans": "状态族", "en": "Family"},
    "status_params_title": {"zh-hans": "配置参数", "en": "Config parameters"},
    "status_immunities_title": {"zh-hans": "免疫该状态的单位", "en": "Units immune to this status"},
    "status_appliers_title": {"zh-hans": "施加该状态的技能", "en": "Abilities applying this status"},
    "status_block_action": {"zh-hans": "不能行动", "en": "Cannot act"},
    "status_block_move": {"zh-hans": "不能移动", "en": "Cannot move"},
    "status_damage_break": {"zh-hans": "受到伤害后解除", "en": "Breaks on damage"},
    "status_damage_mods": {"zh-hans": "期间受到的伤害倍率（对生命值 / 对护甲）", "en": "Damage taken while active (to HP / to armor)"},
    "status_dot_damage_type": {"zh-hans": "持续伤害类型", "en": "Damage type of the ticks"},
    "damage_matrix_title": {"zh-hans": "类别受击倍率表", "en": "Damage modifiers by unit class"},
    "damage_list_title": {"zh-hans": "全部伤害类型", "en": "All damage types"},
    "damage_matrix_note": {
        "zh-hans": "数值为倍率，表示该类别的单位承受每种伤害的比例：1.0 为全额，低于 1 为减免，高于 1 为易伤。来自 battle_config 的 classes.class_types[].damage_mods。技能的伤害类型只会取穿甲到深水炸弹七种；表中出现的近战、抛射、炮弹没有任何技能直接使用，其生效方式无法仅从数据确定。",
        "en": "Values are multipliers for how much of each damage type units of the class take: 1.0 is full damage, below 1 is resistance, above 1 is vulnerability. From battle_config classes.class_types[].damage_mods. Abilities only use the seven types from Piercing to Depth Charge; Melee, Projectile and Shell appear here but are not used by any ability, and how they apply cannot be determined from the data alone.",
    },
    "damage_cutoffs": {"zh-hans": "克制 / 被克标记阈值", "en": "Good-versus / weak-versus thresholds"},
    "damage_no_name": {"zh-hans": "（游戏内无显示名）", "en": "(no display name in game)"},
    "damage_icon_note": {
        "zh-hans": "图标是游戏自带的伤害类型图标。近战与粉碎共用同一个图标；抛射对应的图标没有被游戏附带，因此不显示。",
        "en": "Icons are the game's own damage type sprites. Melee and Crushing share one sprite; the sprite Projectile maps to is not shipped with the game, so none is shown.",
    },
    "encounter_title": {"zh-hans": "遭遇战", "en": "Encounters"},
    "encounter_variants_title": {"zh-hans": "变体", "en": "Variants"},
    "encounter_level": {"zh-hans": "遭遇等级", "en": "Encounter level"},
    "encounter_attacker_slots": {"zh-hans": "进攻方可用格位", "en": "Attacker slots"},
    "encounter_regen": {"zh-hans": "可重复挑战", "en": "Regenerates"},
    "encounter_no_regen": {"zh-hans": "不可重复", "en": "Does not regenerate"},
    "encounter_player_units": {"zh-hans": "预置己方单位", "en": "Pre-placed player units"},
    "encounter_env_status": {"zh-hans": "环境状态效果", "en": "Environmental status effect"},
    "encounter_ai": {"zh-hans": "敌方 AI 类型", "en": "Enemy AI type"},
    "encounter_size": {"zh-hans": "区域尺寸", "en": "Area size"},
    "encounter_tables_title": {"zh-hans": "所属刷新表", "en": "Spawn tables"},
    "encounter_missions_title": {"zh-hans": "需要该遭遇的任务目标", "en": "Mission objectives requiring this encounter"},
    "encounter_count": {"zh-hans": "次数", "en": "Count"},
    "encounter_show_units": {"zh-hans": "展开编成", "en": "Show units"},
    "table_levels": {"zh-hans": "适用玩家等级", "en": "Player levels"},
    "table_max": {"zh-hans": "同时存在上限", "en": "Max concurrent"},
    "table_interval": {"zh-hans": "刷新间隔（分钟）", "en": "Spawn interval (minutes)"},
    "table_prereqs": {"zh-hans": "前置条件", "en": "Prerequisites"},
    "table_tag": {"zh-hans": "标签", "en": "Tag"},
    "table_npc": {"zh-hans": "NPC 编号", "en": "NPC ids"},
    "table_note": {
        "zh-hans": "spawn_percent 为配置原值。同一张表内的数值合计并不等于 100，因此这里不把它换算成概率。",
        "en": "spawn_percent is the raw config value. Values in one table do not add up to 100, so they are not presented as probabilities.",
    },
    "level_xp": {"zh-hans": "升至下一级所需经验", "en": "XP to next level"},
    "level_population": {"zh-hans": "人口上限", "en": "Population limit"},
    "level_encounters": {"zh-hans": "主城遭遇数上限（最小–最大）", "en": "Main land encounter limit (min–max)"},
    "level_attack_zones": {"zh-hans": "可攻击区域数", "en": "Attack zones"},
    "level_awards": {"zh-hans": "升级奖励", "en": "Level-up awards"},
    "settings_title": {"zh-hans": "战斗与遭遇的全局参数", "en": "Global battle and encounter settings"},
    "settings_note": {"zh-hans": "来自 battle_config.settings 的原始键值。", "en": "Raw keys from battle_config.settings."},
    "settings_zones": {"zh-hans": "攻击区域类型", "en": "Attack zone types"},
    "settings_tag_meta": {"zh-hans": "单位标签元数据", "en": "Unit tag metadata"},
    "settings_tag_deploy": {"zh-hans": "每次战斗部署上限", "en": "Per-battle deploy limit"},
    "settings_tag_ui": {"zh-hans": "界面中显示", "en": "Shown in UI"},
    "yes": {"zh-hans": "是", "en": "Yes"},
    "no": {"zh-hans": "否", "en": "No"},
    "mission_objectives": {"zh-hans": "任务目标", "en": "Objectives"},
    "mission_giver": {"zh-hans": "发布者", "en": "Given by"},
    "mission_rewards": {"zh-hans": "任务奖励", "en": "Rewards"},
    "mission_requires": {"zh-hans": "完成条件", "en": "Completion requirement"},
    "changelog_title": {"zh-hans": "版本对比", "en": "Version diff"},
    "changelog_single": {
        "zh-hans": "目前只有一个快照（{build}），没有更早的版本可以比较。游戏更新后重新提取并构建，这里会列出所有数值变化。",
        "en": "There is only one snapshot ({build}) so far, so there is nothing to compare yet. After the game updates, extract and build again and every numeric change will be listed here.",
    },
    "changelog_empty": {"zh-hans": "两个版本之间没有检测到数值变化。", "en": "No numeric changes between these builds."},
    "changelog_added": {"zh-hans": "新增", "en": "Added"},
    "changelog_removed": {"zh-hans": "移除", "en": "Removed"},
    "changelog_old": {"zh-hans": "旧值", "en": "Old"},
    "changelog_new": {"zh-hans": "新值", "en": "New"},
    "kind_unit": {"zh-hans": "兵种", "en": "Unit"},
    "kind_ability": {"zh-hans": "技能", "en": "Ability"},
    "kind_status_effect": {"zh-hans": "状态效果", "en": "Status effect"},
    "kind_class": {"zh-hans": "类别", "en": "Class"},
    "kind_setting": {"zh-hans": "全局参数", "en": "Setting"},
    "kind_config": {"zh-hans": "其他配置表", "en": "Other config tables"},
    "kind_level": {"zh-hans": "玩家等级", "en": "Player level"},
    "kind_spawn_table": {"zh-hans": "刷新表", "en": "Spawn table"},
    "kind_building": {"zh-hans": "建筑", "en": "Building"},
    "kind_boss_strike": {"zh-hans": "Boss Strike", "en": "Boss Strike"},
    "kind_encounter": {"zh-hans": "遭遇战", "en": "Encounter"},
    "about_title": {"zh-hans": "关于本站", "en": "About this site"},
    "about_data_title": {"zh-hans": "数据范围", "en": "What is covered"},
    "about_data_text": {
        "zh-hans": "兵种各阶属性与技能、状态效果、单位类别的受击倍率、遭遇战编成与固定奖励、刷新表、任务目标与奖励、玩家等级，以及战斗的全局参数。页面上的图标同样取自游戏客户端。",
        "en": "Unit stats and abilities by rank, status effects, damage modifiers by unit class, encounter compositions and fixed rewards, spawn tables, mission objectives and rewards, player levels, and global battle settings. The icons on these pages are taken from the game client as well.",
    },
    "about_method_title": {"zh-hans": "生成方式", "en": "How it is made"},
    "about_method_text": {
        "zh-hans": "提取器只读地读取本机安装的游戏客户端文件，按游戏版本归档为数据快照；网站由快照确定性生成，同一份快照总是得到相同的页面。游戏更新后重新提取并构建，版本对比页会列出所有数值变化。",
        "en": "An extractor reads the locally installed game client (read-only) and archives a data snapshot per game version. The site is generated deterministically from a snapshot, so the same snapshot always yields the same pages. After a game update, extract and build again and the version diff page lists every numeric change.",
    },
    "about_limits_title": {"zh-hans": "已知边界", "en": "Known limits"},
    "about_limits_text": {
        "zh-hans": "配置文件里没有的内容不会出现在这里：伤害公式的运算顺序、服务端结算的掉落概率、单位的长篇描述文本都不在客户端配置中。少数枚举成员在游戏内没有显示名，本站用自己的标签标注并在页面上说明。带“配置值”字样的字段含义无法仅从数据确定，只呈现原始数值。",
        "en": "Anything absent from the config files is absent here: the order of operations in the damage formula, drop probabilities settled by the server, and long unit descriptions are not in the client configs. A few enum members have no display name in the game; the site labels them itself and says so on the page. Fields marked as config values cannot be interpreted from the data alone and are shown raw.",
    },
    "about_unofficial_title": {"zh-hans": "非官方", "en": "Unofficial"},
    "about_unofficial_text": {
        "zh-hans": "本站与 Madrona Games 无关，未获其认可。游戏数据与图标美术的权利归其各自所有者。",
        "en": "This site is not affiliated with or endorsed by Madrona Games. Rights in the game data and icon art belong to their respective owners.",
    },
    "footer_disclaimer": {
        "zh-hans": "非官方资料库，与 Madrona Games 无关。Battle Nations 为其各自所有者的商标。",
        "en": "Unofficial reference, not affiliated with Madrona Games. Battle Nations is a trademark of its respective owner.",
    },
    "footer_build": {"zh-hans": "游戏版本", "en": "Game version"},
    "home_units": {"zh-hans": "兵种", "en": "Units"},
    "home_source_title": {"zh-hans": "数据来源", "en": "Data source"},
    "home_units_text": {
        "zh-hans": "{names} 个名称、{units} 个版本：各军阶属性、武器与技能的攻击卡、训练与治疗费用；技能总表 {abilities} 条，晋升总表 {promotions} 条",
        "en": "{names} names, {units} versions: stats by rank, an attack card per ability, training and healing costs; tables of all {abilities} abilities and {promotions} rank-ups",
    },
    "home_encounters_text": {
        "zh-hans": "{groups} 种遭遇的敌方编成与波次、{tables} 张刷新表、{strikes} 期 Boss Strike 的积分档与奖励",
        "en": "Enemy compositions and waves of {groups} encounters, {tables} spawn tables, the tiers and rewards of {strikes} Boss Strike events",
    },
    "home_missions_levels": {"zh-hans": "任务与等级", "en": "Missions & levels"},
    "home_missions_levels_text": {
        "zh-hans": "{missions} 个任务的目标与奖励；玩家 1–{levels} 级的经验、人口与遭遇数上限、解锁",
        "en": "Objectives and rewards of {missions} missions; XP, population and encounter caps and unlocks for player levels 1-{levels}",
    },
    "home_combat_data": {"zh-hans": "战斗数据", "en": "Combat data"},
    "home_combat_data_text": {
        "zh-hans": "{statuses} 个状态效果及其施加者与免疫者；伤害类型与类别受击倍率；战区、部署格数与战斗参数",
        "en": "{statuses} status effects with who applies and who resists them; damage types and the class multiplier table; zones, deployment slots and battle settings",
    },
    "home_changelog_text": {"zh-hans": "两份快照之间的全部差异", "en": "Every difference between two snapshots"},
    "home_buildings": {"zh-hans": "建筑", "en": "Buildings"},
    "home_buildings_text": {"zh-hans": "造价、升级、收税、生产任务与训练的单位", "en": "Costs, upgrades, taxes, production jobs and the units trained there"},
    "bs_tiers_title": {"zh-hans": "各档奖励", "en": "Tiers"},
    "col_tier": {"zh-hans": "档位", "en": "Tier"},
    "bs_required_points": {"zh-hans": "所需完成积分", "en": "Required completion points"},
    "bs_progress_cost": {"zh-hans": "进度点数（tier_progress_cost）", "en": "Progress points (tier_progress_cost)"},
    "bs_awarded_points": {"zh-hans": "awarded_points", "en": "awarded_points"},
    "bs_top_prize": {"zh-hans": "最高档奖励说明", "en": "Top prize"},
    "bs_guild_weights_title": {"zh-hans": "按公会规模的积分权重（guild_weights）", "en": "Point weights by guild size (guild_weights)"},
    "bs_note": {
        "zh-hans": "来自 boss_strike_config 的 tier_info；奖励为该档发放的内容。游戏当前配置里有 {n} 期活动，更早的活动不在这份配置里。",
        "en": "From boss_strike_config's tier_info; a tier's rewards are what it grants. The game's current config holds {n} events; earlier ones are not in it.",
    },
    "col_category": {"zh-hans": "分类", "en": "Category"},
    "col_level": {"zh-hans": "等级", "en": "Level"},
    "building_cost": {"zh-hans": "建造费用", "en": "Build cost"},
    "building_facts_title": {"zh-hans": "基本信息", "en": "Facts"},
    "building_units_count": {"zh-hans": "训练的单位", "en": "Units trained"},
    "building_jobs_count": {"zh-hans": "生产任务", "en": "Production jobs"},
    "building_size": {"zh-hans": "占地", "en": "Footprint"},
    "building_build_time": {"zh-hans": "建造时间", "en": "Build time"},
    "building_upgrades_title": {"zh-hans": "升级", "en": "Upgrades"},
    "building_upgrade_cost": {"zh-hans": "升级费用", "en": "Upgrade cost"},
    "building_upgrade_time": {"zh-hans": "升级时间", "en": "Upgrade time"},
    "building_taxes_title": {"zh-hans": "收税", "en": "Taxes"},
    "building_tax_interval": {"zh-hans": "收税间隔", "en": "Tax interval"},
    "building_tax_rewards": {"zh-hans": "每次收益", "en": "Each payment"},
    "building_sell": {"zh-hans": "出售所得", "en": "Sell value"},
    "building_workers": {"zh-hans": "工人", "en": "Workers"},
    "building_requirements": {"zh-hans": "解锁条件", "en": "Requirements"},
    "building_jobs_title": {"zh-hans": "生产任务", "en": "Production jobs"},
    "col_job_time": {"zh-hans": "耗时", "en": "Time"},
    "building_units_title": {"zh-hans": "训练的单位", "en": "Units trained here"},
    "building_trained_in": {"zh-hans": "训练于", "en": "Trained at"},
    "building_note": {
        "zh-hans": "来自 compositions、job_info 与 structure_menu 配置。含义无法仅从数据确定的字段以原字段名显示。",
        "en": "From the compositions, job_info and structure_menu configs. Fields whose meaning cannot be determined from the data alone are shown under their field names.",
    },
    "prereq_population": {"zh-hans": "需要 {n} 点人口上限余额", "en": "Needs {n} spare population limit"},
    "prereq_structures": {"zh-hans": "需拥有其一：{names}", "en": "Needs one of: {names}"},
    "home_source_text": {
        "zh-hans": "全部内容由本机安装的游戏客户端文件提取：配置表、本地化文本、代码中的枚举与游戏自带的图标。不含任何来自 wiki 或其他网站的资料。",
        "en": "Everything is extracted from the locally installed game client: config tables, localized text, code enums and the game's own icons. No wiki or other website is used as a source.",
    },
    "kind_units": {"zh-hans": "兵种", "en": "unit"},
    "kind_abilities": {"zh-hans": "技能", "en": "ability"},
    "kind_status": {"zh-hans": "状态效果", "en": "status effect"},
    "kind_encounters": {"zh-hans": "遭遇战", "en": "encounter"},
    "kind_encounter": {"zh-hans": "遭遇", "en": "encounter"},  # one of them, as a search result names its kind
    "kind_spawn_tables": {"zh-hans": "刷新表", "en": "spawn table"},
    "kind_missions": {"zh-hans": "任务", "en": "mission"},
}

# Display names of UnitTag enum members where the game ships no string for the tag.
TAG_LABELS: Dict[str, Dict[str, str]] = {
    "None": {"zh-hans": "无", "en": "None"},
    "SeaDefense": {"zh-hans": "海上防御", "en": "Sea defense"},
    "Legend": {"zh-hans": "传奇", "en": "Legend"},
    "Artillery": {"zh-hans": "火炮", "en": "Artillery"},
    "Bigfoot": {"zh-hans": "大脚野人", "en": "Bigfoot"},
    "Vrb": {"zh-hans": "VRB", "en": "VRB"},
    "Soldier": {"zh-hans": "士兵", "en": "Soldier"},
    "MechArtillery": {"zh-hans": "机械火炮", "en": "Mech artillery"},
    "Sub": {"zh-hans": "潜艇", "en": "Sub"},
    "Lta": {"zh-hans": "LTA", "en": "LTA"},
    "Ani": {"zh-hans": "动物", "en": "Animal"},
    "Vehicle": {"zh-hans": "车辆", "en": "Vehicle"},
    "Hunter": {"zh-hans": "猎手", "en": "Hunter"},
    "Submersible": {"zh-hans": "潜航", "en": "Submersible"},
    "Ancient": {"zh-hans": "远古", "en": "Ancient"},
    "Sea": {"zh-hans": "海上", "en": "Sea"},
    "Srb": {"zh-hans": "SRB", "en": "SRB"},
    "Battleship": {"zh-hans": "战列舰", "en": "Battleship"},
    "Defense": {"zh-hans": "防御物", "en": "Defense"},
    "Sol": {"zh-hans": "SOL", "en": "SOL"},
    "Tank": {"zh-hans": "坦克", "en": "Tank"},
    "Sealife": {"zh-hans": "海洋生物", "en": "Sea life"},
    "Grouper": {"zh-hans": "石斑鱼", "en": "Grouper"},
    "Helicopter": {"zh-hans": "直升机", "en": "Helicopter"},
    "Ground": {"zh-hans": "地面", "en": "Ground"},
    "FlyingCritter": {"zh-hans": "飞行生物", "en": "Flying critter"},
    "Metal": {"zh-hans": "金属", "en": "Metal"},
    "Ignorable": {"zh-hans": "可忽略", "en": "Ignorable"},
    "Crossover2": {"zh-hans": "联动 2", "en": "Crossover 2"},
    "Ship": {"zh-hans": "舰船", "en": "Ship"},
    "I17Ancient": {"zh-hans": "I17 远古", "en": "I17 Ancient"},
    "Wimp": {"zh-hans": "Wimp", "en": "Wimp"},
    "Fast": {"zh-hans": "快速", "en": "Fast"},
    "Zombie": {"zh-hans": "僵尸", "en": "Zombie"},
    "Spiderwasp": {"zh-hans": "蜘蛛蜂", "en": "Spiderwasp"},
    "Inf": {"zh-hans": "感染者", "en": "Infected"},
    "Fighter": {"zh-hans": "战斗机", "en": "Fighter"},
    "Destroyer": {"zh-hans": "驱逐舰", "en": "Destroyer"},
    "Critter": {"zh-hans": "动物", "en": "Critter"},
    "Air": {"zh-hans": "空中", "en": "Air"},
    "Unicorn": {"zh-hans": "独角兽", "en": "Unicorn"},
    "Civilian": {"zh-hans": "平民", "en": "Civilian"},
    "ZombieCandidate": {"zh-hans": "僵尸候选", "en": "Zombie candidate"},
    "Airc": {"zh-hans": "飞行器", "en": "Aircraft"},
    "Veh": {"zh-hans": "载具", "en": "Vehicle"},
    "MissileStrike": {"zh-hans": "导弹打击", "en": "Missile strike"},
    "Sniper": {"zh-hans": "狙击", "en": "Sniper"},
    "Gunboat": {"zh-hans": "炮艇", "en": "Gunboat"},
    "Crossover": {"zh-hans": "联动", "en": "Crossover"},
    "Hospital": {"zh-hans": "医院", "en": "Hospital"},
    "Personnel": {"zh-hans": "人员", "en": "Personnel"},
    "Unit": {"zh-hans": "单位", "en": "Unit"},
    "Aircraft": {"zh-hans": "飞机", "en": "Aircraft"},
    "Drone": {"zh-hans": "无人机", "en": "Drone"},
    "Bomber": {"zh-hans": "轰炸机", "en": "Bomber"},
    "Structure": {"zh-hans": "建筑", "en": "Structure"},
    "SeaStructure": {"zh-hans": "海上建筑", "en": "Sea structure"},
    "NonCom": {"zh-hans": "非战斗", "en": "Non-combat"},
    "Wall": {"zh-hans": "墙", "en": "Wall"},
    "SeaWall": {"zh-hans": "海墙", "en": "Sea wall"},
    "Armored": {"zh-hans": "装甲", "en": "Armored"},
    "Biological": {"zh-hans": "生物", "en": "Biological"},
    "Elite": {"zh-hans": "精英", "en": "Elite"},
    "Immobile": {"zh-hans": "不可移动", "en": "Immobile"},
    "Mechanical": {"zh-hans": "机械", "en": "Mechanical"},
    "Raider": {"zh-hans": "掠夺者", "en": "Raider"},
    "Slow": {"zh-hans": "缓慢", "en": "Slow"},
    "Stealth": {"zh-hans": "隐身", "en": "Stealth"},
    "UsesCover": {"zh-hans": "利用掩体", "en": "Uses cover"},
    "Mauler": {"zh-hans": "重锤", "en": "Mauler"},
}

# Enum members without a game string get a site label in the same style.
DAMAGE_TYPE_LABELS: Dict[str, Dict[str, str]] = {
    "None": {"zh-hans": "无", "en": "None"},
    "Melee": {"zh-hans": "近战", "en": "Melee"},
    "Projectile": {"zh-hans": "抛射", "en": "Projectile"},
    "Shell": {"zh-hans": "炮弹", "en": "Shell"},
}
RESOURCE_KEYS = {"BpPoints": "bp_points", "PvpEnergy": "pvp_energy_name"}
# Config resource keys whose display string lives under a different localization key.
RESOURCE_ALIASES = {"sp": "skillpoints"}

ABILITY_FIELDS: List = [
    # (config key, label key, format)
    ("damage_type", "col_damage_type", "damage"),
    ("attack", "col_attack", "int"),
    ("damage", "col_value", "int"),
    ("armor_piercing_percent", "abil_ap", "frac_pct"),
    ("critical_hit_percent", "abil_crit", "pct"),
    ("shots_per_attack", "abil_shots", "int"),
    ("attacks_per_use", "abil_attacks", "int"),
    ("attack_direction", "abil_direction", "direction"),
    ("min_range", "abil_min_range", "int"),
    ("max_range", "col_range", "int"),
    ("max_range_mod_atk", "abil_range_mod", "int"),
    ("line_of_fire", "abil_lof", "int"),
    ("charge_time", "abil_charge", "int"),
    ("ability_cooldown", "col_cooldown", "int"),
    ("global_cooldown", "abil_gcd", "int"),
    ("ammo_required", "abil_ammo", "int"),
    ("secondary_damage_percent", "abil_secondary", "pct"),
    ("min_hp_percent", "abil_min_hp", "pct"),
    ("capture", "abil_capture", "bool"),
]
UI.update({
    "abil_ap": {"zh-hans": "穿甲", "en": "Armor piercing"},
    "abil_crit": {"zh-hans": "暴击率", "en": "Crit chance"},
    "abil_shots": {"zh-hans": "每次攻击弹数", "en": "Shots per attack"},
    "abil_attacks": {"zh-hans": "每次使用攻击次数", "en": "Attacks per use"},
    "abil_direction": {"zh-hans": "攻击方向", "en": "Attack direction"},
    "abil_min_range": {"zh-hans": "最小射程", "en": "Min range"},
    "abil_range_mod": {"zh-hans": "射程修正", "en": "Range modifier"},
    "abil_lof": {"zh-hans": "射线类型（配置值）", "en": "Line of fire (config value)"},
    "abil_charge": {"zh-hans": "蓄力回合", "en": "Charge time"},
    "abil_gcd": {"zh-hans": "全局冷却", "en": "Global cooldown"},
    "abil_ammo": {"zh-hans": "每次消耗弹药", "en": "Ammo used"},
    "abil_secondary": {"zh-hans": "次要伤害比例", "en": "Secondary damage"},
    "abil_min_hp": {"zh-hans": "目标生命下限", "en": "Min target HP"},
    "abil_capture": {"zh-hans": "可抓捕", "en": "Capture"},
    # the attack card: the numbers a player reads first, then range and area pictures
    "abil_hits": {"zh-hans": "伤害段数", "en": "Hits per use"},
    "abil_hits_detail": {"zh-hans": "每轮 {shots} 发 × {attacks} 轮", "en": "{shots} shots × {attacks} attacks"},
    "abil_turns": {"zh-hans": "{n} 回合", "en": "{n} turns"},
    "abil_notes_summary": {"zh-hans": "站在其他排时的射程，以及射击方法的依据", "en": "Range from the other rows, and where the line of fire names come from"},
    "ability_orphan": {"zh-hans": "没有任何单位使用这个技能", "en": "No unit uses this ability"},
    "moved_to": {"zh-hans": "这个技能的内容已并入单位页：", "en": "This ability is now shown on its unit's page:"},
    "unit_pvp_abilities": {"zh-hans": "仅 PvP 使用的技能", "en": "Abilities used in PvP only"},
    "ability_index_note": {
        "zh-hans": "技能和单位绑定在一起，内容在各单位页的“武器与技能”里；这里是一张便于按伤害类型、范围筛选的总表。",
        "en": "Abilities live on the pages of the units that have them; this table exists to filter them by damage type and area.",
    },
    "col_hits": {"zh-hans": "段数", "en": "Hits"},
    "col_area": {"zh-hans": "范围", "en": "Area"},
    "pattern_back": {"zh-hans": "后向", "en": "Back-facing"},
    "pattern_fixed": {"zh-hans": "固定区域", "en": "Fixed area"},
    "pattern_multi": {"zh-hans": "多目标", "en": "Multi-target"},
    "pattern_random": {"zh-hans": "随机落点", "en": "Random drop"},
    "pattern_splash": {"zh-hans": "溅射", "en": "Splash"},
    "range_title": {"zh-hans": "能打到哪几行", "en": "Rows it reaches"},
    "range_any": {
        "zh-hans": "射程覆盖全部行距：站在任何一排都能打到敌方的任何一行。",
        "en": "The range spans every distance: from any row it reaches every enemy row.",
    },
    "range_note": {
        "zh-hans": "射程按行计，从攻击者所在的行数起，紧邻的一行算 1。战场每方 {rows} 行（battle_config.layouts），所以站得越靠后，能打到的敌方行数越少。格内数字是两行的间距。",
        "en": "Range counts rows from the attacker's own row, the next row being 1. Each side deploys on {rows} rows (battle_config.layouts), so the further back the attacker stands, the fewer enemy rows it reaches. The number in a cell is the distance between the rows.",
    },
    "range_attacker_row": {"zh-hans": "攻击者所在", "en": "Attacker's row"},
    "range_enemy_row": {"zh-hans": "敌方目标行", "en": "Enemy row"},
    "row_front": {"zh-hans": "前排", "en": "Front"},
    "row_mid": {"zh-hans": "中排", "en": "Middle"},
    "row_back": {"zh-hans": "后排", "en": "Back"},
    "range_too_close": {"zh-hans": "太近", "en": "too close"},
    "range_matrix_intro": {
        "zh-hans": "上面的图按单位站在己方前排绘制。站在中排或后排时能打到的敌方行如下（格内数字是两行的间距）：",
        "en": "The picture above is drawn with the unit in its own front row. From the middle or back row it reaches these enemy rows (the number in a cell is the distance between the rows):",
    },
    "range_distance_note": {
        "zh-hans": "技能配置里和距离有关的只有最小射程和最大射程，它们决定能打到哪几行；每格的伤害由该格的伤害百分比给出，配置里没有按距离修正伤害或命中的字段。",
        "en": "Of distance, the ability configs hold only the minimum and maximum range, which decide the rows that can be reached; a cell's damage is its damage percent, and no field changes damage or accuracy with distance.",
    },
    "lof_note": {
        "zh-hans": "武器射击方法在配置里是 0–3 的编码，没有附带名称表。上面的名称取自游戏自己的文本（触碰打击、直瞄射击、精准射击、间瞄射击）；编码与名称的对应是本站根据各编码下技能的特征推断的：0 基本是近战类，1 是枪炮类，2 是瞄准射击类，3 是炮弹、投掷与鱼雷类，最小射程大于 1 的技能也几乎都在 3 之下。",
        "en": "Line of fire is a 0-3 code in the configs with no name table attached. The names above are the game's own strings (Contact, Direct, Precise, Indirect); pairing them with the codes is this site's inference from the abilities under each code: 0 is mostly melee, 1 guns, 2 aimed shots, 3 shells, throws and torpedoes -- and nearly all abilities with a minimum range above 1 sit under 3.",
    },
    "area_title": {"zh-hans": "攻击范围", "en": "Area"},
    # the battlefield picture carries its own meaning; the key under it names only what colour alone cannot
    "field_enemy_row": {"zh-hans": "敌方{row}", "en": "Enemy {row}"},
    "field_own_row": {"zh-hans": "己方{row}", "en": "Own {row}"},
    "key_range": {"zh-hans": "能打到", "en": "can reach"},
    "key_near": {"zh-hans": "太近，打不到", "en": "too close"},
    "key_hit": {"zh-hans": "受到伤害", "en": "damaged"},
    "key_target": {"zh-hans": "落点", "en": "landing cell"},
    "key_weight": {"zh-hans": "数字是落点权重", "en": "number = landing weight"},
    "key_uniform": {"zh-hans": "每格 {pct}", "en": "{pct} in every cell"},
    "key_clipped": {"zh-hans": "另有 {n} 格落在敌方场地之外", "en": "{n} more cells outside the enemy's field"},
    # what the number in a cell of the interactive field means (the server-drawn picture prints no damage)
    "key_numbers_dmg": {"zh-hans": "受到伤害，数字是基础伤害", "en": "damaged; the number is the base damage"},
    "key_numbers_dmg_pct": {"zh-hans": "受到伤害，数字是基础伤害，小字是伤害比例", "en": "damaged; the number is the base damage, the small figure its share"},
    "key_numbers_pct": {"zh-hans": "受到伤害，数字是伤害比例", "en": "damaged; the number is the damage share"},
    "key_unreachable": {"zh-hans": "站在前排打不到任何一行（最小射程 {min}）", "en": "reaches no row from the front row (minimum range {min})"},
    "abil_raw_summary": {"zh-hans": "每格的原始数据", "en": "Raw data per tile"},
    "abil_tiles_title": {
        "zh-hans": "配置里每个格子的原始字段，图上只标出了其中一部分：",
        "en": "The raw config fields of every tile; the picture marks only some of them:",
    },
})

STAT_LABEL_KEYS = {  # stat field -> game localization key with the game's own stat name
    "accuracy": "accuracy", "dodge": "dodge", "bravery": "bravery", "critical": "critical", "defense": "defense",
    "power": "power", "armor_hp": "armor",
}
RANK_STAT_ORDER = ["hp", "armor_hp", "accuracy", "dodge", "bravery", "critical", "defense", "power", "pv", "ability_slots"]

WEAPON_FIELDS = [
    ("ammo", "stat_ammo"), ("base_atk", "stat_base_atk"), ("base_damage_min", "stat_dmg_min"),
    ("base_damage_max", "stat_dmg_max"), ("base_crit_percent", "stat_base_crit"), ("range_bonus", "stat_range_bonus"),
    ("reload_time", "stat_reload"),
]
UI.update({
    "stat_ammo": {"zh-hans": "弹匣", "en": "Ammo"},
    "stat_base_atk": {"zh-hans": "基础攻击", "en": "Base attack"},
    "stat_dmg_min": {"zh-hans": "最小伤害", "en": "Min damage"},
    "stat_dmg_max": {"zh-hans": "最大伤害", "en": "Max damage"},
    "stat_base_crit": {"zh-hans": "基础暴击率", "en": "Base crit"},
    "stat_range_bonus": {"zh-hans": "射程加成", "en": "Range bonus"},
    "stat_reload": {"zh-hans": "装填回合", "en": "Reload time"},
})


def ui(lang: str, key: str, **kwargs: Any) -> str:
    text = UI.get(key, {}).get(lang) or key
    return text.format(**kwargs) if kwargs else text


class Formatter:
    """Resolves names through the model and formats raw config values for display."""

    def __init__(self, model: Model, lang: str):
        self.m = model
        self.lang = lang
        self.site: Optional[Callable[[str, int], Optional[str]]] = None  # set by the site builder: entity -> page path

    def l(self, key: str, **kwargs: Any) -> str:
        return ui(self.lang, key, **kwargs)

    def t(self, key: Optional[str]) -> str:
        """Localized text of a key; a key the game does not localize is shown as a readable identifier."""
        text = self.m.text(key, self.lang, fallback="")
        if text:
            return text
        return (key or "").removesuffix("_name").removesuffix("_title").replace("_", " ")

    def unit(self, uid: int) -> str:
        return self.t(self.m.units[uid].name_key) if uid in self.m.units else f"#{uid}"

    def ability(self, aid: int) -> str:
        return self.t(self.m.abilities[aid].name_key) if aid in self.m.abilities else f"#{aid}"

    def status(self, sid: int) -> str:
        effect = self.m.status_effects.get(int(sid))
        if effect is None:
            return f"#{sid}"
        family = self.m.families.get(effect.config.get("family"))
        return self.t(family["display_name"]) if family else f"#{sid}"

    def mission_title(self, mid: int) -> str:
        """Mission title; a few missions ship without one and are named by id."""
        mission = self.m.missions.get(mid)
        return (self.t(mission.title_key) if mission else "") or f"{self.l('nav_missions')} #{mid}"

    def class_name(self, cid: int) -> str:
        cls = self.m.classes.get(cid)
        if cls:
            text = self.m.text(cls["display_name"], self.lang, fallback="")
            if text:
                return text
        return self.m.by_name(self.m.classes_enum, cid) or f"#{cid}"

    def damage_type(self, did: int) -> str:
        member = self.m.by_name(self.m.damage_types, did) or str(did)
        key = self.m.damage_type_name_key(member)
        text = self.m.text(key, self.lang, fallback="") if key else ""
        return text or DAMAGE_TYPE_LABELS.get(member, {}).get(self.lang, member)

    def damage_type_has_game_name(self, did: int) -> bool:
        member = self.m.by_name(self.m.damage_types, did) or ""
        key = self.m.damage_type_name_key(member)
        return bool(key) and key in self.m.strings[self.lang]

    def tag(self, tid: int) -> str:
        member = self.m.by_name(self.m.tags, tid) or str(tid)
        meta = self.m.settings.get("unit_tag_metadata", {}).get(str(tid)) or {}
        return self.m.text(meta.get("unit_tag_string_id"), self.lang, fallback="") or \
            TAG_LABELS.get(member, {}).get(self.lang, member)

    def side(self, sid: int) -> str:
        member = self.m.by_name(self.m.sides, sid) or str(sid)
        return self.l(f"side_{member}") if f"side_{member}" in UI else member

    def def_style(self, style: Optional[int]) -> str:
        if style is None or style == 0:
            return self.l("def_style_None")
        member = self.m.by_name(self.m.def_styles, style) or str(style)
        return self.l(f"def_style_{member}") if f"def_style_{member}" in UI else member

    def weapon_type(self, tid: int) -> str:
        member = self.m.by_name(self.m.weapon_types, tid) or str(tid)
        return self.l(f"weapon_type_{member}") if f"weapon_type_{member}" in UI else member

    def status_type(self, tid: int) -> str:
        member = self.m.by_name(self.m.status_types, tid) or str(tid)
        return self.l(f"status_type_{member}") if f"status_type_{member}" in UI else member

    def building(self, ident: int) -> str:
        """A building's name; its id when the game gives it none."""
        menu = self.m.buildings[ident].menu if ident in self.m.buildings else {}
        return self.t(menu.get("name")) if menu.get("name") else f"#{ident}"

    def job(self, ident: int) -> str:
        job = self.m.jobs.get(ident)
        return self.t(job.name_key) if job and job.name_key else f"#{ident}"

    def resource(self, key: str) -> str:
        key = RESOURCE_ALIASES.get(key, key)
        return self.m.text(key, self.lang, fallback="") or key.replace("_", " ")

    def resource_of_enum(self, member: str) -> str:
        return self.resource(RESOURCE_KEYS.get(member, member.lower()))

    def stat_label(self, field: str) -> str:
        game_key = STAT_LABEL_KEYS.get(field)
        if game_key:
            text = self.m.text(game_key, self.lang, fallback="")
            if text and "{" not in text:
                return text
        return self.l(f"stat_{field}")

    def direction(self, value: Any) -> str:
        member = self.m.by_name(self.m.attack_directions, value) if isinstance(value, int) else None
        return self.l(f"dir_{member}") if member else str(value)

    def seconds(self, value: Any) -> str:
        if value is None:
            return self.l("not_applicable")
        if not isinstance(value, (int, float)):
            return str(value)
        seconds = int(value)
        days, rest = divmod(seconds, 86400)
        hours, rest = divmod(rest, 3600)
        minutes, rest = divmod(rest, 60)
        parts = []
        if days:
            parts.append(f"{days}d")
        if hours:
            parts.append(f"{hours}h")
        if minutes:
            parts.append(f"{minutes}m")
        if rest or not parts:
            parts.append(f"{rest}s")
        return " ".join(parts)

    @staticmethod
    def frac_pct(value: Any) -> str:
        return f"{value * 100:g}%"

    @staticmethod
    def pct(value: Any) -> str:
        return f"{value:g}%"

    def ability_value(self, kind: str, value: Any) -> str:
        if kind == "damage":
            return self.damage_type(value)
        if kind == "direction":
            return self.direction(value)
        if kind == "frac_pct":
            return self.frac_pct(value)
        if kind == "pct":
            return self.pct(value)
        if kind == "bool":
            return self.l("yes") if value else self.l("no")
        return f"{value:g}" if isinstance(value, float) else str(value)

    def rewards(self, resources: Dict[str, Any]) -> List[str]:
        return [f"{self.resource(k)} × {v}" for k, v in sorted(resources.items())]

    # -- prerequisites ------------------------------------------------------------------------
    # Config types whose meaning the site reads from their own names and field names: the mission lists are told
    # apart by their type names (complete all / complete any / active / inactive / not started), and what an
    # objective asks of a job, a building or a unit by the type's verb. A number named only `count`, where the
    # headline does not say whether it counts times or things, is kept beside the name as the config writes it.
    # A type it does not read is shown raw, under its type name.
    MISSION_LISTS = {
        "complete_all_missions_prereq_config": "prereq_missions_all",
        "complete_any_mission_prereq_config": "prereq_missions_any",
        "active_missions_prereq_config": "prereq_missions_active",
        "inactive_missions_prereq_config": "prereq_missions_inactive",
        "not_started_missions_prereq_config": "prereq_missions_not_started",
    }
    MISSION_STATUS = (("complete_mission_ids", "prereq_missions_completed"),
                      ("incomplete_mission_ids", "prereq_missions_uncompleted"), ("active_mission_ids", "prereq_missions_active"))
    LISTED_AT_MOST = 12  # names shown before "n more"
    # what an objective asks of one building, by the type's own verb
    STRUCTURE_ACTIONS = {
        "create_structure_prereq_config": "prereq_create_structure",
        "complete_structure_prereq_config": "prereq_complete_structure",
        "collect_taxes_prereq_config": "prereq_collect_taxes",
        "building_assisted_prereq_config": "prereq_building_assisted",
    }
    # the same verbs when the config names no building: whatever is meant by "any"
    ANY_STRUCTURE = {
        "collect_taxes_prereq_config": "prereq_collect_taxes_any",
        "building_assisted_prereq_config": "prereq_building_assisted_any",
    }

    def link(self, kind: str, ident: int) -> Optional[str]:
        """Address of the page the site has for an entity (url prefix and language included); None when it has none."""
        return self.site(kind, ident) if self.site else None

    def join(self, names: List[str]) -> str:
        return ("、" if self.lang == "zh-hans" else ", ").join(names)

    @staticmethod
    def prereq_raw(config: Dict[str, Any]) -> str:
        """The config on one line under its type name: what a page keeps next to its description."""
        return f"{config.get('_t', '')} " + ", ".join(f"{k}={v}" for k, v in config.items() if k != "_t")

    def _items(self, kind: str, ids: List[Any], name) -> Tuple[List[Dict[str, Any]], int]:
        """({name, href} of the first ids listed, how many more there are)."""
        items = [{"name": name(int(ident)), "href": self.link(kind, int(ident))} for ident in ids[:self.LISTED_AT_MOST]]
        return items, max(0, len(ids) - self.LISTED_AT_MOST)

    def _missions(self, ids: List[Any]) -> Tuple[List[Dict[str, Any]], int]:
        return self._items("mission", ids, self.mission_title)

    def _encounters(self, ids: List[Any]) -> Tuple[List[Dict[str, Any]], int]:
        # variants of one encounter share its name, so each is told apart by its id
        return self._items("encounter", ids, lambda i: f"{self.t(self.m.encounters[i]['name'])} #{i}" if i in self.m.encounters else f"#{i}")

    def _buildings(self, ids: List[Any]) -> Tuple[List[Dict[str, Any]], int]:
        # a composition the site has no building page for (an NPC's, a prop) stays as its number
        return self._items("building", [int(i) for i in ids if i is not None], self.building)

    def _solo(self, text: str) -> Dict[str, Any]:
        """The view of a requirement that names nothing: a sentence of its own."""
        return {"text": text, "groups": [], "more": 0, "known": True, "tail": ""}

    def _counted(self, one: str, many: str, count: Any) -> str:
        """The headline for owning something: one wording for a single, another for `count` of them."""
        return self.l(many, n=count) if count is not None and count != 1 else self.l(one)

    def _kept(self, config: Dict[str, Any], *fields: str) -> str:
        """The fields the headline does not carry, as the config writes them: "(count=3)". A 1 is the plain case."""
        kept = [f"{field}={config[field]}" for field in fields if config.get(field) is not None and config[field] != 1]
        return (("（" if self.lang == "zh-hans" else " (") + ", ".join(kept) + ("）" if self.lang == "zh-hans" else ")")) if kept else ""

    def _prereq(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """The view of prereq_view() without "raw": the description, the lists of entities it is made of as
        (headline, items), how many names were left out, the fields kept as the config writes them, and whether
        the type is one the site reads."""
        kind = config.get("_t", "")
        groups: List[Tuple[str, List[Dict[str, Any]]]] = []
        more = 0
        tail = ""  # fields kept as the config writes them, said after the names
        if kind in self.MISSION_LISTS:
            items, more = self._missions(config.get("mission_ids") or [])
            groups = [(self.l(self.MISSION_LISTS[kind]), items)]
        elif kind == "mission_status_prereq_config":
            for field, key in self.MISSION_STATUS:
                if config.get(field):
                    items, left = self._missions(config[field])
                    groups.append((self.l(key), items))
                    more += left
        elif kind == "defeat_encounter_set_prereq_config":
            items, more = self._encounters(config.get("encounter_ids") or [])
            groups = [(self.l("prereq_defeat_set", n=config.get("count", 1)), items)]
        elif kind == "finish_battle_prereq_config" and config.get("encounter_id") is not None:
            items, more = self._encounters([config["encounter_id"]])
            groups = [(self.l("prereq_finish_battle", n=config.get("count", 1)), items)]
        elif kind == "have_any_of_these_structures_prereq_config":
            items, more = self._buildings(config.get("composition_ids") or [])
            groups = [(self._counted("prereq_structures", "prereq_structures_n", config.get("count")), items)] if items else []
        elif kind == "has_composition_prereq_config":
            items, _ = self._buildings([config.get("composition_id")])
            groups = [(self._counted("prereq_structure", "prereq_structure_n", config.get("count")), items)] if items else []
        elif kind == "building_level_prereq_config":
            items, more = self._buildings(config.get("composition_ids") or [])
            groups = [(self.l("prereq_building_level", n=config.get("level")), items)] if items else []
        elif kind == "unit_level_prereq_config":
            items, _ = self._items("unit", [config.get("unit_type")], self.unit)
            groups = [(self.l("prereq_unit_rank", n=config.get("level")), items)]
        # mission objectives: what is to be done with a job, a unit in training or a building, in the type's own words
        elif kind == "collect_job_prereq_config":
            if config.get("job_id") is None:  # no job named: whatever is produced
                return self._solo(self.l("prereq_collect_job_any") + self._kept(config, "count"))
            groups = [(self.l("prereq_collect_job"), self._items("job", [config["job_id"]], self.job)[0])]
            tail = self._kept(config, "count")
        elif kind == "collect_project_prereq_config" and config.get("project_id") is not None:
            # a "project" is a unit in training: a building's project_list_config lists the ids of the units it trains
            groups = [(self.l("prereq_collect_project"), self._items("unit", [config["project_id"]], self.unit)[0])]
            tail = self._kept(config, "count")
        elif kind in self.STRUCTURE_ACTIONS:
            if config.get("composition_id") is None and kind in self.ANY_STRUCTURE:
                return self._solo(self.l(self.ANY_STRUCTURE[kind]) + self._kept(config, "count"))  # no building named: any
            items, _ = self._buildings([config.get("composition_id")])
            groups = [(self.l(self.STRUCTURE_ACTIONS[kind]), items)] if items else []
            tail = self._kept(config, "count")
        elif kind == "attack_npc_building_prereq_config":
            items, _ = self._buildings([config.get("composition_id")])
            groups = [(self.l("prereq_attack_npc_building", npc=config.get("npc_id")), items)] if items else []
            tail = self._kept(config, "count")
        elif kind == "units_killed_prereq_config" and config.get("unit_id") is not None:
            groups = [(self.l("prereq_units_killed", n=config.get("count")), self._items("unit", [config["unit_id"]], self.unit)[0])]
        view = {"text": "", "groups": groups, "more": more, "known": True, "tail": tail}
        if groups:
            chunks = []
            for index, (headline, items) in enumerate(groups):
                names = [item["name"] for item in items]
                last = index == len(groups) - 1  # how many names were left out, and the kept fields, are said once
                if last and more:
                    names.append(self.l("prereq_more", n=more))
                chunks.append(headline + self.join(names) + (tail if last else ""))
            view["text"] = ("；" if self.lang == "zh-hans" else "; ").join(chunks)
            return view
        if kind == "player_level_prereq_config":
            lo, hi = config.get("min_level"), config.get("max_level")
            if lo is not None and hi is not None:
                view["text"] = self.l("prereq_level_between", lo=lo, hi=hi)
            else:
                view["text"] = self.l("prereq_level_min", n=lo) if lo is not None else self.l("prereq_level_max", n=hi)
            return view
        if kind == "impossible_prereq_config":
            view["text"] = self.l("prereq_impossible")
            return view
        if kind == "enough_population_limit_prereq_config":
            view["text"] = self.l("prereq_population", n=config.get("additional_population"))
            return view
        # requirements that name no page of the site
        if kind == "enter_opponent_land_prereq_config" and config.get("opponent_id") is not None:
            view["text"] = self.l("prereq_enter_opponent_land", n=config["opponent_id"])
            return view
        if kind == "have_land_expansions_prereq_config" and config.get("count") is not None:
            view["text"] = self.l("prereq_land_expansions", n=config["count"])
            return view
        if kind == "min_population_capacity_prereq_config" and config.get("capacity") is not None:
            view["text"] = self.l("prereq_population_capacity", n=config["capacity"])
            return view
        if kind == "active_tag_prereq_config" and config.get("tags"):
            view["text"] = self.l("prereq_active_tags") + self.join(str(tag) for tag in config["tags"])
            return view
        if kind == "turn_in_prereq_config" and config.get("resources"):
            view["text"] = self.l("prereq_turn_in") + self.join(self.rewards(config["resources"]))
            return view
        view.update(text=self.prereq_raw(config), known=False)
        return view

    def prereq_view(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """A prerequisite as a headline and the entities it names.

        {"text": plain description, "groups": [(headline, [{"name", "href"}])], "more": how many names were left
        out, "tail": fields kept as the config writes them, "raw": the config on one line, "known": whether the
        type is one the site reads}. A type it does not read has its raw line as text.
        """
        view = self._prereq(config)
        view["raw"] = self.prereq_raw(config)
        return view

    def prereq(self, config: Dict[str, Any]) -> str:
        """One-line description of a prerequisite config; types the site does not read are shown raw."""
        return self._prereq(config)["text"]

    def prereq_html(self, config: Dict[str, Any]) -> Markup:
        """The prerequisite as a chip whose tooltip is the raw config; the entities it names are links. A type the
        site does not read is the config as it is, in plain text."""
        view = self.prereq_view(config)
        # plain strings throughout: MarkupSafe gives Markup a reflected +, so "str + Markup" and "str += Markup"
        # escape the string on the left (the links, the second time this was written)
        def esc(text: Any) -> str:
            return str(escape(text))

        if not view["known"]:
            return Markup(f'<span class="req raw">{esc(view["text"])}</span>')
        sep, group_sep = ("、", "；") if self.lang == "zh-hans" else (", ", "; ")
        chunks = []
        for index, (headline, items) in enumerate(view["groups"]):
            names = [f'<a href="{esc(item["href"])}">{esc(item["name"])}</a>' if item["href"] else esc(item["name"])
                     for item in items]
            piece = esc(headline) + sep.join(names)
            if index == len(view["groups"]) - 1:  # how many names were left out, and the kept fields, are said once
                piece += (sep + esc(self.l("prereq_more", n=view["more"])) if view["more"] else "") + esc(view["tail"])
            chunks.append(piece)
        html = group_sep.join(chunks) if chunks else esc(view["text"])
        return Markup(f'<span class="chip req" title="{esc(view["raw"])}">{html}</span>')


UI.update({
    "prereq_level_between": {"zh-hans": "玩家等级 {lo}–{hi}", "en": "Player level {lo}–{hi}"},
    "prereq_level_min": {"zh-hans": "玩家等级 ≥ {n}", "en": "Player level ≥ {n}"},
    "prereq_level_max": {"zh-hans": "玩家等级 ≤ {n}", "en": "Player level ≤ {n}"},
    "prereq_unit_rank": {"zh-hans": "以下单位达到 R{n}：", "en": "These units at rank {n}: "},
    "prereq_defeat_set": {"zh-hans": "击败以下遭遇 {n} 次：", "en": "Defeat these encounters {n} times: "},
    "prereq_finish_battle": {"zh-hans": "完成以下遭遇的战斗 {n} 次：", "en": "Finish the battle of this encounter {n} times: "},
    "prereq_impossible": {"zh-hans": "不可达成", "en": "Impossible"},
    "prereq_population": {"zh-hans": "需要 {n} 点人口上限余额", "en": "Needs {n} spare population limit"},
    "prereq_missions_all": {"zh-hans": "完成以下全部任务：", "en": "Complete all of these missions: "},
    "prereq_missions_any": {"zh-hans": "完成以下任一任务：", "en": "Complete any of these missions: "},
    "prereq_missions_active": {"zh-hans": "以下任务在进行中：", "en": "These missions are active: "},
    "prereq_missions_inactive": {"zh-hans": "以下任务不在进行中：", "en": "These missions are not active: "},
    "prereq_missions_not_started": {"zh-hans": "以下任务尚未开始：", "en": "These missions have not been started: "},
    "prereq_missions_completed": {"zh-hans": "已完成：", "en": "completed: "},
    "prereq_missions_uncompleted": {"zh-hans": "未完成：", "en": "not completed: "},
    "prereq_structures": {"zh-hans": "需拥有其一：", "en": "Needs one of: "},
    "prereq_structures_n": {"zh-hans": "需拥有其中任意 {n} 个：", "en": "Needs any {n} of: "},
    "prereq_structure": {"zh-hans": "需拥有：", "en": "Needs: "},
    "prereq_structure_n": {"zh-hans": "需拥有 {n} 个：", "en": "Needs {n} of: "},
    "prereq_building_level": {"zh-hans": "以下建筑达到 {n} 级：", "en": "These buildings at level {n}: "},
    "prereq_create_structure": {"zh-hans": "建造以下建筑：", "en": "Build: "},
    "prereq_complete_structure": {"zh-hans": "完成以下建筑的建造：", "en": "Finish building: "},
    "prereq_collect_taxes": {"zh-hans": "收取以下建筑的税：", "en": "Collect taxes from: "},
    "prereq_building_assisted": {"zh-hans": "协助建造以下建筑：", "en": "Help build: "},
    "prereq_attack_npc_building": {"zh-hans": "攻击 NPC #{npc} 的以下建筑：", "en": "Attack this building of NPC #{npc}: "},
    "prereq_collect_job": {"zh-hans": "收取以下生产的产出：", "en": "Collect the output of: "},
    "prereq_collect_job_any": {"zh-hans": "收取生产的产出", "en": "Collect the output of production"},
    "prereq_collect_taxes_any": {"zh-hans": "收取税", "en": "Collect taxes"},
    "prereq_building_assisted_any": {"zh-hans": "协助建造", "en": "Help with building"},
    "prereq_collect_project": {"zh-hans": "收取以下训练项目的产出：", "en": "Collect what this training project turns out: "},
    "prereq_units_killed": {"zh-hans": "击败以下单位 {n} 个：", "en": "Kill {n} of this unit: "},
    "prereq_enter_opponent_land": {"zh-hans": "进入对手 #{n} 的领地", "en": "Enter the land of opponent #{n}"},
    "prereq_land_expansions": {"zh-hans": "拥有 {n} 块土地扩张", "en": "Own {n} land expansions"},
    "prereq_population_capacity": {"zh-hans": "人口上限达到 {n}", "en": "Population capacity of {n}"},
    "prereq_active_tags": {"zh-hans": "以下标签处于激活状态：", "en": "These tags are active: "},
    "prereq_turn_in": {"zh-hans": "上交以下资源：", "en": "Turn in: "},
    "prereq_note": {
        "zh-hans": "条件的文字是本站按配置里的类型名和字段名转写的，指针停在上面可以看到配置原文；读不出类型的条件按原文显示。",
        "en": "The wording of a requirement is this site's rendering of the type and field names in the configs; rest the pointer on one to see the config as it is. A type the site does not read is shown as it is.",
    },
    "prereq_more": {"zh-hans": "等 {n} 个", "en": "{n} more"},
    "open_in_sandbox": {"zh-hans": "在沙盘查看", "en": "Open in sandbox"},
    "wave_order_note": {
        "zh-hans": "没标波次编号的单位排在最前，这只是本站的排版约定：配置没有给这些单位写 wave_number，它们和其余波次的先后无法从数据判断。",
        "en": "Units listed without a wave number come first, which is only this site's way of laying them out: the configs give these units no wave_number, so whether they turn up before or with the other waves cannot be read from the data.",
    },
    "raw_conditions": {"zh-hans": "原始条件（配置原文）", "en": "Raw conditions (config text)"},
    "job_rewards": {"zh-hans": "产出", "en": "Output"},
    "diff_damage_mods": {"zh-hans": "受到的伤害 · 生命", "en": "Damage taken · HP"},
    "diff_armor_damage_mods": {"zh-hans": "受到的伤害 · 装甲", "en": "Damage taken · Armor"},
    "diff_weapon_n": {"zh-hans": "武器 {n}", "en": "Weapon {n}"},
    "diff_cell_n": {"zh-hans": "第 {n} 格", "en": "cell {n}"},
    "diff_weight": {"zh-hans": "落点权重", "en": "landing weight"},
    "show_raw_fields": {"zh-hans": "显示配置里的字段名", "en": "Show the config field names"},
    "show_readable_fields": {"zh-hans": "显示可读名称", "en": "Show readable names"},
    "menu": {"zh-hans": "导航", "en": "Menu"},
    "search_versions": {"zh-hans": "{n} 个版本", "en": "{n} versions"},
    "search_index_failed": {"zh-hans": "搜索索引没有加载出来。", "en": "The search index did not load."},
    "retry": {"zh-hans": "重试", "en": "Retry"},
})
