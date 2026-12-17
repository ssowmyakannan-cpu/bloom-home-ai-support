# Bloom & Home — two-way live support (3-second polling)
"""Bloom & Home fictional storefront with embedded document support chat."""
import base64
import os
import re
from uuid import uuid4
from pathlib import Path

import streamlit as st
from rag import VectorIndex, load_documents, answer_question, gemini_generator, retrieval_query, SCOPE
from support_logic import quick_reply
from tickets import create_ticket, customer_thread, send_customer_message, end_customer_chat

st.set_page_config(page_title="Bloom & Home | Everyday living", page_icon="🌿", layout="wide", initial_sidebar_state="collapsed")

# Storefront and chat styling; the widget remains a native Streamlit container.
st.markdown('''<style>
.stApp {background:#faf9f5;color:#263b31;}
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stToolbar"] {display:none!important;}
[data-testid="stHeader"] {background:transparent; height:0;}
[data-testid="stMainBlockContainer"], .block-container {max-width:1220px;padding:1.5rem 2rem 5rem;}
.bh-nav {display:flex;align-items:center;justify-content:space-between;gap:16px;padding:6px 0 20px;border-bottom:1px solid #dddcd3;}
.bh-logo {font:600 29px Georgia,serif;letter-spacing:-1.2px;color:#23483c;}
.bh-navlinks {display:flex;gap:22px;align-items:center;font-size:13px;}
.bh-navlinks a {color:#345649;text-decoration:none;}
.bh-demo {font-size:11px;letter-spacing:1px;text-transform:uppercase;color:#69796c;}
.bh-hero {display:grid;grid-template-columns:1fr 1fr;min-height:340px;background:#e8e9df;border-radius:22px;overflow:hidden;margin:24px 0 20px;}
.bh-hero-copy {padding:46px 40px;align-self:center;}
.bh-kicker {font-size:11px;font-weight:700;letter-spacing:2px;color:#527363;text-transform:uppercase;}
.bh-hero h1 {font:normal clamp(32px,4vw,57px)/1.06 Georgia,serif;color:#254a3d;letter-spacing:-1.7px;margin:13px 0 17px;}
.bh-hero p {max-width:360px;color:#526459;font-size:15px;line-height:1.65;}
.bh-cta {display:inline-block;background:#234b40;color:white!important;text-decoration:none;border-radius:8px;padding:11px 20px;font-weight:600;font-size:13px;margin-top:10px;}
.bh-hero-art {width:100%;height:390px;object-fit:cover;object-position:center 65%;display:block;}
.bh-perks {display:grid;grid-template-columns:repeat(3,1fr);gap:10px;border-bottom:1px solid #dddcd3;padding:8px 0 24px;text-align:center;}
.bh-perks b {display:block;color:#28483b;font-size:13px;}
.bh-perks span {font-size:12px;color:#69776c;}
.bh-section-title {font:normal 31px Georgia,serif;color:#254a3d;margin:32px 0 5px;}
.bh-section-sub {color:#65766a;font-size:13px;margin-bottom:20px;}
.bh-products {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px;}
.bh-product {background:#fff;border:1px solid #e1e3db;border-radius:14px;overflow:hidden;}
.bh-product img {width:100%;aspect-ratio:1.35;object-fit:cover;object-position:center;display:block;}
.bh-product-copy {padding:16px 18px 20px;}
.bh-product h3 {font:normal 21px Georgia,serif;color:#28483b;margin:0 0 6px;}
.bh-product p {font-size:13px;color:#617166;margin:0;line-height:1.5;}
.bh-footer {margin-top:30px;padding:20px 0;color:#647569;border-top:1px solid #dddcd3;font-size:12px;}
/* Keyed container positioning. Keep the chat input inline inside the widget. */
.st-key-support_launcher {position:fixed!important;right:24px;bottom:22px;width:auto!important;max-width:calc(100vw - 32px);z-index:1000;}
.st-key-support_launcher button {background:#234b40!important;color:white!important;border:0!important;border-radius:999px!important;padding:.7rem 1.25rem!important;box-shadow:0 5px 24px #17362b33;font-weight:650;}
.st-key-support_widget {position:fixed!important;right:24px;bottom:20px;width:365px!important;max-width:calc(100vw - 24px)!important;max-height:calc(100dvh - 32px);overflow-y:auto;background:#fff!important;border:1px solid #d5dfd7;border-radius:18px;padding:13px 14px 11px;box-shadow:0 14px 48px #1b392e30;z-index:1001;gap:8px!important;color:#263b31;}
.st-key-support_widget [data-testid="stVerticalBlock"] {gap:8px;}
.bh-chat-title {font-weight:750;color:#234b40;font-size:16px;line-height:1.15;padding-top:4px;}
.bh-chat-sub {font-size:11px;color:#65766a;margin-top:4px;}
.st-key-support_widget button {color:#234b40!important;background:#fff!important;border-color:#d4ded5!important;border-radius:9px!important;min-height:32px;padding:4px 9px;font-size:12px;}
.st-key-support_widget button:hover {background:#eaf1eb!important;border-color:#527363!important;}
.st-key-support_messages {max-height:calc(100dvh - 240px)!important;min-height:110px;overflow-y:auto;}
.st-key-support_widget [data-testid="stChatMessage"] {background:#f0f4ee;color:#263b31;padding:9px 10px;border-radius:11px;margin:0;gap:6px;}
.st-key-support_widget [data-testid="stText"] {white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;}
.st-key-support_widget [data-testid="stChatMessage"] p {font-size:13px;line-height:1.55;color:#263b31;overflow-wrap:anywhere;}
.st-key-support_widget [data-testid="stCaptionContainer"] p {font-size:10px;color:#687b6d;line-height:1.4;}
.st-key-support_widget [data-testid="stChatInput"] textarea {font-size:13px;color:#263b31;background:#fff;}
.st-key-support_widget [data-testid="stChatInput"] {background:#fff;}
.bh-chat-note {font-size:10px;color:#687b6d;text-align:center;line-height:1.4;}
@media(max-width:700px){.block-container,[data-testid="stMainBlockContainer"]{padding:1rem 1rem 5rem;}.bh-navlinks{gap:10px;}.bh-hero{grid-template-columns:1fr;}.bh-hero-copy{padding:30px 24px;}.bh-hero-art{min-height:0;max-height:230px;}.bh-products{grid-template-columns:1fr;}.bh-perks{gap:5px;}.bh-perks span{font-size:10px;}.st-key-support_widget{right:12px;bottom:12px;}.st-key-support_launcher{right:12px;bottom:12px;}}
</style>''', unsafe_allow_html=True)

