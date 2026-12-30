from __future__ import annotations

import asyncio
import logging

from temporalio.client import Client
from temporalio.worker import Worker

from app.activities.definitions import ALL_ACTIVITIES
from app.config import get_settings
from app.db import init_db
from app.workflows.definitions import (
    EpisodeProductionWorkflow,
    SeriesProductionWorkflow,
    YouTubePublishWorkflow,
)


async def main() -> None:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    await init_db()
    client = await Client.connect(settings.temporal_address, namespace=settings.temporal_namespace)
    worker = Worker(
        client,
        task_queue=settings.temporal_task_queue,
        workflows=[SeriesProductionWorkflow, EpisodeProductionWorkflow, YouTubePublishWorkflow],
        activities=ALL_ACTIVITIES,
        max_concurrent_activities=1,
        max_concurrent_workflow_tasks=10,
    )
    logging.getLogger(__name__).info("Creator Factory worker listening on %s", settings.temporal_task_queue)
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
