import base64
import logging
from typing import List, Optional
from email.message import EmailMessage
from bs4 import BeautifulSoup
from auth import get_gmail_service
from models import EmailSummary, EmailDetails, EmailSendResult, DraftResult

logger = logging.getLogger("google_mcp_gmail")

def extract_body(payload: dict) -> tuple[str, str]:
    """Recursively extract plain text and HTML body from a message payload.
    
    Returns:
        tuple: (plain_text_body, html_body)
    """
    body_text = ""
    html_content = ""
    
    def decode_part(part_data):
        # Decode base64url data safely
        return base64.urlsafe_b64decode(part_data.encode('utf-8')).decode('utf-8', errors='ignore')
    
    mime_type = payload.get('mimeType', '')
    body = payload.get('body', {})
    data = body.get('data', '')
    
    if data:
        decoded = decode_part(data)
        if mime_type == 'text/plain':
            body_text += decoded
        elif mime_type == 'text/html':
            html_content += decoded
            
    parts = payload.get('parts', [])
    for part in parts:
        pt, hc = extract_body(part)
        body_text += pt
        html_content += hc
        
    return body_text, html_content

def clean_html_to_text(html_content: str) -> str:
    """Helper to convert HTML to clean plain text using BeautifulSoup."""
    try:
        soup = BeautifulSoup(html_content, 'html.parser')
        for script in soup(["script", "style"]):
            script.decompose()
        text = soup.get_text(separator='\n')
        # Clean up whitespace
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        return '\n'.join(chunk for chunk in chunks if chunk)
    except Exception as e:
        logger.warning(f"Failed to clean HTML to text: {e}")
        return "[HTML body failed to parse]"

def register_gmail_tools(mcp):
    """Register Gmail MCP tools with the FastMCP instance."""
    
    @mcp.tool()
    def list_emails(query: Optional[str] = None, max_results: int = 10) -> List[EmailSummary]:
        """List recent emails from Gmail.
        
        Args:
            query: Optional query to filter emails (e.g., 'is:unread', 'from:boss@example.com').
            max_results: Maximum number of emails to retrieve (default 10, max 100).
        """
        service = get_gmail_service()
        limit = min(max(1, max_results), 100)
        
        logger.info(f"Listing recent emails (query={query}, max_results={limit})")
        
        # 1. Fetch message list (only message IDs and thread IDs returned)
        result = service.users().messages().list(
            userId='me',
            q=query,
            maxResults=limit
        ).execute()
        
        messages = result.get('messages', [])
        summaries = []
        
        # 2. Fetch header metadata for each email sequentially
        for msg in messages:
            try:
                # Optimized metadata fetch containing only required headers
                msg_meta = service.users().messages().get(
                    userId='me',
                    id=msg['id'],
                    format='metadata',
                    metadataHeaders=['From', 'Subject', 'Date']
                ).execute()
                
                headers = msg_meta.get('payload', {}).get('headers', [])
                subject = next((h['value'] for h in headers if h['name'].lower() == 'subject'), '(No Subject)')
                sender = next((h['value'] for h in headers if h['name'].lower() == 'from'), '(No Sender)')
                date = next((h['value'] for h in headers if h['name'].lower() == 'date'), '(No Date)')
                
                summaries.append(EmailSummary(
                    sender=sender,
                    subject=subject,
                    date=date,
                    message_id=msg['id']
                ))
            except Exception as e:
                logger.error(f"Failed to fetch metadata for email {msg['id']}: {e}")
                
        return summaries

    @mcp.tool()
    def get_email(message_id: str) -> EmailDetails:
        """Retrieve the full content of a specific email by ID.
        
        Args:
            message_id: The unique Gmail message ID.
        """
        service = get_gmail_service()
        logger.info(f"Fetching email with ID: {message_id}")
        
        try:
            msg = service.users().messages().get(
                userId='me',
                id=message_id,
                format='full'
            ).execute()
            
            headers = msg.get('payload', {}).get('headers', [])
            subject = next((h['value'] for h in headers if h['name'].lower() == 'subject'), '(No Subject)')
            sender = next((h['value'] for h in headers if h['name'].lower() == 'from'), '(No Sender)')
            date = next((h['value'] for h in headers if h['name'].lower() == 'date'), '(No Date)')
            snippet = msg.get('snippet', '')
            labels = msg.get('labelIds', [])
            
            # Extract plain text and HTML bodies
            body_text, html_body = extract_body(msg.get('payload', {}))
            
            # Fallback to HTML parsing if plain text is empty
            if not body_text.strip() and html_body.strip():
                body_text = clean_html_to_text(html_body)
                
            return EmailDetails(
                message_id=message_id,
                sender=sender,
                subject=subject,
                date=date,
                body=body_text,
                html_body=html_body if html_body.strip() else None,
                snippet=snippet,
                labels=labels
            )
        except Exception as e:
            logger.error(f"Error retrieving email {message_id}: {e}")
            raise

    @mcp.tool()
    def send_email(to: str, subject: str, body: str, html_body: Optional[str] = None) -> EmailSendResult:
        """Send a new email message.
        
        Args:
            to: Recipient email address.
            subject: Email subject.
            body: Plain text content of the email.
            html_body: Optional HTML formatted body content.
        """
        service = get_gmail_service()
        logger.info(f"Sending email to: {to}, subject: '{subject}'")
        
        try:
            message = EmailMessage()
            message['To'] = to
            message['Subject'] = subject
            message.set_content(body)
            
            if html_body:
                message.add_alternative(html_body, subtype='html')
                
            raw_bytes = message.as_bytes()
            encoded_message = base64.urlsafe_b64encode(raw_bytes).decode('utf-8')
            
            sent_msg = service.users().messages().send(
                userId='me',
                body={'raw': encoded_message}
            ).execute()
            
            return EmailSendResult(
                message_id=sent_msg['id'],
                status="SUCCESS"
            )
        except Exception as e:
            logger.error(f"Failed to send email to {to}: {e}")
            raise

    @mcp.tool()
    def search_emails(gmail_query: str) -> List[EmailSummary]:
        """Search emails using Gmail search query syntax (e.g., 'has:attachment', 'newer_than:2d').
        
        Args:
            gmail_query: Gmail search query string.
        """
        # Search is a clean wrapper around list_emails with a required query parameter
        return list_emails(query=gmail_query)

    @mcp.tool()
    def draft_email(to: str, subject: str, body: str) -> DraftResult:
        """Create a new email draft in Gmail.
        
        Args:
            to: Recipient email address.
            subject: Subject line of the draft.
            body: Plain text body of the draft email.
        """
        service = get_gmail_service()
        logger.info(f"Creating draft email for: {to}, subject: '{subject}'")
        
        try:
            message = EmailMessage()
            message['To'] = to
            message['Subject'] = subject
            message.set_content(body)
            
            raw_bytes = message.as_bytes()
            encoded_message = base64.urlsafe_b64encode(raw_bytes).decode('utf-8')
            
            draft_body = {
                'message': {
                    'raw': encoded_message
                }
            }
            
            draft = service.users().drafts().create(
                userId='me',
                body=draft_body
            ).execute()
            
            return DraftResult(
                draft_id=draft['id'],
                message_id=draft.get('message', {}).get('id', ''),
                status="SUCCESS"
            )
        except Exception as e:
            logger.error(f"Failed to create draft for {to}: {e}")
            raise
