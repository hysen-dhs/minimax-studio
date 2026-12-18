# Studio 开发规范

## 代码与边界

- 新 Python 代码遵循 PEP 8，4 空格，函数和变量用 snake_case，类用 PascalCase。接口参数显式声明类型与边界，文件路径用 pathlib。阻塞转码、推理和文件操作避免占用异步事件循环。
- 前端使用原生 JS、HTML、CSS，2 空格、camelCase、双引号、分号。按功能拆模块，沿用现有中文术语和样式变量。用 textContent 呈现用户输入，禁止把外部文件名拼入事件代码。
- 使用仓库内 Prettier 检查新增前端文件，例如 node_modules/.bin/prettier.cmd --check frontend/new.js。遗留文件按改动范围整理，避免全库重排掩盖功能差异。
- 后端校验路径、格式、数量、尺寸和模型组合。保留本机访问限制与 X-Studio 检查。工作流文件需可解析，禁止写入私人提示词、密钥及个人绝对路径。
- 持久化字段新增时提供旧记录兼容测试。涉及文件和数据库的写入应测试中途失败、重试和恢复，避免留下不可定位的成品。

## 验证

在仓库根目录执行。基础检查仅需 Python 3.12 和 Node.js 22，使用本机已有可执行文件或 CI 中的 python。

~~~powershell
.\env\Scripts\python.exe -X utf8 scripts/check.py
~~~

| 改动 | 补充验证 |
|---|---|
| 生成数量、随机种子 | 现有部署环境运行 .\env\Scripts\python.exe -m tests.backend.test_batch，使用内存数据库 |
| 图片多参考、视频参考 | tests/integration/test_multi.py、tests/integration/test_ref.py 需要父目录 ComfyUI 及其环境，验证节点和输入 |
| 界面与历史复用 | 运行 scripts/test_frontend.py 启动隔离服务并执行 tests/frontend/*.test.cjs，需 Edge、npm ci 和隔离的 18888 端口。先检查脚本路由、写操作及截图路径 |
| 真机性能 | 单独记录显卡、模型、尺寸、时长、步数、排队及执行时间 |

基础检查不加载模型。报错修复后重跑原命令。CI 只跑基础检查，本机专项测试附在变更说明中。

## Git 和发版

- 建议以 main 为稳定分支，使用 feat/、fix/、docs/ 等短期分支。提交按单一目的拆分，如 fix(history): 修复旧任务复用。首次提交前通过 git status --short 和 git diff --cached 核对实际文件，尤其是截图、工作流和样例数据。
- 合并前说明用户可见变化、测试证据、兼容性及恢复方式。改动涉及运行环境时同步依赖清单与锁文件。
- 使用 v主版本.次版本.修订号。破坏兼容、向后兼容功能、修复分别递增对应版本。发布前验证备份及迁移，核对发版记录，获授权后对已验证提交打标签、推送。早期文档补编版本不代表已有 Git 标签。
- [文档维护](docs/documentation.md) · [项目 Skill](.agents/README.md) · [Agent 协作](AGENTS.md)
