"""
RAG Engine - Enhanced for Dual Yoga Text Retrieval

NEW FEATURES:
- Dual JSONL file querying (Patanjali & Hatha Yoga Pradīpikā)
- Question-field based similarity matching
- Threshold-based filtering
- Structured sutra response formatting
"""

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM
from sentence_transformers import SentenceTransformer
import faiss
import json
import textwrap
from ddgs import DDGS
from typing import List, Dict, Tuple, Optional
import os
import re
import numpy as np


class YogaSutraRAGEngine:
    """
    Enhanced RAG system for Yoga Sutra texts
    
    Handles dual retrieval from Patanjali and Hatha Yoga Pradīpikā
    """
    
    # Model configurations
    EMBED_MODEL = "BAAI/bge-m3"
    LLM_MODEL = "openai/gpt-oss-20b"
    
    # Similarity threshold for including results
    SIM_THRESHOLD = 0.60
    
    # Yoga text JSONL paths
    YOGA_TEXT_FILES = {
        "patanjali": "data/Patanjali.jsonl",
        "hatha_pradipika": "data/HathaYogaPradipika.jsonl"
    }
    
    def __init__(self):
        """Initialize models and load yoga text vector stores"""
        print("\n[Yoga Sutra RAG Engine Initialization]")
        
        # Load multilingual embedding model
        print("  → Loading BGE-M3 embeddings...")
        self.embedder = SentenceTransformer(self.EMBED_MODEL)
        print(f"    ✅ Embedding model loaded")
        
        # Load LLM for answer generation
        print("  → Loading GPT-OSS-20B...")
        self.tokenizer = AutoTokenizer.from_pretrained(self.LLM_MODEL)
        self.llm = AutoModelForCausalLM.from_pretrained(
            self.LLM_MODEL,
            device_map="auto",
            dtype=torch.bfloat16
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
        
        print("  ✅ Yoga Sutra RAG Engine ready!\n")
    
    
    def _parse_yoga_entry(self, entry: dict) -> dict:
        """
        Parse yoga JSONL entry to standard format
        
        Expected structure:
        {
            "id": 2,
            "type": "Yoga-Questions-based-Hatha-Yoga-Pradipika",
            "question_type": "Question-Answer",
            "Sanskrit": "...",
            "Romanised_Sanskrit": "...",
            "Question": "What should be done...",
            "Answer": "Haṭha Yoga",
            "Reference": "https://... Page Number: 3 Sutra Number: 2"
        }
        """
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
        """
        Build FAISS vector store from yoga JSONL file
        
        Indexes based on "Question" field
        """
        questions = []
        metadata = []
        
        with open(jsonl_path, "r", encoding="utf-8") as f:
            for line in f:
                raw = json.loads(line)
                parsed = self._parse_yoga_entry(raw)
                
                # Skip entries without questions
                if not parsed["question"] or parsed["question"].strip() == "":
                    continue
                
                # Index by question field
                questions.append(parsed["question"])
                metadata.append(parsed)
        
        print(f"    → Processing {len(questions)} questions...")
        
        # Generate embeddings for questions
        embeddings = self.embedder.encode(questions, normalize_embeddings=True)
        
        # Validate embeddings
        if not np.isfinite(embeddings).all():
            print(f"    ⚠️  Warning: Some embeddings contain NaN or Inf values!")
            # Filter out invalid embeddings
            valid_mask = np.isfinite(embeddings).all(axis=1)
            embeddings = embeddings[valid_mask]
            metadata = [m for i, m in enumerate(metadata) if valid_mask[i]]
            print(f"    → Kept {len(metadata)} valid entries")
        
        # Build FAISS index (Inner Product for normalized vectors = cosine similarity)
        index = faiss.IndexFlatIP(embeddings.shape[1])
        index.add(embeddings)
        
        print(f"    ✓ Index built: {index.ntotal} entries, {embeddings.shape[1]} dimensions")
        
        return index, metadata
    
    
    def retrieve_from_yoga_texts(
        self, 
        query: str, 
        k_per_store: int = 3
    ) -> List[Dict]:
        """
        Retrieve top-k entries from BOTH yoga text stores
        
        Args:
            query: User's question
            k_per_store: Number of results to retrieve from each store
        
        Returns:
            List of filtered results with similarity scores above threshold
            Each entry includes: source, score, and all yoga text fields
        """
        print(f"\n[Dual Yoga Text Retrieval]")
        print(f"  User Query: '{query}'")
        print(f"  Searching BOTH stores with this SAME query...")
        
        all_results = []
        
        # Encode query ONCE (same for both stores)
        print(f"\n  → Encoding query with BGE-M3...")
        q_emb = self.embedder.encode([query], normalize_embeddings=True)
        
        # Validate embedding
        if not np.isfinite(q_emb).all():
            print(f"  ⚠️  Warning: Invalid query embedding detected!")
            return []
        
        # Query each yoga text store WITH THE SAME QUERY
        for store_name, index in self.yoga_stores.items():
            print(f"\n  → Searching {store_name} (using same query)...")
            
            # Search in FAISS
            scores, ids = index.search(q_emb, k_per_store)
            
            # Collect results and validate scores
            for score, idx in zip(scores[0], ids[0]):
                # Validate score
                if not np.isfinite(score):
                    print(f"    ⚠️  Skipping invalid score: {score}")
                    continue
                
                # Valid score range for cosine similarity is [-1, 1]
                # But with normalized embeddings and IP, should be [0, 1]
                if score < -1.0 or score > 1.0:
                    print(f"    ⚠️  Skipping out-of-range score: {score:.3f}")
                    continue
                
                entry = self.yoga_metadata[store_name][idx].copy()
                entry['source'] = store_name
                entry['similarity_score'] = float(score)
                
                # Log shows the MATCHED question from the document
                print(f"    ✓ Score: {score:.3f} | Matched Q: {entry['question'][:50]}...")
                
                all_results.append(entry)
        
        # Filter by threshold
        filtered_results = [
            r for r in all_results 
            if r['similarity_score'] >= self.SIM_THRESHOLD
        ]
        
        print(f"\n  → Total retrieved: {len(all_results)}")
        print(f"  → After threshold ({self.SIM_THRESHOLD}): {len(filtered_results)}")
        
        if filtered_results:
            print(f"  ✅ Found {len(filtered_results)} relevant entries")
            # Sort by score (highest first)
            filtered_results.sort(key=lambda x: x['similarity_score'], reverse=True)
            print(f"  → Top similarity: {filtered_results[0]['similarity_score']:.3f}")
        else:
            print(f"  ⚠️  No results above threshold")
        
        return filtered_results
    
    
    def _extract_reference_parts(self, reference: str) -> Tuple[str, str, str]:
        """
        Extract URL, page number, and sutra number from reference string
        
        Example input:
        "https://gyanbharatam.com/manuscript/view?id=9f06... Page Number: 3 Sutra Number: 2"
        
        Returns:
            (url, page_number, sutra_number)
        """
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
    
    
    def format_yoga_response(
        self, 
        top_result: Dict,
        second_result: Optional[Dict],
        user_lang: str = "English"
    ) -> str:
        """
        Format single yoga entry with follow-up question
        
        New Format:
        <answer>
        Sutra:
        <sutra>
        Reference:
        <reference>
        <follow-up question based on second result>
        
        Args:
            top_result: The highest scoring entry (must have crossed threshold)
            second_result: Second-best entry for follow-up (can be below threshold)
            user_lang: User's language preference
        """
        if not top_result:
            return self._no_yoga_knowledge_response(user_lang, second_result)
        
        # Get source name
        source_name = "Patanjali Yoga Sutra" if top_result['source'] == 'patanjali' else "Haṭha Yoga Pradīpikā"
        
        # Build answer section
        answer = top_result['answer']
        
        # Build sutra section
        sutra_text = ""
        if user_lang.lower() == "hindi":
            if top_result['sanskrit']:
                sutra_text = top_result['sanskrit']
        else:  # English or default
            if top_result['romanised_sanskrit']:
                sutra_text = top_result['romanised_sanskrit']
        
        # Build reference section
        url, page_num, sutra_num = self._extract_reference_parts(top_result['reference'])
        
        ref_parts = []
        if page_num:
            ref_parts.append(f"Page {page_num}")
        if sutra_num:
            ref_parts.append(f"Sutra {sutra_num}")
        
        ref_detail = f" ({', '.join(ref_parts)})" if ref_parts else ""
        reference_line = f"{url}{ref_detail}"
        
        # Build follow-up question
        follow_up = self._generate_follow_up_question(second_result, user_lang) if second_result else ""
        
        # Assemble final response
        output = f"{answer}\n\n"
        
        if sutra_text:
            output += f"Sutra:\n{sutra_text}\n\n"
        
        output += f"Reference:\n{reference_line}"
        
        if follow_up:
            output += f"\n\n{follow_up}"
        
        return output
    
    
    def _generate_follow_up_question(self, second_result: Dict, user_lang: str) -> str:
        """
        Generate a follow-up question based on the second-best retrieved result
        
        Args:
            second_result: The second-best match (may be below threshold)
            user_lang: User's language preference
        
        Returns:
            A formatted follow-up question suggestion
        """
        if not second_result:
            return ""
        
        question = second_result.get('question', '')
        if not question:
            return ""
        
        if user_lang.lower() == "hindi":
            prompt = f"🤔 आप यह भी पूछ सकते हैं:\n{question}"
        else:
            prompt = f"🤔 You might also want to ask:\n{question}"
        
        return prompt
    
    
    def _no_yoga_knowledge_response(self, user_lang: str, second_result: Optional[Dict] = None) -> str:
        """Response when no relevant yoga texts found (top result didn't cross threshold)"""
        
        # Base apology message
        if user_lang.lower() == "hindi":
            message = (
                "🙏 क्षमा करें, मुझे हमारे संसाधनों में प्रासंगिक जानकारी नहीं मिली। हालाँकि, आपके प्रश्न से मिलता-जुलता एक और प्रश्न है जिसका उत्तर मैं दे सकता हूँ।"
            )
        else:
            message = (
                "🙏 Sorry, I couldn't find the relevant information in our resources. However, here is another follow-up question similar to your query that I can answer."
            )
        
        # Add follow-up question if second result available
        if second_result:
            follow_up = self._generate_follow_up_question(second_result, user_lang)
            if follow_up:
                message += f"\n\n{follow_up}"
        
        return message
    
    
    def generate_answer_with_llm(
        self,
        query: str,
        formatted_sutras: str,
        user_lang: str = "English"
    ) -> str:
        """
        Optional: Use LLM to enhance/contextualize the formatted sutras
        
        For now, we'll mostly return formatted_sutras directly
        since the formatting is already specified
        """
        # For structured yoga responses, we primarily use the formatted output
        # LLM can be used for additional context if needed
        
        return formatted_sutras


def test_dual_retrieval():
    """Test the dual retrieval system"""
    engine = YogaSutraRAGEngine()
    
    test_queries = [
        "What is yoga?",
        "What should be done to attain Râja Yoga?",
        "What are the benefits of pranayama?"
    ]
    
    for query in test_queries:
        print("\n" + "="*80)
        print(f"TEST QUERY: {query}")
        print("="*80)
        
        results = engine.retrieve_from_yoga_texts(query, k_per_store=2)
        
        formatted = engine.format_yoga_response(results, "English")
        
        print("\n[FORMATTED OUTPUT]")
        print(formatted)
        print("\n")


if __name__ == "__main__":
    # Run test
    test_dual_retrieval()