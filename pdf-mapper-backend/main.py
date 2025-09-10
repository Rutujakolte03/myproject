# main.py
from fastapi import FastAPI, UploadFile, File, HTTPException, Request, status
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Union, Dict, Any, Optional
import os
import uuid
import shutil
import logging

from db import init_db, insert_annotations, fetch_annotations

# -- App setup ---------------------------------------------------------------
app = FastAPI(title="PDF Field Mapping API")

# CORS (allow all for local development)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ensure DB and uploads folder exist
init_db()
ROOT_DIR = os.path.dirname(__file__)
UPLOADS_DIR = os.path.join(ROOT_DIR, "uploads")
os.makedirs(UPLOADS_DIR, exist_ok=True)

# Serve uploaded PDFs as static files
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")

# simple logger
logger = logging.getLogger("uvicorn.error")


# -- Pydantic models ---------------------------------------------------------
class AnnotationIn(BaseModel):
    process: int
    form_id: int
    field_id: int
    field_name: str
    field_header: Optional[str] = ""
    bbox: Union[List[float], Dict[str, float]]  # [x1,y1,x2,y2] or dict
    page: int
    scale: Optional[float] = 1.0
    field_type: Optional[str] = ""
    metadata: Optional[Dict[str, Any]] = {}


class FetchIn(BaseModel):
    process_id: int
    form_id: int


# -- Routes -----------------------------------------------------------------
@app.get("/")
def read_root():
    return {"message": "PDF Field Mapping API is running. See /docs for Swagger UI."}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/upload-pdf/", status_code=status.HTTP_200_OK)
async def upload_pdf(request: Request, file: UploadFile = File(...)):
    """
    Save uploaded PDF to uploads/ and return pdf_id plus a URL where it can be accessed.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file uploaded")

    pdf_id = str(uuid.uuid4())
    ext = os.path.splitext(file.filename)[1] or ".pdf"
    save_name = f"{pdf_id}{ext}"
    save_path = os.path.join(UPLOADS_DIR, save_name)

    try:
        with open(save_path, "wb") as out_file:
            shutil.copyfileobj(file.file, out_file)
    except Exception as e:
        logger.exception("Failed to save uploaded file")
        raise HTTPException(status_code=500, detail="Failed to save file") from e
    finally:
        try:
            file.file.close()
        except Exception:
            pass

    # direct URL to access PDF
    file_url = f"http://127.0.0.1:8000/uploads/{save_name}"

    return {"pdf_id": pdf_id, "filename": file.filename, "path": save_path, "url": file_url}


@app.post("/api/pdf-annotation-mappings/bulk/", status_code=status.HTTP_200_OK)
async def save_mappings_bulk(items: List[AnnotationIn]):
    """Bulk save a list of annotation mappings."""
    if not items:
        return JSONResponse({"status": "ok", "saved": 0})

    try:
        dict_items = [i.dict() for i in items]
        insert_annotations(dict_items)
    except Exception as e:
        logger.exception("Failed to insert annotations")
        raise HTTPException(status_code=500, detail="Failed to save annotations") from e

    return {"status": "ok", "saved": len(dict_items)}


@app.post("/app_admin/api/fetch-create-table/", status_code=status.HTTP_200_OK)
async def fetch_create_table(payload: FetchIn):
    """Fetch saved annotations for a given process_id and form_id."""
    try:
        results = fetch_annotations(payload.process_id, payload.form_id)
    except Exception as e:
        logger.exception("Failed to fetch annotations")
        raise HTTPException(status_code=500, detail="Failed to fetch annotations") from e

    return results
