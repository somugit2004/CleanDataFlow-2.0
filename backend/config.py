import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    PROJECT_NAME: str = "CleanDataFlow Terminal 2.0 Backend"
    VERSION: str = "2.4.0"
    YFINANCE_ENABLED: bool = os.getenv("YFINANCE_ENABLED", "true").lower() == "true"
    NSE_API_KEY: str = os.getenv("NSE_API_KEY", "")
    BSE_API_KEY: str = os.getenv("BSE_API_KEY", "")
    DATA_PROVIDER: str = os.getenv("DATA_PROVIDER", "yfinance")
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./analysis_storage.db")
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))

settings = Settings()
