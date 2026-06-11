import os
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, AliasChoices

class Settings(BaseSettings):
    google_credentials_file: str = Field(default="credentials.json", validation_alias="GOOGLE_CREDENTIALS_FILE")
    google_token_file: str = Field(default="token.json", validation_alias="GOOGLE_TOKEN_FILE")
    
    google_client_id: Optional[str] = Field(default=None, validation_alias="GOOGLE_CLIENT_ID")
    google_client_secret: Optional[str] = Field(default=None, validation_alias="GOOGLE_CLIENT_SECRET")
    google_project_id: Optional[str] = Field(default=None, validation_alias="GOOGLE_PROJECT_ID")
    
    google_credentials_json: Optional[str] = Field(default=None, validation_alias="GOOGLE_CREDENTIALS_JSON")
    google_token_json: Optional[str] = Field(default=None, validation_alias="GOOGLE_TOKEN_JSON")
    
    mcp_host: str = Field(default="127.0.0.1", validation_alias=AliasChoices("HOST", "MCP_HOST"))
    mcp_port: int = Field(default=8000, validation_alias=AliasChoices("PORT", "MCP_PORT"))
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

# Instantiate the settings to be imported by other modules
settings = Settings()

