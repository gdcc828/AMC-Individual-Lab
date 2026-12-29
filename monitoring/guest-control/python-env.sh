# Resolve an already prepared environment. Never invoke an installer here.
find_voip_python() {
    local cache python
    cache=$("${UVX%/*}/uv" cache dir) || return 1
    for python in "${VOIP_PYTHON:-}" "$cache"/environments-v*/*/*/bin/python; do
        [[ -x "$python" ]] || continue
        if "$python" -B -c 'from importlib.metadata import version; assert version("paramiko") == "5.1.0" and version("virl2-client") == "2.11.0"' 2>/dev/null; then
            printf '%s\n' "$python"
            return 0
        fi
    done
    printf 'Prepare the pinned Lab 05 Python environment before running (see README.md).\n' >&2
    return 1
}
