from typing import List, Optional
from pydantic import BaseModel, Field

class EmailSummary(BaseModel):
    """Summarized information about a single email."""
    sender: str = Field(description="The sender of the email (From header)")
    subject: str = Field(description="The subject line of the email")
    date: str = Field(description="The date/time when the email was sent/received")
    message_id: str = Field(description="The unique Gmail message ID")

class EmailDetails(BaseModel):
    """Detailed information about an email, including body content."""
    message_id: str = Field(description="The unique Gmail message ID")
    sender: str = Field(description="The sender of the email")
    subject: str = Field(description="The subject of the email")
    date: str = Field(description="The date the email was received")
    body: str = Field(description="The plain-text body of the email")
    html_body: Optional[str] = Field(None, description="The HTML body of the email if available")
    snippet: str = Field(description="A short preview snippet of the email")
    labels: List[str] = Field(default_factory=list, description="Labels associated with this message")

class EmailSendResult(BaseModel):
    """Result status of sending an email."""
    message_id: str = Field(description="The sent message ID")
    status: str = Field(description="Status message (e.g., 'SUCCESS')")

class DraftResult(BaseModel):
    """Result of creating an email draft."""
    draft_id: str = Field(description="The unique draft ID")
    message_id: str = Field(description="The message ID associated with the draft")
    status: str = Field(description="Status message")

class DocumentSummary(BaseModel):
    """Summary of a Google Document."""
    document_id: str = Field(description="The unique Google Document/File ID")
    title: str = Field(description="The title of the document")

class DocumentDetails(BaseModel):
    """Detailed representation of a Google Document's contents."""
    document_id: str = Field(description="The Google Document ID")
    title: str = Field(description="The title of the document")
    content: str = Field(description="The full body text of the document")

class DocumentOperationResult(BaseModel):
    """Result of a write or append operation on a document."""
    document_id: str = Field(description="The Google Document ID")
    status: str = Field(description="Status of the operation (e.g., 'SUCCESS')")
