import asyncio
from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy


ACTIVITY_RETRY = RetryPolicy(
    initial_interval=timedelta(seconds=3),
    backoff_coefficient=2.0,
    maximum_interval=timedelta(minutes=2),
    maximum_attempts=3,
)


@workflow.defn(name="SeriesProductionWorkflow")
class SeriesProductionWorkflow:
    @workflow.run
    async def run(self, request: dict, series_id: str) -> dict:
        # LangGraph runs analyst -> curriculum architect -> independent auditor -> bounded revision.
        try:
            result = await workflow.execute_activity(
                "generate_series_plan",
                args=[request, series_id],
                start_to_close_timeout=timedelta(minutes=90),
                retry_policy=RetryPolicy(maximum_attempts=2, initial_interval=timedelta(seconds=10)),
            )
            saved = await workflow.execute_activity(
                "save_series",
                args=[request, result["plan"], result["audit"], series_id],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=ACTIVITY_RETRY,
            )
            if saved.get("status") != "PLAN_APPROVED":
                return saved

            # Start all ten child workflows. Their activities are still serialized by the single
            # Temporal worker + Ollama semaphore, but a manual-voice wait in one child must not
            # prevent the other nine episodes from reaching their own voiceover/approval states.
            await workflow.execute_activity(
                "set_series_status",
                args=[series_id, "PRODUCING_EPISODES", {"episode_count": 10, "execution_mode": "bounded_parallel_child_workflows"}],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=ACTIVITY_RETRY,
            )
            child_work = []
            for episode_number in range(1, 11):
                child_workflow_id = f"episode-production-{series_id}-{episode_number:02d}"
                await workflow.execute_activity(
                    "update_episode_status",
                    args=[series_id, episode_number, "QUEUED", {"started_by": "series_batch_workflow", "workflow_id": child_workflow_id}],
                    start_to_close_timeout=timedelta(minutes=5),
                    retry_policy=ACTIVITY_RETRY,
                )
                child_work.append(
                    workflow.execute_child_workflow(
                        EpisodeProductionWorkflow.run,
                        args=[series_id, episode_number, request.get("narration_mode", "auto")],
                        id=child_workflow_id,
                        task_queue=workflow.info().task_queue,
                    )
                )
            child_results = await asyncio.gather(*child_work)
            episode_results = [
                {"episode_number": index, "result": result}
                for index, result in enumerate(child_results, start=1)
            ]

            all_ready = all(
                item.get("result", {}).get("status") == "AWAITING_HUMAN_APPROVAL"
                for item in episode_results
            )
            batch_status = "PRODUCTION_BATCH_COMPLETED" if all_ready else "PRODUCTION_BATCH_COMPLETED_WITH_ERRORS"
            await workflow.execute_activity(
                "set_series_status",
                args=[series_id, batch_status, {"episodes": episode_results}],
                start_to_close_timeout=timedelta(minutes=5),
            )
            return {"series_id": series_id, "status": batch_status, "episode_results": episode_results}
        except Exception as exc:
            await workflow.execute_activity(
                "set_series_status",
                args=[series_id, "PLANNING_FAILED", {"error_type": type(exc).__name__, "message": str(exc)[:1000]}],
                start_to_close_timeout=timedelta(minutes=5),
            )
            raise