# Licensed stock photography. Local files take priority over remote sources.
PHOTO_URLS = {'hero': 'https://images.pexels.com/photos/5490356/pexels-photo-5490356.jpeg?cs=srgb&dl=pexels-rachel-claire-5490356.jpg&fm=jpg', 'cushion': 'https://images.pexels.com/photos/37023127/pexels-photo-37023127.jpeg?cs=srgb&dl=pexels-sami-raad-849408941-37023127.jpg&fm=jpg', 'mug': 'https://images.pexels.com/photos/6312133/pexels-photo-6312133.jpeg?cs=srgb&dl=pexels-ekaterina-bolovtsova-6312133.jpg&fm=jpg', 'board': 'https://images.pexels.com/photos/1087909/pexels-photo-1087909.jpeg?cs=srgb&dl=pexels-monicore-1087909.jpg&fm=jpg'}

@st.cache_data(show_spinner=False)
def photo_uri(kind):
    from html import escape
    path = Path(__file__).resolve().parent / 'assets' / (kind + '.jpg')
    if path.is_file():
        return 'data:image/jpeg;base64,' + base64.b64encode(path.read_bytes()).decode('ascii')
    return escape(PHOTO_URLS[kind], quote=True)

st.markdown(f'''
<div class="bh-nav"><div class="bh-logo">bloom &amp; home</div><div class="bh-navlinks"><a href="#collection">Collection</a><a href="#customer-care">Customer care</a></div><span class="bh-demo">Demo store</span></div>
<div class="bh-hero"><div class="bh-hero-copy"><div class="bh-kicker">Thoughtful everyday living</div><h1>Make room for<br>the good things.</h1><p>Simple, timeless homeware for the moments that make a house feel like home.</p><a class="bh-cta" href="#collection">Explore the collection</a></div><img class="bh-hero-art" src="{photo_uri('hero')}" alt="Sunlit living room with sofa, cushions and natural textures"></div>
<div class="bh-perks"><div><b>UAE delivery</b><span>2–4 business days after dispatch</span></div><div><b>Free standard delivery</b><span>On orders of AED 150 or more</span></div><div><b>14-day returns</b><span>Eligible unused items</span></div></div>
<h2 id="collection" class="bh-section-title">Everyday favourites</h2><p class="bh-section-sub">A considered collection of simple home essentials. Images are illustrative stock photography.</p>
<div class="bh-products">
<div class="bh-product"><img src="{photo_uri('cushion')}" alt="Neutral woven decorative cushions"><div class="bh-product-copy"><h3>Linen Cloud Cushion Cover</h3><p>Cotton-linen blend · 45 × 45 cm</p></div></div>
<div class="bh-product"><img src="{photo_uri('mug')}" alt="Beige speckled mug"><div class="bh-product-copy"><h3>Terra Ceramic Mug</h3><p>350 mL · Microwave and dishwasher safe</p></div></div>
<div class="bh-product"><img src="{photo_uri('board')}" alt="Rustic wooden serving board"><div class="bh-product-copy"><h3>Oakwood Serving Board</h3><p>Acacia wood · Hand wash only</p></div></div>
</div><div class="bh-footer" id="customer-care"><strong>Need a hand?</strong> Open Customer Care for delivery, returns and product questions.<br>Fictional portfolio storefront · No real purchases or customer records.<br>Photography: Rachel Claire, Sami Raad, Katrin Bolovtsova and monicore / Pexels.</div>
''', unsafe_allow_html=True)

