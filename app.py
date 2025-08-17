import os
import json
import uuid
import time
from datetime import datetime, date
from typing import List, Dict, Any

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import streamlit as st

from data_sources import search_pubmed, fetch_pubmed_details, search_patentsview, search_clinical_trials
from analysis import yearly_counts, simple_gap_analysis, cluster_texts, extract_top_terms
from db import get_engine, ensure_schema, log_event, upsert_query

# --- Streamlit Page Config ---
st.set_page_config(
    page_title="SaúdeJá • Jornada de Inovação",
    page_icon="🧭",
    layout="wide"
)

# --- Session & Privacy ---
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

SESSION_ID = st.session_state.session_id

# --- Header ---
st.title("🧭 Jornada Interativa de Desenvolvimento & Inovação — SaúdeJá")
st.caption("Explore oportunidades tecnológicas com dados públicos (PubMed, PatentsView, ClinicalTrials). Todas as interações são **anonimizadas** e registradas apenas com um UUID de sessão.")

# --- Database init (Postgres via DATABASE_URL or fallback SQLite) ---
engine = get_engine()
ensure_schema(engine)

# --- Sidebar: Inputs ---
with st.sidebar:
    st.header("⚙️ Parâmetros")
    topic = st.text_input("Tema de Interesse (ex.: 'tratamento de diabetes')", value="tratamento de diabetes")
    col_a, col_b = st.columns(2)
    start_year = col_a.number_input("Ano inicial", min_value=1990, max_value=datetime.now().year, value=2020, step=1)
    end_year = col_b.number_input("Ano final", min_value=1990, max_value=datetime.now().year, value=datetime.now().year, step=1)
    st.markdown("---")
    st.subheader("Fontes")
    use_pubmed = st.checkbox("Artigos — PubMed", value=True)
    use_patents = st.checkbox("Patentes — PatentsView", value=True)
    use_trials = st.checkbox("Ensaios — ClinicalTrials.gov", value=False)
    st.markdown("---")
    max_results = st.slider("Limite por fonte", min_value=20, max_value=200, value=80, step=20)
    st.markdown("---")
    st.subheader("Privacidade")
    st.write(f"ID de sessão: `{SESSION_ID}`")
    st.caption("Não coletamos nome, e-mail ou IP. Consulte README para detalhes LGPD.")

tab1, tab2, tab3, tab4 = st.tabs(["🔎 Descoberta", "📈 Tendências & Gaps", "🧠 Clusters & Palavras‑chave", "📤 Relatório"])

@st.cache_data(show_spinner=False, ttl=60*30)
def run_discovery(topic: str, start_year: int, end_year: int, max_results: int,
                  use_pubmed: bool, use_patents: bool, use_trials: bool):
    payload = {
        "topic": topic,
        "start_year": start_year,
        "end_year": end_year,
        "max_results": max_results,
        "use_pubmed": use_pubmed,
        "use_patents": use_patents,
        "use_trials": use_trials,
    }
    return payload

