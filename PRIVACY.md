# Privacy Policy

**Plugin**: Cheso (Dify tool plugin)
**Last updated**: 2026-12-09

## What this plugin does

This plugin connects Dify to the Cheso MCP service (`https://mcp.cheso.ai/mcp`)
so that Dify applications can generate presentations, images, posters and
videos through your own Cheso account.

## Data we collect

This plugin itself **collects nothing**. It runs inside your own Dify
environment (Dify Cloud workspace or your self-hosted instance) and stores
no data anywhere.

## Data sent to third parties

When you use a tool from this plugin, the plugin forwards to the Cheso
service:

1. Your **Cheso API key** (sent as an `Authorization: Bearer` header on every
   request, used only to authenticate with Cheso);
2. The **tool parameters you provide** (for example the prompt text for a
   poster or presentation), which are required to fulfill the request.

All traffic goes exclusively to `https://mcp.cheso.ai/mcp` over HTTPS. No
other third-party endpoint is contacted. Your Dify conversation content is
**not** sent anywhere except the parameters you explicitly pass to a tool
call.

The use of data received by Cheso is governed by Cheso's own terms and
privacy policy:

- Terms of Service: https://cheso.ai/policy/terms
- Privacy Policy: https://cheso.ai/policy/privacy

## Data retention

The plugin keeps no logs and no persistent state. Generated files are
returned to your Dify application and handled according to your own Dify
configuration.

## Contact

For questions about this plugin, contact the Cheso team at
support@cheso.ai or via https://cheso.fillout.com/t/czTVusabWNus.
