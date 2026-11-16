"""Chat interface. Usage: uv run streamlit run app.py"""

import streamlit as st

from agent.agent import KpiAgent

st.set_page_config(page_title="Assistente de Performance de Atendimento", page_icon="📊", layout="centered")
st.title("Assistente de Performance de Atendimento")
st.caption("RAG na documentação de atendimento + SQL nas tabelas de KPI · dados sintéticos da Lar Digital")


@st.cache_resource
def load_agent() -> KpiAgent:
    return KpiAgent()


agent = load_agent()
if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.subheader("Experimente perguntar")
    for example in [
        "Por que o SLA caiu em abril de 2026?",
        "Qual canal teve o pior SLA na semana de 06/04/2026?",
        "Quanto o chatbot economiza por mês?",
        "Quantos agentes por dia vamos precisar em agosto?",
    ]:
        if st.button(example, use_container_width=True):
            st.session_state.pending = example
    st.divider()
    st.caption(f"Modelo: {agent.settings.provider} · {agent.settings.chat_model}")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("details"):
            with st.expander("Fontes e consultas"):
                st.markdown(message["details"])

question = st.chat_input("Pergunte sobre KPIs, SLA, causas ou capacity") or st.session_state.pop("pending", None)
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Consultando documentação e dados..."):
            answer = agent.ask(question)
        st.markdown(answer.text)
        details = ""
        if answer.sources:
            details += "**Documentos:** " + ", ".join(f"`{s}`" for s in answer.sources) + "\n\n"
        for sql in answer.sql:
            details += f"```sql\n{sql}\n```\n"
        if details:
            with st.expander("Fontes e consultas"):
                st.markdown(details)
    st.session_state.messages.append({"role": "assistant", "content": answer.text, "details": details})
