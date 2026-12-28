"""
Predefined Questions and Answers for Quick Access
No RAG/web search needed for these common questions
"""

# Predefined Q&A pairs
PREDEFINED_QA = {
    "1": {
        "question": "What is Yoga?",
        "answer": """Yoga as it is commonly known, is derived from the Sanskrit word Yuj which means Union of soul and supersoul. As per Patañjali Yoga Sūtra, it is yogaś citta‑vṛtti‑nirodhaḥ (sutra 2) which means Yoga Is cessation of the fluctuations of the mind.

References:
https://gyanbharatam.com/manuscript/view?id=2d6a454c-ee2c-4ee8-8093-e98e392ccb2e (Page 2)
https://www.hellomyyoga.com/blog/yoga/definition/🧘"""
    },
    "2": {
        "question": "Which texts are the foundational works on yoga philosophy?",
        "answer": """Foundational works for Yogo philosophy are:


Patañjali Yoga Sūtra
https://gyanbharatam.com/manuscript/view?id=2d6a454c-ee2c-4ee8-8093-e98e392ccb2e

	Haṭha Yoga Pradīpikā
https://gyanbharatam.com/manuscript/view?id=9f06fbc7-3682-4966-8d7c-8fb86aaa0275

Yoga Vāsiṣṭha Sāra
https://gyanbharatam.com/manuscript/view?id=3fbcbd4e-290c-4f19-bfcc-53c6fe8cd65d

Yoga Yājñavalkya
https://gyanbharatam.com/manuscript/view?id=2f2112b5-6d8b-4a15-a1bd-8ca73bb0a6bb

Yoga śāstram
https://gyanbharatam.com/manuscript/view?id=3ab5c69d-5d8e-424d-90d8-fdf4a200a0cf"""
    },
    "3": {
        "question": "Dive deeper into Patañjali's Yoga Sūtras.",
        "answer": """First Sutra from Patañjali Yoga Sūtra is atha yogānusāsnam‌ which means now Yoga Is explained. 
Give any number from 1 to 56 to retrieve the sura from Patañjali Yoga Sūtra and its meaning with reference. While the present demo contains 56 sutras, actual grantha contains 195 sutras.

Reference:
https://gyanbharatam.com/manuscript/view?id=2d6a454c-ee2c-4ee8-8093-e98e392ccb2e (Page 2)"""
    },
    "4": {
        "question": "Tell me about five Yoga Asanas to begin with.",
        "answer": """Tāḍāsana (Mountain Pose)—good for posture and core  
Vṛkṣāsana (Tree Pose)—builds balance and leg strength  
Bhujangāsana (Cobra Pose) – strengthens back and opens chest  
Adho Mukha Śvānāsana (Downward Dog) – stretches hamstrings and shoulders  
Utkatāsana (Chair Pose) – tones thighs, core, and shoulders  

These poses are widely recommended for building strength and flexibility.  

Reference: 
https://ekamyoga.com/blogs/online-yoga-guide/best-asanas-in-yoga-for-strength-flexibility-and-wellness"""
    },
    "5": {
        "question": "When is International Yoga Day, and who proposed it?",
        "answer": """International Yoga Day is celebrated every year on 21 June. It was proposed by India’s Prime Minister Narendra Modi during his address to the UN General Assembly on 27 September 2014.  

References: https://www.ndtv.com/offbeat/international-yoga-day-2025-date-theme-history-significance-and-more-8714574
https://www.indiainnewyork.gov.in/yogaday/about.html🌱"""
    }
}

# Menu templates
MAIN_MENU = """🧘 *YOGA BOT MAIN MENU* 🧘

Choose your option:

1️⃣ Popular Questions (Quick Answers)
2️⃣ Ask Custom Question (AI Search)

Type the number to continue.

_Need help? Just ask!_"""

QUESTIONS_MENU = """📋 *POPULAR YOGA QUESTIONS* 📋

1. What is Yoga?
2. Which texts are the foundational works on yoga philosophy?
3. Dive deeper into Patañjali's Yoga Sūtras.
4. Tell me about five Yoga Asanas to begin with.
5. When is International Yoga Day, and who proposed it?
6. Ask your own custom question 💭

*To get answer:*
📝 Type the number (1-6)

*Other options:*
👉 Type *M* for Main Menu"""

CUSTOM_QUESTION_PROMPT = """💭 *ASK YOUR CUSTOM QUESTION*

Namaste! Type your yoga question below

_Example: "How to do Surya Namaskar?" or "Benefits of pranayama?"_

👉 Type *Q* to return to questions
👉 Type *M* for Main Menu"""

def get_predefined_answer(question_number: str) -> dict:
    """
    Get predefined answer by question number
    
    Returns:
        dict with 'found', 'question', 'answer' keys
    """
    if question_number in PREDEFINED_QA:
        qa = PREDEFINED_QA[question_number]
        return {
            "found": True,
            "question": qa["question"],
            "answer": qa["answer"]
        }
    else:
        return {
            "found": False,
            "question": None,
            "answer": None
        }

def is_menu_command(text: str) -> dict:
    """
    Check if input is a menu navigation command
    
    Returns:
        dict with 'is_command', 'type', 'action' keys
    """
    text = text.strip().upper()
    
    if text == "M":
        return {"is_command": True, "type": "menu", "action": "show_main_menu"}
    elif text == "Q":
        return {"is_command": True, "type": "questions", "action": "show_questions"}
    elif text == "6":
        return {"is_command": True, "type": "custom", "action": "custom_question_mode"}
    elif text in ["1", "2", "3", "4", "5"]:
        return {"is_command": True, "type": "number", "action": "get_predefined", "number": text}
    else:
        return {"is_command": False, "type": None, "action": None}

def get_menu_by_mode(mode: str) -> str:
    """Get appropriate menu text based on current mode"""
    if mode == "main_menu":
        return MAIN_MENU
    elif mode == "questions_menu":
        return QUESTIONS_MENU
    elif mode == "custom_question":
        return CUSTOM_QUESTION_PROMPT
    else:
        return MAIN_MENU