import json, stat
from pathlib import Path
from run import model_sandbox

def sandbox(work, title, model):
    argv, env = model_sandbox(work, title)
    provider = model.split('/', 1)[0]
    inline = json.loads(env['OPENCODE_CONFIG_CONTENT'])
    inline.update(enabled_providers=[provider], small_model=model)
    env['OPENCODE_CONFIG_CONTENT'] = json.dumps(inline)
    if provider == 'opencode':
        # /etc is already mounted, but Arch's systemd-resolved symlink target is not.
        resolver = Path('/etc/resolv.conf').resolve(strict=True)
        if resolver in {Path('/run/systemd/resolve') / name
                        for name in ('stub-resolv.conf', 'resolv.conf')}:
            info = resolver.stat()
            if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o022:
                raise ValueError('unexpected DNS resolver configuration')
            argv += ['--ro-bind', str(resolver), str(resolver)]
    return argv, env
