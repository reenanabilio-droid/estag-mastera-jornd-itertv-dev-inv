from typing import Dict, List
import pandas as pd
import numpy as np
from collections import Counter

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans

def yearly_counts(df: pd.DataFrame, date_col: str) -> pd.Series:
    if df is None or df.empty or date_col not in df.columns:
        return pd.Series(dtype=int)
    ser = pd.to_datetime(df[date_col], errors="coerce").dt.year.dropna().astype(int)
    return ser.value_counts().sort_index()

def simple_gap_analysis(pub_counts: pd.Series, pat_counts: pd.Series, trial_counts: pd.Series) -> List[str]:
    insights = []
    # If publications rising but patents low
    if not pub_counts.empty:
        last_year = pub_counts.index.max()
        recent_pub = pub_counts[pub_counts.index >= last_year - 1].sum()
        recent_pat = pat_counts[pat_counts.index >= last_year - 1].sum() if not pat_counts.empty else 0
        if recent_pub >= 5 and recent_pat <= max(1, recent_pub // 5):
            insights.append("Alta atividade científica recente com baixa proteção intelectual — oportunidade para **propriedade intelectual**.")
    # If patents high but trials low
    if not pat_counts.empty:
        last_year_p = pat_counts.index.max()
        recent_pat2 = pat_counts[pat_counts.index >= last_year_p - 2].sum()
        recent_tri = trial_counts[trial_counts.index >= last_year_p - 2].sum() if not trial_counts.empty else 0
        if recent_pat2 >= 5 and recent_tri == 0:
            insights.append("Muitas patentes recentes sem validação clínica aparente — **testes/POCs** podem acelerar adoção.")
    # If everything is low
    if sum(pub_counts.values) + sum(pat_counts.values) + sum(trial_counts.values) <= 5:
        insights.append("Baixa densidade de resultados — nicho **pouco explorado**; considerar pesquisa exploratória ou revisão sistemática.")
    if not insights:
        insights.append("Distribuição equilibrada entre ciência, patentes e ensaios — foco em **parcerias e escalonamento**.")
    return insights

def cluster_texts(texts: List[str], k: int = 3):
    """Return dataframe with cluster labels and top terms per cluster."""
    vectorizer = TfidfVectorizer(max_df=0.7, min_df=2, ngram_range=(1,2), stop_words='english')
    X = vectorizer.fit_transform(texts)
    model = KMeans(n_clusters=k, n_init=10, random_state=42)
    labels = model.fit_predict(X)
    df = pd.DataFrame({"text": texts, "cluster": labels})
    # Top terms per cluster
    top_terms = {}
    try:
        centers = model.cluster_centers_.argsort()[:, ::-1]
        terms = vectorizer.get_feature_names_out()
        for i in range(k):
            words = [terms[ind] for ind in centers[i, :8]]
            top_terms[i] = words
    except Exception:
        # Fallback: compute by mean TF-IDF
        for i in range(k):
            idx = (labels == i)
            mean_vec = X[idx].mean(axis=0)
            arr = np.asarray(mean_vec).ravel()
            top_idx = arr.argsort()[::-1][:8]
            terms = vectorizer.get_feature_names_out()
            top_terms[i] = [terms[j] for j in top_idx]
    return df, top_terms

def extract_top_terms(texts: List[str], n: int = 20) -> List[str]:
    vectorizer = TfidfVectorizer(max_df=0.8, min_df=2, stop_words='english')
    X = vectorizer.fit_transform(texts)
    sums = X.sum(axis=0)
    terms = vectorizer.get_feature_names_out()
    scores = [(terms[i], sums[0, i]) for i in range(len(terms))]
    scores.sort(key=lambda x: x[1], reverse=True)
    return [w for w, _ in scores[:n]]
