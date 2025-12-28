# queue_mgr.py
import os
import asyncio
import time
import uuid
import logging
from typing import List, Dict
from db import get_list_recipients, create_job, update_job, get_job
from sender import send_batch, send_individual, render_template

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

BATCH_SIZE = int(os.getenv('BATCH_SIZE', '100'))
DELAY_MS = int(os.getenv('DELAY_MS', '3000'))
CONCURRENCY = int(os.getenv('CONCURRENCY', '2'))

logger.info(f"Queue Manager Config: batch_size={BATCH_SIZE}, delay_ms={DELAY_MS}, concurrency={CONCURRENCY}")

_job_queue: asyncio.Queue = asyncio.Queue()
_worker_started = False
_worker_lock = asyncio.Lock()
_semaphore = asyncio.Semaphore(CONCURRENCY)

def chunk(lst, n):
    for i in range(0, len(lst), n):
        yield lst[i:i+n]

async def enqueue_send_job(list_id: str, subject: str, html: str, job_id: str):
    logger.info(f"Enqueueing job {job_id} for list {list_id}, subject: '{subject}'")
    await _job_queue.put((list_id, subject, html, job_id))
    # create job record with status queued - caller should have created job
    await ensure_worker_running()
    logger.info(f"Job {job_id} enqueued, queue size: {_job_queue.qsize()}")

async def ensure_worker_running():
    global _worker_started
    async with _worker_lock:
        if not _worker_started:
            _worker_started = True
            logger.info("Starting worker loop...")
            asyncio.create_task(_worker_loop())

async def _worker_loop():
    logger.info("Worker loop started, waiting for jobs...")
    while True:
        item = await _job_queue.get()
        list_id, subject, html, job_id = item
        logger.info(f"Worker picked up job {job_id}")
        try:
            await _process_job(list_id, subject, html, job_id)
            logger.info(f"Job {job_id} completed successfully")
        except Exception as e:
            logger.error(f"Job {job_id} failed: {e}", exc_info=True)
            update_job(job_id, status='error', error=str(e))
        _job_queue.task_done()

async def _process_job(list_id: str, subject: str, html: str, job_id: str):
    logger.info(f"Processing job {job_id}, fetching recipients for list {list_id}")
    recipients = get_list_recipients(list_id)
    total = len(recipients)
    logger.info(f"Job {job_id}: {total} recipients to send to")
    update_job(job_id, status='running', total=total, sent=0)
    sent = 0
    # Create chunks
    chunks = list(chunk(recipients, BATCH_SIZE))
    logger.info(f"Job {job_id}: split into {len(chunks)} batches of size {BATCH_SIZE}")
    
    for idx, batch in enumerate(chunks):
        logger.info(f"Job {job_id}: processing batch {idx+1}/{len(chunks)} ({len(batch)} recipients)")
        # send batch under concurrency semaphore
        async with _semaphore:
            try:
                # If html contains {{name}} and you need personalization per recipient,
                # consider sending individually. Here we send BCC batch for speed.
                await send_batch(batch, subject, html)
                sent += len(batch)
                update_job(job_id, sent=sent)
                logger.info(f"Job {job_id}: batch {idx+1} sent successfully, total sent: {sent}/{total}")
            except Exception as e:
                logger.warning(f"Job {job_id}: batch {idx+1} failed, falling back to individual sends: {e}")
                # fallback: try individual sends for this batch
                for r in batch:
                    try:
                        await send_individual(r, subject, html)
                        sent += 1
                        update_job(job_id, sent=sent)
                        logger.info(f"Job {job_id}: individual email sent to {r['email']}, total sent: {sent}/{total}")
                    except Exception as e2:
                        # log but continue
                        logger.error(f"Job {job_id}: failed to send to {r['email']}: {e2}")
                        update_job(job_id, error=str(e2))
        # delay between batches
        if idx < len(chunks)-1:
            delay_sec = DELAY_MS / 1000.0
            logger.info(f"Job {job_id}: waiting {delay_sec}s before next batch...")
            await asyncio.sleep(delay_sec)
    
    logger.info(f"Job {job_id}: finished processing, sent {sent}/{total} emails")
    update_job(job_id, status='done', finished_at=int(time.time()))
