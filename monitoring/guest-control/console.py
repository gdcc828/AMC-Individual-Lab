"""Access the existing CML serial consoles; no changes to lab networking."""
from contextlib import contextmanager
import fcntl
import os
import re
import socket
import threading
import time
import uuid
from urllib.parse import urlparse

import paramiko

LAB = 'VoIP-QoS-Analysis-v2'
LAB_ID = os.getenv('AMC_LAB_ID')
NODES = ('desktop-0', 'SIP-C', 'R2-IOL')
DIAGNOSTIC_LOCK = threading.Lock()
LAST_DIAGNOSTIC = {}


class MarkerTimeout(TimeoutError):
    """The serial response did not contain both command markers."""


def diagnose(source, stage, detail, elapsed=None):
    """Log safe stage labels, rate-limited per source and stage."""
    now = time.monotonic()
    key = source, stage
    with DIAGNOSTIC_LOCK:
        if now - LAST_DIAGNOSTIC.get(key, float('-inf')) < 30:
            return
        LAST_DIAGNOSTIC[key] = now
    timing = '' if elapsed is None else f' ({elapsed:.2f}s)'
    print(f'{source}: {stage}: {detail}{timing}', flush=True)


@contextmanager
def stage(source, label, slow=1.0):
    start = time.monotonic()
    try:
        yield
    except Exception as error:
        detail = f'TimeoutError: {error}' if isinstance(error, MarkerTimeout) else type(error).__name__
        diagnose(source, label, detail, time.monotonic() - start)
        raise
    else:
        elapsed = time.monotonic() - start
        if elapsed >= slow:
            diagnose(source, label, 'slow', elapsed)


@contextmanager
def console_lock(node):
    with open(f"{os.environ['XDG_RUNTIME_DIR']}/voip-{node}.lock", 'a') as lock:
        with stage(node, 'console lock wait'):
            fcntl.flock(lock, fcntl.LOCK_EX)
        yield


class Console:
    def __init__(self, node):
        if node not in NODES:
            raise ValueError('unexpected node')
        self.node = node
        host = urlparse(os.environ['CML_URL']).hostname
        with stage(node, 'SSH TCP connection'):
            self.transport = paramiko.Transport(socket.create_connection((host, 22), 4))
        try:
            with stage(node, 'SSH handshake and authentication'):
                self.transport.start_client(timeout=4)
                if self.transport.get_remote_server_key().fingerprint != os.environ['CML_SSH_FINGERPRINT']:
                    raise ValueError('CML SSH host key mismatch')
                self.transport.auth_password(os.environ['CML_USERNAME'], os.environ['CML_PASSWORD'])
            with stage(node, 'CML console attachment'):
                self.channel = self.transport.open_session(timeout=4)
                self.channel.get_pty(width=240, height=100)
                self.channel.exec_command(f'open /{LAB}/{node}/0')
                self.read(r"Escape character is '\^\]'\.", 4)
            with stage(node, 'prompt synchronization'):
                self.sync_prompt()
        except BaseException:
            self.close()
            raise

    def sync_prompt(self):
        self.channel.sendall('\r' if self.node == 'R2-IOL' else '\x15\r')
        if self.node == 'R2-IOL':
            self.prompt = rb'\n[^\r\n]{1,60}[>#] *$'
            self.read(self.prompt, 4)
            return
        self.prompt = rb'\r?\n[^\r\n]{1,90}[$#] *(?:\x1b\[6n)?$'
        pattern = self.prompt + rb'|login: *$|\n> *(?:\x1b\[6n)?$'
        match, _ = self.read(pattern, 4)
        if match[0].startswith(b'\n>'):
            self.channel.sendall('\x03\r')
            match, _ = self.read(pattern, 4)
        if b'login:' in match[0]:
            password = os.getenv('VOIP_NODE_PASSWORD')
            if not password:
                diagnose(self.node, 'guest login', 'credentials unavailable at login prompt')
                raise RuntimeError('guest console is at login: set VOIP_NODE_PASSWORD in the local credentials')
            self.channel.sendall(os.environ['VOIP_NODE_USER'] + '\r')
            self.read(rb'Password: *$', 4)
            self.channel.sendall(password + '\r')
            self.read(self.prompt, 4)

    def close(self):
        self.transport.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def read(self, pattern, seconds, *, start_marker=None):
        if isinstance(pattern, str):
            pattern = pattern.encode()
        until = time.monotonic() + seconds
        data = bytearray()
        while (left := until - time.monotonic()) > 0:
            self.channel.settimeout(left)
            try:
                chunk = self.channel.recv(65536)
            except TimeoutError:
                if start_marker is None:
                    raise
                break
            if not chunk:
                raise EOFError('console closed')
            data.extend(chunk)
            match = re.search(pattern, data)
            if match:
                return match, bytes(data)
            if len(data) > 512_000:
                raise ValueError('oversized console response')
        if start_marker is not None:
            started = re.search(rb'\n' + start_marker + rb'\r?\n', data)
            raise MarkerTimeout('completion marker missing' if started else 'start marker missing')
        raise TimeoutError('console response timeout')

    def linux(self, command, timeout=2.5, *, strip=True, label=None):
        with stage(self.node, 'Linux command execution' + (f' ({label})' if label else '')):
            while self.channel.recv_ready():
                self.channel.recv(65536)
            tag = uuid.uuid4().hex
            self.channel.sendall(f"printf '\\n%s\\n' {tag}_start; ( {command} ); printf '\\n%s:%s\\n' {tag}_end \"$?\"\r")
            match, _ = self.read(
                rb'(?s)\n' + tag.encode() + rb'_start\r?\n(.*?)\r?\n' + tag.encode() + rb'_end:(\d+)\r?\n',
                timeout, start_marker=tag.encode() + b'_start')
            output = match[1].decode(errors='replace').replace('\r', '')
            if match[2] != b'0':
                diagnose(self.node, 'Linux command exit', f'status {int(match[2])}')
                raise RuntimeError(f'guest command exit {int(match[2])}')
        return output.strip() if strip else output

    def ios(self, command):
        with stage(self.node, 'IOS command execution'):
            self.channel.sendall(command + '\r')
            _, data = self.read(self.prompt, 2.5)
        return data.decode(errors='replace').replace('\r', '')
