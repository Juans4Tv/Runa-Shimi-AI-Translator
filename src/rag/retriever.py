"""RAG - Recuperación de información sobre diccionario + gramática (kichwa_ecuador).

Índice TF-IDF de n-gramas de caracteres (robusto para morfología), con similitud
coseno calculada en GPU (torch.cuda) si está disponible; fallback CPU.

Documentos indexados:
- entradas kichwa->castellano (headword + glosa + ejemplos)
- entradas castellano->kichwa (headword_es + traducciones)
- reglas morfológicas (sufijo -> significado)
- páginas seleccionadas de gramática con paradigmas (evidencia del corpus)

Salida: data/processed/rag/index.pkl + _stats.json
"""
from __future__ import annotations

import json
import pathlib
import pickle
import sys

import numpy as np
import torch
from sklearn.feature_extraction.text import TfidfVectorizer

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "data" / "processed" / "rag"

# Páginas de gramática con paradigmas morfológicos (evidencia en OCR del corpus).
GRAMMAR_PARADIGM_PAGES = list(range(28, 41)) + list(range(16, 31))
RK_MORPH_PAGES = list(range(22, 36))


def load_jsonl(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def build_documents() -> list[dict]:
    docs = []
    # kichwa -> castellano
    for r in load_jsonl(ROOT / "data" / "processed" / "clean" / "entries_kichwa_castellano.jsonl"):
        docs.append({
            "id": f"k2c:{r['page']}:{r['headword']}",
            "text": f"KICHWA {r['headword']}: {r['gloss']} {' '.join(r['examples'])} {'Sin: '+', '.join(r['synonyms']) if r['synonyms'] else ''}".strip(),
            "kind": "diccionario_k2c",
            "headword": r["headword"],
        })
    # castellano -> kichwa
    for r in load_jsonl(ROOT / "data" / "processed" / "clean" / "entries_castellano_kichwa.jsonl"):
        docs.append({
            "id": f"c2k:{r['page']}:{r['headword_es']}",
            "text": f"ESPAÑOL {r['headword_es']}: {', '.join(r['translations_kichwa'])}",
            "kind": "diccionario_c2k",
            "headword": r["headword_es"],
        })
    # reglas morfológicas
    import sys
    sys.path.insert(0, str(ROOT / "src" / "analyzer"))
    from morphology import SUFFIXES
    for suf, cat, meaning, evidence in SUFFIXES:
        docs.append({
            "id": f"morf:-{suf}",
            "text": f"MORFOLOGIA sufijo -{suf} categoria {cat}: {meaning}",
            "kind": "morfologia",
            "headword": f"-{suf}",
        })
    # páginas de gramática con paradigmas
    gram_dir = ROOT / "data" / "interim" / "gramatica_raw"
    for pg in GRAMMAR_PARADIGM_PAGES:
        f = gram_dir / f"page_{pg:03d}.txt"
        if f.exists():
            docs.append({
                "id": f"gram:{pg}",
                "text": "GRAMATICA: " + f.read_text(encoding="utf-8")[:1200],
                "kind": "gramatica",
                "headword": f"gramatica-pag-{pg}",
            })
    # páginas de morfología del RK
    rk_dir = ROOT / "data" / "interim" / "rk_raw"
    for pg in RK_MORPH_PAGES:
        f = rk_dir / f"page_{pg:03d}.txt"
        if f.exists():
            docs.append({
                "id": f"rk_morf:{pg}",
                "text": "GRAMATICA_RK: " + f.read_text(encoding="utf-8")[:1200],
                "kind": "gramatica_rk",
                "headword": f"rk-morf-pag-{pg}",
            })
    return docs


def device() -> torch.device:
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


class Retriever:
    def __init__(self, docs: list[dict], vectorizer: TfidfVectorizer, matrix: np.ndarray):
        self.docs = docs
        self.vectorizer = vectorizer
        self._dev = device()
        # Solo se retiene la versión en el dispositivo (GPU/CPU) para ahorrar RAM.
        self._M = torch.tensor(matrix, dtype=torch.float32).to(self._dev)

    def retrieve(self, query: str, k: int = 5) -> list[dict]:
        q = self.vectorizer.transform([query])
        Q = torch.tensor(q.toarray(), dtype=torch.float32).to(self._dev)
        # coseno: Q @ M.T / (||Q|| * ||M||)
        qn = Q / (Q.norm(dim=1, keepdim=True) + 1e-9)
        Mn = self._M / (self._M.norm(dim=1, keepdim=True) + 1e-9)
        sims = (qn @ Mn.T).squeeze(0).cpu().numpy()
        top = np.argsort(-sims)[:k]
        return [
            {"doc_id": self.docs[i]["id"], "kind": self.docs[i]["kind"],
             "headword": self.docs[i]["headword"], "text": self.docs[i]["text"],
             "score": float(sims[i])}
            for i in top if sims[i] > 0
        ]


def build() -> Retriever:
    OUT.mkdir(parents=True, exist_ok=True)
    docs = build_documents()
    texts = [d["text"] for d in docs]
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=1, sublinear_tf=True)
    matrix = vec.fit_transform(texts).toarray()
    index_path = OUT / "index.pkl"
    with open(index_path, "wb") as f:
        pickle.dump({"docs": docs, "vectorizer": vec, "matrix": matrix}, f)
    stats = {"n_docs": len(docs), "n_features": matrix.shape[1], "kinds": {}}
    for d in docs:
        stats["kinds"][d["kind"]] = stats["kinds"].get(d["kind"], 0) + 1
    (OUT / "_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return Retriever(docs, vec, matrix)


def load() -> Retriever:
    index_path = OUT / "index.pkl"
    if not index_path.exists():
        raise RuntimeError(
            "Índice RAG no encontrado. Ejecuta primero: python -m src.rag.retriever"
            " (reconstruye el índice tras cualquier cambio en los datos)."
        )
    with open(index_path, "rb") as f:
        data = pickle.load(f)
    # Guardia de reproducibilidad: avisar si el nº de documentos cambió respecto
    # a los datos actuales (índice desactualizado).
    current = len(build_documents())
    if current != len(data["docs"]):
        print(
            f"[aviso] Índice RAG desactualizado: {len(data['docs'])} docs guardados, "
            f"{current} en los datos actuales. Reconstruye con: python -m src.rag.retriever",
            file=sys.stderr,
        )
    return Retriever(data["docs"], data["vectorizer"], data["matrix"])


if __name__ == "__main__":
    r = build()
    for q in ["chaki", "¿cómo saludar en la casa?", "caminar"]:
        print("\nQ:", q)
        for hit in r.retrieve(q, 3):
            print("  ", round(hit["score"], 3), hit["kind"], hit["headword"], "|", hit["text"][:60])
