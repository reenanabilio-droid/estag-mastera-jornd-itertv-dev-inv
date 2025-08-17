# 🧭 SaúdeJá — Jornada Interativa de Desenvolvimento & Inovação (Streamlit)

Uma aplicação **Streamlit** em Python para guiar profissionais de P&D na **descoberta de oportunidades tecnológicas** (procedimentos, protocolos, medicamentos, instrumentos, aparelhos, próteses).

> **Fontes integradas (sem chave de API):**
> - Artigos científicos: **PubMed (NCBI E-utilities)**
> - Patentes: **PatentsView API**
> - Ensaios clínicos: **ClinicalTrials.gov**
>
> **Banco de dados:** PostgreSQL (Neon/Supabase/Aiven) via **SQLAlchemy**. *(há fallback em SQLite apenas para desenvolvimento local)*

## ✨ O que a jornada faz
- Entrada de **tema** (ex.: "tratamento de diabetes") e **janela temporal**.
- Busca **artigos**, **patentes** e **ensaios** (on‑demand, limites configuráveis).
- **Visualizações** de tendência por ano (matplotlib) e **insights de gaps** automáticos.
- **Clustering** (TF‑IDF + KMeans) para sugerir **tópicos/linhas de pesquisa**.
- **Relatório** em Markdown com amostras e achados.
- **Registro anônimo** de interações e consultas em banco relacional (LGPD).

## 🧪 Demo local (dev)
```bash
# 1) Crie e ative um ambiente
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 2) Instale dependências
pip install -r requirements.txt

# 3) Rode a aplicação
streamlit run app.py
```

> Sem `DATABASE_URL` a app usa **SQLite** local (`local.db`) apenas para desenvolvimento. Para avaliação/produção use Postgres (Neon/Supabase).

## 🌐 Deploy (Streamlit Community Cloud)
1. **Fork** este repositório público no seu GitHub.
2. Acesse [share.streamlit.io](https://share.streamlit.io) (Streamlit Community Cloud).
3. Crie um novo app apontando para `app.py` deste repositório.
4. Em **Secrets**, adicione:
   ```toml
   # .streamlit/secrets.toml
   DATABASE_URL = "postgresql+psycopg2://USER:PASSWORD@HOST/DBNAME"
   ```
   - Recomendo **Neon** (free tier) ou **Supabase**:
     - Neon: crie um projeto Postgres, copie a **connection string** (psycopg2).
     - Supabase: `Project Settings → Database → Connection string → SQLAlchemy`.
5. Salve e **Deploy**. A app estará acessível em `https://<seu-app>.streamlit.app`.

## 🗄️ Banco de Dados (Postgres)
A app cria as tabelas automaticamente se não existirem:

```sql
CREATE TABLE interactions (
  id SERIAL PRIMARY KEY,
  session_id VARCHAR(64) NOT NULL,
  ts TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  action TEXT NOT NULL,
  payload JSON
);

CREATE TABLE queries (
  id SERIAL PRIMARY KEY,
  session_id VARCHAR(64) NOT NULL,
  query TEXT NOT NULL,
  source TEXT NOT NULL,
  n_results INTEGER NOT NULL,
  ts TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

**LGPD/Privacidade**: não armazenamos PII (nome, e-mail, IP). Cada sessão recebe um **UUID**. Conteúdos salvos: `action`, `payload` com parâmetros e contagens, e as **consultas** com quantidade de resultados.

## 🔌 APIs & Limites
- **PubMed**: ESearch + EFetch (XML) para recuperar **título, abstract e data**. Sem chave (use com moderação).
- **PatentsView**: endpoint `/patents/query` via POST com filtro por `patent_year` e busca em `patent_title`.
- **ClinicalTrials.gov** v2: `/api/v2/studies` com filtro por termo. Filtramos por **start year** no cliente.
- Todos os requests usam `timeout` e `User-Agent` dedicados.

## 🧠 Clustering & Palavras‑chave
- Vetorização **TF‑IDF** (1–2‑gramas) + **KMeans** (`k` ajustável).
- Exibimos **top termos** por cluster e amostra de textos.
- Requisito mínimo de ~6 textos para qualidade mínima de agrupamento.

## 🧯 Tratamento de erros & robustez
- `@st.cache_data` para reduzir chamadas repetidas.
- Timeouts em todas as requisições HTTP.
- Criação de schema idempotente.
- Fallback em SQLite local se `DATABASE_URL` não existir (apenas dev).

## 🧩 Estrutura do projeto
```
.
├── app.py
├── data_sources.py
├── analysis.py
├── db.py
├── utils.py
├── requirements.txt
├── schema.sql
└── .streamlit
    └── secrets.toml.example
```

## 📦 Dependências
Veja `requirements.txt`. Principais:
- `streamlit`, `pandas`, `matplotlib`, `requests`
- `sqlalchemy`, `psycopg2-binary`
- `scikit-learn` (clustering)

## 🚀 Como cheguei nesta solução (raciocínio de design)
1. **Requisitos essenciais**: interatividade, dados públicos, BD, visualizações e relatório. Optei por três fontes robustas sem chave: **PubMed**, **PatentsView** e **ClinicalTrials**.
2. **Arquitetura limpa**: separei **UI** (`app.py`), **dados/APIs** (`data_sources.py`), **análise** (`analysis.py`) e **persistência** (`db.py`). Facilita manutenção, testes e escalabilidade.
3. **LGPD by design**: nenhum PII é coletado; apenas um **UUID de sessão**. Tudo o que é logado é técnico/analítico.
4. **Valor para o usuário**: gráficos de **tendência**, **insights de gaps** regrados e um **clustering** simples que sugere temas/linhas de pesquisa a partir de abstracts/títulos.
5. **Deployment simples**: roda localmente com SQLite (dev) e em produção com Postgres (Neon/Supabase). `secrets.toml` evita expor credenciais.
6. **Extensibilidade**: fácil plugar **Google Scholar (scholarly)**, **Crossref**, ou sumarização por IA (OpenAI) se desejável, mantendo a base estável.

## 🧪 Exemplos de uso
- Tema: `tratamento de diabetes`, janela `2020–2025`, fontes `PubMed + Patents + CT.gov`, limite `80`.
- Observe picos de publicações e baixa densidade de patentes → oportunidade de **PI**.
- Rode clustering com `k=3` para ver grupos como `insulin pump`, `glucose monitoring`, `metformin adjuvant` (termos ilustrativos).

## 🔒 Boas práticas
- **Nunca** commitar chaves/senhas. Use `secrets.toml` (Streamlit) ou variáveis de ambiente.
- Cite fontes/datasets conforme licenças (PubMed/NIH, USPTO PatentsView, ClinicalTrials).
- Respeite limites de uso das APIs (intervalos entre chamadas, caching).

---

Feito para o desafio da **Mastera** (setor Agro) com **contexto Saúde/P&D** — foco em **autonomia, abstração e inovação pragmática**.
