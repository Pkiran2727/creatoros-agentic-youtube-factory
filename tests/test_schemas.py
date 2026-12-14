import pytest
from pydantic import ValidationError

from app.schemas import EpisodeSpec, SeriesPlan


def build_episodes():
    return [
        EpisodeSpec(
            episode_number=i,
            title=f"Episode {i}: A distinct technical topic",
            learning_outcome=f"By the end, learners can independently implement capability number {i}.",
            key_concepts=[f"concept-{i}-a", f"concept-{i}-b"],
            practical_demo=f"Build and verify a practical demonstration for capability number {i}.",
            differentiation_note=f"This episode focuses on capability {i}, distinct from all other episodes.",
        ).model_dump(mode="json")
        for i in range(1, 11)
    ]


def test_series_plan_requires_exactly_ten_episodes():
    data = {
        "series_title": "A useful technical learning series",
        "series_description": "A detailed series description that explains the learning journey, practical outcomes, cumulative project and target audience for all ten videos.",
        "target_audience": "Python developers learning agentic systems",
        "project_thread": "One practical project evolves across all ten episodes.",
        "technical_version_policy": "Verify current APIs against official docs before scripting.",
        "episodes": build_episodes(),
    }
    plan = SeriesPlan.model_validate(data)
    assert len(plan.episodes) == 10
    assert [episode.episode_number for episode in plan.episodes] == list(range(1, 11))


def test_series_plan_rejects_duplicate_titles():
    episodes = build_episodes()
    episodes[1]["title"] = episodes[0]["title"]
    data = {
        "series_title": "A useful technical learning series",
        "series_description": "A detailed series description that explains the learning journey, practical outcomes, cumulative project and target audience for all ten videos.",
        "target_audience": "Python developers learning agentic systems",
        "project_thread": "One practical project evolves across all ten episodes.",
        "technical_version_policy": "Verify current APIs against official docs before scripting.",
        "episodes": episodes,
    }
    with pytest.raises(ValidationError):
        SeriesPlan.model_validate(data)
