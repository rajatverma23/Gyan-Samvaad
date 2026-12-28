"""
RAG Engine - Handles all retrieval, routing, and LLM operations

UPDATES:
- Fixed: References now always included in responses
- Fixed: WhatsApp-friendly formatting (no markdown)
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
import re


class RAGEngine:
    """
    Complete RAG system with intelligent routing and web fallback
    """
    
    # Model configurations
    EMBED_MODEL = "BAAI/bge-m3"
    LLM_MODEL = "openai/gpt-oss-20b"
    ROUTER_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
    
    # Similarity threshold for RAG vs Web
    SIM_THRESHOLD = 0.50
    
    # Data file paths
    DATA_FILES = {
        "general_yoga": "data/General_Yoga_Questions.jsonl",
        "mann_ki_baat": "data/Mann-ki-Baat.jsonl",
        "asanas": "data/Which-asanas-build-strength-and-flexibility.jsonl",
        "yoga_texts": "data/Which-texts-are-the-foundational-work-on-yoga-philosophy.jsonl",
        "patanjali_sutras": "data/Yoga_Sutas_of_Patanjali.jsonl"
    }
    
    def __init__(self):
        """Initialize all models and vector stores"""
        print("\n[RAG Engine Initialization - Multilingual Mode]")
        
        # ✅ Load multilingual embedding model
        print("  → Loading BGE-M3 multilingual embeddings...")
        self.embedder = SentenceTransformer(self.EMBED_MODEL)
        print(f"    ✅ Model loaded: {self.EMBED_MODEL}")
        print(f"    ✅ Supports: Hindi, English, and 100+ languages")
        
        # Load main LLM (unchanged)
        print("  → Loading GPT-OSS-20B...")
        self.tokenizer = AutoTokenizer.from_pretrained(self.LLM_MODEL)
        self.llm = AutoModelForCausalLM.from_pretrained(
            self.LLM_MODEL,
            device_map="auto",
            torch_dtype=torch.bfloat16
        )
        
        # Load router model (unchanged - already multilingual)
        print("  → Loading router model...")
        self.router_tokenizer = AutoTokenizer.from_pretrained(self.ROUTER_MODEL)
        self.router_model = AutoModelForCausalLM.from_pretrained(
            self.ROUTER_MODEL,
            device_map="auto",
            torch_dtype=torch.float16
        )
        
        # Build vector stores (will use new embeddings)
        print("  → Building multilingual vector stores...")
        self.vector_stores = {}
        self.metadata = {}
        
        for name, path in self.DATA_FILES.items():
            if os.path.exists(path):
                self.vector_stores[name], self.metadata[name] = self._build_vector_store(path)
                print(f"    ✅ {name}: {self.vector_stores[name].ntotal} entries")
            else:
                print(f"    ⚠️ Warning: {path} not found, skipping {name}")
        
        print("  ✅ RAG Engine initialized successfully (Multilingual Mode)!\n")
    
    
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
            "reference": entry.get("References") or entry.get("reference_link") or entry.get("reference")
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
    
    
    def retrieve(self, query: str, store_name: str, k: int = 1) -> Tuple[List[Dict], float]:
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
        UPDATED: Better formatting for reference extraction
        """
        blocks = []
        
        for i, d in enumerate(docs, 1):
            ref = d.get('reference', 'N/A')
            if ref and ref != 'N/A':
                reference_line = f"REFERENCE: {ref}"
            else:
                reference_line = "REFERENCE: Not available"
            
            blocks.append(
                f"[Document {i}]\n"
                f"SOURCE: {store_name}\n"
                f"QUESTION: {d['question']}\n"
                f"ANSWER: {d['answer']}\n"
                f"{reference_line}"
            )
        
        return "\n\n".join(blocks)
    
    def test_similarity(self, query: str, store_name: str = "general_yoga"):
        """Test similarity scores for debugging"""
        print(f"\n🔍 Testing query: '{query}'")
        print(f"   Store: {store_name}")
        
        q_emb = self.embedder.encode([query], normalize_embeddings=True)
        scores, ids = self.vector_stores[store_name].search(q_emb, k=5)
        
        print(f"   Top 5 similarity scores:")
        for i, (score, idx) in enumerate(zip(scores[0], ids[0]), 1):
            doc = self.metadata[store_name][idx]
            print(f"   {i}. Score: {score:.3f} | {doc['question'][:60]}...")
        
        print(f"   Threshold: {self.SIM_THRESHOLD}")
        print(f"   Decision: {'✅ Use RAG' if scores[0][0] >= self.SIM_THRESHOLD else '❌ Use Web'}\n")
        
        return scores[0][0]
    
    
    def _extract_references(self, docs: List[Dict]) -> str:
        """
        Extract all valid references from documents
        UPDATED: Ensures references are always included
        """
        references = []
        
        for doc in docs:
            ref = doc.get('reference_link')
            if ref and ref not in ['N/A', 'Not available', None, '']:
                # Clean the reference
                ref = ref.strip()
                if ref and ref not in references:
                    references.append(ref)
        
        if references:
            return "\n\n📚 References:\n" + "\n".join([f"• {ref}" for ref in references])
        else:
            return ""
    
    
    def _format_for_whatsapp(self, text: str) -> str:
        """
        Convert text to WhatsApp-friendly format
        UPDATED: Removes markdown, uses simple formatting
        """
        # Remove markdown bold **text** or __text__
        text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
        text = re.sub(r'__(.+?)__', r'\1', text)
        
        # Remove markdown italic *text* or _text_
        text = re.sub(r'\*(.+?)\*', r'\1', text)
        text = re.sub(r'_(.+?)_', r'\1', text)
        
        # Remove markdown headers (##, ###)
        text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
        
        # Convert markdown lists to simple format
        text = re.sub(r'^\s*[-*+]\s+', '• ', text, flags=re.MULTILINE)
        text = re.sub(r'^\s*\d+\.\s+', '• ', text, flags=re.MULTILINE)
        
        # Remove code blocks ```
        text = re.sub(r'```[\s\S]*?```', '', text)
        text = re.sub(r'`(.+?)`', r'\1', text)
        
        # Remove extra blank lines (more than 2)
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        # Trim whitespace
        text = text.strip()
        
        return text
    
    
    def generate_answer(
        self, 
        query: str, 
        context: str, 
        conversation_history: str = "",
        lang: str = "English",
        docs: List[Dict] = None
    ) -> str:
        """
        Generate final answer using GPT-OSS-20B
        Always includes references, WhatsApp-friendly format
        
        Args:
            query: User's question
            context: Retrieved context (RAG or web)
            conversation_history: Previous conversation turns
            lang: Response language
            docs: Original documents (for reference extraction)
        
        Returns:
            Generated answer string with references
        """
        # Build prompt with conversation awareness
        prompt_template = """You are a friendly, knowledgeable yoga teacher having a conversation on WhatsApp.

IMPORTANT INSTRUCTIONS:
1. Answer in a conversational, friendly tone
2. Keep responses concise, 2-3 lines
3. Use simple formatting - NO markdown (no **, __, ##, etc.)
4. Use simple bullet points with • if needed
5. Always include references at the end if available in context
6. Respond in {lang}

{conversation_section}

Context Documents:
{context}

Current Question: {question}

Instructions for your answer:
- Be warm and conversational
- Keep it brief and clear
- Use simple text formatting only
- End with references if available in context

Answer:"""
        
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
                do_sample=True,
                temperature=0.2,
                top_p=0.9
            )
        
        # Decode only new tokens
        gen_tokens = output[0][inputs["input_ids"].shape[-1]:]
        answer = self.tokenizer.decode(gen_tokens, skip_special_tokens=True).strip()
        
        # Clean up common artifacts
        if "assistant" in answer.lower():
            parts = answer.split("assistantfinal", 1)
            if len(parts) > 1:
                answer = parts[1].strip()
        
        # Remove any leading colons or "Answer:"
        answer = re.sub(r'^(Answer:|A:)\s*', '', answer, flags=re.IGNORECASE)
        
        # Format for WhatsApp (remove markdown)
        answer = self._format_for_whatsapp(answer)
        
        # Extract and append references if not already in answer
        if docs:
            references_section = self._extract_references(docs)
            
            # Check if references are already in the answer
            has_references = any(keyword in answer.lower() for keyword in ['reference:', 'source:', 'read more:', 'link:'])
            
            if references_section and not has_references:
                # Add references to answer
                answer = answer + references_section
        
        # Ensure answer isn't too long for WhatsApp
        if len(answer) > 4000:
            answer = answer[:3900] + "...\n\n(Response truncated for WhatsApp)"
        
        return answer


# Singleton instance for efficiency
_engine_instance = None

def get_rag_engine() -> RAGEngine:
    """Get or create singleton RAG engine instance"""
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = RAGEngine()
    return _engine_instance