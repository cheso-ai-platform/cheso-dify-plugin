# Cheso — Dify Plugin

Turn your ideas, files, and research into **presentations, images, posters, and videos** with [Cheso](https://cheso.ai) — directly inside your Dify agents, chatflows and workflows.

用 Cheso 创意平台，把灵感、文件和研究资料变成 PPT、图片、海报和视频。连接 Cheso 账号后，即可在 Dify 中创作；打开 Cheso 项目可以继续编辑，并把文件分享给团队。

The plugin is a thin, transparent bridge: every tool call is forwarded to the official Cheso MCP endpoint (`https://mcp.cheso.ai/mcp`) over HTTPS, using your own Cheso account via OAuth 2.1 (authorization code + PKCE, with on-the-fly dynamic client registration — no manual client setup).

## Features

- **Create** slide decks (PPT/PPTX), research reports, posters, web pages, videos, images and image edits from a single prompt
- **Upload** reference files and **convert / translate** documents while keeping the layout
- **Track** running tasks, answer Cheso's questions, and pick up recent projects
- Works in Dify **Agent**, **Chatflow** and **Workflow** apps

## Prerequisites

- A [Cheso](https://cheso.ai) account
- Dify Cloud or a self-hosted Dify Community Edition (v1.0.0+)

## Setup

1. Install the plugin from the Dify Marketplace (or upload the `.difypkg` file).
2. Open the plugin's authorization page and click **Authorize with OAuth** — sign in to Cheso in the popup and you're done. The plugin registers an OAuth client automatically; there is nothing to configure by hand.
3. Add the Cheso tools to your agent / workflow and start creating.

## Try these prompts

- Make a five-slide PPT explaining how a solar panel works.
- Design a poster for a weekend community garden workshop.
- Create a short video showing the phases of the moon.
- 给周六上午十点的社区读书会做一张中文海报，标题用「一起读书」。

Generation tasks run asynchronously: after `create_task`, poll `get_task`
(about every 20 seconds) until the task completes, then share the returned
project URL or download links. Generating work may consume Cheso credits;
conversions may use one daily export. Need a PowerPoint file? Ask to convert
the finished slides to `.pptx` with `convert_file`.

## Development

```bash
pip install -r requirements.txt
python -m main   # local debugging against a Dify instance
```

Package for distribution with the official Dify plugin CLI:

```bash
dify plugin package ./cheso-dify-plugin
```

## Links

- Website: https://cheso.ai
- Source code: https://github.com/cheso-ai-platform/cheso-dify-plugin
- Support: support@cheso.ai · https://cheso.fillout.com/t/czTVusabWNus
- Privacy Policy: https://cheso.ai/policy/privacy
- Terms of Service: https://cheso.ai/policy/terms

## Privacy

See [PRIVACY.md](./PRIVACY.md). In short: the plugin stores nothing and only
talks to `mcp.cheso.ai` with your own credentials.
