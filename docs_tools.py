import logging
import re
from typing import List, Optional, Tuple, Dict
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

def parse_inline(text: str) -> List[Dict]:
    # Returns a list of dicts: {'text': '...', 'bold': bool, 'italic': bool}
    pattern = re.compile(r'(\*\*\*|___|\*\*|__|\*|_)')
    parts = pattern.split(text)
    
    runs = []
    bold = False
    italic = False
    
    for part in parts:
        if not part:
            continue
        if pattern.match(part):
            if part in ('***', '___'):
                bold = not bold
                italic = not italic
            elif part in ('**', '__'):
                bold = not bold
            elif part in ('*', '_'):
                italic = not italic
        else:
            runs.append({
                'text': part,
                'bold': bold,
                'italic': italic
            })
    return runs

def markdown_to_google_docs_requests(markdown_text: str, start_index: int) -> Tuple[str, List[Dict]]:
    """Parses markdown text and generates plain text and Google Docs API formatting requests.
    
    Supported:
    - Headings: # (HEADING_1) to ###### (HEADING_6)
    - Bullet list: * item, - item, + item
    - Numbered list: 1. item, 2. item, etc.
    - Inline styles: **bold**, *italic*
    """
    lines = markdown_text.splitlines()
    plain_text_parts = []
    requests = []
    
    curr_len = 0
    
    # Regex definitions
    heading_re = re.compile(r'^(#{1,6})\s+(.*)$')
    bullet_re = re.compile(r'^(\s*)([*\-+])\s+(.*)$')
    numbered_re = re.compile(r'^(\s*)(\d+)\.\s+(.*)$')
    
    for i, line in enumerate(lines):
        line_start_pos = curr_len
        
        # Determine paragraph type
        heading_match = heading_re.match(line)
        bullet_match = bullet_re.match(line)
        numbered_match = numbered_re.match(line)
        
        is_list_item = False
        bullet_preset = None
        nesting_level = 0
        heading_level = None
        line_content = line
        
        if heading_match:
            heading_level = len(heading_match.group(1))
            line_content = heading_match.group(2)
        elif bullet_match:
            is_list_item = True
            bullet_preset = "BULLET_DISC_CIRCLE_SQUARE"
            indent_spaces = len(bullet_match.group(1))
            nesting_level = indent_spaces // 2
            line_content = bullet_match.group(3)
        elif numbered_match:
            is_list_item = True
            bullet_preset = "NUMBERED_DECIMAL_ALPHA_ROMAN"
            indent_spaces = len(numbered_match.group(1))
            nesting_level = indent_spaces // 2
            line_content = numbered_match.group(3)
            
        # Append tabs for nesting if it's a list item
        if is_list_item:
            tab_prefix = "\t" * nesting_level
            plain_text_parts.append(tab_prefix)
            curr_len += len(tab_prefix)
            
        # Parse inline formatting for the line content
        runs = parse_inline(line_content)
        for run in runs:
            run_text = run['text']
            run_start = curr_len
            plain_text_parts.append(run_text)
            curr_len += len(run_text)
            run_end = curr_len
            
            # Add text styling request if needed
            if run['bold'] or run['italic']:
                requests.append({
                    'updateTextStyle': {
                        'range': {
                            'startIndex': start_index + run_start,
                            'endIndex': start_index + run_end
                        },
                        'textStyle': {
                            'bold': run['bold'],
                            'italic': run['italic']
                        },
                        'fields': 'bold,italic'
                    }
                })
                
        # Append newline to end the paragraph
        plain_text_parts.append("\n")
        curr_len += 1
        line_end_pos = curr_len
        
        # Apply paragraph-level styling
        if heading_level is not None:
            requests.append({
                'updateParagraphStyle': {
                    'range': {
                        'startIndex': start_index + line_start_pos,
                        'endIndex': start_index + line_end_pos
                    },
                    'paragraphStyle': {
                        'namedStyleType': f"HEADING_{heading_level}"
                    },
                    'fields': 'namedStyleType'
                }
            })
        elif is_list_item:
            requests.append({
                'createParagraphBullets': {
                    'range': {
                        'startIndex': start_index + line_start_pos,
                        'endIndex': start_index + line_end_pos
                    },
                    'bulletPreset': bullet_preset
                }
            })
            
    full_plain_text = "".join(plain_text_parts)
    return full_plain_text, requests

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
    def create_document(title: str, content: Optional[str] = None, parse_markdown: bool = True) -> DocumentDetails:
        """Create a new Google Doc with an optional initial body content.
        
        Args:
            title: The title of the new document.
            content: Optional initial text (markdown supported) to write to the document.
            parse_markdown: If True, parses markdown formatting (headings, lists, bold, italic).
        """
        docs_service = get_docs_service()
        logger.info(f"Creating new Google Doc: '{title}'")
        
        try:
            doc = docs_service.documents().create(body={'title': title}).execute()
            doc_id = doc.get('documentId')
            
            if content:
                if parse_markdown:
                    plain_text, formatting_requests = markdown_to_google_docs_requests(content, 1)
                    requests = [
                        {
                            'insertText': {
                                'location': {'index': 1},
                                'text': plain_text
                            }
                        }
                    ] + formatting_requests
                else:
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
    def update_document(document_id: str, content: str, parse_markdown: bool = True) -> DocumentOperationResult:
        """Overwrite the entire content of a Google Doc.
        
        Args:
            document_id: The unique Google Doc identifier.
            content: The new text content (markdown supported) to replace the entire document content.
            parse_markdown: If True, parses markdown formatting (headings, lists, bold, italic).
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
            if parse_markdown:
                plain_text, formatting_requests = markdown_to_google_docs_requests(content, 1)
                requests.append({
                    'insertText': {
                        'location': {'index': 1},
                        'text': plain_text
                    }
                })
                requests.extend(formatting_requests)
            else:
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
    def append_document(document_id: str, content: str, parse_markdown: bool = True) -> DocumentOperationResult:
        """Append text content (markdown supported) to the end of a Google Doc.
        
        Args:
            document_id: The unique Google Doc identifier.
            content: The text content (markdown supported) to append.
            parse_markdown: If True, parses markdown formatting (headings, lists, bold, italic).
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
                
            if parse_markdown:
                plain_text, formatting_requests = markdown_to_google_docs_requests(content, max(1, end_index))
                requests = [
                    {
                        'insertText': {
                            'location': {
                                'index': max(1, end_index)
                            },
                            'text': plain_text
                        }
                    }
                ] + formatting_requests
            else:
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
