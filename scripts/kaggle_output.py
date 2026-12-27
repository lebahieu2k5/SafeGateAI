"""Run the pinned Kaggle CLI output command without its automatic raw log file."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

from safegate.pipeline.cloud_artifacts import MAX_BYTES


def main() -> None:
    if sys.argv[1:3] != ["kernels", "output"]:
        raise SystemExit("Chỉ hỗ trợ kaggle kernels output")
    from kaggle.api.kaggle_api_extended import KaggleApi
    from kaggle.cli import main as cli_main
    from kagglesdk.kernels.services.kernels_api_service import KernelsApiClient

    original = KernelsApiClient.list_kernel_session_output
    received = 0

    def files_only(client: Any, request: Any = None) -> Any:
        response = original(client, request)
        response.log = ""
        return response

    def download_file(_client: Any, response: Any, outfile: str, *_args: Any) -> None:
        nonlocal received
        target = Path(outfile)
        target.parent.mkdir(parents=True, exist_ok=True)
        with response, target.open("xb") as stream:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                received += len(chunk)
                if received > MAX_BYTES:
                    raise ValueError("Output Kaggle vượt giới hạn tải 2 GB")
                stream.write(chunk)

    with (patch.object(KernelsApiClient, "list_kernel_session_output", files_only),
          patch.object(KaggleApi, "download_file", download_file)):
        cli_main()


if __name__ == "__main__":
    main()
