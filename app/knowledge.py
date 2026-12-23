"""Recherche BM25 dans les recommandations officielles (RAG léger, sans modèle d'embeddings à héberger).

Quelques dizaines de passages : BM25 suffit à cette échelle, répond en moins d'une milliseconde et reste explicable
(on sait quels mots ont fait remonter un passage). Choix argumenté dans docs/veille/benchmark-services-ia.md.
"""
import math
import re
import unicodedata
from collections import Counter

STOPWORDS = set("""a au aux avec ce ces dans de des du elle en et eux il je la le les leur lui ma mais me meme mes moi
mon ne nos notre nous on ou par pas pour qu que qui sa se ses son sur ta te tes toi ton tu un une vos votre vous
c d j l m n s t y est sont ete etre avoir fait plus moins comme si tout tous toute toutes cette cet aussi
quoi quel quelle quels quelles combien comment pourquoi faut dois peux puis
faire assez trop bien vite quand depuis deux semaine semaines mois temps""".split())


# Mots de la question dits autrement dans le document, ou qui égarent la recherche (« verre » n'y est que d'alcool).
SYNONYMS = {"boire": ("boisson",), "bois": ("boisson",), "vin": ("alcool",), "biere": ("alcool",), "bieres": ("alcool",),
            "sale": ("sel",), "salee": ("sel",), "verre": (), "verres": (), "manger": ()}
TITLE = 120   # un passage commence par son titre, puis sa recommandation principale
# Le rapport raconte aussi comment les messages ont été testés (« mort, maladie, guerre… ») : le coach ne lit que ses
# recommandations finales et leurs repères. L'API de données garde les 102 passages.
ADVICE_PAGES = {*range(32, 38), *range(49, 53)}


def tokenize(text: str) -> list[str]:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return [w for w in re.findall(r"[a-z0-9]+", text) if w not in STOPWORDS and len(w) > 1]


class BM25Index:
    def __init__(self, passages: list[dict], k1: float = 1.5, b: float = 0.75):
        self.passages, self.k1, self.b = passages, k1, b
        self.docs = [Counter(tokenize(p["text"] + " " + p["section"])) for p in passages]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg_length = sum(self.lengths) / len(self.lengths)
        frequency = Counter(term for doc in self.docs for term in doc)
        n = len(self.docs)
        self.idf = {term: math.log(1 + (n - df + 0.5) / (df + 0.5)) for term, df in frequency.items()}

    def terms(self, query: str) -> list[str]:
        """Les mots de la question connus du document ; sans autre indice (« Que manger ? »), ceux qui égarent aussi."""
        words = tokenize(query)
        known = [term for word in words for term in SYNONYMS.get(word, (word,)) if term in self.idf]
        return known or [word for word in words if word in self.idf]

    def search(self, query: str, k: int = 3) -> list[dict]:
        terms = self.terms(query)
        scored = []
        for index, doc in enumerate(self.docs):
            score = 0.0
            for term in terms:
                tf = doc.get(term, 0)
                if tf:
                    norm = tf + self.k1 * (1 - self.b + self.b * self.lengths[index] / self.avg_length)
                    score += self.idf[term] * tf * (self.k1 + 1) / norm
            if score > 0:
                scored.append((score, index))
        scored.sort(reverse=True)
        return [{**self.passages[i], "score": round(s, 2)} for s, i in scored[:k]]

    def excerpt(self, query: str, text: str, size: int = 450) -> str:
        """Le début du passage si son titre parle de la question, sinon la première phrase qui en parle."""
        terms = self.terms(query)
        if not terms or set(terms) & set(tokenize(text[:TITLE])):
            return text[:size]
        rarest = max(terms, key=self.idf.get)
        starts = [0, *(m.end() for m in re.finditer(r"[.!?•\uf020]\s+", text)), len(text)]
        sentences = zip(starts, starts[1:], strict=False)
        return text[next((a for a, b in sentences if rarest in tokenize(text[a:b])), 0):][:size]


def coach_index(passages: list[dict]) -> BM25Index:
    """L'index du coach : les pages de recommandations seulement. Le banc d'essai des modèles utilise le même."""
    return BM25Index([p for p in passages if p["page"] in ADVICE_PAGES])
