---
name: studio-git
description: 在 Studio 仓库规划或执行 Git 分支、提交、合并、版本号选择、打标签和发布核验时使用。仅询问规范或版本建议时只读检查。
---

# Studio Git 与版本管理

## 确认任务和基线

从仓库根目录读取 [贡献指南](../../../CONTRIBUTING.md)、[发版记录](../../../CHANGELOG.md) 及适用的 AGENTS.md。区分建议、本地提交、合并、推送、标签和 GitHub Release，按已有授权执行对应步骤。仅要求“提交”时默认本地提交，明确要求同步 GitHub 时再推送。

先运行以下只读命令。无提交时用未跟踪清单核对首次提交范围。

~~~sh
git status --short --branch
git diff --stat
git diff --cached --stat
git ls-files --others --exclude-standard
git tag --list 'v*' --sort=-version:refname
git log -1 --oneline
~~~

## 分支和提交

- main 保存稳定代码。沿用适用的任务分支，否则在开始开发时从已核实的基线创建短期分支。若有无关修改，先确认不会携带或覆盖它们。不要为回答问题切分支。
- 功能用 feat/project 或 feat/assets，修复用 fix/history，文档用 docs/update。重构、测试和工具维护分别用 refactor/、test/、chore/ 加短横线英文主题。检查分支是否已有同名工作。
- 提交标题使用 type(scope): 中文动宾短句，范围可省略。示例：feat(project): 增加项目切换、fix(history): 修复旧任务复用、docs: 更新部署说明。独立目的分开提交，必要的测试与实现一起提交。
- 执行 [测试矩阵](../../../tests/README.md) 中相关项和 scripts/check.py。只暂存目标路径，逐项检查 git diff --cached --name-status、git diff --cached --check 和实际差异。排除用户作品、凭据、运行包、模型和本机数据。若暂存区混有他人改动，保留其状态，不把它们带入提交。
- 核实提交身份。缺少身份时说明缺口，不编造作者或更改全局配置。提交后核对 git show --stat -1 和工作区状态。合并前核实目标分支及差异；有冲突时保留现场，避免强推、硬重置或覆盖已有标签。

## 版本与发布

1. 读取根目录 VERSION。更新 VERSION 和 CHANGELOG.md 后运行 python scripts/check_version.py --sync-readme。用 python scripts/check_version.py 核对 README 和 CHANGELOG.md。正式发版在打标签后、推送前运行 python scripts/check_version.py --release，失败则停止发布并报告差异。对照稳定分支上可达的正式标签、已发布记录和本次完整变更。补编的历史版本可能没有对应标签；若有冲突，报告差异，先核实基线再发布。
2. 从 v1.1.0 举例：兼容修复用 v1.1.1，兼容新增功能用 v1.2.0，破坏兼容的变更用 v2.0.0。多个变化取最高等级。纯文档、测试或工具维护通常不升产品版本。不能只凭功能名称推定破坏兼容。
3. 正式发布前核实备份、数据恢复路径、检查证据及目标提交。用 scripts/build_runtime.py 从干净的目标版本构建，核验 ZIP 不含 tests、开发工具或用户数据；源码仓库保留测试。
4. 获授权后按发布流程核对发版记录、版本、日期和功能，在已验证的提交上创建注释标签。仅推送指定分支或标签。核对远端分支哈希、标签解引用后的提交以及 CI 和 Release 状态。网络失败先查远端，避免重复发布。
5. 报告实际分支、提交哈希、版本判断依据、验证结果和未执行环节。没有远端证据时只报告本地结果。