with tab1:
    st.subheader("🔎 Descoberta guiada")
    st.write("Preencha os parâmetros na barra lateral e clique em **Executar análise**.")

    if st.button("🚀 Executar análise", type="primary"):
        params = run_discovery(topic, start_year, end_year, max_results, use_pubmed, use_patents, use_trials)
        log_event(engine, SESSION_ID, "run_analysis_clicked", params)
        st.success("Parâmetros registrados. Iniciando consultas...")

        results = {}
        totals = {}

        # PubMed
        if use_pubmed:
            with st.spinner("Consultando PubMed..."):
                ids = search_pubmed(topic, start_year, end_year, retmax=max_results)
                pubmed_df = fetch_pubmed_details(ids)
                if not pubmed_df.empty:
                    pubmed_df["source"] = "pubmed"
                results["pubmed"] = pubmed_df
                totals["Artigos (PubMed)"] = len(pubmed_df)
                log_event(engine, SESSION_ID, "fetched_pubmed", {"n": len(pubmed_df)})
                upsert_query(engine, SESSION_ID, topic, "pubmed", len(pubmed_df))
        else:
            results["pubmed"] = pd.DataFrame()

        # Patents
        if use_patents:
            with st.spinner("Consultando PatentsView..."):
                patents_df = search_patentsview(topic, start_year, end_year, per_page=max_results)
                if not patents_df.empty:
                    patents_df["source"] = "patent"
                results["patents"] = patents_df
                totals["Patentes (PatentsView)"] = len(patents_df)
                log_event(engine, SESSION_ID, "fetched_patents", {"n": len(patents_df)})
                upsert_query(engine, SESSION_ID, topic, "patents", len(patents_df))
        else:
            results["patents"] = pd.DataFrame()

        # ClinicalTrials
        if use_trials:
            with st.spinner("Consultando ClinicalTrials.gov..."):
                trials_df = search_clinical_trials(topic, start_year, end_year, max_results)
                if not trials_df.empty:
                    trials_df["source"] = "trial"
                results["trials"] = trials_df
                totals["Ensaios (CT.gov)"] = len(trials_df)
                log_event(engine, SESSION_ID, "fetched_trials", {"n": len(trials_df)})
                upsert_query(engine, SESSION_ID, topic, "trials", len(trials_df))
        else:
            results["trials"] = pd.DataFrame()

        st.session_state["results"] = results
        st.session_state["totals"] = totals
        st.rerun()

    # If there are results in the state, show quick summary
    if "totals" in st.session_state:
        st.info("Resumo da coleta")
        c1, c2, c3 = st.columns(3)
        totals = st.session_state["totals"]
        c1.metric("Artigos (PubMed)", totals.get("Artigos (PubMed)", 0))
        c2.metric("Patentes (PatentsView)", totals.get("Patentes (PatentsView)", 0))
        c3.metric("Ensaios (CT.gov)", totals.get("Ensaios (CT.gov)", 0))

        with st.expander("🔍 Visualizar tabelas (amostra)"):
            res = st.session_state["results"]
            if not res["pubmed"].empty:
                st.markdown("**PubMed — Top 10**")
                st.dataframe(res["pubmed"].head(10))
            if not res["patents"].empty:
                st.markdown("**Patentes — Top 10**")
                st.dataframe(res["patents"].head(10))
            if not res["trials"].empty:
                st.markdown("**Ensaios — Top 10**")
                st.dataframe(res["trials"].head(10))

with tab2:
    st.subheader("📈 Tendências & Gaps")
    res = st.session_state.get("results")
    if not res:
        st.warning("Execute a análise na aba **Descoberta** primeiro.")
    else:
        # Yearly counts
        pubmed_counts = yearly_counts(res["pubmed"], date_col="pub_date")
        patent_counts = yearly_counts(res["patents"], date_col="patent_date")
        trials_counts = yearly_counts(res["trials"], date_col="start_date")

        col1, col2, col3 = st.columns(3)
        with col1:
            st.markdown("**Artigos por ano**")
            fig1, ax1 = plt.subplots()
            ax1.bar(pubmed_counts.index.astype(str), pubmed_counts.values)
            ax1.set_xlabel("Ano")
            ax1.set_ylabel("Qtde")
            st.pyplot(fig1)

        with col2:
            st.markdown("**Patentes por ano**")
            fig2, ax2 = plt.subplots()
            ax2.bar(patent_counts.index.astype(str), patent_counts.values)
            ax2.set_xlabel("Ano")
            ax2.set_ylabel("Qtde")
            st.pyplot(fig2)

        with col3:
            st.markdown("**Ensaios por ano**")
            fig3, ax3 = plt.subplots()
            ax3.bar(trials_counts.index.astype(str), trials_counts.values)
            ax3.set_xlabel("Ano")
            ax3.set_ylabel("Qtde")
            st.pyplot(fig3)

        # Gap analysis
        insights = simple_gap_analysis(pubmed_counts, patent_counts, trials_counts)
        st.markdown("### 🔎 Insights automáticos de gaps")
        for i in insights:
            st.write(f"- {i}")

        log_event(engine, SESSION_ID, "gap_analysis_viewed", {
            "pubmed_years": len(pubmed_counts),
            "patent_years": len(patent_counts),
            "trial_years": len(trials_counts)
        })

