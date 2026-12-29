"""V2 CLI admission; reuse the scoped native dispatch and capture middleware."""

import re
import shlex

if __package__:
    from unified import session_guard as legacy
else:
    try:
        import legacy_guard as legacy  # staged model sandbox
    except ModuleNotFoundError as error:
        if error.name != 'legacy_guard':
            raise
        import sys
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        sys.path[:0] = [str(root), str(root / 'unified')]
        from unified import session_guard as legacy

AUTHORIZED, BLOCKED, CAPTURE, SCOPED = legacy.AUTHORIZED, legacy.BLOCKED, legacy.CAPTURE, legacy.SCOPED
DISPLAY = ('include', 'exclude', 'begin', 'section', 'count')
PROTECTED = ('history', 'logging', 'archive', 'tech-support', 'file', 'aliases')
SHELL_TOKEN = re.compile(r'''[^;'"|]+|'[^']*'|"[^"]*"|[;|]''')


def shell_split(text, separator):
    tokens = SHELL_TOKEN.findall(text)
    if ''.join(tokens) != text:
        raise ValueError('unbalanced shell quotes')
    parts = ['']
    for token in tokens:
        if token == separator:
            parts.append('')
        else:
            parts[-1] += token
    return parts


def probe_options(args, switches, values):
    """Consume documented probe option shapes without inspecting destinations."""
    options, positional = {}, []
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in switches:
            pass
        elif arg.startswith('-'):
            flag = arg[:2]
            if flag not in values or flag in options:
                return {}, []
            if arg == flag:
                i += 1
                if i == len(args):
                    return {}, []
                arg = flag + args[i]
            if not re.fullmatch(r'[\w.:%+\-]+', arg[2:]) or arg[2:].startswith('-'):
                return {}, []
            options[flag] = arg[2:]
        else:
            positional.append(arg)
        i += 1
    return options, positional


def linux(line):
    # No shell expansion, redirection or conditional chaining. A pipe may only consume stdin
    # using a display filter; it cannot start another diagnostic or open a file.
    if re.search(r'[&`$<>\\#]', line) or '||' in line:
        return False
    # Split only unquoted pipes, then inspect the same words the shell sees.
    unquoted = re.sub(r'"[^"]*"|\'[^\']*\'', '', line)
    if re.search(r'[*?\[\]~()]', unquoted):
        return False
    stages = shell_split(line, '|')
    groups = [shlex.split(stage) for stage in stages]
    if any(not group for group in groups):
        return False
    for head, *args in groups[1:]:
        if head == 'grep' and args and not args[-1].startswith('-') and all(
                re.fullmatch(r'-[EFiwnvxo]+', arg) for arg in args[:-1]):
            continue
        if head in {'head', 'tail'} and (not args or len(args) == 2 and args[0] == '-n' and args[1].isdigit()):
            continue
        return False
    head, *args = groups[0]
    if head in {'ping', 'ping6'}:
        opts, targets = probe_options(args, {'-4', '-6', '-n', '-q', '-v', '-D', '-O', '-a'},
                                      {'-c', '-i', '-I', '-s', '-W', '-w', '-t', '-M', '-Q'})
        # Broadcast, flood and preload are not ordinary finite reachability probes.
        return (len(targets) == 1 and bool(re.fullmatch(r'[\w.:%-]+', targets[0]))
                and bool(re.fullmatch(r'[1-9]\d*', opts.get('-c', '')))
                and ('-i' not in opts or bool(re.fullmatch(r'(?:[1-9]\d*(?:\.\d+)?|0\.\d*[1-9]\d*)', opts['-i']))))
    if head in {'traceroute', 'traceroute6', 'tracepath', 'tracepath6'}:
        _, targets = probe_options(args, {'-4', '-6', '-n', '-I', '-T', '-U', '-F'},
                                   {'-m', '-q', '-w', '-p', '-s', '-i', '-f', '-l'})
        return len(targets) == 1 and bool(re.fullmatch(r'[\w.:%-]+', targets[0]))
    if head in {'ip', 'bridge', 'tc'}:
        if any(not re.fullmatch(r'[\w.:%/+-]+', arg) for arg in args):
            return False
        display_flags = {'-4', '-6', '-br', '-brief', '-j', '-json', '-p', '-pretty', '-o', '-oneline',
                         '-s', '-stats', '-statistics', '-d', '-details', '-h', '-human', '-c', '-color'}
        while args and args[0] in display_flags:
            args = args[1:]
        objects = ({'a', 'addr', 'address', 'l', 'li', 'link', 'r', 'ro', 'route', 'n', 'neigh', 'neighbor',
                    'neighbour', 'rule', 'maddr', 'mroute', 'addrlabel', 'nexthop', 'netns', 'vrf'} if head == 'ip'
                   else {'link', 'fdb', 'mdb', 'vlan'} if head == 'bridge' else {'qdisc', 'class', 'filter', 'chain'})
        if not args or args[0] not in objects:
            return False
        if len(args) == 1:
            return True
        # Only known query verbs, never default a supplied verb into read-only.
        verbs = {'show', 'sh', 'list', 'lst'}
        if head == 'ip' and args[0] in {'r', 'ro', 'route'}:
            verbs.add('get')
        return args[1] in verbs and all(not arg.startswith('-') and
                                       ('/' not in arg or re.fullmatch(r'[\da-fA-F:.]+/\d+', arg)) for arg in args[2:])
    if head == 'ss':
        return all(re.fullmatch(r'-[46antulxwpersmioHn]+', arg) for arg in args)
    if head in {'ifconfig', 'route', 'arp', 'netstat'}:
        flags = {'ifconfig': {'-a', '-s', '-v'}, 'route': {'-n', '-e', '-A'},
                 'arp': {'-a', '-n', '-e', '-v'}, 'netstat': {'-r', '-rn', '-nr', '-n', '-i', '-s', '-a', '-t', '-u', '-l'}}
        return (all(arg in flags[head] for arg in args)
                or head == 'ifconfig' and len(args) == 1 and not args[0].startswith('-')
                and bool(re.fullmatch(r'[\w.:]+', args[0])))
    if head in {'hostname', 'uptime', 'uname'}:
        return not args if head == 'hostname' else all(re.fullmatch(r'-[a-zA-Z]+', arg) for arg in args)
    return head == 'cat' and bool(args) and set(args) <= {'/etc/hosts', '/etc/resolv.conf'}


