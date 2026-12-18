---
name: studio-check
description: 在 MiniMax Studio 仓库验收本地改动或准备发布时，检查源码、工作流和仓库文档，并按改动选择补充测试。
---

在 Studio 根目录执行 git status --short、git diff --stat 和 git diff --cached --stat，注意未跟踪文件不在差异统计内。

运行 .\env\Scripts\python.exe -X utf8 scripts/check.py。无 Studio 环境时可使用 python -X utf8 scripts/check.py。失败时指出具体路径和原因，缺少工具时报告未运行的检查。

根据 [测试矩阵](../../../CONTRIBUTING.md) 选择补充测试。仅做仓库检查时不启动服务、不提交生成任务、不修改数据库。发布前对照发版记录与 Git 标签，报告差异。

输出检查范围、通过项、失败项及未验证内容。说明是否使用模拟请求、是否实际推理。
