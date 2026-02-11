import fnmatch
import json
from abc import ABC, abstractmethod
from zipfile import ZipFile


class Insight(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    @abstractmethod
    def description(self) -> str: ...

    @abstractmethod
    def run(self, zip_file: ZipFile) -> None: ...

    @staticmethod
    def read_json(zip_file: ZipFile, path: str) -> dict | list:
        with zip_file.open(path) as f:
            return json.load(f)

    @staticmethod
    def iter_ndjson(zip_file: ZipFile, path: str):
        with zip_file.open(path) as f:
            for line in f:
                line = line.strip()
                if line:
                    yield json.loads(line)

    @staticmethod
    def find_files(zip_file: ZipFile, pattern: str) -> list[str]:
        return [n for n in zip_file.namelist() if fnmatch.fnmatch(n.lower(), pattern.lower())]
