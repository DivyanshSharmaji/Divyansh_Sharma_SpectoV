from __future__ import annotations
import re
from dataclasses import asdict, dataclass
from typing import Any
from ..config import settings

@dataclass
class RoutePlan:
    intent: str
    complexity: str
    risk: str
    steps: list[dict[str, Any]]
    retrieval_required: bool
    vision_required: bool
    audio_required: bool
    external_tools: list[str]
    verification_required: bool
    human_approval_required: bool
    model: str
    max_steps: int
    rationale: list[str]

def analyse_and_plan(message: str, file_metas: list[dict], has_images: bool=False) -> RoutePlan:
    text=message.lower()
    suffixes=[str(f.get("filename", "")).lower().rsplit(".",1)[-1] for f in file_metas]
    image_present=has_images or any(x in {"png","jpg","jpeg","webp"} for x in suffixes)
    audio_present=any(x in {"wav","mp3","m4a","ogg","webm"} for x in suffixes)
    has_docs=bool(file_metas)
    order_intent=bool(re.search(r"\b(order|tracking|track|shipment)\b",text) or re.search(r"\bwhere is my delivery\b|\btrack my delivery\b",text))
    return_action=bool(re.search(r"\b(i want to return|return my|return this|request a return|start a return|refund my|request a refund|want a refund|need a refund|replacement|replace|damaged|broken|wrong item|defective)\b",text))
    refund_intent=return_action and not bool(re.search(r"\b(return policy|refund policy|replacement policy)\b",text))
    policy_intent=bool(re.search(r"\b(policy|warranty|return window|shipping|delivery time|delivery timings|how long.*delivery|refund rules)\b",text))
    invoice_intent=bool(re.search(r"\b(invoice|receipt|bill|purchase|amount|total|tax)\b",text))
    document_intent=has_docs and any(x in {"pdf","docx","csv","txt"} for x in suffixes)
    compare_intent=bool(re.search(r"\b(compare|contradict|analyse|analyze|investigate|multiple|summarize|summarise|report)\b",text))
    simple=bool(re.fullmatch(r"\s*(hi|hello|hey|thanks|thank you|good morning|good afternoon|good evening)[!. ]*", text)) or len(text.split()) <= 8 and not any([order_intent,refund_intent,policy_intent,invoice_intent,image_present,has_docs])
    risk="high" if re.search(r"\b(payment dispute|fraud|chargeback|legal|safety|medical|account takeover)\b",text) else ("medium" if refund_intent or order_intent else "low")
    intent="greeting" if simple and re.search(r"\b(hi|hello|hey|thanks|thank)\b",text) else "general_question"
    if refund_intent: intent="damaged_product_replacement" if image_present or "damaged" in text or "broken" in text else "return_or_refund"
    elif order_intent: intent="order_status"
    elif invoice_intent: intent="invoice_question"
    elif document_intent: intent="document_question"
    elif policy_intent: intent="policy_question"
    elif image_present: intent="image_question"
    elif audio_present: intent="audio_message"
    elif compare_intent or len(text.split()) > 45: intent="complex_research"
    elif simple and intent!="greeting": intent="simple_question"

    steps=[]; rationale=[]; tools=[]
    retrieval_required=policy_intent or refund_intent or invoice_intent or document_intent or compare_intent or has_docs
    verification_required=refund_intent or risk=="high" or has_docs or compare_intent or policy_intent or invoice_intent or order_intent or image_present or audio_present
    human_approval=refund_intent or risk=="high"
    vision_required=image_present
    audio_required=audio_present
    complexity="low"
    model=settings.small_model
    if simple:
        steps=[{"node":"small_llm","purpose":"Answer a simple query","required":True}]
        rationale.append("Short, self-contained request; no external evidence or multimodal processing detected.")
    elif intent=="order_status":
        steps=[{"node":"order_lookup","purpose":"Read the authenticated customer's order record","required":True},
               {"node":"small_llm","purpose":"Explain the order result","required":True}]
        tools.append("order_lookup"); rationale.append("Order intent requires a structured order-system lookup.")
        complexity="medium"
    else:
        if audio_required:
            steps.append({"node":"audio_transcription","purpose":"Transcribe the customer voice message locally","required":True}); tools.append("audio_transcription")
            rationale.append("An audio attachment was detected; local speech-to-text is needed.")
        if vision_required:
            steps.append({"node":"vision_analysis","purpose":"Inspect uploaded product image","required":True}); tools.append("vision_analysis")
            rationale.append("An image was attached; visual inspection is required.")
        if (invoice_intent or document_intent) and has_docs:
            steps.append({"node":"document_extraction","purpose":"Extract text and invoice fields from uploaded files","required":True}); tools.append("document_extraction")
        if order_intent or refund_intent:
            steps.append({"node":"order_lookup","purpose":"Check order ownership and status","required":True}); tools.append("order_lookup")
        if retrieval_required:
            steps.append({"node":"knowledge_retrieval","purpose":"Retrieve relevant store policies and uploaded evidence","required":True}); tools.append("knowledge_retrieval")
        complexity="high" if compare_intent or risk=="high" or (vision_required and refund_intent) else "medium"
        if complexity=="high": model=settings.large_model
        steps.append({"node":"response_generation","purpose":"Generate an evidence-grounded customer response","required":True})
        if verification_required:
            steps.append({"node":"answer_verification","purpose":"Check material claims against evidence and tool outputs","required":True})
        rationale.append("Route assembled from detected intent, available attachments, required business tools and risk.")
    if verification_required and not any(s["node"]=="answer_verification" for s in steps):
        steps.append({"node":"answer_verification","purpose":"Check claims before responding","required":True})
    if human_approval:
        steps.append({"node":"human_approval","purpose":"Require an authorised person before financial or replacement action","required":True})
    # Keep a fixed ceiling on graph depth.
    steps=steps[:settings.max_execution_steps]
    return RoutePlan(intent,complexity,risk,steps,retrieval_required,vision_required,audio_required,tools,
                     verification_required,human_approval,model,settings.max_execution_steps,rationale)

