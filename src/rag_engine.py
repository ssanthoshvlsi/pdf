from pathlib import Path
from typing import Callable, List, Dict, Any

import chromadb
import ollama

from config import DB_DIR, DEFAULT_LLM_MODEL, DEFAULT_EMBED_MODEL, TOP_K_RESULTS, configure_tesseract
from ingestion import scan_folder_for_pdfs, extract_pdf_chunks


class LocalRAGEngine:
    def __init__(self, llm_model: str = DEFAULT_LLM_MODEL, embed_model: str = DEFAULT_EMBED_MODEL):
        self.llm_model = llm_model
        self.embed_model = embed_model
        self.ocr_available = configure_tesseract()

        self.client = chromadb.PersistentClient(path=str(DB_DIR))
        self.collection = self.client.get_or_create_collection(
            name="pdf_knowledge_base",
            metadata={"hnsw:space": "cosine"},
        )

    def check_ollama_health(self) -> tuple[bool, str]:
        try:
            models_resp = ollama.list()
            installed = [m.model for m in models_resp.models]
            return True, f"Connected to Ollama. Available models: {', '.join(installed) if installed else 'None'}"
        except Exception as e:
            return False, f"Ollama is not reachable ({e}). Please start Ollama first."

    def get_indexed_count(self) -> int:
        return self.collection.count()

    def clear_index(self) -> None:
        self.client.delete_collection("pdf_knowledge_base")
        self.collection = self.client.get_or_create_collection(
            name="pdf_knowledge_base",
            metadata={"hnsw:space": "cosine"},
        )

    def _embed_texts(self, texts: List[str]) -> List[List[float]]:
        response = ollama.embed(model=self.embed_model, input=texts)
        return response["embeddings"]

    def index_folder(
        self,
        folder_path: str,
        progress_callback: Callable[[int, int, str], None] | None = None,
    ) -> int:
        pdfs = scan_folder_for_pdfs(folder_path)
        total_files = len(pdfs)
        total_chunks_added = 0

        for idx, pdf_path in enumerate(pdfs):
            if progress_callback:
                progress_callback(idx, total_files, f"Reading {pdf_path.name}...")

            records = extract_pdf_chunks(
                pdf_path,
                ocr_available=self.ocr_available,
                status_callback=lambda msg: progress_callback(idx, total_files, msg) if progress_callback else None,
            )

            if not records:
                continue

            # Batch insert into ChromaDB
            batch_size = 32
            for i in range(0, len(records), batch_size):
                batch = records[i : i + batch_size]
                texts = [r["text"] for r in batch]
                ids = [r["id"] for r in batch]
                metadatas = [r["metadata"] for r in batch]
                embeddings = self._embed_texts(texts)

                self.collection.upsert(
                    ids=ids,
                    documents=texts,
                    embeddings=embeddings,
                    metadatas=metadatas,
                )
                total_chunks_added += len(batch)

        if progress_callback:
            progress_callback(total_files, total_files, f"Done! Indexed {total_chunks_added} chunks from {total_files} PDFs.")

        return total_chunks_added

    def ask(self, question: str) -> str:
        if self.collection.count() == 0:
            return "The local search index is empty. Please add a folder of PDFs first."

        query_embedding = self._embed_texts([question])[0]
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(TOP_K_RESULTS, self.collection.count()),
        )

        documents = results["documents"][0]
        metadatas = results["metadatas"][0]

        if not documents:
            return "No relevant passages found in your indexed PDFs."

        # Build context block and deduplicated ordered citation list
        context_blocks = []
        seen_sources = []
        for i, (doc, meta) in enumerate(zip(documents, metadatas), start=1):
            src_label = f"{meta['source']}, p. {meta['page']}"
            if src_label not in seen_sources:
                seen_sources.append(src_label)
            context_blocks.append(f"[Passage {i} | Source: {src_label}]\n{doc}")

        context_str = "\n\n---\n\n".join(context_blocks)
        sources_footer = f"Sources: {'; '.join(seen_sources)}."

        system_prompt = (
            "You are a strict technical research assistant. Answer the user's question using ONLY "
            "the provided passages from their local PDF library. Do not use outside knowledge. "
            "If the passages do not contain enough information to answer the question, state clearly: "
            "'The provided documents do not contain enough information to answer this question.' "
            "Keep your explanation clear, accurate, and grounded in the text."
        )

        user_prompt = (
            f"Passages:\n{context_str}\n\n"
            f"Question: {question}\n\n"
            "Write a thorough answer based strictly on the passages above. Do not invent citations; "
            "the exact source list will be appended automatically."
        )

        response = ollama.chat(
            model=self.llm_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            options={"temperature": 0.1},
        )

        answer_text = response["message"]["content"].strip()
        return f"{answer_text}\n\n{sources_footer}"
