# 项目 Skill 管理

| 名称 | 使用场景 | 入口 |
|---|---|---|
| studio-check | 本地改动验收、发版前检查 | [操作说明](skills/studio-check/SKILL.md) |
| studio-git | 分支、提交、版本选择和发布核验 | [操作说明](skills/studio-git/SKILL.md) |

## 新增与维护

1. 高频且有明确操作步骤的任务适合建 Skill。长期协作规则放 AGENTS.md，确定性校验写进 scripts。先查清单，避免重复。
2. 在 .agents/skills/小写短横线名称/ 下创建 SKILL.md。UTF-8 无 BOM，首行起为 YAML 头，name 与目录同名，description 写明用途和触发场景。正文写输入、步骤、失败处理和输出。按需附带 references、scripts、assets 或 agents/openai.yaml。
3. 检查第三方代码、许可证、依赖及文件写入范围。不得嵌入凭据、自动上传作品或自行扩大权限。项目技能随 Git 维护，无需复制到全局配置。
4. 更新本页清单，运行 scripts/check.py。使用一个正常案例与一个失败案例验证，记录结果。修改触发条件时检查相邻任务会不会误用。移除时同步清理引用。
5. 兼容客户端可用 $studio-check 或 $studio-git 调用。未发现技能时按入口文件手动执行，是否自动发现取决于客户端。
