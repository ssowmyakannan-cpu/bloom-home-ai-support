"""Local, token-free conversational handling before RAG."""
import re


def quick_reply(question):
    q = re.sub(r'\s+', ' ', question.strip().casefold()).strip(' !?.😊👋')
    if re.fullmatch(r'(hi|hey|hello|hi there|hello there|hey there|good morning|good afternoon|good evening)', q):
        return {'answer': 'Hello! Welcome to Bloom & Home. How can I help you today?', 'sources': [], 'needs_human': False}
    if re.fullmatch(r'(thanks|thank you|thanks a lot|thank you so much|many thanks|thankyou)', q):
        return {'answer': 'You’re welcome! Let me know if you need anything else.', 'sources': [], 'needs_human': False}
    if re.fullmatch(r'(bye|goodbye|see you|see you later|good night)', q):
        return {'answer': 'Thanks for visiting Bloom & Home. Have a lovely day!', 'sources': [], 'needs_human': False}
    if re.fullmatch(r'(human( support)?|agent|customer support|contact support|talk to (a )?human)', q) or re.search(r'\b(?:speak|talk|connect|contact|reach|need|want|request)\b.{0,45}\b(?:human|agent|representative|customer support|support team)\b', q):
        return {'answer': 'I can send your question to our demo support desk. Select Request human help below.', 'sources': [], 'needs_human': True}
    return None