def ios(line):
    if re.search(r'[;&`<>]', line):
        return False
    cmd, *tail = line.casefold().split(None, 1)
    rest = tail[0] if tail else ''
    if cmd in {'sh', 'sho', 'show'}:
        query, pipe, display = rest.partition('|')
        words = query.split()
        if ((words and any(bad.startswith(words[0]) for bad in PROTECTED))
                 or set(words) & {'history', 'logging', 'tech-support'} or legacy.IOS_DENY.search(line)):
            return False
        filters = display.split()
        return not pipe or not filters or any(word.startswith(filters[0]) for word in DISPLAY)
    if cmd not in {'ping', 'traceroute', 'trace'} or not rest or '|' in rest:
        return False
    # A target is required; do not enter interactive/extended probe prompts.
    target, *options = rest.split()
    if target == 'vrf' and len(options) >= 2:
        _, target, *options = options
    if target in {'ip', 'ipv6'} and options:
        target, *options = options
    if target in {'ip', 'ipv6', 'vrf', 'appletalk', 'clns', 'decnet', 'ipx', 'mpls', 'srb', 'tag', 'vines', 'xns',
                  'repeat', 'timeout', 'size', 'source'}:
        return False
    # IOS owns option syntax; retain only the boundary against interactive or
    # unbounded forms. Wrong-platform options can fail natively.
    return (bool(re.fullmatch(r'[\w.:%-]+', target))
            and not any(word in {'sw', 'swe', 'swee', 'sweep'} for word in [target, *options])
            and not any('repeat'.startswith(word) and re.fullmatch(r'\+?0+|-\d+', value)
                        for word, value in zip([target, *options], options)))


def admitted(platform, raw):
    if not isinstance(raw, str) or not raw.strip() or re.search(r'[^\x20-\x7e\t\r\n]|\r(?!\n)', raw):
        return False
    predicate = {'ios': ios, 'linux': linux}.get(platform)
    try:
        # Inspect every segment before forwarding the original bundle. Shell
        # semicolons inside quotes are data, not separate commands.
        segments = [part.strip() for line in raw.splitlines()
                    for part in (shell_split(line, ';') if platform == 'linux' else line.split(';'))]
        return (predicate is not None and any(segments)
                and all(predicate(part) for part in segments if part))
    except ValueError:
        return False


def main():
    # Process-local binding in the v2 MCP process only. The stock registration,
    # lab gate, and native capture path are precisely the archived implementation.
    legacy.admitted = admitted
    legacy.main()


if __name__ == '__main__':
    main()
