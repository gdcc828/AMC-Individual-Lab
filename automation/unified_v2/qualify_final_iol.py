import json, os, stat
from pathlib import Path
import qualify_20261214 as prior

def sandbox(work, title, model, options):
    argv, env = prior.sandbox(work, title, model)
    provider, name = model.split('/', 1)
    if provider == 'thki':
        env['THKI_API_KEY'] = os.environ['THKI_API_KEY']
        resolver = Path('/etc/resolv.conf').resolve(strict=True)
        if resolver in {Path('/run/systemd/resolve') / x for x in ('stub-resolv.conf', 'resolv.conf')}:
            mode = resolver.stat().st_mode
            if not stat.S_ISREG(mode) or mode & 0o022:
                raise ValueError('unexpected DNS resolver configuration')
            argv += ['--ro-bind', str(resolver), str(resolver)]
    if provider == 'thki_proxy' or options:
        inline = json.loads(env['OPENCODE_CONFIG_CONTENT'])
        inline['provider'] = {provider: {'whitelist': [name], 'models': {
            name: {'tool_call': True, 'options': options},
        }}}
        env['OPENCODE_CONFIG_CONTENT'] = json.dumps(inline)
    return argv, env
