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
    SIM_THRESHOLD = 0.72
    
    # Yoga text JSONL paths: data/ at the top of the repository, shared with the website.
    # In Docker, docker-compose.yml mounts that folder as data/ next to this file.
    _HERE = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR = os.environ.get("YOGA_DATA_DIR") or (
        os.path.join(_HERE, "data") if os.path.isdir(os.path.join(_HERE, "data"))
        else os.path.join(_HERE, "..", "..", "..", "data")
    )
    YOGA_TEXT_FILES = {
        "patanjali": os.path.join(DATA_DIR, "Patanjali.jsonl"),
        "hatha_pradipika": os.path.join(DATA_DIR, "HathaYogaPradipika.jsonl")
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
            "Hindi_Question": "राज योग प्राप्त करने के लिए क्या करना चाहिए?" (optional),
            "Answer": "Haṭha Yoga",
            "Hindi_Answer": "हठ योग" (optional),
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
            "hindi_question": entry.get("Hindi_Question", ""),  # Added Hindi question support
            "answer": entry.get("Answer", ""),
            "hindi_answer": entry.get("Hindi_Answer", ""),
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
            All results, highest score first. SIM_THRESHOLD is not applied here:
            the caller checks it for the answer, and the follow-up may be below it.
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
        
        # Sort by score (highest first)
        all_results.sort(key=lambda x: x['similarity_score'], reverse=True)
        
        print(f"\n  → Total retrieved: {len(all_results)}")
        if all_results:
            print(f"  → Top similarity: {all_results[0]['similarity_score']:.3f}")
        
        return all_results
    
    
    def _extract_reference_parts(self, reference: str) -> Tuple[str, str, str, str]:
        """
        Extract URL, page number, and sutra/shloka number from reference string
        
        Example input:
        "https://gyanbharatam.com/manuscript/view?id=9f06... Page Number: 3 Sutra Number: 2"
        "https://gyanbharatam.com/manuscript/view?id=9f06... Page Number: 3 Shloka Number: 2"
        
        Returns:
            (url, page_number, verse_number, verse_type)
            verse_type will be "sutra" or "shloka"
        """
        url = ""
        page_num = ""
        verse_num = ""
        verse_type = "sutra"  # default
        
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
            verse_num = sutra_match.group(1)
            verse_type = "sutra"
        
        # Extract Shloka Number (for Hatha Yoga Pradipika)
        shloka_match = re.search(r'Shloka Number:\s*([\d.]+)', reference)
        if shloka_match:
            verse_num = shloka_match.group(1)
            verse_type = "shloka"
        
        return url, page_num, verse_num, verse_type
    
    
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
        
        # Build answer section - use Hindi answer if available and requested
        if user_lang.lower() == "hindi" and top_result.get('hindi_answer'):
            answer = top_result['hindi_answer']
        else:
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
        url, page_num, verse_num, verse_type = self._extract_reference_parts(top_result['reference'])
        
        # Get book name based on source
        if top_result['source'] == 'patanjali':
            book_name = "Patanjali Yoga Sutra" if user_lang.lower() != "hindi" else "पतंजलि योग सूत्र"
        else:
            book_name = "Haṭha Yoga Pradīpikā" if user_lang.lower() != "hindi" else "हठ योग प्रदीपिका"
        
        # Language-specific labels
        if user_lang.lower() == "hindi":
            sanskrit_text_label = "संस्कृत पाठ:"
            reference_label = "संदर्भ:"
            page_label = "पृष्ठ"
            # Use appropriate verse label based on source
            if top_result['source'] == 'patanjali':
                verse_num_label = "सूत्र"
            else:
                verse_num_label = "श्लोक"
        else:
            sanskrit_text_label = "Sanskrit Text:"
            reference_label = "Reference:"
            page_label = "Page"
            # Use appropriate verse label based on source
            if top_result['source'] == 'patanjali':
                verse_num_label = "Sutra"
            else:
                verse_num_label = "Shloka"
        
        ref_parts = []
        if page_num:
            ref_parts.append(f"{page_label} {page_num}")
        if verse_num:
            ref_parts.append(f"{verse_num_label} {verse_num}")
        
        ref_detail = f" ({', '.join(ref_parts)})" if ref_parts else ""
        reference_line = f" {url}{ref_detail}" if url else ref_detail
        
        # Build follow-up question
        follow_up = self._generate_follow_up_question(second_result, user_lang) if second_result else ""
        
        # Assemble final response with consistent spacing
        output = f"{answer}\n"
        
        if sutra_text:
            output += f"\n{sanskrit_text_label}\n{sutra_text}\n"
        
        output += f"\n{reference_label}\n{book_name}{reference_line}"
        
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
        
        # Use Hindi question if available and requested
        if user_lang.lower() == "hindi" and second_result.get('hindi_question'):
            question = second_result['hindi_question']
        else:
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
                "🙏 क्षमा करें, मुझे आपके प्रश्न के लिए प्रासंगिक जानकारी नहीं मिली।\n\n"
                "मैं आपको प्राचीन योग ग्रंथों जैसे पतंजलि योग सूत्र और हठ योग प्रदीपिका "
                "को पढ़ने के लिए प्रोत्साहित करता हूं। ये ग्रंथ योग ज्ञान के अनमोल भंडार हैं।"
            )
        else:
            message = (
                "🙏 I apologize, I couldn't find relevant information for your question.\n\n"
                "I encourage you to explore the ancient yoga texts like Patañjali Yoga Sūtra "
                "and Haṭha Yoga Pradīpikā. These texts are invaluable sources of yoga wisdom."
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
        
        top = results[0] if results and results[0]['similarity_score'] >= engine.SIM_THRESHOLD else None
        second = results[1] if len(results) > 1 else None
        formatted = engine.format_yoga_response(top, second, "English")
        
        print("\n[FORMATTED OUTPUT]")
        print(formatted)
        print("\n")


if __name__ == "__main__":
    # Run test
    test_dual_retrieval()