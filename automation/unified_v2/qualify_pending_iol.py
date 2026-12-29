import json
from qualify_final_iol import sandbox

def configured_sandbox(work, title, model):
    argv, env = sandbox(work, title, model, {})
    inline = json.loads(env['OPENCODE_CONFIG_CONTENT'])
    inline.pop('provider', None)
    env['OPENCODE_CONFIG_CONTENT'] = json.dumps(inline)
    return argv, env
