"""AI news aggregator package and command entry point."""


def main() -> None:
    """Run the project CLI when invoked through the installed script."""
    from main import main as run_cli

    run_cli()
