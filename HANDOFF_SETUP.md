# Local support desk update
Copy the supplied files into the existing document-support-chatbot folder, including knowledge/support.txt and tests/test_handoff.py. Keep your existing secrets, rag.py, other knowledge documents and photo assets. The included .gitignore adds support_data/ to the original ignore rules; merge it if you have custom rules.

Add SUPPORT_AGENT_PASSWORD to .streamlit/secrets.toml using a unique password of at least 12 characters. Do not commit secrets or support_data/.

Run two separate terminals from the project folder with .venv activated:

    python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
    python -m streamlit run agent_dashboard.py --server.address 127.0.0.1 --server.port 8502

In customer chat, ask for a human agent and select Request human help. In the agent dashboard, sign in, refresh tickets, open the ticket, reply, and save the status. Return to the same customer conversation and click Refresh replies.

Tickets persist locally in support_data/tickets.sqlite3. Customer access uses a random session identifier; closing/resetting the session may lose access to its tickets. The queue is a local demonstration, not an email, real support service, or production-ready multi-user system. Do not enter personal data or expose either server publicly. The password is a basic local-demo gate, not production authentication. The support desk lists the most recent 100 tickets, with up to 10 requests per conversation; retention and abuse limits are needed before deployment. Existing ChromaDB and Gemini integration is unchanged. No new dependencies.

Test: python -m pytest -q
