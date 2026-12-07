"""Read, preview and confirm files for the local demonstration company."""

from hashlib import sha256
import json
from pathlib import PurePosixPath

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError
from starlette.concurrency import run_in_threadpool

from app.db.models import ImportBatch
from app.db.session import new_session
from app.import_files import FIELDS, MAX_BYTES, prepare
from app.seed import DEMO_COMPANY_ID

router = APIRouter(prefix="/internal/import-files")


@router.get("")
def history():
    with new_session() as session:
        batches = session.scalars(select(ImportBatch).where(
            ImportBatch.company_id == DEMO_COMPANY_ID,
        ).order_by(ImportBatch.created_at.desc(), ImportBatch.id).limit(100))
        return [{"id": str(batch.id), "filename": batch.filename, "created_at": batch.created_at,
                 "status": batch.status, "report": batch.report} for batch in batches]


def process(filename, data, mapping, save):
    with new_session() as session:
        try:
            return prepare(session, filename, data, mapping, save)
        except (FileExistsError, IntegrityError) as error:
            raise HTTPException(409, "Arquivo duplicado ou registro em conflito.") from error
        except OperationalError as error:
            raise HTTPException(503, "Banco indisponível ou ocupado. Tente novamente.") from error
        except ValueError as error:
            raise HTTPException(422, str(error)) from error


@router.post("/{action}")
async def upload(action: str, request: Request):
    if request.headers.get("origin") not in (None, "http://127.0.0.1:3001", "http://localhost:3001"):
        raise HTTPException(403, "Origem do envio inválida.")
    if action not in ("preview", "confirm"):
        raise HTTPException(404, "Operação indisponível.")
    filename = request.query_params.get("filename", "")
    if not filename or len(filename) > 240 or filename != PurePosixPath(filename).name or "\\" in filename:
        raise HTTPException(422, "Nome de arquivo inválido.")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "O arquivo ultrapassa 2 MiB.")
        data.extend(chunk)
    if not data:
        raise HTTPException(422, "O arquivo está vazio.")
    mapping = None
    if "mapping" in request.query_params:
        try:
            mapping = json.loads(request.query_params["mapping"])
            if not isinstance(mapping, dict) or any(
                key not in FIELDS or type(index) is not int or not 0 <= index < 40
                for key, index in mapping.items()
            ):
                raise ValueError
            if len(set(mapping.values())) != len(mapping):
                raise ValueError
        except ValueError:
            raise HTTPException(422, "Mapeamento de colunas inválido.") from None
    save = action == "confirm"
    if save and (mapping is None or request.query_params.get("fingerprint") != "sha256:" + sha256(data).hexdigest()):
        raise HTTPException(409, "Atualize a prévia antes de confirmar.")
    return await run_in_threadpool(process, filename, bytes(data), mapping, save)
