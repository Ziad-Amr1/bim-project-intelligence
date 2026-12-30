import argparse

from reka_core.bootstrap import AppContainer
from reka_core.core.settings import AppSettings

from app.queue import WorkerQueue


def build_container() -> AppContainer:
    settings = AppSettings(
        seed_demo_data=False,
        create_tables_on_startup=True,
    )
    return AppContainer(settings)


def main() -> None:
    parser = argparse.ArgumentParser(description="REKA background processing worker")
    parser.add_argument("--once", action="store_true", help="Process queued jobs once and exit")
    parser.add_argument("--poll-seconds", type=int, default=5)
    args = parser.parse_args()

    container = build_container()
    queue = WorkerQueue(container.settings.redis_url)
    if args.once:
        count = queue.run_once(container)
        print(f"Processed {count} jobs")
    else:
        queue.run_forever(container, poll_seconds=args.poll_seconds)


if __name__ == "__main__":
    main()
