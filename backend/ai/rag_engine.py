"""
RAG Engine Module
Uses FAISS (pure Python wheels, no C++ needed) + sentence-transformers
for semantic search over extracted page elements.
Grounds Groq generation in real page data to prevent hallucination.
"""
import json
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings

load_dotenv(override=True)

RAG_DIR = Path(os.getenv("RAG_KNOWLEDGE_DIR", "./data/rag_knowledge"))
RAG_DIR.mkdir(parents=True, exist_ok=True)

EMBEDDING_MODEL = "all-MiniLM-L6-v2"


async def initialize_rag(elements: dict) -> "RAGEngine":
    engine = RAGEngine()
    await engine.build(elements)
    return engine


class RAGEngine:
    def __init__(self):
        self.vectorstore: Optional[FAISS] = None
        self.embeddings = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )

    async def build(self, elements: dict):
        documents = self._elements_to_documents(elements)

        splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
        chunks = splitter.create_documents(
            texts=[d["content"] for d in documents],
            metadatas=[d["metadata"] for d in documents],
        )

        self.vectorstore = FAISS.from_documents(chunks, self.embeddings)

        # Save index locally for reuse
        save_path = str(RAG_DIR / "faiss_index")
        self.vectorstore.save_local(save_path)

    def query(self, query: str, k: int = 5) -> list[dict]:
        if not self.vectorstore:
            return []
        results = self.vectorstore.similarity_search_with_score(query, k=k)
        return [
            {"content": doc.page_content, "metadata": doc.metadata, "score": float(score)}
            for doc, score in results
        ]

    def get_context_for_element(self, element_type: str, element_info: dict) -> str:
        query = f"{element_type} {element_info.get('label', '')} {element_info.get('placeholder', '')} {element_info.get('text', '')}"
        results = self.query(query.strip(), k=3)
        return "\n".join([r["content"] for r in results])

    def _elements_to_documents(self, elements: dict) -> list[dict]:
        docs = []
        meta = elements.get("metadata", {})

        docs.append({
            "content": f"""
Website: {meta.get('title', 'Unknown')}
URL: {meta.get('url', '')}
This page has:
- {len(elements.get('input_fields', []))} input fields
- {len(elements.get('forms', []))} forms
- {len(elements.get('buttons', []))} buttons
- {len(elements.get('navigation_links', []))} navigation links
- {len(elements.get('checkboxes', []))} checkboxes/radio buttons
- {len(elements.get('selects', []))} dropdowns
- {len(elements.get('textareas', []))} text areas
""".strip(),
            "metadata": {"type": "overview", "url": meta.get("url", "")},
        })

        for inp in elements.get("input_fields", []):
            docs.append({
                "content": f"""Input Field:
  Type: {inp.get('type', 'text')}
  Label: {inp.get('label', '')}
  Placeholder: {inp.get('placeholder', '')}
  Name: {inp.get('name', '')}
  Required: {inp.get('required', False)}
Test considerations:
  - Valid input: fill with appropriate test data
  - Invalid input: test boundary conditions
  - Empty submission: test if required validation works
  - Special characters: test XSS/injection safety""",
                "metadata": {"type": "input", "field_name": inp.get("name", ""), "url": meta.get("url", "")},
            })

        for i, form in enumerate(elements.get("forms", [])):
            field_names = [f.get("name", "") for f in form.get("fields", [])]
            docs.append({
                "content": f"""Form #{i+1}:
  Action: {form.get('action', '/')}
  Method: {form.get('method', 'GET')}
  Fields: {', '.join(filter(None, field_names))}
Test considerations:
  - Happy path: fill all required fields with valid data and submit
  - Missing required fields: submit with empty required fields
  - Full form submission: test end-to-end form workflow""",
                "metadata": {"type": "form", "form_id": form.get("id", ""), "url": meta.get("url", "")},
            })

        for btn in elements.get("buttons", []):
            docs.append({
                "content": f"""Button:
  Text: {btn.get('text', '')}
  Type: {btn.get('type', 'button')}
Test considerations:
  - Click the button and verify expected behavior
  - Verify button is visible and enabled
  - Test keyboard accessibility""",
                "metadata": {"type": "button", "text": btn.get("text", ""), "url": meta.get("url", "")},
            })

        for link in elements.get("navigation_links", []):
            docs.append({
                "content": f"""Navigation Link:
  Text: {link.get('text', '')}
  URL: {link.get('href', '')}
Test considerations:
  - Verify link is clickable and navigates correctly
  - Verify page loads without errors after navigation""",
                "metadata": {"type": "navigation", "href": link.get("href", ""), "url": meta.get("url", "")},
            })

        for sel in elements.get("selects", []):
            option_values = [o.get("text", "") for o in sel.get("options", [])]
            docs.append({
                "content": f"""Dropdown/Select:
  Label: {sel.get('label', '')}
  Name: {sel.get('name', '')}
  Options: {', '.join(option_values[:10])}
Test considerations:
  - Select each option and verify selection
  - Verify default selected option""",
                "metadata": {"type": "select", "name": sel.get("name", ""), "url": meta.get("url", "")},
            })

        return docs