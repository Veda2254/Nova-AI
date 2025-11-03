# backend/app/tools/pdf_qa_tool.py
import os
from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.retrievers import BM25Retriever
from langchain.retrievers import EnsembleRetriever

# --- NEW: Import DocArrayInMemorySearch and remove FAISS ---
from langchain_community.vectorstores import DocArrayInMemorySearch

from langchain_ollama import OllamaEmbeddings
from langchain_ollama.llms import OllamaLLM
from langchain.chains import create_history_aware_retriever, create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage

# --- Globals ---
pdf_chain = None
# This will be managed by main.py
pdf_shared_context = {}

# --- Prompts ---
contextualize_q_prompt = ChatPromptTemplate.from_messages([
    ("system", "Given a chat history and the latest user question which might reference context in the chat history, "
               "formulate a standalone question which can be understood without the chat history. "
               "Do NOT answer the question, just reformulate it if needed and otherwise return it as is."),
    MessagesPlaceholder("chat_history"),
    ("human", "{input}")
])

qa_prompt = ChatPromptTemplate.from_messages([
    ("system", "You are an assistant for answering questions based strictly on the uploaded PDF. "
               "Only use the retrieved context to answer the question. "
               "If the answer is not in the PDF, say '⚠️ I could not find this in the document.'\n\n{context}"),
    MessagesPlaceholder("chat_history"),
    ("human", "{input}")
])

# --- Setup Function ---
def load_pdf_context(pdf_path, context_dict):
    global pdf_chain, pdf_shared_context
    pdf_shared_context = context_dict

    if not pdf_path:
        pdf_chain = None
        print("PDF context has been cleared.")
        return

    print("\n--- PDF CONTEXT LOADING STARTED ---")
    current_pdf = os.path.basename(pdf_path)

    print("[1/4] Loading and splitting document...")
    loader = PyPDFLoader(file_path=pdf_path)
    documents = loader.load()
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=750, chunk_overlap=100)
    splits = text_splitter.split_documents(documents)

    print("[2/4] Initializing embeddings and vector store...")
    embedding = OllamaEmbeddings(model="nomic-embed-text")

    # --- CHANGED: Use DocArrayInMemorySearch instead of FAISS ---
    vectorstore = DocArrayInMemorySearch.from_documents(splits, embedding=embedding)
    vectorstore_retriever = vectorstore.as_retriever(search_kwargs={"k": 7})

    print("[3/4] Setting up keyword and ensemble retrievers...")
    bm25_retriever = BM25Retriever.from_documents(splits)
    bm25_retriever.k = 7
    ensemble_retriever = EnsembleRetriever(
        retrievers=[bm25_retriever, vectorstore_retriever],
        weights=[0.6, 0.4]
    )

    print("[4/4] Creating the RAG chain...")
    llm = OllamaLLM(model="gemma3:4b", temperature=0)
    contextual_retriever = create_history_aware_retriever(llm, ensemble_retriever, contextualize_q_prompt)
    qa_chain = create_stuff_documents_chain(llm, qa_prompt)
    pdf_chain = create_retrieval_chain(contextual_retriever, qa_chain)

    print(f"✅ PDF context successfully loaded from: {current_pdf}")
    print("--- PDF CONTEXT LOADING FINISHED ---\n")

# --- Main Tool Function ---
def answer_pdf_question(question, history):
    global pdf_chain
    if pdf_chain is None:
        return "❌ No PDF uploaded. Please upload a PDF before asking questions."

    chat_history_msgs = []
    for msg in history:
        if msg["role"] == "user":
            chat_history_msgs.append(HumanMessage(content=msg["content"]))
        elif msg["role"] == "assistant":
            chat_history_msgs.append(AIMessage(content=msg["content"]))

    response = pdf_chain.invoke({
        "input": question,
        "chat_history": chat_history_msgs
    })

    answer = response.get("answer", "").strip() or "⚠️ Sorry, I couldn't find an answer in the document."
    return f"📄 ({pdf_shared_context.get('name', 'PDF')}) {answer}"