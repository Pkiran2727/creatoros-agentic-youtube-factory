from temporalio import activity

from app.activities import tasks
from app.services.youtube import upload_and_schedule_episode


@activity.defn(name="generate_series_plan")
async def generate_series_plan(request: dict, series_id: str) -> dict:
    return await tasks.generate_series_plan(request, series_id)


@activity.defn(name="audit_series_plan")
async def audit_series_plan(request: dict, plan_data: dict, series_id: str) -> dict:
    return await tasks.audit_series_plan(request, plan_data, series_id)


@activity.defn(name="revise_series_plan")
async def revise_series_plan(request: dict, plan_data: dict, audit_data: dict, series_id: str) -> dict:
    return await tasks.revise_series_plan(request, plan_data, audit_data, series_id)


@activity.defn(name="save_series")
async def save_series(request: dict, plan_data: dict, audit_data: dict, series_id: str) -> dict:
    return await tasks.save_series(request, plan_data, audit_data, series_id)


@activity.defn(name="research_episode")
async def research_episode(series_id: str, episode_number: int, workflow_id: str) -> dict:
    return await tasks.research_episode(series_id, episode_number, workflow_id)


@activity.defn(name="draft_episode_content")
async def draft_episode_content(series_id: str, episode_number: int, research: dict, audit_findings: list, workflow_id: str) -> dict:
    return await tasks.draft_episode_content(series_id, episode_number, research, audit_findings, workflow_id)


@activity.defn(name="audit_episode_content")
async def audit_episode_content(series_id: str, episode_number: int, content_data: dict, research: dict, workflow_id: str) -> dict:
    return await tasks.audit_episode_content(series_id, episode_number, content_data, research, workflow_id)


@activity.defn(name="write_episode_script")
async def write_episode_script(series_id: str, episode_number: int, content_data: dict, audit_findings: list, workflow_id: str) -> dict:
    return await tasks.write_episode_script(series_id, episode_number, content_data, audit_findings, workflow_id)


@activity.defn(name="audit_episode_script")
async def audit_episode_script(series_id: str, episode_number: int, content_data: dict, script_data: dict, workflow_id: str) -> dict:
    return await tasks.audit_episode_script(series_id, episode_number, content_data, script_data, workflow_id)


@activity.defn(name="has_voiceover")
async def has_voiceover(series_id: str, episode_number: int) -> dict:
    return await tasks.has_voiceover(series_id, episode_number)


@activity.defn(name="render_episode")
async def render_episode(series_id: str, episode_number: int, script_data: dict, workflow_id: str, narration_mode: str = "auto") -> dict:
    return await tasks.render_episode(series_id, episode_number, script_data, workflow_id, narration_mode)


@activity.defn(name="audit_video")
async def audit_video(series_id: str, episode_number: int, render_result: dict, workflow_id: str) -> dict:
    return await tasks.audit_video(series_id, episode_number, render_result, workflow_id)


@activity.defn(name="update_episode_status")
async def update_episode_status(series_id: str, episode_number: int, status: str, detail: dict) -> dict:
    return await tasks.update_episode_status(series_id, episode_number, status, detail)


@activity.defn(name="upload_and_schedule_episode")
async def upload_and_schedule_episode_activity(episode_id: str) -> dict:
    return await upload_and_schedule_episode(episode_id)


ALL_ACTIVITIES = [
    generate_series_plan,
    audit_series_plan,
    revise_series_plan,
    save_series,
    research_episode,
    draft_episode_content,
    audit_episode_content,
    write_episode_script,
    audit_episode_script,
    has_voiceover,
    render_episode,
    audit_video,
    update_episode_status,
    upload_and_schedule_episode_activity,
]


@activity.defn(name="set_series_status")
async def set_series_status(series_id: str, status: str, detail: dict) -> dict:
    return await tasks.set_series_status(series_id, status, detail)

ALL_ACTIVITIES.append(set_series_status)
