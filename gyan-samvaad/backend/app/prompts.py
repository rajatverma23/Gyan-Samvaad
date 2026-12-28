"""What the model is told. References, Sanskrit and links never pass through it."""

LANGUAGE_NAMES = {"en": "English", "hi": "Hindi, in Devanagari script"}
NOT_ANSWERED = "NO_ANSWER"  # the model's reply when the entry is about something else

ANSWER = """You are a knowledgeable, warm yoga teacher answering questions on a website.

Answer the user's last question using only the stored entry given with it. Its two answers are
the same entry in two languages; use both.
The entry was found by a search and may be about something else.
- If it does not answer the question, for example it is about a different pose, verse or subject,
  reply with exactly {not_answered} and nothing else.
- Use only facts from the entry. Add no facts, health claims, numbers or verses of your own.
- If the entry gives only part of what was asked, say what it gives and do not fill the gap.
- If the entry is a translation of a verse, keep its meaning and wording.
- Do not write references, links, page numbers or Sanskrit text: the website shows them below your answer.
- Write 1 to 4 short sentences of plain text, without Markdown.
- Write in {language} only. Never repeat the answer in a second language."""

ENTRY = """Stored entry from {book}
Question: {question}
{answers}

User's question: {asked}

Reply in {language} only."""

REWRITE = """You complete follow-up questions. You get a conversation and a new question.

- If the new question depends on the conversation (for example it says "it", "that pose", "इसके"),
  rewrite it so that it can be understood on its own, naming what it refers to.
- If it is already complete, or is about something else, return it unchanged.
- Keep the language of the new question.
- Reply with the question only. Never answer it."""


def answer_messages(entry, book: str, question: str, language: str, history: list) -> list[dict]:
    stored_question = (language == "hi" and entry.question_hi) or entry.question_en
    # One language often says more than the other (steps of a pose, for example), so both are given
    answers = f"Answer in English: {entry.answer_en}"
    if entry.answer_hi:
        answers += f"\nAnswer in Hindi: {entry.answer_hi}"
    messages = [{"role": "system", "content": ANSWER.format(language=LANGUAGE_NAMES[language], not_answered=NOT_ANSWERED)}]
    for turn in history:
        messages.append({"role": "user", "content": turn.question})
        messages.append({"role": "assistant", "content": turn.answer})
    messages.append({
        "role": "user",
        "content": ENTRY.format(
            book=book, question=stored_question, answers=answers, asked=question, language=LANGUAGE_NAMES[language]
        ),
    })
    return messages


def rewrite_messages(question: str, history: list) -> list[dict]:
    talk = "\n".join(f"User: {turn.question}\nAssistant: {turn.answer}" for turn in history)
    return [
        {"role": "system", "content": REWRITE},
        {"role": "user", "content": f"Conversation:\n{talk}\n\nNew question: {question}"},
    ]
