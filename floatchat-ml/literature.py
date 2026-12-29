"""Sentence-embedding search over the files in papers/ (txt, md, pdf)."""
import hashlib

import chromadb

import config

PAPERS = config.ROOT / "papers"
CHUNK, OVERLAP = 1000, 150
MAX_DISTANCE = 0.7  # cosine distance; a knob, not yet calibrated on real papers


def collection():
    client = chromadb.PersistentClient(path=str(config.DATA_DIR / "chroma"))
    return client.get_or_create_collection("papers", metadata={"hnsw:space": "cosine"})


def read(path):
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    return path.read_text(errors="replace")


def chunks(text):
    text = " ".join(text.split())
    return [text[i:i + CHUNK] for i in range(0, max(len(text) - OVERLAP, 1), CHUNK - OVERLAP) if text]


def ingest(folder=PAPERS):
    """Re-running gives the same collection: each file's chunks are replaced, removed files dropped."""
    store = collection()
    files = sorted(p for p in folder.glob("*") if p.suffix.lower() in (".txt", ".md", ".pdf"))
    wanted = set()
    for path in files:
        parts = chunks(read(path))
        ids = [hashlib.sha256(f"{path.name}:{i}".encode()).hexdigest() for i in range(len(parts))]
        if parts:
            store.upsert(ids=ids, documents=parts,
                         metadatas=[{"source": path.name, "chunk": i} for i in range(len(parts))])
        wanted.update(ids)
    stale = [i for i in store.get(include=[])["ids"] if i not in wanted]
    if stale:
        store.delete(ids=stale)
    return {"files": len(files), "chunks": len(wanted)}


def search(query, k=3):
    store = collection()
    if not store.count():
        return []
    found = store.query(query_texts=[query], n_results=min(k, store.count()))
    return [{"source": meta["source"], "chunk": meta["chunk"], "text": doc, "distance": round(dist, 3)}
            for doc, meta, dist in zip(found["documents"][0], found["metadatas"][0], found["distances"][0])
            if dist <= MAX_DISTANCE]


if __name__ == "__main__":
    PAPERS.mkdir(exist_ok=True)
    print(ingest())