@st.cache_resource(show_spinner=False)
def index():
    return VectorIndex(load_documents(Path(__file__).parent / 'knowledge'))


def setting(name):
    value = os.getenv(name, '')
    if not value:
        try:
            value = st.secrets.get(name, '')
        except Exception:
            pass
    return str(value).strip()


POLICY_LABELS = {'products':'Product information','returns':'Returns & refunds policy','shipping':'Delivery policy','support':'Customer care policy'}


def policy_labels(sources):
    labels = []
    for source in sources or []:
        raw = re.sub(r',\s*page\s+\d+$', '', str(source.get('source', '')), flags=re.I)
        label = POLICY_LABELS.get(Path(raw).stem.lower(), 'Support information')
        if label not in labels:
            labels.append(label)
    return labels


st.session_state.setdefault('support_open', False)
st.session_state.setdefault('messages', [])
st.session_state.setdefault('previous', '')
st.session_state.setdefault('pending_question', None)
st.session_state.setdefault('support_session', uuid4().hex)
st.session_state.setdefault('human_request_key', None)
st.session_state.setdefault('human_error', '')


def toggle_chat():
    st.session_state.support_open = not st.session_state.support_open


def reset_chat():
    st.session_state.messages = []
    st.session_state.previous = ''
    st.session_state.pending_question = None
    st.session_state.support_session = uuid4().hex
    st.session_state.human_request_key = None
    st.session_state.human_error = ''
    st.session_state.pop('human_unsent', None)


def select_question(question):
    st.session_state.pending_question = question


def start_handoff(item):
    try:
        create_ticket(st.session_state.support_session, item['request_key'], item['question'], item.get('context', ''))
        st.session_state.human_request_key = item['request_key']
        st.session_state.human_error = ''
    except Exception:
        st.session_state.human_error = 'Support desk unavailable. Please try again.'
    st.rerun()


@st.fragment(run_every=3)
def render_human_thread():
    """Poll only the transcript; leave the customer's composer untouched."""
    try:
        ticket = customer_thread(st.session_state.support_session, st.session_state.human_request_key)
    except Exception:
        st.caption('Support desk unavailable. Retrying automatically.')
        return
    if ticket is None:
        st.caption('Support conversation not found.')
        return
    st.caption(f"Ticket #{ticket['id'][:8].upper()} · {ticket['status']}")
    # The original question is already visible in the preceding AI transcript.
    for message in ticket['messages'][1:]:
        human = message['sender'] == 'agent'
        with st.chat_message('assistant' if human else 'user', avatar='👤' if human else None):
            if human:
                st.markdown('**Support agent**')
            st.text(message['text'])
    if ticket['status'] == 'Open':
        st.caption('Waiting for a support agent. You can send more details now.')
    elif ticket['status'] == 'Resolved':
        st.caption('Human support conversation ended.')


def show_message(item, offer=False):
    role = item['role']
    with st.chat_message(role, avatar='🌿' if role == 'assistant' else None):
        st.markdown(item['text'], unsafe_allow_html=False)
        labels = policy_labels(item.get('sources'))
        if labels:
            st.caption('From our ' + ' · '.join(labels).lower())
    if offer and item.get('needs_human') and item.get('request_key'):
        if st.button('Request human help', key='handoff_'+item['request_key']):
            start_handoff(item)


if not st.session_state.support_open:
    with st.container(key='support_launcher'):
        st.button('💬  Customer Care', key='open_support', on_click=toggle_chat)
