"""Launch the existing CML MCP with IOS configuration initialization disabled for exec."""

from importlib.metadata import version


CML_MCP_VERSION = "0.40.0"


def run_guarded_exec(run_command, node_label, command, **kwargs):
    return run_command(node_label, command, init_config_commands=[], **kwargs)


def disable_exec_config_init(cli):
    # Scope the SDK override to ClPyats instances created by the MCP CLI module.
    class ReadOnlyInitPyats(cli.ClPyats):
        def run_command(self, node_label, command):
            return run_guarded_exec(super().run_command, node_label, command)

    cli.ClPyats = ReadOnlyInitPyats


def main():
    if version("cml-mcp") != CML_MCP_VERSION:
        raise SystemExit("CML MCP version has not been validated for the exec initialization guard")
    from cml_mcp.tools import cli
    from cml_mcp.__main__ import main as mcp_main

    disable_exec_config_init(cli)
    return mcp_main()


if __name__ == "__main__":
    raise SystemExit(main())
