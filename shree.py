set(nltk.corpus.stopwords.words('english'))

analyzer = SentimentIntensityAnalyzer()

def clean_text(text: str) -> str:
    if not isinstance(text, str):
        return ""
    text = text.lower()
    # remove URLs, emails
    text = re.sub(r'\S+@\S+', '', text)
    text = re.sub(r'http\S+|www\S+','', text)
    # remove punctuation
    text = text.translate(str.maketrans('', '', string.punctuation))
    # collapse whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def sentiment_scores(text: str) -> dict:
    """Return Vader sentiment dictionary and a simplified label."""
    if not text:
        return {"neg": 0.0, "neu": 1.0, "pos": 0.0, "compound": 0.0, "label": "neutral"}
    vs = analyzer.polarity_scores(text)
    comp = vs['compound']
    if comp >= 0.05:
        label = 'positive'
    elif comp <= -0.05:
        label = 'negative'
    else:
        label = 'neutral'
    vs['label'] = label
    return vs

def aggregate_candidate_feedback(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate feedback per candidate by concatenating feedback text."""
    agg = df.groupby(['candidate_id','candidate_name']).agg({
        'feedback_text':' '.join,
        'date': lambda x: ','.join(sorted(set(x)))
    }).reset_index()
    return agg

def extract_keywords_tfidf(corpus, top_k=5):
    """Return top_k keywords for each document using TF-IDF."""
    vectorizer = TfidfVectorizer(stop_words='english', max_df=0.85, min_df=1, ngram_range=(1,2))
    X = vectorizer.fit_transform(corpus)
    feature_names = np.array(vectorizer.get_feature_names_out())
    keywords_per_doc = []
    for row in range(X.shape[0]):
        rowdata = X[row].toarray().ravel()
        top_idx = rowdata.argsort()[-top_k:][::-1]
        top_terms = feature_names[top_idx]
        top_scores = rowdata[top_idx]
        # keep only non-zero
        terms_scores = [(t, float(s)) for t,s in zip(top_terms, top_scores) if s>0]
        keywords_per_doc.append(terms_scores)
    return keywords_per_doc

def simple_scoring(sentiment_compound, keyword_list):
    """
    Create a simple overall score:
    - sentiment_compound scaled to [0,1] (neg range -> 0, pos ->1)
    - keyword_count bonus for presence of positive/negative words (simple)
    """
    # scale compound (-1..1) to 0..1
    scaled_sent = (sentiment_compound + 1) / 2
    # keyword bonus: more top keywords present -> small boost
    kw_bonus = min(0.2, 0.02 * len(keyword_list))
    score = scaled_sent * 0.8 + kw_bonus
    return float(score)

def generate_wordcloud(text, outfile):
    if not text.strip():
        return
    wc = WordCloud(width=800, height=400, background_color='white', collocations=False, stopwords=STOPWORDS).generate(text)
    plt.figure(figsize=(10,5))
    plt.imshow(wc, interpolation='bilinear')
    plt.axis('off')
    plt.tight_layout()
    plt.savefig(outfile, dpi=150)
    plt.close()

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    if not os.path.exists(INPUT_CSV):
        print(f"ERROR: Input CSV '{INPUT_CSV}' not found. Put your feedback CSV in the same folder.")
        return

    # 1. Load data
    df = pd.read_csv(INPUT_CSV, dtype=str).fillna('')
    # Ensure columns exist
    for col in ['candidate_id','candidate_name','feedback_text','date']:
        if col not in df.columns:
            print(f"ERROR: Missing column '{col}' in CSV.")
            return

    # 2. Clean feedback_text
    df['clean_text'] = df['feedback_text'].apply(clean_text)

    # 3. Sentiment per row
    sent_cols = ['neg','neu','pos','compound','label']
    sent_results = df['clean_text'].apply(sentiment_scores).apply(pd.Series)
    for c in sent_cols:
        df[c] = sent_results[c]

    # 4. Aggregate per candidate
    agg = aggregate_candidate_feedback(df)
    agg['clean_text'] = agg['feedback_text'].apply(clean_text)

    # 5. Extract TF-IDF keywords (per candidate)
    corpus = agg['clean_text'].tolist()
    kw_per_doc = extract_keywords_tfidf(corpus, top_k=TOP_K_KEYWORDS)
    agg['keywords'] = kw_per_doc

    # 6. Compute sentiment aggregate per candidate (average compound)
    # Map each candidate's row-level compound to candidate
    compound_map = df.groupby(['candidate_id','candidate_name'])['compound'].mean().reset_index()
    agg = agg.merge(compound_map, on=['candidate_id','candidate_name'], how='left')

    # 7. Compute simple overall score
    agg['overall_score'] = agg.apply(lambda r: simple_scoring(r['compound'], [k for k,_ in r['keywords']]), axis=1)

    # 8. Label final recommendation from score
    def recommendation(score):
        if score >= 0.7:
            return 'Strong Hire'
        elif score >= 0.5:
            return 'Consider'
        else:
            return 'Further Review'
    agg['recommendation'] = agg['overall_score'].apply(recommendation)

    # 9. Save summary CSV
    def kw_to_str(kw):
        return ', '.join([f"{t}({s:.2f})" for t,s in kw]) if kw else ''
    out_df = agg[['candidate_id','candidate_name','date','feedback_text']].copy()
    out_df['keywords'] = agg['keywords'].apply(kw_to_str)
    out_df['avg_compound'] = agg['compound']
    out_df['overall_score'] = agg['overall_score']
    out_df['recommendation'] = agg['recommendation']
    out_csv = os.path.join(OUTPUT_DIR, 'candidate_summary.csv')
    out_df.to_csv(out_csv, index=False)
    print(f"Saved candidate summary to: {out_csv}")

    # 10. Create visualizations
    # a) Score bar chart
    plt.figure(figsize=(8,6))
    names = agg['candidate_name']
    scores = agg['overall_score']
    plt.barh(names, scores)
    plt.xlabel('Overall Score (0-1)')
    plt.title('Candidate Overall Scores')
    plt.tight_layout()
    barfile = os.path.join(OUTPUT_DIR, 'candidate_scores.png')
    plt.savefig(barfile, dpi=150)
    plt.close()
    print(f"Saved bar chart: {barfile}")

    # b) Sentiment distribution pie
    # compute row-level sentiment distribution
    sent_counts = df['label'].value_counts().reindex(['positive','neutral',…
Ye chla k dekhna
Project
Dekh rahi hu
Ha
candidate_id,candidate_name,interviewer,feedback_text,date
1,Rahul Sharma,Amit,"Good communication, strong basics in data structures. Needs improvement in time management.",2025-11-10
1,Rahul Sharma,Sneha,"Confident, explains answers well but slow in coding problems.",2025-11-12
2,Anita Verma,Amit,"Excellent problem solving and quick thinking. Lacks domain knowledge in databases.",2025-11-11
3,Manish Kum system design.",2025-11-14
