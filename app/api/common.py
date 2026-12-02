from typing import Annotated

from fastapi import Depends, Query
from fastapi.responses import Response

from app.core import storage


class Pagination:
    def __init__(
        self,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> None:
        self.limit = limit
        self.offset = offset


PaginationParams = Annotated[Pagination, Depends()]


def file_response(storage_path: str, media_type: str, filename: str, inline: bool) -> Response:
    disposition = "inline" if inline else "attachment"
    # Strip quotes so the filename cannot break out of the header value.
    safe_name = filename.replace('"', "")
    return Response(
        content=storage.read_file(storage_path),
        media_type=media_type,
        headers={"Content-Disposition": f'{disposition}; filename="{safe_name}"'},
    )
