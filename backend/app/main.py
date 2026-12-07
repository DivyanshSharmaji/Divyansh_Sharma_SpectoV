from __future__ import annotations
import json, os, uuid
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from .config import settings
from .db import init_db, get_db, utcnow
from .schemas import ChatRequest
from .services.files import ALLOWED, extract_text, chunk_text
from .services.retrieval import add_chunks
from .services.engine import process_chat
from .services.ollama import check_ollama

app=FastAPI(title="NeuroRoute API", version="0.1.0", description="Local-first adaptive customer support inference platform")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173","http://127.0.0.1:5173"],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.on_event("startup")
def startup(): init_db()

@app.get("/api/health")
def health():
    return {"status":"ok","app":settings.app_name,"mode":"local-first demo","tenant_id":settings.tenant_id}

@app.get("/api/models")
async def models():
    status=await check_ollama()
    return {"ollama":status,"configured":{"small":settings.small_model,"large":settings.large_model,"vision":settings.vision_model},
            "fallback_mode":not status["available"]}

async def _save_upload(file: UploadFile, kind: str, customer_id: str|None):
    name=Path(file.filename or "upload.bin").name
    suffix=Path(name).suffix.lower()
    if suffix not in ALLOWED: raise HTTPException(415,f"Unsupported file type: {suffix or 'unknown'}")
    content=await file.read()
    if len(content)>settings.max_upload_mb*1024*1024: raise HTTPException(413,f"File exceeds {settings.max_upload_mb} MB limit")
    fid="file-"+uuid.uuid4().hex[:12]
    stored=Path(settings.upload_dir)/(fid+suffix)
    stored.write_bytes(content)
    text=extract_text(str(stored),name)
    with get_db() as conn:
        conn.execute("""INSERT INTO uploaded_files(id,tenant_id,customer_id,filename,content_type,stored_path,extracted_text,kind,created_at)
                     VALUES(?,?,?,?,?,?,?,?,?)""",
                     (fid,settings.tenant_id,customer_id,name,file.content_type or "application/octet-stream",str(stored),text,kind,utcnow()))
    # Knowledge-base files are indexed for all customers in this demo tenant.
    if kind=="knowledge" and text.strip():
        add_chunks(settings.tenant_id,fid,name,chunk_text(text))
    return {"id":fid,"filename":name,"content_type":file.content_type,"kind":kind,
            "extracted_characters":len(text),"text_extracted":bool(text.strip()),
            "vision_candidate":suffix in {".png",".jpg",".jpeg",".webp"},
            "audio_candidate":suffix in {".wav",".mp3",".m4a",".ogg",".webm"}}

@app.post("/api/upload")
async def upload(file: UploadFile=File(...), customer_id: str=Form(default="cust_001")):
    with get_db() as conn:
        ok=conn.execute("SELECT 1 FROM customers WHERE id=? AND tenant_id=?",(customer_id,settings.tenant_id)).fetchone()
    if not ok: raise HTTPException(403,"Unknown demo customer")
    return await _save_upload(file,"attachment",customer_id)

@app.post("/api/admin/knowledge")
async def upload_knowledge(file: UploadFile=File(...)):
    return await _save_upload(file,"knowledge",None)

@app.get("/api/admin/knowledge")
def list_knowledge():
    with get_db() as conn:
        rows=conn.execute("SELECT id,filename,content_type,created_at,extracted_text FROM uploaded_files WHERE tenant_id=? AND kind='knowledge' ORDER BY created_at DESC",(settings.tenant_id,)).fetchall()
    return [{"id":r["id"],"filename":r["filename"],"content_type":r["content_type"],"created_at":r["created_at"],"extracted_characters":len(r["extracted_text"])} for r in rows]

@app.delete("/api/admin/knowledge/{file_id}")
def delete_knowledge(file_id: str):
    with get_db() as conn:
        row=conn.execute("SELECT stored_path FROM uploaded_files WHERE id=? AND tenant_id=? AND kind='knowledge'",(file_id,settings.tenant_id)).fetchone()
        if not row: raise HTTPException(404,"Knowledge file not found")
        conn.execute("DELETE FROM document_chunks WHERE file_id=? AND tenant_id=?",(file_id,settings.tenant_id))
        conn.execute("DELETE FROM document_fts WHERE file_id=? AND tenant_id=?",(file_id,settings.tenant_id))
        conn.execute("DELETE FROM uploaded_files WHERE id=?",(file_id,))
    try: Path(row["stored_path"]).unlink(missing_ok=True)
    except Exception: pass
    return {"deleted":True,"id":file_id}