def plan_as_dict(plan: RoutePlan): return asdict(plan)

def fixed_pipeline_plan(message: str="", file_metas: list[dict]|None=None, has_images: bool=False) -> RoutePlan:
    # Keep required business tools identical to adaptive mode; only freeze the inference strategy.
    plan=analyse_and_plan(message,file_metas or [],has_images)
    plan.complexity="high"
    plan.model=settings.large_model
    plan.steps=[{"node":"large_llm","purpose":"Fixed baseline always uses the large model","required":True} if s["node"] in {"small_llm","response_generation"} else s for s in plan.steps]
    plan.retrieval_required=True
    plan.verification_required=True
    existing={step["node"] for step in plan.steps}
    if "knowledge_retrieval" not in existing:
        plan.steps.insert(0,{"node":"knowledge_retrieval","purpose":"Baseline always retrieves store knowledge","required":True})
    if "answer_verification" not in existing:
        plan.steps.append({"node":"answer_verification","purpose":"Baseline always verifies","required":True})
    plan.rationale=["Fixed baseline uses the large model and retrieval/verification policy for every request."]
    return plan


def apply_feedback_optimiser(plan: RoutePlan, mode: str="adaptive") -> tuple[RoutePlan, dict]:
    """Use explicit human/customer outcome feedback to make future low-risk routes safer.

    This is a conservative online policy, not an unvalidated model retrain. It only
    escalates a low-risk intent to the large model after >=5 negative outcomes.
    High-risk routes are never downgraded by feedback.
    """
    if mode != "adaptive":
        return plan, {"status":"disabled_for_baseline","samples":0}
    try:
        from ..db import get_db
        with get_db() as conn:
            row=conn.execute("""SELECT COUNT(*) AS n, AVG(CASE WHEN resolved=1 THEN 1.0 ELSE 0.0 END) AS success_rate
                FROM run_feedback f JOIN runs r ON r.id=f.run_id WHERE r.intent=? AND r.mode='adaptive'""",(plan.intent,)).fetchone()
        n=int(row["n"] or 0); rate=float(row["success_rate"] or 0)
    except Exception:
        return plan, {"status":"unavailable","samples":0}
    result={"status":"learning","samples":n,"success_rate":round(rate,3) if n else None,"adjustment":"none"}
    if n >= 5 and rate < 0.80 and plan.risk == "low" and plan.model != settings.large_model:
        plan.model=settings.large_model
        plan.complexity="high"
        plan.steps=[{"node":"large_llm","purpose":"Escalated due to poor historical customer outcome for this intent","required":True} if s["node"] in {"small_llm","response_generation"} else s for s in plan.steps]
        plan.rationale.append(f"Feedback optimiser escalated this intent: {n} outcomes, {rate:.0%} marked resolved.")
        result["adjustment"]="promoted_to_large_model"
    return plan, result
