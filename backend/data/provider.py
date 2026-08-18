from abc import ABC, abstractmethod
import pandas as pd
from typing import Dict, Any

class BaseDataProvider(ABC):
    @abstractmethod
    def fetch_stock_data(self, symbol: str, period: str = "3mo") -> pd.DataFrame:
        pass

    @abstractmethod
    def fetch_sector_data(self, sector_symbol: str = "^NSEI", period: str = "3mo") -> pd.DataFrame:
        pass

    @abstractmethod
    def get_stock_info(self, symbol: str) -> Dict[str, Any]:
        pass