@app.post("/api/chat")
async def chat(payload: ChatRequest):
    with get_db() as conn:
        ok=conn.execute("SELECT 1 FROM customers WHERE id=? AND tenant_id=?",(payload.customer_id,settings.tenant_id)).fetchone()
    if not ok: raise HTTPException(403,"Unknown demo customer")
    return await process_chat(payload.message,payload.customer_id,payload.conversation_id,payload.file_ids,"adaptive")

@app.post("/api/benchmark/run")
async def run_benchmark():
    cases=[
      {"name":"Greeting","query":"Hi there","expected":["hello","help"]},
      {"name":"Shipping policy","query":"How long does standard shipping take?","expected":["3 to 7","3-7","business days"]},
      {"name":"Return policy","query":"What is the return window?","expected":["10 calendar days","10 days"]},
      {"name":"Order tracking","query":"Where is my order NR-1002?","expected":["nr-1002","in transit","trk-884202"]},
      {"name":"Replacement request","query":"My product arrived damaged. I want a replacement for order NR-1001.","expected":["replacement","review"]},
    ]
    results=[]
    for idx,case in enumerate(cases):
        adaptive=await process_chat(case["query"],settings.customer_id,None,[],"adaptive",allow_business_actions=False)
        fixed=await process_chat(case["query"],settings.customer_id,None,[],"fixed",allow_business_actions=False)
        def score(answer):
            text=answer.lower()
            return 1 if any(k in text for k in case["expected"]) else 0
        results.append({"case":case["name"],
          "adaptive":{"pass":bool(score(adaptive["answer"])),"latency_ms":adaptive["metrics"]["latency_ms"],"tokens":adaptive["metrics"]["total_tokens"],"confidence":adaptive["confidence"],"route":adaptive["route"].get("steps",[])},
          "fixed":{"pass":bool(score(fixed["answer"])),"latency_ms":fixed["metrics"]["latency_ms"],"tokens":fixed["metrics"]["total_tokens"],"confidence":fixed["confidence"]}})
    a_pass=sum(x["adaptive"]["pass"] for x in results); f_pass=sum(x["fixed"]["pass"] for x in results)
    a_lat=sum(x["adaptive"]["latency_ms"] for x in results)/len(results); f_lat=sum(x["fixed"]["latency_ms"] for x in results)/len(results)
    a_tok=sum(x["adaptive"]["tokens"] for x in results)/len(results); f_tok=sum(x["fixed"]["tokens"] for x in results)/len(results)
    return {"note":"Small smoke benchmark with keyword-based rubric. Use a larger human-reviewed test set for formal accuracy claims.",
            "cases":results,"summary":{"adaptive_pass_rate":a_pass/len(results),"fixed_pass_rate":f_pass/len(results),
            "adaptive_avg_latency_ms":round(a_lat,1),"fixed_avg_latency_ms":round(f_lat,1),
            "adaptive_avg_tokens":round(a_tok,1),"fixed_avg_tokens":round(f_tok,1)}}

@app.get("/api/orders")
def orders(customer_id: str=Query(default="cust_001")):
    with get_db() as conn:
        rows=conn.execute("SELECT id,product,status,order_date,delivery_date,amount,tracking_code FROM orders WHERE tenant_id=? AND customer_id=? ORDER BY order_date DESC",(settings.tenant_id,customer_id)).fetchall()
    return [dict(r) for r in rows]

@app.get("/api/tickets")
def tickets(status: str|None=None):
    with get_db() as conn:
        if status:
            rows=conn.execute("SELECT * FROM support_tickets WHERE tenant_id=? AND status=? ORDER BY created_at DESC",(settings.tenant_id,status)).fetchall()
        else:
            rows=conn.execute("SELECT * FROM support_tickets WHERE tenant_id=? ORDER BY created_at DESC",(settings.tenant_id,)).fetchall()
    return [dict(r) for r in rows]

@app.post("/api/tickets/{ticket_id}/decision")
def ticket_decision(ticket_id: str, decision: str=Query(..., pattern="^(approve|reject)$")):
    new_status="approved_for_processing" if decision=="approve" else "rejected"
    with get_db() as conn:
        row=conn.execute("SELECT id FROM support_tickets WHERE id=? AND tenant_id=?",(ticket_id,settings.tenant_id)).fetchone()
        if not row: raise HTTPException(404,"Ticket not found")
        conn.execute("UPDATE support_tickets SET status=?,updated_at=? WHERE id=?",(new_status,utcnow(),ticket_id))
    return {"id":ticket_id,"status":new_status,"note":"Demo approval only; no payment or shipment provider is connected."}

