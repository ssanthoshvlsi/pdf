# LocalPDF-QA

Offline desktop application for querying textbooks, scanned PDFs, and IEEE research papers using local Tesseract OCR, ChromaDB, and Ollama.

## Prerequisites on Your Machine

1. **Install Ollama:** Download from [ollama.com](https://ollama.com) and pull the embedding and chat models:
   ```bash
   ollama pull nomic-embed-text
   ollama pull qwen2.5:7b