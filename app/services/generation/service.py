import logging
import uuid
from typing import Literal

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.core import storage
from app.core.config import get_settings
from app.core.errors import InvalidInputError, NotFoundError, field_errors
from app.models import GeneratedDocument, User
from app.repositories.scoping import get_owned, list_owned
from app.services.generation import renderer
from app.services.generation.templates import LANGUAGES, STYLES, TEMPLATES, TemplateDefinition

logger = logging.getLogger(__name__)

OutputFormat = Literal["docx", "pdf"]
Language = Literal["pt", "en"]
Style = Literal["classic", "modern", "minimal"]


def get_template(name: str) -> TemplateDefinition:
    template = TEMPLATES.get(name)
    if template is None:
        raise NotFoundError(f"Template '{name}' not found", code="template_not_found")
    return template


def validate_template_data(template_name: str, data: dict) -> BaseModel:
    template = get_template(template_name)
    try:
        return template.schema.model_validate(data)
    except ValidationError as exc:
        raise InvalidInputError(
            f"Invalid data for template '{template_name}'",
            code="validation_error",
            errors=field_errors(exc),
        ) from exc


def generate_document(
    db: Session,
    user: User,
    template_name: str,
    data: dict,
    output_format: OutputFormat,
    agent_task_id: uuid.UUID | None = None,
    language: Language = "pt",
    style: Style = "modern",
) -> GeneratedDocument:
    if language not in LANGUAGES:
        raise InvalidInputError(f"Unsupported language '{language}'", code="invalid_input")
    if style not in STYLES:
        raise InvalidInputError(f"Unsupported style '{style}'", code="invalid_input")
    validated = validate_template_data(template_name, data)
    template = get_template(template_name)
    # Includes computed fields (e.g. quotation totals), so the stored data matches the file.
    context = validated.model_dump(mode="json")

    template_path = get_settings().templates_dir / language / template.filename
    content = renderer.render_docx(template_path, context, language, style)
    if output_format == "pdf":
        content = renderer.convert_to_pdf(content)

    generated = GeneratedDocument(
        owner_id=user.id,
        template_name=template_name,
        input_data=context,
        format=output_format,
        language=language,
        style=style,
        storage_path=storage.save_file(content, output_format, folder="generated"),
        source="agent" if agent_task_id else "user",
        agent_task_id=agent_task_id,
    )
    db.add(generated)
    db.commit()
    db.refresh(generated)
    logger.info(
        "Document generated",
        extra={"generated_id": str(generated.id), "template": template_name},
    )
    return generated


def get_generated(db: Session, user: User, generated_id: uuid.UUID) -> GeneratedDocument:
    generated = get_owned(db, GeneratedDocument, generated_id, user)
    if generated is None:
        raise NotFoundError("Generated document not found", code="generated_not_found")
    return generated


def list_generated(db: Session, user: User, limit: int, offset: int) -> list[GeneratedDocument]:
    return list_owned(db, GeneratedDocument, user, limit, offset)
