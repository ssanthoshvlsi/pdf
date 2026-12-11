# LocalPDF-QA

Offline desktop application for querying textbooks, scanned PDFs, and IEEE research papers using local Tesseract OCR, ChromaDB, and Ollama.

## Prerequisites on Your Machine

1. **Install Ollama:** Download from [ollama.com](https://ollama.com) and pull the embedding and chat models:
   ```bash
   ollama pull nomic-embed-text
   ollama pull qwen2.5:7b
   ```
2. **Tesseract OCR:**
   * **Ubuntu:** Automatically installed as a dependency when installing the `.deb` package (`sudo apt install ./local-pdf-qa_1.0.0_amd64.deb`).
   * **Windows:** Install from UB-Mannheim Tesseract builds if you need OCR for scanned PDFs.

## Downloading Installers from GitHub

1. Push this repository to GitHub (`main` branch).
2. Open the **Actions** tab in your GitHub repository.
3. Click the completed workflow run and download:
   * `LocalPDF-QA-Windows-Installer` (`LocalPDF-QA-Setup-Win64.exe`)
   * `LocalPDF-QA-Ubuntu-DEB` (`local-pdf-qa_1.0.0_amd64.deb`)
