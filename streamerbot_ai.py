"""Retired desktop compatibility entrypoint.

The supported LocalCast AI application runs through webapp.py and
headless_runtime.py. Historical settings/model migration is handled separately
by migrate-desktop.sh; this module no longer contains a second chatbot runtime.
"""


def main() -> None:
    raise SystemExit(
        "The LocalCast AI desktop interface has been retired. "
        "Use the Docker/browser dashboard instead; see README.md."
    )


if __name__ == "__main__":
    main()
