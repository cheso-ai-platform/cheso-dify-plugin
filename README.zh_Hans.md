# Cheso — Dify 插件

用 [Cheso](https://cheso.ai) 创意平台，把灵感、文件和研究资料变成 **PPT、图片、海报和视频**——直接在 Dify 的 Agent、Chatflow 和 Workflow 里创作。

本插件是一个轻量透明的桥接层：所有工具调用都通过 HTTPS 转发到 Cheso 官方 MCP 端点（`https://mcp.cheso.ai/mcp`），使用你自己的 Cheso 账号（OAuth 2.1 授权码 + PKCE，插件自动完成动态客户端注册，无需手动配置）。

## 功能

- **生成**：一句话生成 PPT/PPTX、研究报告、海报、网页、视频、图片和改图
- **上传**：上传参考文件，**转换/翻译**文档且保留排版
- **跟进**：查看任务进度、回答 Cheso 的追问、继续最近的项目
- 支持 Dify **Agent**、**Chatflow**、**Workflow** 应用

## 前提

- 一个 [Cheso](https://cheso.ai) 账号
- Dify Cloud 或自部署 Dify 社区版（v1.0.0+）

## 配置

1. 从 Dify Marketplace 安装插件（或上传 `.difypkg` 文件）。
2. 打开插件授权页，点击 **OAuth 授权**，在弹窗中登录 Cheso 即可。插件会自动注册 OAuth 客户端，无需任何手动配置。
3. 把 Cheso 工具加入你的 Agent / 工作流，开始创作。

## 试试这些指令

- 做一份五页的 PPT，解释太阳能电池板的工作原理。
- 给周六上午十点的社区读书会做一张中文海报，标题用「一起读书」。
- 生成一个展示月相变化的短视频。

生成类任务是异步的：`create_task` 之后每 20 秒左右轮询一次 `get_task`，
任务完成后分享返回的项目链接或下载地址。生成会消耗 Cheso 积分；文档转换
每天有一次免费导出额度。需要 PowerPoint 文件？让 `convert_file` 把完成的
幻灯片转成 `.pptx`。

## 链接

- 官网：https://cheso.ai
- 源码：https://github.com/cheso-ai-platform/cheso-dify-plugin
- 支持：support@cheso.ai · https://cheso.fillout.com/t/czTVusabWNus
- 隐私政策：https://cheso.ai/policy/privacy
- 服务条款：https://cheso.ai/policy/terms

## 隐私

见 [PRIVACY.md](./PRIVACY.md)。简言之：插件本身不存储任何数据，只携带你
自己的凭据与 `mcp.cheso.ai` 通信。
