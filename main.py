# main.py
import os
import time
import uuid
import logging
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import csv, io
from db import init_db, save_list, create_job, list_jobs, get_job
from queue_mgr import enqueue_send_job, ensure_worker_running
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

load_dotenv()

app = FastAPI()
init_db()
app.mount("/static", StaticFiles(directory="static"), name="static")

logger.info("FastAPI app initialized, static files mounted")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/", response_class=HTMLResponse)
async def index():
    return FileResponse("static/index.html")

@app.post("/api/upload")
async def upload_csv(csvfile: UploadFile = File(...)):
    logger.info(f"Received CSV upload: {csvfile.filename}")
    # parse CSV into recipients array
    content = (await csvfile.read()).decode('utf-8').strip()
    if not content:
        logger.warning("Empty CSV file received")
        return {"error": "empty file"}
    rdr = csv.reader(io.StringIO(content))
    recipients = []
    for row in rdr:
        if not row: continue
        email = row[0].strip()
        name = row[1].strip() if len(row) > 1 else ""
        if email:
            recipients.append({"email": email, "name": name})
    list_id = str(uuid.uuid4())
    save_list(list_id, recipients, int(time.time()))
    logger.info(f"Saved list {list_id} with {len(recipients)} recipients")
    return {"listId": list_id, "count": len(recipients)}

@app.post("/api/send")
async def start_send(listId: str = Form(...), subject: str = Form(...), html: str = Form(...)):
    logger.info(f"Received send request for list {listId}, subject: '{subject}'")
    # create job record
    job_id = str(uuid.uuid4())
    job = {
        'id': job_id,
        'list_id': listId,
        'subject': subject,
        'html': html,
        'status': 'queued',
        'created_at': int(time.time()),
        'total': 0,
        'sent': 0
    }
    create_job(job)
    logger.info(f"Created job {job_id}")
    # enqueue in queue manager
    await enqueue_send_job(listId, subject, html, job_id)
    logger.info(f"Job {job_id} enqueued successfully")
    return {"jobId": job_id}

@app.get("/api/jobs")
async def get_jobs():
    logger.debug("Fetching all jobs")
    return list_jobs()

@app.get("/api/job/{job_id}")
async def job_status(job_id: str):
    logger.debug(f"Fetching status for job {job_id}")
    j = get_job(job_id)
    return j or {}

# serve static files for app.js etc.
