"""
RAG Engine - Handles all retrieval, routing, and LLM operations

This module encapsulates:
- Vector store management (FAISS)
- LLM routing (Qwen 1.5B)
- Document retrieval
- Web search fallback
- Answer generation (GPT-OSS-20B)
"""

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM
from sentence_transformers import SentenceTransformer
import faiss
import json
import textwrap
from ddgs import DDGS
from typing import List, Dict, Tuple
import os


class RAGEngine:
    """
    Complete RAG system with intelligent routing and web fallback
    """
    
    # Model configurations
    EMBED_MODEL = "BAAI/bge-base-en-v1.5"
    LLM_MODEL = "openai/gpt-oss-20b"
    ROUTER_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
    
    # Similarity threshold for RAG vs Web
    SIM_THRESHOLD = 0.55
    
    # Data file paths
    DATA_FILES = {
        "general_yoga": "data/General_Yoga_Questions_fixed.jsonl",
        "mann_ki_baat": "data/Mann-ki-Baat.jsonl",
        "asanas": "data/Which-asanas-build-strength-and-flexibility.jsonl",
        "yoga_texts": "data/Which-texts-are-the-foundational-work-on-yoga-philosophy.jsonl",
        "patanjali_sutras": "data/Yoga_Sutas_of_Patanjali.jsonl"
    }
    
    def __init__(self):
        """Initialize all models and vector stores"""
        print("\n[RAG Engine Initialization]")
        
        # Load embedding model
        print("  → Loading embedding model...")
        self.embedder = SentenceTransformer(self.EMBED_MODEL)
        
        # Load main LLM (GPT-OSS-20B)
        print("  → Loading GPT-OSS-20B...")
        self.tokenizer = AutoTokenizer.from_pretrained(self.LLM_MODEL)
        self.llm = AutoModelForCausalLM.from_pretrained(
            self.LLM_MODEL,
            device_map="auto",
            torch_dtype=torch.bfloat16
        )
        
        # Load router model (Qwen 1.5B)
        print("  → Loading router model...")
        self.router_tokenizer = AutoTokenizer.from_pretrained(self.ROUTER_MODEL)
        self.router_model = AutoModelForCausalLM.from_pretrained(
            self.ROUTER_MODEL,
            device_map="auto",
            torch_dtype=torch.float16
        )
        
        # Build vector stores
        print("  → Building vector stores...")
        self.vector_stores = {}
        self.metadata = {}
        
        for name, path in self.DATA_FILES.items():
            if os.path.exists(path):
                self.vector_stores[name], self.metadata[name] = self._build_vector_store(path)
                print(f"    ✓ {name}: {self.vector_stores[name].ntotal} entries")
            else:
                print(f"    ⚠ Warning: {path} not found, skipping {name}")
        
        print("  ✓ RAG Engine initialized successfully!\n")
    
    
    def _normalize_entry(self, entry: dict) -> dict:
        """Normalize different JSONL formats to standard schema"""
        return {
            "id": entry.get("id") or entry.get("Id"),
            "source": entry.get("source"),
            "question": entry.get("Questions") or entry.get("Question") or entry.get("question"),
            "answer": (
                entry.get("Answer")
                or entry.get("answer")
                or f"{entry.get('Sutra', '')} — {entry.get('Explanation', '')}"
            ),
            "reference": entry.get("References") or entry.get("reference_link")
        }
    
    
    def _build_vector_store(self, jsonl_path: str) -> Tuple[faiss.Index, List[Dict]]:
        """Build FAISS vector store from JSONL file"""
        texts = []
        metadata = []
        
        with open(jsonl_path, "r", encoding="utf-8") as f:
            for line in f:
                raw = json.loads(line)
                norm = self._normalize_entry(raw)
                texts.append(norm["question"])
                metadata.append(norm)
        
        # Generate embeddings
        embeddings = self.embedder.encode(texts, normalize_embeddings=True)
        
        # Build FAISS index
        index = faiss.IndexFlatIP(embeddings.shape[1])
        index.add(embeddings)
        
        return index, metadata
    
    
    def route_query(self, query: str) -> str:
        """
        Route query to appropriate knowledge base using LLM
        
        Returns:
            Knowledge base name (one of DATA_FILES keys)
        """
        messages = [
            {
                "role": "system",
                "content": (
                    "You are a router. "
                    "Choose exactly ONE label from this list:\n"
                    "- general_yoga\n"
                    "- mann_ki_baat\n"
                    "- asanas\n"
                    "- yoga_texts\n"
                    "- patanjali_sutras\n\n"
                    "Output ONLY the label.\n"
                    "Do NOT explain.\n"
                    "Do NOT add any other text."
                )
            },
            {
                "role": "user",
                "content": query
            }
        ]
        
        # Apply Qwen chat template
        prompt = self.router_tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True
        )
        
        inputs = self.router_tokenizer(
            prompt,
            return_tensors="pt"
        ).to(self.router_model.device)
        
        with torch.no_grad():
            output = self.router_model.generate(
                **inputs,
                max_new_tokens=8,
                do_sample=False
            )
        
        # Extract only newly generated tokens
        gen_tokens = output[0][inputs["input_ids"].shape[-1]:]
        raw_label = self.router_tokenizer.decode(gen_tokens, skip_special_tokens=True)
        
        # Clean and validate
        label = raw_label.strip().split()[0]
        
        if label in self.DATA_FILES:
            return label
        
        print(f"  ⚠ Invalid router output: '{raw_label}' → defaulting to general_yoga")
        return "general_yoga"
    
    
    def retrieve(self, query: str, store_name: str, k: int = 3) -> Tuple[List[Dict], float]:
        """
        Retrieve top-k documents from specified vector store
        
        Returns:
            (documents, top_similarity_score)
        """
        if store_name not in self.vector_stores:
            print(f"  ⚠ Store '{store_name}' not found, using general_yoga")
            store_name = "general_yoga"
        
        # Encode query
        q_emb = self.embedder.encode([query], normalize_embeddings=True)
        
        # Search in FAISS
        scores, ids = self.vector_stores[store_name].search(q_emb, k)
        
        # Get documents
        docs = [self.metadata[store_name][i] for i in ids[0]]
        top_score = float(scores[0][0])
        
        return docs, top_score
    
    
    def web_search(self, query: str, max_results: int = 3) -> List[Dict]:
        """
        Fallback web search using DuckDuckGo
        
        Returns:
            List of search result dictionaries
        """
        docs = []
        
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=max_results))
            
            for r in results:
                docs.append({
                    "question": r["title"],
                    "answer": textwrap.shorten(r["body"], width=500),
                    "reference": r["href"]
                })
        except Exception as e:
            print(f"  ⚠ Web search failed: {e}")
            docs = [{
                "question": "Web search unavailable",
                "answer": "Unable to fetch web results at this time.",
                "reference": "N/A"
            }]
        
        return docs
    
    
    def build_context(self, docs: List[Dict], store_name: str) -> str:
        """
        Format documents into context string for LLM
        """
        blocks = []
        
        for i, d in enumerate(docs, 1):
            blocks.append(
                f"[{i}] SOURCE: {store_name}\n"
                f"QUESTION: {d['question']}\n"
                f"ANSWER: {d['answer']}\n"
                f"REFERENCE: {d.get('reference', 'N/A')}"
            )
        
        return "\n\n".join(blocks)
    
    
    def generate_answer(
        self, 
        query: str, 
        context: str, 
        conversation_history: str = "",
        lang: str = "English"
    ) -> str:
        """
        Generate final answer using GPT-OSS-20B
        
        Args:
            query: User's question
            context: Retrieved context (RAG or web)
            conversation_history: Previous conversation turns
            lang: Response language
        
        Returns:
            Generated answer string
        """
        # Build prompt with conversation awareness
        prompt_template = """You are a friendly, knowledgeable, and compassionate yoga teacher.

Answer in a friendly manner including proper citations and references.
If multiple sources are used, cite ALL of them.
Respond in {lang}.

{conversation_section}

Context:
{context}

Current Question:
{question}

Answer (be concise and cite sources):"""
        
        conversation_section = ""
        if conversation_history:
            conversation_section = f"Previous Conversation:\n{conversation_history}\n"
        
        prompt = prompt_template.format(
            lang=lang,
            conversation_section=conversation_section,
            context=context,
            question=query
        )
        
        # Generate answer
        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.llm.device)
        
        with torch.no_grad():
            output = self.llm.generate(
                **inputs,
                max_new_tokens=512,
                do_sample=False,
                temperature=0.7
            )
        
        # Decode only new tokens
        gen_tokens = output[0][inputs["input_ids"].shape[-1]:]
        answer = self.tokenizer.decode(gen_tokens, skip_special_tokens=True).strip()
        
        # Clean up common artifacts
        if "assistant" in answer.lower():
            parts = answer.split("assistant", 1)
            if len(parts) > 1:
                answer = parts[1].strip()
        
        return answer


# Singleton instance for efficiency
_engine_instance = None

def get_rag_engine() -> RAGEngine:
    """Get or create singleton RAG engine instance"""
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = RAGEngine()
    return _engine_instance
