import chromadb
from chromadb.utils import embedding_functions
import uuid
from app.config import settings


class VectorStore:
    def __init__(self):
        self.client = chromadb.PersistentClient(path=settings.CHROMA_PATH)
        self.ef = embedding_functions.DefaultEmbeddingFunction()
        self.collection = self.client.get_or_create_collection(
            name="entries",
            embedding_function=self.ef,
        )

    def add_entry(self, entry_id: int, content: str, meta: dict) -> str:
        doc_id = str(uuid.uuid4())

        # ChromaDB metadata values must be str/int/float/bool — flatten lists
        flat_meta = {"entry_id": entry_id}
        for k, v in meta.items():
            if isinstance(v, list):
                flat_meta[k] = ", ".join(str(i) for i in v)
            elif isinstance(v, (str, int, float, bool)):
                flat_meta[k] = v

        self.collection.add(
            documents=[content],
            metadatas=[flat_meta],
            ids=[doc_id],
        )
        return doc_id

    def search(self, query: str, n_results: int = 20) -> list[int]:
        total = self.collection.count()
        if total == 0:
            return []

        results = self.collection.query(
            query_texts=[query],
            n_results=min(n_results, total),
        )

        entry_ids = []
        for meta in results["metadatas"][0]:
            entry_ids.append(int(meta["entry_id"]))
        return entry_ids

    def delete_entry(self, embedding_id: str):
        self.collection.delete(ids=[embedding_id])

    def count(self) -> int:
        return self.collection.count()


# Singleton — shared across requests
vector_store = VectorStore()
