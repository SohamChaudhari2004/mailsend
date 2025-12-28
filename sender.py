# sender.py
import os
import asyncio
import logging
from aiosmtplib import SMTP
from email.message import EmailMessage
from typing import List, Dict
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

load_dotenv()  # ensure .env is loaded before any os.environ reads
SMTP_HOST = os.getenv('SMTP_HOST')
SMTP_PORT = int(os.getenv('SMTP_PORT', '587'))
SMTP_USER = os.getenv('SMTP_USER')
SMTP_PASS = os.getenv('SMTP_PASS')
FROM_NAME = os.getenv('FROM_NAME', 'Sender')
FROM_EMAIL = os.getenv('FROM_EMAIL', SMTP_USER)
UNSUBSCRIBE_EMAIL = os.getenv('UNSUBSCRIBE_EMAIL', 'unsubscribe@example.com')

logger.info(f"SMTP Config: host={SMTP_HOST}, port={SMTP_PORT}, user={SMTP_USER}, from={FROM_EMAIL}")

def render_template(html: str, recipient: Dict[str,str]) -> str:
    rendered = html.replace('{{name}}', recipient.get('name','')).replace('{{email}}', recipient['email']) \
               .replace('{{unsubscribe}}', UNSUBSCRIBE_EMAIL)
    logger.debug(f"Rendered template for {recipient['email']}")
    return rendered

async def send_mail_message(message: EmailMessage):
    logger.info(f"Connecting to SMTP server {SMTP_HOST}:{SMTP_PORT}...")
    smtp = SMTP(hostname=SMTP_HOST, port=SMTP_PORT, start_tls=True)
    try:
        await smtp.connect()
        logger.info("Connected successfully, logging in...")
        await smtp.login(SMTP_USER, SMTP_PASS)
        logger.info(f"Logged in, sending message to {message['To']}...")
        resp = await smtp.send_message(message)
        logger.info(f"Message sent successfully: {resp}")
        await smtp.quit()
        return resp
    except Exception as e:
        logger.error(f"Error sending message: {e}", exc_info=True)
        try:
            await smtp.quit()
        except:
            pass
        raise

async def send_batch(recipients: List[Dict[str,str]], subject: str, html: str):
    """
    Send a single message with BCC to recipients.
    """
    recipients_emails = [r['email'] for r in recipients]
    logger.info(f"Sending batch to {len(recipients_emails)} recipients: {', '.join(recipients_emails)}")
    
    msg = EmailMessage()
    msg['From'] = f"{FROM_NAME} <{FROM_EMAIL}>"
    msg['To'] = FROM_EMAIL  # keep to sender
    msg['Subject'] = subject
    msg['List-Unsubscribe'] = f"<mailto:{UNSUBSCRIBE_EMAIL}>"
    msg.set_content("This email requires an HTML-capable email client.")
    msg.add_alternative(html, subtype='html')
    
    logger.info(f"Connecting to SMTP server {SMTP_HOST}:{SMTP_PORT}...")
    smtp = SMTP(hostname=SMTP_HOST, port=SMTP_PORT, start_tls=True)
    try:
        await smtp.connect()
        logger.info("Connected successfully, logging in...")
        await smtp.login(SMTP_USER, SMTP_PASS)
        logger.info(f"Logged in, sending batch message...")
        resp = await smtp.send_message(msg, recipients=recipients_emails)
        logger.info(f"Batch sent successfully: {resp}")
        await smtp.quit()
        return resp
    except Exception as e:
        logger.error(f"Error sending batch: {e}", exc_info=True)
        try:
            await smtp.quit()
        except:
            pass
        raise

async def send_individual(recipient: Dict[str,str], subject: str, html: str):
    logger.info(f"Preparing individual email for {recipient['email']}")
    rendered = render_template(html, recipient)
    msg = EmailMessage()
    msg['From'] = f"{FROM_NAME} <{FROM_EMAIL}>"
    msg['To'] = recipient['email']
    msg['Subject'] = subject
    msg['List-Unsubscribe'] = f"<mailto:{UNSUBSCRIBE_EMAIL}>"
    msg.set_content("This email requires an HTML-capable email client.")
    msg.add_alternative(rendered, subtype='html')
    result = await send_mail_message(msg)
    logger.info(f"Individual email sent to {recipient['email']}")
    return result
