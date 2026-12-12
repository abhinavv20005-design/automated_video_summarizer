def semantic_summarize(text, level):
    sentences = sent_tokenize(text)
    if len(sentences) <= 3:
        return sentences, "Overview"

    embeddings = embedder.encode(sentences)

    # adaptive cluster count
    cluster_map = {
        "short": 2,
        "medium": 4,
        "detailed": 6
    }
    n_clusters = min(cluster_map.get(level, 4), len(sentences))

    clustering = AgglomerativeClustering(
        n_clusters=n_clusters,
        metric="cosine",
        linkage="average"
    )
    labels = clustering.fit_predict(embeddings)

    summary = []
    title_keywords = []

    for label in set(labels):
        idx = np.where(labels == label)[0]
        centroid = embeddings[idx].mean(axis=0)

        best = idx[
            np.argmax(
                np.dot(embeddings[idx], centroid)
            )
        ]
        summary.append(sentences[best])
        title_keywords.extend(sentences[best].split())

    title = generate_title(title_keywords)
    return summary, title