from abc import ABC, abstractmethod


class DBAdapter(ABC):
    @abstractmethod
    def setup(self):
        pass

    @abstractmethod
    def find_duplicate(self, vendor_name: str, invoice_number: str) -> bool:
        pass

    @abstractmethod
    def insert_invoice(self, record: dict):
        pass
