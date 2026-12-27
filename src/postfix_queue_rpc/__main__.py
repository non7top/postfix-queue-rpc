import argparse
import os
import shlex
from importlib.metadata import PackageNotFoundError, version

import uvicorn

from postfix_queue_rpc.app import create_app
from postfix_queue_rpc.queue import PostfixQueue
from postfix_queue_rpc.settings import Settings


def _pkg_version() -> str:
    try:
        return version("postfix-queue-rpc")
    except PackageNotFoundError:
        return "0.0.0"


def main(argv: list[str] | None = None) -> int:
    defaults = Settings.load()
    parser = argparse.ArgumentParser(
        prog="postfix-queue-rpc",
        description="Stateless internal RPC daemon wrapping Postfix postqueue and postsuper.",
    )
    parser.add_argument(
        "--host",
        default=defaults.host,
        help="TCP bind host (default from env or 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=defaults.port,
        help="TCP bind port (default: 8010)",
    )
    parser.add_argument(
        "--unix-socket",
        default=defaults.unix_socket,
        help="Bind Unix domain socket path",
    )
    parser.add_argument(
        "--exec-prefix",
        default=None,
        help="Command prefix before postqueue/postsuper (overrides POSTFIX_EXEC)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {_pkg_version()}")
    args = parser.parse_args(argv)

    prefix = (
        tuple(shlex.split(args.exec_prefix))
        if args.exec_prefix is not None
        else defaults.exec_prefix
    )
    queue = PostfixQueue(exec_prefix=prefix, timeout=defaults.timeout)
    app = create_app(queue, auth_token=defaults.auth_token)
    if args.unix_socket:
        os.makedirs(os.path.dirname(os.path.abspath(args.unix_socket)), exist_ok=True)
        uvicorn.run(app, uds=args.unix_socket)
    else:
        uvicorn.run(app, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
