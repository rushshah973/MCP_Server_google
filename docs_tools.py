import logging
from typing import List, Optional
from auth import get_docs_service, get_drive_service
from models import DocumentSummary, DocumentDetails, DocumentOperationResult

logger = logging.getLogger("google_mcp_docs")

def extract_text_from_doc(doc_struct: dict) -> str:
    """Helper to parse a Google Doc's JSON structure into plain text.
    
    Iterates recursively through paragraph elements, table cells, and tables of contents.
    """
    body_content = doc_struct.get('body', {}).get('content', [])
    text_segments = []
    
    def read_structural_elements(elements):
        for value in elements:
            if 'paragraph' in value:
                elements = value.get('paragraph', {}).get('elements', [])
                for elem in elements:
                    if 'textRun' in elem:
                        text_segments.append(elem.get('textRun', {}).get('content', ''))
            elif 'table' in value:
                table = value.get('table', {})
                for row in table.get('tableRows', []):
                    for cell in row.get('tableCells', []):
                        read_structural_elements(cell.get('content', []))
            elif 'tableOfContents' in value:
                toc = value.get('tableOfContents', {})
                read_structural_elements(toc.get('content', []))
                
    read_structural_elements(body_content)
    return "".join(text_segments)

def register_docs_tools(mcp):
    """Register Google Docs and Drive MCP tools with the FastMCP instance."""
    
    @mcp.tool()
    def list_documents() -> List[DocumentSummary]:
        """List recent Google Documents owned or accessed by the user."""
        drive_service = get_drive_service()
        logger.info("Listing recent Google Docs from Google Drive")
        
        # Query for Google Docs mimeType
        query = "mimeType = 'application/vnd.google-apps.document' and trashed = false"
        
        results = drive_service.files().list(
            q=query,
            pageSize=50,
            orderBy="modifiedTime desc",
            fields="files(id, name)"
        ).execute()
        
        files = results.get('files', [])
        return [DocumentSummary(document_id=f['id'], title=f['name']) for f in files]

    @mcp.tool()
    def get_document(document_id: str) -> DocumentDetails:
        """Retrieve the plain text content of a Google Doc by its ID.
        
        Args:
            document_id: The unique Google Doc identifier.
        """
        docs_service = get_docs_service()
        logger.info(f"Fetching Google Doc: {document_id}")
        
        try:
            doc = docs_service.documents().get(documentId=document_id).execute()
            title = doc.get('title', 'Untitled Document')
            content = extract_text_from_doc(doc)
            
            return DocumentDetails(
                document_id=document_id,
                title=title,
                content=content
            )
        except Exception as e:
            logger.error(f"Failed to fetch document {document_id}: {e}")
            raise

    @mcp.tool()
    def create_document(title: str, content: Optional[str] = None) -> DocumentDetails:
        """Create a new Google Doc with an optional initial body content.
        
        Args:
            title: The title of the new document.
            content: Optional initial plain text to write to the document.
        """
        docs_service = get_docs_service()
        logger.info(f"Creating new Google Doc: '{title}'")
        
        try:
            doc = docs_service.documents().create(body={'title': title}).execute()
            doc_id = doc.get('documentId')
            
            if content:
                requests = [{
                    'insertText': {
                        'location': {'index': 1},
                        'text': content
                    }
                }]
                docs_service.documents().batchUpdate(
                    documentId=doc_id,
                    body={'requests': requests}
                ).execute()
                
            return DocumentDetails(
                document_id=doc_id,
                title=title,
                content=content or ""
            )
        except Exception as e:
            logger.error(f"Failed to create document '{title}': {e}")
            raise

    @mcp.tool()
    def update_document(document_id: str, content: str) -> DocumentOperationResult:
        """Overwrite the entire content of a Google Doc.
        
        Args:
            document_id: The unique Google Doc identifier.
            content: The new text content to replace the entire document content.
        """
        docs_service = get_docs_service()
        logger.info(f"Overwriting content for document: {document_id}")
        
        try:
            doc = docs_service.documents().get(documentId=document_id).execute()
            content_list = doc.get('body', {}).get('content', [])
            
            requests = []
            if content_list:
                # endIndex is 1-indexed, but the last index represents final newline.
                end_index = content_list[-1].get('endIndex', 2)
                
                # Delete existing text if document has characters beyond default newline.
                if end_index > 2:
                    requests.append({
                        'deleteContentRange': {
                            'range': {
                                'startIndex': 1,
                                'endIndex': end_index - 1
                            }
                        }
                    })
            
            # Insert the new content
            requests.append({
                'insertText': {
                    'location': {'index': 1},
                    'text': content
                }
            })
            
            docs_service.documents().batchUpdate(
                documentId=document_id,
                body={'requests': requests}
            ).execute()
            
            return DocumentOperationResult(
                document_id=document_id,
                status="SUCCESS"
            )
        except Exception as e:
            logger.error(f"Failed to update document {document_id}: {e}")
            raise

    @mcp.tool()
    def append_document(document_id: str, content: str) -> DocumentOperationResult:
        """Append text content to the end of a Google Doc.
        
        Args:
            document_id: The unique Google Doc identifier.
            content: The plain text content to append.
        """
        docs_service = get_docs_service()
        logger.info(f"Appending content to document: {document_id}")
        
        try:
            doc = docs_service.documents().get(documentId=document_id).execute()
            content_list = doc.get('body', {}).get('content', [])
            
            if not content_list:
                end_index = 1
            else:
                last_element = content_list[-1]
                end_index = last_element.get('endIndex', 2) - 1
                
            requests = [{
                'insertText': {
                    'location': {
                        'index': max(1, end_index)
                    },
                    'text': content
                }
            }]
            
            docs_service.documents().batchUpdate(
                documentId=document_id,
                body={'requests': requests}
            ).execute()
            
            return DocumentOperationResult(
                document_id=document_id,
                status="SUCCESS"
            )
        except Exception as e:
            logger.error(f"Failed to append to document {document_id}: {e}")
            raise
