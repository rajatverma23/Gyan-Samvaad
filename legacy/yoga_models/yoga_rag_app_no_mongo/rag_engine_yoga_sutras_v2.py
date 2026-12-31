"""
RAG Engine - Enhanced for Dual Yoga Text Retrieval

UPDATED: 4-Section Structured Response Format
1. Definition
2. Conceptual Understanding
3. Call to action
4. Gyanbharatam reference

RAG-ONLY: No web search fallback
"""

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM
from sentence_transformers import SentenceTransformer
import faiss
import json
from typing import List, Dict, Tuple, Optional
import os
import re


class YogaSutraRAGEngine:
    """
    Enhanced RAG system for Yoga Sutra texts
    
    Handles dual retrieval from Patanjali and Hatha Yoga Pradīpikā
    Formats responses in structured 4-section format
    """
    
    # Model configurations
    EMBED_MODEL = "BAAI/bge-m3"
    LLM_MODEL = "openai/gpt-oss-20b"
    
    # Similarity threshold for including results
    SIM_THRESHOLD = 0.50
    
    # Yoga text JSONL paths
    YOGA_TEXT_FILES = {
        "patanjali": "data/Patanjali.jsonl",
        "hatha_pradipika": "data/HaṭhaYogaPradīpikā.jsonl"
    }
    
    def __init__(self):
        """Initialize models and load yoga text vector stores"""
        print("\n[Yoga Sutra RAG Engine Initialization - Structured Format]")
        
        # Load multilingual embedding model
        print("  → Loading BGE-M3 embeddings...")
        self.embedder = SentenceTransformer(self.EMBED_MODEL)
        print(f"    ✅ Embedding model loaded")
        
        # Load LLM for answer generation (optional, for advanced processing)
        print("  → Loading GPT-OSS-20B...")
        self.tokenizer = AutoTokenizer.from_pretrained(self.LLM_MODEL)
        self.llm = AutoModelForCausalLM.from_pretrained(
            self.LLM_MODEL,
            device_map="auto",
            torch_dtype=torch.bfloat16
        )
        print(f"    ✅ LLM loaded")
        
        # Build vector stores for yoga texts
        print("  → Building yoga text vector stores...")
        self.yoga_stores = {}
        self.yoga_metadata = {}
        
        for name, path in self.YOGA_TEXT_FILES.items():
            if os.path.exists(path):
                store, metadata = self._build_yoga_vector_store(path)
                self.yoga_stores[name] = store
                self.yoga_metadata[name] = metadata
                print(f"    ✅ {name}: {store.ntotal} entries")
            else:
                print(f"    ⚠️  Warning: {path} not found, skipping {name}")
        
        print("  ✅ Yoga Sutra RAG Engine ready (Structured Format Mode)!\n")
    
    
    def _parse_yoga_entry(self, entry: dict) -> dict:
        """Parse yoga JSONL entry to standard format"""
        return {
            "id": entry.get("id"),
            "type": entry.get("type", ""),
            "question_type": entry.get("question_type", ""),
            "sanskrit": entry.get("Sanskrit", ""),
            "romanised_sanskrit": entry.get("Romanised_Sanskrit", ""),
            "question": entry.get("Question", ""),
            "answer": entry.get("Answer", ""),
            "reference": entry.get("Reference", "")
        }
    
    
    def _build_yoga_vector_store(self, jsonl_path: str) -> Tuple[faiss.Index, List[Dict]]:
        """Build FAISS vector store from yoga JSONL file"""
        questions = []
        metadata = []
        
        with open(jsonl_path, "r", encoding="utf-8") as f:
            for line in f:
                raw = json.loads(line)
                parsed = self._parse_yoga_entry(raw)
                questions.append(parsed["question"])
                metadata.append(parsed)
        
        # Generate embeddings for questions
        embeddings = self.embedder.encode(questions, normalize_embeddings=True)
        
        # Build FAISS index
        index = faiss.IndexFlatIP(embeddings.shape[1])
        index.add(embeddings)
        
        return index, metadata
    
    
    def retrieve_from_yoga_texts(
        self, 
        query: str, 
        k_per_store: int = 2
    ) -> List[Dict]:
        """
        Retrieve top-k entries from BOTH yoga text stores
        
        Returns only results above similarity threshold
        """
        print(f"\n[Dual Yoga Text Retrieval - RAG Only]")
        print(f"  Query: {query}")
        
        all_results = []
        
        # Query each yoga text store
        for store_name, index in self.yoga_stores.items():
            print(f"\n  → Querying {store_name}...")
            
            # Encode query
            q_emb = self.embedder.encode([query], normalize_embeddings=True)
            
            # Search in FAISS
            scores, ids = index.search(q_emb, k_per_store)
            
            # Collect results
            for score, idx in zip(scores[0], ids[0]):
                entry = self.yoga_metadata[store_name][idx].copy()
                entry['source'] = store_name
                entry['similarity_score'] = float(score)
                
                print(f"    • Score: {score:.3f} | Q: {entry['question'][:60]}...")
                
                all_results.append(entry)
        
        # Filter by threshold
        filtered_results = [
            r for r in all_results 
            if r['similarity_score'] >= self.SIM_THRESHOLD
        ]
        
        print(f"\n  → Total retrieved: {len(all_results)}")
        print(f"  → After threshold ({self.SIM_THRESHOLD}): {len(filtered_results)}")
        
        # Sort by score (highest first)
        filtered_results.sort(key=lambda x: x['similarity_score'], reverse=True)
        
        return filtered_results
    
    
    def _extract_reference_parts(self, reference: str) -> Tuple[str, str, str]:
        """Extract URL, page number, and sutra number from reference string"""
        url = ""
        page_num = ""
        sutra_num = ""
        
        # Extract URL
        url_match = re.search(r'(https?://[^\s]+)', reference)
        if url_match:
            url = url_match.group(1)
        
        # Extract Page Number
        page_match = re.search(r'Page Number:\s*(\d+)', reference)
        if page_match:
            page_num = page_match.group(1)
        
        # Extract Sutra Number
        sutra_match = re.search(r'Sutra Number:\s*([\d.]+)', reference)
        if sutra_match:
            sutra_num = sutra_match.group(1)
        
        return url, page_num, sutra_num
    
    
    def _build_structured_response(
        self,
        all_answers: List[str],
        all_sutras: List[str],
        all_references: List[str],
        sources: List[str],
        user_query: str,
        user_lang: str
    ) -> str:
        """
        Build response in 4-section structured format:
        1. Definition
        2. Conceptual Understanding
        3. Call to action
        4. Gyanbharatam reference
        """
        
        # Section 1: Definition
        # Take the first answer as primary definition
        definition = all_answers[0] if all_answers else ""
        
        # Section 2: Conceptual Understanding
        # Combine sutras and additional context
        conceptual = ""
        if all_sutras:
            if user_lang.lower() == "hindi":
                conceptual = "संस्कृत सूत्र:\n" + "\n".join(all_sutras)
            else:
                conceptual = "Sanskrit Sutras:\n" + "\n".join(all_sutras)
        
        # Add additional answers if available
        if len(all_answers) > 1:
            additional_context = "\n\nAdditional Insights:\n" + "\n\n".join(all_answers[1:])
            conceptual += additional_context
        
        # Section 3: Call to action
        call_to_action = self._generate_call_to_action(user_query, sources, user_lang)
        
        # Section 4: Gyanbharatam reference
        references_section = "📚 Gyanbharatam References:\n" + "\n".join(
            f"• {ref}" for ref in all_references
        )
        
        # Combine all sections with newlines
        structured_response = f"""1. Definition
{definition}

2. Conceptual Understanding
{conceptual}

3. {call_to_action}

4. {references_section}"""
        
        return structured_response
    
    
    def _generate_call_to_action(
        self, 
        user_query: str, 
        sources: List[str],
        user_lang: str
    ) -> str:
        """
        Generate contextual call to action based on query and sources
        """
        query_lower = user_query.lower()
        
        # Contextual suggestions based on query keywords
        if any(word in query_lower for word in ['yoga', 'definition', 'what is']):
            if user_lang.lower() == "hindi":
                return "आगे जानें:\nयोग के आठ अंगों (अष्टांग योग) के बारे में अधिक जानने के लिए पूछें।"
            else:
                return "Explore Further:\nAsk about the eight limbs of yoga (Ashtanga Yoga) for deeper understanding."
        
        elif any(word in query_lower for word in ['asana', 'posture', 'pose']):
            if user_lang.lower() == "hindi":
                return "अगला कदम:\nविशिष्ट आसनों के लाभ और सावधानियों के बारे में पूछें।"
            else:
                return "Next Steps:\nInquire about the benefits and precautions of specific asanas."
        
        elif any(word in query_lower for word in ['pranayama', 'breath', 'breathing']):
            if user_lang.lower() == "hindi":
                return "आगे बढ़ें:\nप्राणायाम की विभिन्न तकनीकों और उनके प्रभावों के बारे में जानें।"
            else:
                return "Continue Learning:\nExplore different pranayama techniques and their effects."
        
        elif any(word in query_lower for word in ['meditation', 'dhyana', 'concentrate']):
            if user_lang.lower() == "hindi":
                return "गहराई से जानें:\nध्यान की प्रक्रिया और इसके चरणों के बारे में अधिक पूछें।"
            else:
                return "Deepen Your Practice:\nLearn more about the meditation process and its stages."
        
        else:
            # Generic call to action
            if user_lang.lower() == "hindi":
                return "और जानें:\nयोग के किसी भी पहलू के बारे में बेझिझक पूछें - हम यहाँ मार्गदर्शन के लिए हैं।"
            else:
                return "Learn More:\nFeel free to ask about any aspect of yoga - we're here to guide you."
    
    
    def format_yoga_response(
        self, 
        results: List[Dict], 
        user_lang: str = "English",
        user_query: str = ""
    ) -> str:
        """
        Format yoga sutra results in structured 4-section format:
        
        1. Definition
        2. Conceptual Understanding
        3. Call to action or ask more based on context
        4. Gyanbharatam reference
        
        Each section separated by newline.
        """
        if not results:
            return self._no_yoga_knowledge_response(user_lang)
        
        # Extract all answers and sutras
        all_answers = []
        all_sutras = []
        all_references = []
        sources = []
        
        for result in results:
            all_answers.append(result['answer'])
            
            # Collect sutras based on language
            if user_lang.lower() == "hindi":
                if result['sanskrit']:
                    all_sutras.append(result['sanskrit'])
            else:  # English
                if result['romanised_sanskrit']:
                    all_sutras.append(result['romanised_sanskrit'])
            
            # Collect references
            url, page_num, sutra_num = self._extract_reference_parts(result['reference'])
            ref_parts = []
            if page_num:
                ref_parts.append(f"Page {page_num}")
            if sutra_num:
                ref_parts.append(f"Sutra {sutra_num}")
            ref_detail = f" ({', '.join(ref_parts)})" if ref_parts else ""
            all_references.append(f"{url}{ref_detail}")
            
            # Track sources
            source_name = "Patanjali Yoga Sutra" if result['source'] == 'patanjali' else "Haṭha Yoga Pradīpikā"
            if source_name not in sources:
                sources.append(source_name)
        
        # Build structured response
        return self._build_structured_response(
            all_answers=all_answers,
            all_sutras=all_sutras,
            all_references=all_references,
            sources=sources,
            user_query=user_query,
            user_lang=user_lang
        )
    
    
    def _no_yoga_knowledge_response(self, user_lang: str) -> str:
        """Response when no relevant yoga texts found"""
        if user_lang.lower() == "hindi":
            return (
                "🙏 क्षमा करें, मुझे आपके प्रश्न के लिए प्रासंगिक जानकारी नहीं मिली।\n\n"
                "मैं आपको प्राचीन योग ग्रंथों जैसे पतंजलि योग सूत्र और हठ योग प्रदीपिका "
                "को पढ़ने के लिए प्रोत्साहित करता हूं। ये ग्रंथ योग ज्ञान के अनमोल भंडार हैं।"
            )
        else:
            return (
                "🙏 I apologize, I couldn't find relevant information for your question in the yoga texts.\n\n"
                "I encourage you to explore the ancient yoga texts like Patañjali Yoga Sūtra "
                "and Haṭha Yoga Pradīpikā. These texts are invaluable sources of yoga wisdom."
            )


def test_structured_format():
    """Test the structured 4-section format"""
    engine = YogaSutraRAGEngine()
    
    test_queries = [
        ("What is yoga?", "English"),
        ("योग क्या है?", "Hindi"),
        ("What are the benefits of pranayama?", "English")
    ]
    
    for query, lang in test_queries:
        print("\n" + "="*80)
        print(f"TEST QUERY: {query} (Language: {lang})")
        print("="*80)
        
        results = engine.retrieve_from_yoga_texts(query, k_per_store=2)
        
        formatted = engine.format_yoga_response(results, lang, query)
        
        print("\n[STRUCTURED OUTPUT]")
        print(formatted)
        print("\n")


if __name__ == "__main__":
    # Run test
    test_structured_format()