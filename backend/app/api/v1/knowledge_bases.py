from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.knowledge import (
    ChunkPublic,
    DocumentConfirmRequest,
    DocumentDownloadResponse,
    DocumentPresignRequest,
    DocumentPresignResponse,
    DocumentPublic,
    KnowledgeBaseCreate,
    KnowledgeBasePublic,
)
from app.services import document_service, knowledge_service, storage_service

router = APIRouter(prefix="/knowledge-bases", tags=["knowledge-bases"])


@router.get("", response_model=list[KnowledgeBasePublic])
async def list_kbs(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rows = await knowledge_service.list_knowledge_bases(db, user)
    return [KnowledgeBasePublic.model_validate(r) for r in rows]


@router.post("", response_model=KnowledgeBasePublic, status_code=status.HTTP_201_CREATED)
async def create_kb(
    payload: KnowledgeBaseCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb = await knowledge_service.create_knowledge_base(db, user, payload)
    return KnowledgeBasePublic.model_validate(kb)


@router.get("/{kb_id}", response_model=KnowledgeBasePublic)
async def get_kb(
    kb_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb = await knowledge_service.get_knowledge_base(db, user, kb_id)
    if not kb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge base not found")
    return KnowledgeBasePublic.model_validate(kb)


@router.delete("/{kb_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_kb(
    kb_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await knowledge_service.delete_knowledge_base(db, user, kb_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{kb_id}/documents", response_model=list[DocumentPublic])
async def list_documents(
    kb_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rows = await document_service.list_documents(db, user, kb_id)
    return [DocumentPublic.model_validate(r) for r in rows]


@router.post(
    "/{kb_id}/documents/presign",
    response_model=DocumentPresignResponse,
)
async def presign_document(
    kb_id: str,
    payload: DocumentPresignRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb = await knowledge_service.get_knowledge_base(db, user, kb_id)
    if not kb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge base not found")
    return document_service.build_presign(kb_id, payload)


@router.post(
    "/{kb_id}/documents/confirm",
    response_model=DocumentPublic,
    status_code=status.HTTP_201_CREATED,
)
async def confirm_document(
    kb_id: str,
    payload: DocumentConfirmRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = await document_service.confirm_upload(db, user, kb_id, payload)
    return DocumentPublic.model_validate(doc)


@router.delete(
    "/{kb_id}/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_document(
    kb_id: str,
    document_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await document_service.delete_document(db, user, kb_id, document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{kb_id}/documents/{document_id}/download",
    response_model=DocumentDownloadResponse,
)
async def download_document(
    kb_id: str,
    document_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await document_service.get_document_download(db, user, kb_id, document_id)


@router.get("/{kb_id}/documents/{document_id}/content")
async def get_document_content(
    kb_id: str,
    document_id: str,
    inline: bool = Query(default=False, description="inline preview vs attachment download"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc, data = await document_service.read_document_content(db, user, kb_id, document_id)
    disposition = "inline" if inline else "attachment"
    headers = {
        "Content-Disposition": storage_service.content_disposition_header(
            disposition, doc.filename
        ),
    }
    return Response(content=data, media_type=doc.content_type, headers=headers)


@router.get(
    "/{kb_id}/documents/{document_id}/chunks",
    response_model=list[ChunkPublic],
)
async def list_document_chunks(
    kb_id: str,
    document_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rows = await document_service.list_document_chunks(db, user, kb_id, document_id)
    return [ChunkPublic.model_validate(r) for r in rows]
