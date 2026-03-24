from pymilvus import Collection, CollectionSchema, DataType, FieldSchema, connections, utility

from app.core.config import settings

DEFAULT_COLLECTION = "literature_embeddings"


def connect_milvus() -> None:
    connections.connect(alias="default", host=settings.milvus_host, port=settings.milvus_port)


def ensure_default_collection(dim: int = 1024) -> Collection:
    connect_milvus()
    if utility.has_collection(DEFAULT_COLLECTION):
        collection = Collection(DEFAULT_COLLECTION)
        collection.load()
        return collection

    fields = [
        FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=True),
        FieldSchema(name="doc_id", dtype=DataType.VARCHAR, max_length=128),
        FieldSchema(name="chunk_text", dtype=DataType.VARCHAR, max_length=8192),
        FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=dim),
    ]
    schema = CollectionSchema(fields=fields, description="ResearchHub literature embeddings")
    collection = Collection(name=DEFAULT_COLLECTION, schema=schema)
    index_params = {
        "metric_type": "COSINE",
        "index_type": "HNSW",
        "params": {"M": 16, "efConstruction": 200},
    }
    collection.create_index(field_name="embedding", index_params=index_params)
    collection.load()
    return collection
