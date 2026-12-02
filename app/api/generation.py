import uuid

from fastapi import APIRouter, status

from app.api.common import PaginationParams, file_response
from app.core.deps import CurrentUser, DbSession
from app.schemas.generation import GeneratedDocumentResponse, GenerateRequest, TemplateResponse
from app.services.generation import service as generation_service
from app.services.generation.templates import TEMPLATES

router = APIRouter(tags=["generation"])

MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


@router.get("/templates", response_model=list[TemplateResponse])
def list_templates(user: CurrentUser):
    return [
        TemplateResponse(
            name=t.name,
            category=t.category,
            description=t.description,
            fields=t.schema.model_json_schema(),
            example=t.example,
        )
        for t in TEMPLATES.values()
    ]


@router.post(
    "/documents/generate",
    response_model=GeneratedDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_document(body: GenerateRequest, user: CurrentUser, db: DbSession):
    return generation_service.generate_document(
        db,
        user,
        body.template_name,
        body.data,
        body.output_format,
        language=body.language,
        style=body.style,
    )


@router.get("/documents/generated", response_model=list[GeneratedDocumentResponse])
def list_generated(user: CurrentUser, db: DbSession, page: PaginationParams):
    """Generation history."""
    return generation_service.list_generated(db, user, page.limit, page.offset)


@router.get("/documents/generated/{generated_id}", response_model=GeneratedDocumentResponse)
def get_generated(generated_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return generation_service.get_generated(db, user, generated_id)


@router.get("/documents/generated/{generated_id}/download")
def download_generated(
    generated_id: uuid.UUID, user: CurrentUser, db: DbSession, inline: bool = False
):
    """Download the file. Use `inline=true` to preview a PDF in the browser."""
    generated = generation_service.get_generated(db, user, generated_id)
    filename = f"{generated.template_name}.{generated.format}"
    return file_response(generated.storage_path, MEDIA_TYPES[generated.format], filename, inline)