@workflow.defn(name="EpisodeProductionWorkflow")
class EpisodeProductionWorkflow:
    def __init__(self) -> None:
        self._voiceover_ready = False

    @workflow.signal
    def voiceover_uploaded(self) -> None:
        # Signal is deterministic workflow state; actual audio is stored in the shared workspace.
        self._voiceover_ready = True

    @workflow.run
    async def run(self, series_id: str, episode_number: int, narration_mode: str = "auto") -> dict:
        workflow_id = workflow.info().workflow_id
        try:
            research = await workflow.execute_activity(
                "research_episode",
                args=[series_id, episode_number, workflow_id],
                start_to_close_timeout=timedelta(minutes=20),
                retry_policy=ACTIVITY_RETRY,
            )
        except Exception as exc:
            return await workflow.execute_activity(
                "update_episode_status",
                args=[series_id, episode_number, "RESEARCH_BLOCKED", {"error_type": type(exc).__name__, "message": str(exc)[:1000]}],
                start_to_close_timeout=timedelta(minutes=5),
            )

        try:
            # LangGraph runs a writer/auditor/reviser loop with at most two revisions.
            content_result = await workflow.execute_activity(
                "draft_episode_content",
                args=[series_id, episode_number, research, [], workflow_id],
                start_to_close_timeout=timedelta(minutes=90),
                retry_policy=RetryPolicy(maximum_attempts=2, initial_interval=timedelta(seconds=10)),
            )
        except Exception as exc:
            return await workflow.execute_activity(
                "update_episode_status",
                args=[series_id, episode_number, "CONTENT_GENERATION_FAILED", {"error_type": type(exc).__name__, "message": str(exc)[:1000]}],
                start_to_close_timeout=timedelta(minutes=5),
            )
        content = content_result["content"]
        content_audit = content_result["audit"]
        if not content_audit.get("passed"):
            return await workflow.execute_activity(
                "update_episode_status",
                args=[series_id, episode_number, "CONTENT_REVIEW_REQUIRED", {"audit": content_audit}],
                start_to_close_timeout=timedelta(minutes=5),
            )

        try:
            script_result = await workflow.execute_activity(
                "write_episode_script",
                args=[series_id, episode_number, content, [], workflow_id],
                start_to_close_timeout=timedelta(minutes=60),
                retry_policy=RetryPolicy(maximum_attempts=2, initial_interval=timedelta(seconds=10)),
            )
        except Exception as exc:
            return await workflow.execute_activity(
                "update_episode_status",
                args=[series_id, episode_number, "SCRIPT_GENERATION_FAILED", {"error_type": type(exc).__name__, "message": str(exc)[:1000]}],
                start_to_close_timeout=timedelta(minutes=5),
            )
        script = script_result["script"]
        script_audit = script_result["audit"]
        if not script_audit.get("passed"):
            return await workflow.execute_activity(
                "update_episode_status",
                args=[series_id, episode_number, "SCRIPT_REVIEW_REQUIRED", {"audit": script_audit}],
                start_to_close_timeout=timedelta(minutes=5),
            )

        if narration_mode == "manual":
            voiceover = await workflow.execute_activity(
                "has_voiceover",
                args=[series_id, episode_number],
                start_to_close_timeout=timedelta(minutes=2),
                retry_policy=ACTIVITY_RETRY,
            )
            if not voiceover.get("exists"):
                await workflow.execute_activity(
                    "update_episode_status",
                    args=[series_id, episode_number, "AWAITING_MANUAL_VOICEOVER", {"message": "Upload a WAV narration file to continue."}],
                    start_to_close_timeout=timedelta(minutes=5),
                    retry_policy=ACTIVITY_RETRY,
                )
                await workflow.wait_condition(lambda: self._voiceover_ready)

        try:
            render_result = await workflow.execute_activity(
                "render_episode",
                args=[series_id, episode_number, script, workflow_id, narration_mode],
                start_to_close_timeout=timedelta(hours=2),
                retry_policy=RetryPolicy(maximum_attempts=2, initial_interval=timedelta(seconds=5)),
            )
        except Exception as exc:
            return await workflow.execute_activity(
                "update_episode_status",
                args=[series_id, episode_number, "RENDER_FAILED", {"error_type": type(exc).__name__, "message": str(exc)[:1000]}],
                start_to_close_timeout=timedelta(minutes=5),
            )
        try:
            video_audit = await workflow.execute_activity(
                "audit_video",
                args=[series_id, episode_number, render_result, workflow_id],
                start_to_close_timeout=timedelta(hours=1),
                retry_policy=RetryPolicy(maximum_attempts=2, initial_interval=timedelta(seconds=10)),
            )
        except Exception as exc:
            return await workflow.execute_activity(
                "update_episode_status",
                args=[series_id, episode_number, "VIDEO_QA_ERROR", {"error_type": type(exc).__name__, "message": str(exc)[:1000]}],
                start_to_close_timeout=timedelta(minutes=5),
            )
        if not video_audit.get("passed"):
            return await workflow.execute_activity(
                "update_episode_status",
                args=[series_id, episode_number, "VIDEO_QA_FAILED", {"audit": video_audit}],
                start_to_close_timeout=timedelta(minutes=5),
            )
        return {"status": "AWAITING_HUMAN_APPROVAL", "render": render_result, "video_audit": video_audit}


@workflow.defn(name="YouTubePublishWorkflow")
class YouTubePublishWorkflow:
    @workflow.run
    async def run(self, episode_id: str) -> dict:
        # Upload is non-idempotent. One attempt only; uncertain results require human reconciliation.
        try:
            return await workflow.execute_activity(
                "upload_and_schedule_episode",
                args=[episode_id],
                start_to_close_timeout=timedelta(hours=2),
                retry_policy=RetryPolicy(maximum_attempts=1),
            )
        except Exception as exc:
            return {"status": "PUBLISH_RESULT_UNKNOWN", "error_type": type(exc).__name__, "message": str(exc)[:1000], "manual_reconciliation_required": True}
