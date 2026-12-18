# 文档维护约定

| 文件 | 维护时机 | 记录内容 |
|---|---|---|
| VERSION | 发布版本变动 | 单行三段数字，由服务与打包脚本读取 |
| README.md | 入口、依赖或目录变化 | 项目用途、运行前提、操作和导航 |
| CONTRIBUTING.md、AGENTS.md | 协作流程变化 | 开发与检查流程、Agent 操作边界 |
| docs/AIGC-Studio-开发记录.md | 功能实现或验证范围变化 | 日期、变化、兼容性、测试结果及未测项 |
| CHANGELOG.md | 实际发版 | 版本、日期、主要功能，最新在前 |
| .agents/README.md | 新增、调整或移除 Skill | 清单、适用任务和验证方法 |

使用中文、UTF-8、ISO 日期和仓库相对链接。示例使用虚构素材。截图提交前检查个人信息和作品授权。历史日志保留当时事实，用新条目纠正旧结论。

方案应明确标记“讨论中”或“已决定”，实现并验证后再更新功能清单。机器配置、磁盘盘点、测试耗时和备份清单留在部署环境，仓库文档不依赖外部磁盘链接。

界面截图统一放在 docs/images/，从同级文档使用 images/文件名 引用。技能索引见 [项目 Skill 管理](../.agents/README.md)。

发版时先修改 VERSION，在 CHANGELOG.md 顶部增加形如 `## [1.2.0] - 2026-12-20` 的标题，其下每行以 `- ` 开头。运行 `python scripts/check_version.py --sync-readme` 同步展示版本。创建标签后用 `python scripts/check_version.py --release` 检查 HEAD，标签推送时 CI 自动复核。
