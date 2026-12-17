"""Separate local-only support agent demo; never expose this app publicly."""
import os
import hmac
import streamlit as st
from tickets import agent_queue, agent_thread, send_agent_message, STATUSES
from uuid import uuid4

st.set_page_config(page_title='Bloom & Home | Support desk', page_icon='🌿', layout='wide')
st.title('Bloom & Home · Support desk')
st.caption('Local demo · Fictional questions only')
password = os.getenv('SUPPORT_AGENT_PASSWORD', '')
if not password:
    try:
        password = str(st.secrets.get('SUPPORT_AGENT_PASSWORD', ''))
    except Exception:
        pass
if len(password) < 12:
    st.warning('Set SUPPORT_AGENT_PASSWORD (at least 12 characters) in .streamlit/secrets.toml before opening the support desk.')
    st.stop()
if not st.session_state.get('agent_authenticated'):
    with st.form('agent_login'):
        supplied = st.text_input('Agent password', type='password')
        if st.form_submit_button('Sign in'):
            if hmac.compare_digest(supplied.encode(), password.encode()):
                st.session_state.agent_authenticated = True
                st.rerun()
            else:
                st.error('Incorrect password.')
    st.stop()
if st.button('Sign out'):
    st.session_state.agent_authenticated = False
    st.rerun()
st.session_state.setdefault('selected_ticket', None)

@st.fragment(run_every=3)
def queue_panel():
    try:
        tickets = agent_queue()
    except Exception:
        st.warning('Support queue unavailable. Retrying automatically.')
        return
    cols = st.columns(3)
    for col, status in zip(cols, STATUSES):
        col.metric(status, sum(t['status'] == status for t in tickets))
    st.caption('Most recent 100 tickets · Updates automatically')
    if not tickets:
        st.info('No support requests yet.')
    for t in tickets:
        if st.button(f"#{t['id'][:8].upper()} · {t['status']} · {t['question'][:50]}", key='select_'+t['id'], use_container_width=True):
            st.session_state.selected_ticket = t['id']
            st.rerun()

@st.fragment(run_every=3)
def transcript_panel(ticket_id):
    try:
        thread = agent_thread(ticket_id)
    except Exception:
        st.warning('Conversation unavailable. Retrying automatically.')
        return
    if not thread:
        st.info('Conversation not found.')
        return
    st.subheader(f"Ticket #{ticket_id[:8].upper()}")
    st.caption(thread['status'])
    if thread['context']:
        with st.expander('Previous customer question'):
            st.text(thread['context'])
    with st.container(height=360):
        for message in thread['messages']:
            human = message['sender'] == 'agent'
            with st.chat_message('assistant' if human else 'user', avatar='👤' if human else None):
                st.markdown('**Support agent**' if human else '**Customer**')
                st.text(message['text'])
    if thread['status'] == 'Resolved':
        st.info('The customer has ended the conversation. No further replies can be sent.')

queue, conversation = st.columns([1, 2])
with queue:
    st.subheader('Support queue')
    queue_panel()
with conversation:
    ticket_id = st.session_state.selected_ticket
    if not ticket_id:
        st.info('Select a support conversation from the queue.')
    else:
        transcript_panel(ticket_id)
        # Keep the composer outside the polling fragment so typing is uninterrupted.
        if st.session_state.get('sent_ticket') == ticket_id:
            st.session_state.pop('draft_'+ticket_id, None)
            st.session_state.pop('sent_ticket', None)
        with st.form('agent_reply_'+ticket_id, clear_on_submit=False):
            reply = st.text_area('Message to customer', max_chars=2000, key='draft_'+ticket_id)
            if st.form_submit_button('Send message'):
                try:
                    send_agent_message(ticket_id, reply, uuid4().hex)
                    st.session_state['sent_ticket'] = ticket_id
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
                except Exception:
                    st.error('Unable to send. Please try again.')