@app.post("/api/runs/{run_id}/feedback")
def run_feedback(run_id: str, resolved: bool=Query(...), note: str=Query(default="")):
    with get_db() as conn:
        row=conn.execute("SELECT id FROM runs WHERE id=? AND tenant_id=?",(run_id,settings.tenant_id)).fetchone()
        if not row: raise HTTPException(404,"Run not found")
        conn.execute("INSERT OR REPLACE INTO run_feedback(run_id,resolved,note,created_at) VALUES(?,?,?,?)",
                     (run_id,int(resolved),note[:500],utcnow()))
    return {"run_id":run_id,"resolved":resolved,"message":"Outcome feedback saved; future low-risk routing can learn from this result."}

@app.get("/api/metrics")
def metrics():
    with get_db() as conn:
        totals=conn.execute("SELECT COUNT(*) n,AVG(latency_ms) latency,AVG(tokens) tokens,AVG(confidence) confidence,SUM(escalated) escalated FROM runs WHERE tenant_id=?",(settings.tenant_id,)).fetchone()
        adaptive=conn.execute("SELECT COUNT(*) n,AVG(latency_ms) latency,AVG(tokens) tokens,AVG(confidence) confidence,AVG(api_cost_usd) api_cost FROM runs WHERE tenant_id=? AND mode='adaptive'",(settings.tenant_id,)).fetchone()
        fixed=conn.execute("SELECT COUNT(*) n,AVG(latency_ms) latency,AVG(tokens) tokens,AVG(confidence) confidence,AVG(api_cost_usd) api_cost FROM runs WHERE tenant_id=? AND mode='fixed'",(settings.tenant_id,)).fetchone()
        tickets_n=conn.execute("SELECT COUNT(*) FROM support_tickets WHERE tenant_id=?",(settings.tenant_id,)).fetchone()[0]
        pending=conn.execute("SELECT COUNT(*) FROM support_tickets WHERE tenant_id=? AND status='pending_approval'",(settings.tenant_id,)).fetchone()[0]
        recent=conn.execute("SELECT id,intent,model_calls,tokens,latency_ms,confidence,escalated,mode,created_at FROM runs WHERE tenant_id=? ORDER BY created_at DESC LIMIT 20",(settings.tenant_id,)).fetchall()
        feedback=conn.execute("SELECT COUNT(*) n,AVG(resolved) rate FROM run_feedback f JOIN runs r ON r.id=f.run_id WHERE r.tenant_id=?",(settings.tenant_id,)).fetchone()
    def pack(row): return {"count":row["n"],"avg_latency_ms":round(row["latency"] or 0,1),"avg_tokens":round(row["tokens"] or 0,1),"avg_confidence":round(row["confidence"] or 0,3),"avg_api_cost_usd":round(row["api_cost"] or 0,4)}
    return {"total_runs":totals["n"],"avg_latency_ms":round(totals["latency"] or 0,1),"avg_tokens":round(totals["tokens"] or 0,1),
            "avg_confidence":round(totals["confidence"] or 0,3),"escalations":totals["escalated"] or 0,
            "tickets":tickets_n,"pending_approval":pending,"feedback_count":feedback["n"],"customer_resolution_feedback_rate":round(feedback["rate"] or 0,3),"adaptive":pack(adaptive),"fixed":pack(fixed),"recent_runs":[dict(r) for r in recent],
            "api_cost_usd":0.0,"cost_note":"Local models: no hosted model API charges; local hardware/electricity are not estimated."}

@app.get("/api/conversations/{conversation_id}")
def conversation(conversation_id: str):
    with get_db() as conn:
        rows=conn.execute("SELECT role,content,created_at FROM messages WHERE conversation_id=? ORDER BY id",(conversation_id,)).fetchall()
    if not rows: raise HTTPException(404,"Conversation not found")
    return [dict(r) for r in rows]

# Serve built frontend when `frontend/dist` exists (single-origin production mode).
FRONTEND_DIST=Path(__file__).resolve().parents[2]/"frontend"/"dist"
if FRONTEND_DIST.exists():
    app.mount("/",StaticFiles(directory=str(FRONTEND_DIST),html=True),name="frontend")
