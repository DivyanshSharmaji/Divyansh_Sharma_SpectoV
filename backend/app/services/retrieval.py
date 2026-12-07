from __future__ import annotations
import re
from ..db import get_db

STOP={"the","a","an","is","are","what","how","do","i","my","me","we","you","your","to","of","for","and","or","can","please","this","that","it","in","on","with","from","about"}
def terms(text: str):
    return [w for w in re.findall(r"[a-z0-9-]{2,}", text.lower()) if w not in STOP]

def retrieve(query: str, tenant_id: str, file_ids: list[str]|None=None, customer_id: str|None=None, limit: int=5) -> list[dict]:
    file_ids=file_ids or []
    found=[]
    with get_db() as conn:
        # FTS5 first; search is tenant-scoped.
        q=" OR ".join('"'+w.replace('"','')+'"' for w in terms(query)[:12])
        if q:
            try:
                rows=conn.execute("""SELECT source_name,chunk_text,file_id,bm25(document_fts) AS rank
                    FROM document_fts WHERE document_fts MATCH ? AND tenant_id=? ORDER BY rank LIMIT ?""",
                    (q, tenant_id, limit*2)).fetchall()
                found.extend([dict(r) for r in rows])
            except Exception:
                pass
        # Include customer-uploaded attachments explicitly selected in the conversation.
        for fid in file_ids:
            row=conn.execute("SELECT filename,extracted_text FROM uploaded_files WHERE id=? AND tenant_id=? AND customer_id=? AND kind='attachment'", (fid,tenant_id,customer_id or "")).fetchone()
            if row and row["extracted_text"]:
                text=row["extracted_text"]
                found.append({"source_name":row["filename"],"chunk_text":text[:1800],"file_id":fid,"rank":-1})
        # Lexical fallback if FTS query returns nothing.
        if not found:
            words=terms(query)
            rows=conn.execute("SELECT source_name,chunk_text,file_id FROM document_chunks WHERE tenant_id=?",(tenant_id,)).fetchall()
            for r in rows:
                score=sum(1 for w in words if w in r["chunk_text"].lower())
                if score: found.append({**dict(r),"rank":-score})
            found.sort(key=lambda x:x.get("rank",0))
    seen=set(); result=[]
    for row in found:
        key=(row.get("source_name"), row.get("chunk_text"))
        if key not in seen:
            seen.add(key); result.append({"source":row.get("source_name"),"text":row.get("chunk_text"),"file_id":row.get("file_id")})
        if len(result)>=limit: break
    return result

def add_chunks(tenant_id: str, file_id: str, source_name: str, chunks: list[str]):
    with get_db() as conn:
        for chunk in chunks:
            conn.execute("INSERT INTO document_chunks(tenant_id,file_id,source_name,chunk_text) VALUES(?,?,?,?)",
                         (tenant_id,file_id,source_name,chunk))
            conn.execute("INSERT INTO document_fts(chunk_text,source_name,tenant_id,file_id) VALUES(?,?,?,?)",
                         (chunk,source_name,tenant_id,file_id))
