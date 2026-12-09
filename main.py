from dify_plugin import DifyPluginEnv, Plugin

# Generation of PPT / images / posters can take minutes on the cheso side,
# so keep the request timeout generous.
plugin = Plugin(DifyPluginEnv(MAX_REQUEST_TIMEOUT=300))

if __name__ == "__main__":
    plugin.run()
