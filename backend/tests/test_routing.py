from app.services.routing import analyse_and_plan
from app.services.files import chunk_text

def test_simple_request_uses_small_model():
    plan=analyse_and_plan("Hi there",[])
    assert plan.complexity=="low"
    assert plan.steps[0]["node"]=="small_llm"

def test_order_request_adds_order_tool():
    plan=analyse_and_plan("Where is my order NR-1002?",[])
    assert "order_lookup" in plan.external_tools
    assert plan.intent=="order_status"

def test_damage_image_request_adds_vision_and_human_approval():
    plan=analyse_and_plan("My laptop is damaged, please replace it",[{"filename":"damage.jpg"}],True)
    nodes=[s["node"] for s in plan.steps]
    assert plan.vision_required
    assert "vision_analysis" in nodes
    assert plan.human_approval_required

def test_policy_query_uses_retrieval_and_verification():
    plan=analyse_and_plan("What is the return policy?",[])
    nodes=[s["node"] for s in plan.steps]
    assert plan.retrieval_required and plan.verification_required
    assert "knowledge_retrieval" in nodes

def test_chunk_text_overlap():
    chunks=chunk_text("word "*500, size=300, overlap=30)
    assert len(chunks)>1
    assert all(chunks)


def test_audio_attachment_selects_transcription():
    plan=analyse_and_plan("Please review this voice note", [{"filename":"voice.m4a"}])
    assert plan.audio_required
    assert "audio_transcription" in [step["node"] for step in plan.steps]


def test_fixed_pipeline_uses_large_model_for_greeting():
    from app.services.routing import fixed_pipeline_plan
    from app.config import settings
    plan=fixed_pipeline_plan("Hi there", [])
    assert plan.model == settings.large_model
    assert "large_llm" in [step["node"] for step in plan.steps]
