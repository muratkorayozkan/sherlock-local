"""Entry point for the bundled Windows executable and its scan subprocess."""
import sys

from sherlock_local.__main__ import main


if __name__ == "__main__":
    if sys.argv[1:] == ["--scan-worker"]:
        from sherlock_local.worker import main as worker_main

        worker_main()
    else:
        main()
