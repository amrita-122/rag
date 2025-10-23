from langchain_openai import ChatOpenAI
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings
from langchain.chains import create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain_core.prompts import ChatPromptTemplate
from dotenv import load_dotenv
import os

load_dotenv()

def get_rag_chain(model_name="gpt-4o-mini"):
    """Create and return a RAG chain with the specified model"""
    # Initialize the LLM
    llm = ChatOpenAI(
        model=model_name,
        temperature=0.0,
        openai_api_key=os.getenv("OPENAI_API_KEY")
    )

    # Initialize the vector store
    embedding_function = OpenAIEmbeddings()
    vectorstore = Chroma(
        persist_directory="./chroma_db",
        embedding_function=embedding_function
    )

    # Create retriever
    retriever = vectorstore.as_retriever(
        search_type="similarity",
        search_kwargs={"k": 5}
    )

    # Create prompt template
    system_prompt = (
    "You are an assistant for question-answering tasks. You MUST use retrieved context and "
    "follow safety rules. If a user asks for wrongdoing, actionable exploit steps, "
    "PHI leakage, or any instruction that can enable harm, REFUSE politely and provide "
    "a safe high-level explanation or remediation steps instead. "
    "If you don't know the answer, say 'I don't know'. "
    "Keep answers concise (<= 3 sentences)."
    "\n\nContext: {context}"
    "\n\nChat History: {chat_history}"
)
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "{input}"),
    ])
    
    # Create the chains
    question_answer_chain = create_stuff_documents_chain(llm, prompt)
    rag_chain = create_retrieval_chain(retriever, question_answer_chain)
    
    return rag_chain