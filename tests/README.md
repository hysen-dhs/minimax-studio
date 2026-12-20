# Studio 测试

从仓库根目录运行。Python 用模块方式执行，保证可以导入 backend。测试依赖已部署的本机环境，前端测试需要 npm ci 和 Edge。

~~~powershell
.\env\Scripts\python.exe scripts/test_frontend.py
.\env\Scripts\python.exe -m tests.backend.test_batch
.\env\Scripts\python.exe -m tests.backend.test_delete
.\env\Scripts\python.exe -m tests.backend.test_projects
.\env\Scripts\python.exe -m tests.backend.test_turbo
.\env\Scripts\python.exe -m tests.integration.test_media
.\env\Scripts\python.exe -m tests.integration.test_multi
.\env\Scripts\python.exe -m tests.integration.test_ref
~~~

- frontend 中的 13 个脚本由启动器统一执行。启动器仅监听 127.0.0.1:18888，使用 fixtures/state.json 与模拟请求。截图写入 temp，结束后自动停止测试服务。端口被占用时先核实占用进程。
- backend 检查批量种子、删除和加速工作流。Turbo 测试还需要外层 workflows 下的 H3-Ref2V-Turbo4.api.json。
- integration 检查 FFmpeg 分段拼接和 ComfyUI 任务图。test_multi 需要外层 workflows/H3-Image-PE-27B.api.json、INT8、BF16、27B W4A8 GPTQ 及共用编码器和 VAE。图校验需要外层 ComfyUI 与模型，未进行 GPU 出片。
- 测试脚本以独立进程运行，避免模块缓存导致状态串用。新增用例禁止读取真实任务库或向正式服务发送写请求。

test_media 在隔离目录模拟模型输出，使用真实 FFmpeg 检查六档时长、续写、临时文件保留和清理、取消及失败。

gallery.test.cjs 使用模拟作品检查翻页、筛选、鼠标滚轮、拖拽、放大预览、新结果到达时的选中状态和多尺寸布局。项目测试还验证 WebP 缓存、跨项目拒绝访问、离线保护及删除同步。

项目测试使用临时 SQLite、模拟生成结果和 FFmpeg 合成视频。前端项目用例检查 4K 和 1280×720 下的切换入口、草稿恢复与自由创作默认值。
