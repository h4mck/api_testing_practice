"""Import or replay a saved result document without rerunning API scenarios."""

import argparse
import json
from pathlib import Path

from src.api.helpers.database import import_document


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", type=Path)
    options = parser.parse_args()
    try:
        document = json.loads(options.document.read_text(encoding="utf-8"))
        inserted = import_document(document)
    except Exception as error:
        details = getattr(getattr(error, "diag", None), "message_primary", None)
        parser.exit(1, f"Import failed: {type(error).__name__}: {details or 'check the document and database configuration'}\n")
    print("Imported new run" if inserted else "Identical run already present; no duplicate rows")


if __name__ == "__main__":
    main()
