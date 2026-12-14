import argparse
from collections.abc import Sequence

from cli.parser import build_parser


COMMAND_ALIASES = {
    "--setup": "setup",
    "--start": "start",
    "--stop": "stop",
    "--status": "status",
    "--syncthing": "syncthing",
}


def parse_args(
    parser: argparse.ArgumentParser,
    argv: Sequence[str] | None = None,
) -> argparse.Namespace:
    import sys

    normalized = list(sys.argv[1:] if argv is None else argv)
    if normalized and normalized[0] in COMMAND_ALIASES:
        normalized[0] = COMMAND_ALIASES[normalized[0]]
    return parser.parse_args(normalized)


def main() -> None:
    parser = build_parser()
    args = parse_args(parser)
    args.func(args)


if __name__ == "__main__":
    main()