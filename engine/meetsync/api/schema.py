"""Write the message schema used to generate TypeScript types."""

import json
import sys
from pathlib import Path

from meetsync.api.messages import Contracts


def render() -> str:
    schema = Contracts.model_json_schema(mode="serialization")
    return json.dumps(schema, indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(render(), encoding="utf-8", newline="\n")
