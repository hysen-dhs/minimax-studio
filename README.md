# MiniMax Studio

**当前版本：v1.4.0**

[更新日志](CHANGELOG.md) · [版本号](VERSION)

## 当前版本功能

运行在 Windows 上的本地创作界面。Studio 用 FastAPI 管理队列与历史，通过本机 ComfyUI 调用 MiniMax H3。

| 模型 | 功能 |
|---|---|
| FL2VA | 文生视频、首帧、首尾帧、续写，支持标准、8 步和 4 步 |
| Ref2VA | 图片、视频与音频参考，支持标准和 4 步 |
| H3-Image | 文生图、多图参考编辑和自定义尺寸，可选 INT8（默认）或剪枝 BF16 |
| H3-Image-PE | 文生图提示词中文扩写，支持取消、预览、编辑与撤销 |

支持批量生成、下载重命名、作品收藏与删除、历史参数复用、任务队列和资源监控。点击左侧底部版本号查看版本说明，API 为 GET /api/version。

## 浏览最近生成的作品

每屏显示四件作品。用左右按钮翻页，或在缩略图上滚动鼠标滚轮、水平拖拽。可按图片、视频、收藏筛选，点击「回到最新」返回当前筛选的第一件作品。

双击图片进入大图预览，滚轮缩放，拖动平移，方向键切换图片，Esc 退出。「作品信息」查看生成参数和文件位置。右键缩略图可复制种子、复用参数或定位文件。

各输出目录的 `.studio-thumbs` 存放按需生成的 WebP 缩略图。Studio 内删除作品会同步清理缩略图。手动移除成品后，打开对应工作区会分批清理缓存并保留历史。

## 成品和临时文件

- 新作品按本地完成时间与实际种子命名，例如 `20261220002601-42.mp4`。同名时追加序号。下载时可修改文件名，旧作品不会批量改名。
- 视频默认保留模型原声。「仅环境音」通过提示词引导新片段，可能仍有对白或音乐。「完全静音」移除整条新成片的音轨，续写原文件不受影响。
- 临时文件位于父目录的 `input/StudioTemp` 和 `output/StudioTemp`。需要留存的原片及中间文件请在停止 Studio 前移出这些目录。正常停止时清理，异常退出后下次启动检查。

## 在已部署环境运行

本仓库只包含 Studio。运行时目录名为 Studio，父目录需要已配置的 ComfyUI、独立引擎环境 env、models（含 h3i.json 及对应权重）、input、output 和 temp。单独克隆仓库即可做静态检查，生成还需要这些本地依赖。

中文扩写需要在父目录配置 `workflows/H3-Image-PE-27B.api.json` 和 27B W4A8 GPTQ 权重。扩写前请等待队列清空。应用后保留当前画幅，可在历史记录中查看原文和最终文本。没有安装 PE 时仍可直接生成图片。

1. 在 Studio 目录使用 Python 3.12 虚拟环境 env，按 requirements.txt 安装后端依赖。首次部署时准备 database、logs 和 temp 子目录。前端静态资源由后端提供。
2. 使用父目录的 Start-Studio.cmd，或在仓库根目录运行 `.\env\Scripts\python.exe backend\launch.py start`。打开 [Studio](http://127.0.0.1:8888/)，等待 [ComfyUI](http://127.0.0.1:8188/) 在线。
3. 每批可提交 1–32 份，种子 -1 表示随机。成品自动保存到父目录的 output/Studio。通过界面删除可同步清理历史。备份时同时保存 database、父目录的 input/Studio 和 output/Studio。
4. 等待任务完成或取消，再运行父目录的 Stop-Studio.cmd。关闭浏览器不会停止服务，ComfyUI 需单独停止。

## 通用项目管理（v1.2.0）

点击顶部「自由创作」可新建、打开或切换项目。仅需填写名称，可指定存放位置。切回自由创作即退出项目。项目重命名保留目录名，从最近列表移除保留所有文件。草稿存于当前浏览器，项目历史和媒体保存在项目目录。详见[开发记录](docs/AIGC-Studio-开发记录.md)。

## 仓库导航

- [开发与测试](CONTRIBUTING.md) · [Agent 约定](AGENTS.md) · [项目 Skill](.agents/README.md)
- [开发路线图](docs/roadmap.md) · [文档规范](docs/documentation.md) · [开发记录](docs/AIGC-Studio-开发记录.md) · [发版记录](CHANGELOG.md)

本机部署、硬件与性能记录存放在父目录的 docs 中。

## 测试与运行包

[测试目录及运行命令](tests/README.md) 随源码维护。在仓库根目录执行 `.\env\Scripts\python.exe scripts/build_runtime.py` 创建 `dist/Studio-v<版本号>-runtime.zip`。正式分发使用该包，GitHub 自动生成的源码压缩包仍含测试。

解压至已配置的 AIGC 根目录，保留原有 Studio/env、数据库和用户文件。更新前先备份并停止 Studio。该包仅含应用、启动脚本、依赖清单及空运行目录，不含 Python 环境、模型、ComfyUI、测试或用户数据。
