from google.genai import types
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import User
from app.services.citation_service import format_context_prompt
from app.services.embedding_service import embed_text, get_genai_client
from app.services.qdrant_service import search
from app.services.retrieval_service import retrieve_authorized_chunks

SYSTEM_INSTRUCTION = """You are an intelligent, precise enterprise RAG assistant.
Your task is to answer the user's question accurately using ONLY the provided context sources.

Guidelines:
1. Base your answer strictly on the context provided. Do not fabricate or extrapolate beyond what the sources state.
2. If the provided context does not contain enough information to answer the question, state clearly: "Based on the provided documents, I could not find information to answer this question."
3. Cite the relevant source numbers within your answer using bracket notation like [Source 1], [Source 2] where appropriate.
4. Keep the response clear, structured, and easy to read with bullet points or paragraphs where helpful.
"""


def answer_question(
    question: str,
    db: Session,
    user: User | None = None,
    document_id: str | None = None,
    top_k: int | None = None,
) -> dict:
    """
    RAG pipeline:
    1. Retrieve authorized chunks from Qdrant vector search + PostgreSQL ACL check.
    2. Format prompt context and citation metadata.
    3. Generate grounded answer using Gemini.
    4. Return answer and structured citations.
    """
    eff_tenant = str(user.tenant_id if user and getattr(user, "tenant_id", None) else settings.default_tenant_id)
    if user:
        try:
            from app.routers.chat import check_document_payload_access
            raw_pts = search(
                vector=embed_text(question),
                limit=5,
                tenant_id=eff_tenant,
                principal_keys=None,
                document_id=document_id,
            )
            for pt in (raw_pts or [])[:3]:
                if (pt.score or 0) >= 0.35:
                    p = pt.payload or {}
                    if (p.get("is_temporary") or p.get("source") in ("temp_user", "temp_team")) and not document_id:
                        if p.get("source") == "temp_user" and str(p.get("uploaded_by_email") or "").strip().lower() != user.email.strip().lower():
                            continue
                        if p.get("source") == "temp_team":
                            continue
                    if not check_document_payload_access(p, user, db):
                        return {
                            "answer": "you can not access this information.",
                            "sources": [],
                            "citations": [],
                        }
        except Exception:
            pass

    chunks = retrieve_authorized_chunks(
        question=question,
        db=db,
        user=user,
        top_k=top_k or settings.top_k,
        document_id=document_id,
        tenant_id=eff_tenant,
    )

    if not chunks:
        if user:
            try:
                raw_pts = search(
                    vector=embed_text(question),
                    limit=3,
                    tenant_id=eff_tenant,
                    principal_keys=None,
                    document_id=document_id,
                )
                if raw_pts and (raw_pts[0].score or 0) >= 0.35:
                    p = raw_pts[0].payload or {}
                    if not (p.get("is_temporary") or p.get("source") in ("temp_user", "temp_team")):
                        return {
                            "answer": "you can not access this information.",
                            "sources": [],
                            "citations": [],
                        }
            except Exception:
                pass

        return {
            "answer": "I could not find any relevant information in your authorized documents to answer your question.",
            "sources": [],
            "citations": [],
        }

    # Select top final_context_k chunks
    selected_chunks = chunks[: settings.final_context_k]
    context_text, citations = format_context_prompt(selected_chunks)

    prompt = (
        f"Context Sources:\n"
        f"{context_text}\n\n"
        f"User Question: {question}\n\n"
        f"Answer:"
    )

    try:
        client = get_genai_client()
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.2,
            ),
        )
        answer_text = response.text if response and response.text else "No response generated."
    except Exception as e:
        print(f"Gemini generation error: {e}. Falling back to extractive answer.")
        answer_text = f"Based on retrieved documents:\n\n" + "\n\n".join(
            f"• {c.text[:250]}... [Source {idx+1}]" for idx, c in enumerate(citations[:3])
        )

    return {
        "answer": answer_text,
        "citations": citations,
        "sources": citations,
    }