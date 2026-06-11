import os
import json
import logging
from typing import Optional
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from config import settings

# Setup logging
logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
logger = logging.getLogger("google_mcp_auth")

# Defined scopes covering Gmail, Google Docs, and Google Drive metadata for listing docs
SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive.metadata.readonly"
]

def get_credentials() -> Optional[Credentials]:
    """Retrieve and refresh Google OAuth 2.0 credentials.
    
    If token.json exists (or is passed as GOOGLE_TOKEN_JSON env var), load it and refresh if expired.
    If it does not exist or refresh fails, return None.
    """
    creds = None
    token_file = settings.google_token_file
    
    # 1. Try to load existing credentials
    if settings.google_token_json:
        try:
            token_info = json.loads(settings.google_token_json)
            creds = Credentials.from_authorized_user_info(token_info, SCOPES)
            logger.debug("Successfully loaded credentials from GOOGLE_TOKEN_JSON environment variable.")
        except Exception as e:
            logger.warning(f"Failed to load credentials from GOOGLE_TOKEN_JSON: {e}")
            creds = None
    elif os.path.exists(token_file):
        try:
            creds = Credentials.from_authorized_user_file(token_file, SCOPES)
            logger.debug("Successfully loaded credentials from token file.")
        except Exception as e:
            logger.warning(f"Failed to load credentials from {token_file}: {e}")
            creds = None
            
    # 2. Refresh credentials if expired
    if creds and creds.expired and creds.refresh_token:
        try:
            logger.info("Credentials expired. Refreshing token...")
            creds.refresh(Request())
            # Save refreshed credentials
            try:
                with open(token_file, 'w') as token:
                    token.write(creds.to_json())
                logger.info("Token refreshed and saved successfully to file.")
            except Exception as fe:
                logger.warning(f"Token refreshed successfully, but could not save to file: {fe}")
        except Exception as e:
            logger.error(f"Failed to refresh credentials: {e}")
            creds = None
            
    return creds

def get_gmail_service():
    """Build and return an authenticated Gmail service client."""
    creds = get_credentials()
    if not creds:
        raise RuntimeError(
            "Google Gmail API is not authenticated. Please run the authentication script:\n"
            "  python auth.py\n"
            "to authenticate your Google account and generate the required token.json file."
        )
    return build('gmail', 'v1', credentials=creds)

def get_docs_service():
    """Build and return an authenticated Google Docs service client."""
    creds = get_credentials()
    if not creds:
        raise RuntimeError(
            "Google Docs API is not authenticated. Please run the authentication script:\n"
            "  python auth.py\n"
            "to authenticate your Google account and generate the required token.json file."
        )
    return build('docs', 'v1', credentials=creds)

def get_drive_service():
    """Build and return an authenticated Google Drive service client."""
    creds = get_credentials()
    if not creds:
        raise RuntimeError(
            "Google Drive API is not authenticated. Please run the authentication script:\n"
            "  python auth.py\n"
            "to authenticate your Google account and generate the required token.json file."
        )
    return build('drive', 'v3', credentials=creds)

def run_auth_flow() -> bool:
    """Run interactive OAuth 2.0 flow to authorize user and save token.json."""
    print("Starting Google OAuth 2.0 Authorization Flow...")
    
    # Check if credentials JSON string or direct credentials are in config
    if settings.google_credentials_json:
        try:
            client_config = json.loads(settings.google_credentials_json)
            flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
        except Exception as e:
            print(f"Error parsing GOOGLE_CREDENTIALS_JSON: {e}")
            return False
    elif settings.google_client_id and settings.google_client_secret:
        client_config = {
            "installed": {
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
                "project_id": settings.google_project_id or "google-mcp-project"
            }
        }
        flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
    else:
        # Load from credentials file
        cred_path = settings.google_credentials_file
        if not os.path.exists(cred_path):
            print(
                f"\nError: Client secrets JSON file not found at '{cred_path}'.\n"
                f"Please ensure you place the credentials JSON file downloaded from the\n"
                f"Google Cloud Console at '{cred_path}', or configure the env variables:\n"
                f"  GOOGLE_CREDENTIALS_JSON\n"
                f"  GOOGLE_CLIENT_ID\n"
                f"  GOOGLE_CLIENT_SECRET"
            )
            return False
        flow = InstalledAppFlow.from_client_secrets_file(cred_path, SCOPES)
        
    print("\nA browser window will open shortly to complete authorization.")
    # Run local server on a dynamic port to complete the OAuth redirect
    creds = flow.run_local_server(port=0)
    
    # Save token.json
    token_file = settings.google_token_file
    with open(token_file, 'w') as token:
        token.write(creds.to_json())
        
    print(f"\nAuthorization successful! Token has been written to: {token_file}")
    return True

if __name__ == "__main__":
    import sys
    from dotenv import load_dotenv
    load_dotenv()
    success = run_auth_flow()
    sys.exit(0 if success else 1)
