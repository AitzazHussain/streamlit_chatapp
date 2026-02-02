import streamlit as st
from openai import OpenAI
import os
from datetime import datetime
import json

# Page configuration
st.set_page_config(
    page_title="Document Chat",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better UI
st.markdown("""
    <style>
    .main { padding: 2rem 1rem; }
    .stChatMessage { margin: 1rem 0; }
    [data-testid="stSidebar"] { background-color: #f0f2f6; }
    .document-info { background: #e3f2fd; padding: 1rem; border-radius: 0.5rem; margin: 1rem 0; }
    .chat-container { max-width: 900px; margin: 0 auto; }
    </style>
""", unsafe_allow_html=True)

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "document_content" not in st.session_state:
    st.session_state.document_content = None
if "document_name" not in st.session_state:
    st.session_state.document_name = None
if "saved_contexts" not in st.session_state:
    st.session_state.saved_contexts = {}
if "client" not in st.session_state:
    st.session_state.client = None

@st.cache_resource
def initialize_openai_client(api_key):
    """Initialize and cache OpenAI client"""
    return OpenAI(api_key=api_key)

@st.cache_data
def process_document(file_content: str, file_name: str):
    """Cache processed document content"""
    return {"content": file_content, "name": file_name, "processed_at": datetime.now().isoformat()}

def save_context(context_name: str):
    """Save current conversation context"""
    if st.session_state.messages:
        st.session_state.saved_contexts[context_name] = {
            "messages": st.session_state.messages.copy(),
            "document": st.session_state.document_name,
            "saved_at": datetime.now().isoformat()
        }
        st.success(f"Context '{context_name}' saved successfully!")
    else:
        st.warning("No conversation to save.")

def load_context(context_name: str):
    """Load saved conversation context"""
    if context_name in st.session_state.saved_contexts:
        context = st.session_state.saved_contexts[context_name]
        st.session_state.messages = context["messages"].copy()
        st.success(f"Context '{context_name}' loaded successfully!")
        st.rerun()
    else:
        st.error("Context not found.")

def clear_chat():
    """Clear current conversation"""
    st.session_state.messages = []
    st.rerun()

# Sidebar configuration
with st.sidebar:
    st.title("⚙️ Configuration")
    
    api_key = st.text_input("OpenAI API Key", type="password", help="Enter your OpenAI API key")
    
    if api_key:
        st.session_state.client = initialize_openai_client(api_key)
    
    st.divider()
    
    # Document upload section
    st.subheader("📁 Document Upload")
    uploaded_file = st.file_uploader("Upload a TXT document", type=["txt", "md", "pdf"])
    
    if uploaded_file:
        try:
            if uploaded_file.type == "application/pdf":
                st.info("PDF support requires PyPDF2. Install with: pip install PyPDF2")
            else:
                file_content = uploaded_file.read().decode('utf-8')
                processed = process_document(file_content, uploaded_file.name)
                st.session_state.document_content = processed["content"]
                st.session_state.document_name = processed["name"]
                st.success(f"✅ Document loaded: {uploaded_file.name}")
        except Exception as e:
            st.error(f"Error loading document: {e}")
    
    if st.session_state.document_name:
        st.markdown(f"""
        <div class="document-info">
        <strong>Current Document:</strong><br>
        📄 {st.session_state.document_name}<br>
        <small>Size: {len(st.session_state.document_content) / 1024:.2f} KB</small>
        </div>
        """, unsafe_allow_html=True)
    
    st.divider()
    
    # Context management
    st.subheader("💾 Context Management")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("💾 Save Context", use_container_width=True):
            st.session_state.show_save_dialog = True
    
    with col2:
        if st.button("🗑️ Clear Chat", use_container_width=True):
            clear_chat()
    
    if "show_save_dialog" in st.session_state and st.session_state.show_save_dialog:
        context_name = st.text_input("Context name:", key="context_name_input")
        if st.button("Save", key="save_btn"):
            if context_name:
                save_context(context_name)
                st.session_state.show_save_dialog = False
                st.rerun()
    
    if st.session_state.saved_contexts:
        st.subheader("📋 Saved Contexts")
        for context_name in st.session_state.saved_contexts.keys():
            col1, col2 = st.columns([3, 1])
            with col1:
                if st.button(f"📂 {context_name}", use_container_width=True, key=f"load_{context_name}"):
                    load_context(context_name)
            with col2:
                if st.button("×", key=f"delete_{context_name}"):
                    del st.session_state.saved_contexts[context_name]
                    st.rerun()

# Main chat interface
st.title("📄 Document Chat Assistant")

if not st.session_state.client:
    st.warning("⚠️ Please enter your OpenAI API key in the sidebar to proceed.")
else:
    if not st.session_state.document_content:
        st.info("📤 Upload a document in the sidebar to start chatting.")
    else:
        # Display chat messages
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
        
        # Chat input
        if prompt := st.chat_input("Ask something about your document..."):
            if not st.session_state.document_content:
                st.error("Please upload a document first.")
            else:
                # Add user message
                st.session_state.messages.append({"role": "user", "content": prompt})
                
                with st.chat_message("user"):
                    st.markdown(prompt)
                
                # Generate response with streaming
                with st.chat_message("assistant"):
                    try:
                        system_prompt = f"""You are a helpful assistant. Answer questions based ONLY on the following document content.
                        
DOCUMENT CONTENT:
---
{st.session_state.document_content}
---

Be concise and helpful. If the answer is not in the document, say so."""
                        
                        with st.spinner("Thinking..."):
                            stream = st.session_state.client.chat.completions.create(
                                model="gpt-5mini",
                                messages=[
                                    {"role": "system", "content": system_prompt},
                                    *st.session_state.messages
                                ],
                                stream=True,
                                temperature=0.7,
                                max_tokens=1000
                            )
                            
                            response_content = st.write_stream(stream)
                        
                        # Add assistant message
                        st.session_state.messages.append({"role": "assistant", "content": response_content})
                    
                    except Exception as e:
                        st.error(f"Error generating response: {e}")
