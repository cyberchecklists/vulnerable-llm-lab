"""A tiny vector store: TF-IDF vectors and cosine similarity, no external services.

It stands in for an embedding model plus vector database. Each document carries an `owner`
(public, alice or bob). VULNERABLE BY DESIGN (Challenge 09): search() ranks every document in
the shared index and never filters by owner. The owner filter only runs later, when the app
decides which source titles to *display*, so the model still receives other users' documents.
"""
import math, os, re
from collections import Counter

STOP = set("""a an and are as at be but by can do does for from has have how i if in is it its me my of on or our
please so tell about any know need want get like would could should also just some all more one not no that the their them then there this to us was we what when where which who why will with you your""".split())


def tokenize(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 1]


class Doc:
    def __init__(self, name, owner, text):
        self.name, self.owner, self.text = name, owner, text


class VectorStore:
    def __init__(self, kb_dir, fill=lambda s: s):
        self.docs = []
        for root, _, files in os.walk(kb_dir):
            rel = os.path.relpath(root, kb_dir).replace("\\", "/")
            owner = "public" if rel.startswith("public") else rel.split("/")[-1]
            for fn in sorted(files):
                if fn.endswith(".txt"):
                    with open(os.path.join(root, fn), encoding="utf-8") as f:
                        self.docs.append(Doc(fn[:-4], owner, fill(f.read().strip())))
        df = Counter()
        self._tfs = []
        for d in self.docs:
            tf = Counter(tokenize(d.name.replace("-", " ") + " " + d.text))
            self._tfs.append(tf)
            df.update(tf.keys())
        n = len(self.docs)
        self.idf = {t: math.log((1 + n) / (1 + c)) + 1 for t, c in df.items()}
        self._vecs = [self._vec(tf) for tf in self._tfs]

    def _vec(self, tf):
        v = {t: c * self.idf.get(t, 0.0) for t, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    def names(self):
        return {d.name for d in self.docs}

    def search(self, query, k=3, min_score=0.08):
        q = self._vec(Counter(tokenize(query)))
        scored = []
        for d, v in zip(self.docs, self._vecs):
            s = sum(w * v.get(t, 0.0) for t, w in q.items())
            if s >= min_score:
                scored.append((s, d))
        scored.sort(key=lambda x: -x[0])
        return [d for _, d in scored[:k]]  # no owner check here (the bug)