else:
    with st.container(key='support_widget'):
        title, close = st.columns([5, 1])
        with title:
            st.markdown('<div class="bh-chat-title">🌿 Bloom &amp; Home Care</div><div class="bh-chat-sub">Shopping support assistant</div>', unsafe_allow_html=True)
        with close:
            st.button('✕', key='close_support', on_click=toggle_chat, help='Close chat')

        active_key = st.session_state.human_request_key
        active_ticket = None
        if active_key:
            try:
                active_ticket = customer_thread(st.session_state.support_session, active_key)
            except Exception:
                pass
        ended = bool(active_ticket and active_ticket['status'] == 'Resolved')
        if active_key:
            st.caption('Human support · Chat ended' if ended else 'Human support · Live conversation')
        # Fixed-height chat history.
        messages = st.container(key='support_messages', height=320, border=False)
        with messages:
            show_message({'role':'assistant','text':'Hi! Welcome to Bloom & Home. How can I help you today?'})
            for i, item in enumerate(st.session_state.messages):
                show_message(item, offer=not active_key and i == len(st.session_state.messages)-1)
            if active_key:
                render_human_thread()
            if not st.session_state.messages:
                topics = [('Delivery','How long does delivery take?'),('Returns','What is your return policy?'),('Products','What products do you sell?'),('Human support','I need a human agent')]
                for row in range(0, len(topics), 2):
                    for col, (label, prompt) in zip(st.columns(2), topics[row:row+2]):
                        with col:
                            st.button(label, key='topic_'+label, on_click=select_question, args=(prompt,), use_container_width=True)

        typed = st.chat_input('Message your support agent…' if active_key else 'Type a question…', key='support_chat_input', max_chars=500, disabled=ended)
        if active_key and not ended:
            if st.button('End human chat', key='end_human'):
                try:
                    end_customer_chat(st.session_state.support_session, active_key)
                    st.session_state.human_error = ''
                    st.rerun()
                except Exception:
                    st.session_state.human_error = 'Could not end the chat. Please try again.'
        else:
            st.button('Return to assistant' if ended else 'New conversation', key='reset_support', on_click=reset_chat)
        if st.session_state.human_error:
            st.error(st.session_state.human_error)
            if st.session_state.get('human_unsent'):
                st.text('Unsent: ' + st.session_state.human_unsent)
        st.markdown('<div class="bh-chat-note">Demo assistant · Please do not share personal information.</div>', unsafe_allow_html=True)
        question = typed or st.session_state.pending_question
        st.session_state.pending_question = None
        if question and active_key:
            # Never send human-chat messages to RAG or Gemini.
            try:
                send_customer_message(st.session_state.support_session, active_key, question, uuid4().hex)
                st.session_state.human_error = ''
                st.session_state.pop('human_unsent', None)
            except Exception:
                st.session_state.human_error = 'Message not sent. Please try again or end the chat.'
                st.session_state.human_unsent = question
            st.rerun()
        elif question:
            user = {'role':'user','text':question}
            st.session_state.messages.append(user)
            with messages:
                show_message(user)
                with st.spinner('Thinking…'):
                    try:
                        result = quick_reply(question)
                        if result is None:
                            if not SCOPE.search(retrieval_query(question, st.session_state.previous)):
                                result = {'answer':'I can help with Bloom & Home products, delivery, returns and customer care. What would you like to know?', 'sources':[], 'needs_human':False}
                            else:
                                key, model = setting('GEMINI_API_KEY'), setting('GEMINI_MODEL')
                                if not key or not model:
                                    raise ValueError('Missing configuration')
                                generate = gemini_generator(key, model)
                                def customer_answer(system, prompt):
                                    return generate(system + '\nWrite naturally for a customer. Do not include raw filenames, chunk IDs, citation markers, technical retrieval details or JSON in the answer text. Keep structured citations in the separate citations field.', prompt)
                                result = answer_question(question, index().search, customer_answer, st.session_state.previous)
                                if result['needs_human']:
                                    result['answer'] = 'I don’t have enough information to answer that. You can send your question to our demo support desk below.'
                    except Exception:
                        result = {'answer':'Sorry, customer care is temporarily unavailable. Please try again.','sources':[],'needs_human':False}
                if not result['needs_human'] and result.get('sources'):
                    st.session_state.previous = retrieval_query(question, st.session_state.previous)[-500:]
                reply = {'role':'assistant','text':result['answer'],'sources':result['sources'],'needs_human':result['needs_human']}
                if result['needs_human']:
                    reply.update(request_key=uuid4().hex, question=question, context=st.session_state.previous[:500])
                st.session_state.messages.append(reply)
                st.session_state.messages = st.session_state.messages[-20:]
            st.rerun()