with tab3:
    st.subheader("🧠 Clusters & Palavras‑chave")
    res = st.session_state.get("results")
    if not res:
        st.warning("Execute a análise na aba **Descoberta** primeiro.")
    else:
        # Prepare texts
        texts = []
        labels = []
        if not res["pubmed"].empty:
            for _, r in res["pubmed"].iterrows():
                text = " ".join([str(r.get("title","")), str(r.get("abstract",""))]).strip()
                if text:
                    texts.append(text)
                    labels.append("Artigo")
        if not res["patents"].empty:
            for _, r in res["patents"].iterrows():
                text = " ".join([str(r.get("title","")), str(r.get("abstract",""))]).strip()
                if text:
                    texts.append(text)
                    labels.append("Patente")
        if not res["trials"].empty:
            for _, r in res["trials"].iterrows():
                text = " ".join([str(r.get("title","")), str(r.get("summary",""))]).strip()
                if text:
                    texts.append(text)
                    labels.append("Ensaio")

        if len(texts) < 6:
            st.info("Colete mais resultados para habilitar o clustering (mínimo recomendado: 6 textos).")
        else:
            k = st.slider("Número de clusters (k)", min_value=2, max_value=6, value=3, step=1)
            clustered, top_terms = cluster_texts(texts, k=k)
            st.markdown("#### Tópicos detectados")
            for idx, terms in top_terms.items():
                st.write(f"**Cluster {idx}** → {', '.join(terms)}")

            # Small table preview
            preview = pd.DataFrame({"tipo": labels, "cluster": clustered["cluster"], "texto": clustered["text"].str.slice(0, 160) + "..."})
            st.dataframe(preview.head(15))

            log_event(engine, SESSION_ID, "clustering_done", {"k": k, "n_texts": len(texts)})

with tab4:
    st.subheader("📤 Gerar Relatório")
    res = st.session_state.get("results")
    if not res:
        st.warning("Execute a análise na aba **Descoberta** primeiro.")
    else:
        # Assemble a simple markdown report
        topic_str = topic
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        pub_n = len(res["pubmed"]) if "pubmed" in res and isinstance(res["pubmed"], pd.DataFrame) else 0
        pat_n = len(res["patents"]) if "patents" in res and isinstance(res["patents"], pd.DataFrame) else 0
        tri_n = len(res["trials"]) if "trials" in res and isinstance(res["trials"], pd.DataFrame) else 0

        pub_counts = yearly_counts(res["pubmed"], date_col="pub_date")
        pat_counts = yearly_counts(res["patents"], date_col="patent_date")
        tri_counts = yearly_counts(res["trials"], date_col="start_date")

        insights = simple_gap_analysis(pub_counts, pat_counts, tri_counts)

        md = []
        md.append(f"# Relatório — Jornada de Inovação (SaúdeJá)")
        md.append(f"**Tema:** {topic_str}")
        md.append(f"**Janela:** {start_year}–{end_year}")
        md.append(f"**Data/Hora:** {now}")
        md.append("")
        md.append("## Resumo")
        md.append(f"- Artigos (PubMed): **{pub_n}**")
        md.append(f"- Patentes (PatentsView): **{pat_n}**")
        md.append(f"- Ensaios (CT.gov): **{tri_n}**")
        md.append("")
        md.append("## Tendências (por ano)")
        md.append(f"- Artigos: {dict(pub_counts)}")
        md.append(f"- Patentes: {dict(pat_counts)}")
        md.append(f"- Ensaios: {dict(tri_counts)}")
        md.append("")
        md.append("## Insights de Gaps")
        for i in insights:
            md.append(f"- {i}")
        md.append("")
        md.append("## Amostras")
        if not res['pubmed'].empty:
            md.append("### PubMed (top 5)")
            for _, r in res["pubmed"].head(5).iterrows():
                md.append(f"- {r.get('pub_date','?')}: {r.get('title','(sem título)')} — PMID {r.get('pmid','?')}")
        if not res['patents'].empty:
            md.append("### Patentes (top 5)")
            for _, r in res["patents"].head(5).iterrows():
                md.append(f"- {r.get('patent_date','?')}: {r.get('title','(sem título)')} — Nº {r.get('patent_number','?')}")
        if not res['trials'].empty:
            md.append("### Ensaios (top 5)")
            for _, r in res["trials"].head(5).iterrows():
                md.append(f"- {r.get('start_date','?')}: {r.get('title','(sem título)')} — {r.get('nct_id','?')}")

        report_text = "\n".join(md)
        st.download_button("📄 Baixar relatório (Markdown)", report_text, file_name="relatorio_saudeja.md")

        log_event(engine, SESSION_ID, "report_generated", {"length": len(report_text)})
        st.success("Relatório gerado!")
