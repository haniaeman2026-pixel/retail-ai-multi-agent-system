"""Task 2: chunking, embeddings, a SQLite vector store, retrieval and cited answers.

Embeddings are Latent Semantic Analysis vectors (TF-IDF + truncated SVD) with
domain synonym expansion. They run offline: no downloads and no API key.
"""
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from .config import KB_DIR, VECTOR_DB

SYNONYMS = {
    "replace": "replacement", "replaced": "replacement", "exchange": "replacement",
    "defective": "defect", "defects": "defect", "faulty": "defect", "broken": "defect",
    "malfunction": "defect", "damaged": "damage",
    "refunds": "refund", "reimbursement": "refund", "money": "refund",
    "returns": "return", "returned": "return", "returning": "return",
    "delivery": "deliver", "deliveries": "deliver", "delivered": "deliver",
    "shipping": "deliver", "shipment": "deliver", "arrive": "deliver",
    "late": "delay", "delayed": "delay", "delays": "delay",
    "orders": "order", "products": "product", "item": "product", "items": "product",
    "days": "day", "months": "month", "weeks": "week", "hours": "hour",
    "earbud": "earbuds", "headphone": "headphones",
    "guarantee": "warranty", "repaired": "repair", "repairs": "repair",
    "charged": "charge", "charges": "charge", "billed": "billing",
    "incorrect": "wrong", "photos": "photograph", "photographs": "photograph",
    "photo": "photograph", "twice": "duplicate", "double": "duplicate",
    "covered": "warranty", "coverage": "warranty", "fulfilment": "fulfillment", "cancel": "cancellation", "pictures": "photograph", "cost": "price", "costs": "price",
    "customers": "customer", "kettles": "kettle", "fans": "fan", "lamps": "lamp",
    "speakers": "speaker", "keyboards": "keyboard", "coolers": "cooler",
}
# Words that carry no policy content and so never block an answer.
FILLER = set(
    "a an the is are was were be been do does did can could will would should may might i we "
    "you they it my our your their me us of on in at to for from with without and or not no if "
    "after before within about what which who whom when where why how much many long take takes "
    "there this that these those have has had get gets got company companys policy policies "
    "please tell explain know want need day week month hour one two three four five six seven "
    "eight nine ten fourteen any some s company's customer product order kind long soon than "
    "more less over under under also just only so its into per as by am he she them happens happen "
    "apply applies allowed possible give gives ask buy bought purchase purchased report reported "
    "process work works working stopped receive received back send sent details detail information "
    "still yet someone must required require provide eligible document documents full see show "
    "if new use used period duration length time".split()
)


def tokens(text):
    text = re.sub(r"\b(send|give)(ing)? (it |them )?back\b", "return", text.lower().replace("'s", ""))
    words = re.findall(r"[a-z]+", text)
    return [SYNONYMS.get(w, w) for w in words]


@dataclass
class Chunk:
    source: str
    chunk_id: int
    text: str

    @property
    def citation(self):
        return f"{self.source}#chunk{self.chunk_id}"


DOCUMENTS = {
    "return": "Return_Policy.txt", "warranty": "Warranty_Policy.txt", "deliver": "Delivery_Policy.txt",
    "billing": "Billing_Policy.txt", "refund": "Billing_Policy.txt", "fulfillment": "Order_Fulfillment.txt",
}


def indexed_text(chunk):
    """Text that gets embedded: document title plus chunk body."""
    return chunk.source.replace(".txt", "").replace("_", " ") + ". " + chunk.text


def load_chunks(kb_dir=KB_DIR, max_words=40):
    """One chunk per paragraph (long paragraphs are split). Catalog rows are chunked singly."""
    chunks = []
    for path in sorted(kb_dir.glob("*.txt")):
        text = path.read_text(encoding="utf-8")
        parts = []
        if "product_id" in text:  # product catalogue table
            for line in (l.strip() for l in text.splitlines()):
                row = re.match(r"^\d+\s+(.+?)\s+(\w+)\s+(\d+)$", line)
                if row:
                    name, category, price = row.groups()
                    parts.append(f"{name} is in the {category} category with a price of PKR {int(price):,}.")
                elif line and not line.startswith("product_id"):
                    parts.append(line)
        else:
            for para in re.split(r"\n\s*\n", text):
                words = para.split()
                parts += [" ".join(words[i:i + max_words]) for i in range(0, len(words), max_words)]
        chunks += [Chunk(path.name, i, part) for i, part in enumerate(parts, 1)]
    if not chunks:
        raise FileNotFoundError(f"No .txt documents found in {kb_dir}")
    return chunks


class Embedder:
    def __init__(self, corpus):
        self.tfidf = TfidfVectorizer(tokenizer=tokens, token_pattern=None, ngram_range=(1, 2),
                                     sublinear_tf=True, stop_words=None)
        matrix = self.tfidf.fit_transform(corpus)
        dims = max(2, min(64, min(matrix.shape) - 1))
        self.svd = TruncatedSVD(n_components=dims, random_state=42).fit(matrix)

    def encode(self, texts):
        return normalize(self.svd.transform(self.tfidf.transform(texts))).astype(np.float32)


class VectorStore:
    """A small persistent vector database backed by SQLite with cosine search."""

    def __init__(self, path=VECTOR_DB):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)

    def _connect(self):
        return closing(sqlite3.connect(self.path))

    def build(self, chunks, vectors):
        with self._connect() as db, db:
            db.execute("DROP TABLE IF EXISTS chunks")
            db.execute("CREATE TABLE chunks(id INTEGER PRIMARY KEY, source TEXT,"
                       " chunk_id INTEGER, text TEXT, vector BLOB)")
            db.executemany(
                "INSERT INTO chunks(source, chunk_id, text, vector) VALUES (?,?,?,?)",
                [(c.source, c.chunk_id, c.text, v.tobytes()) for c, v in zip(chunks, vectors)],
            )

    def search(self, vector, k=4):
        with self._connect() as db:
            rows = db.execute("SELECT source, chunk_id, text, vector FROM chunks").fetchall()
        matrix = np.vstack([np.frombuffer(r[3], dtype=np.float32) for r in rows])
        scores = matrix @ vector
        top = np.argsort(-scores)[:k]
        return [(Chunk(*rows[i][:3]), float(scores[i])) for i in top]


NUMBER_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen".split())}
NUMBER_WORDS.update({"a": 1, "an": 1, "twenty": 20, "thirty": 30})


def parse_days(question):
    """Turn 'five days', '2 weeks', '8 months', 'a year' into a number of days."""
    m = re.search(r"\b(\d+|" + "|".join(NUMBER_WORDS) + r")[\s-]+(day|week|month|year)s?\b",
                  question.lower())
    if not m:
        return None
    n = int(m[1]) if m[1].isdigit() else NUMBER_WORDS[m[1]]
    return n * {"day": 1, "week": 7, "month": 30, "year": 365}[m[2]]


INSUFFICIENT = ("Insufficient information: the company documents do not contain enough "
                "to answer this question. Please check with a manager.")


class RagPipeline:
    def __init__(self, store=None, min_score=0.2):
        self.chunks = load_chunks()
        texts = [indexed_text(c) for c in self.chunks]
        self.embedder = Embedder(texts)
        self.store = store or VectorStore()
        self.store.build(self.chunks, self.embedder.encode(texts))
        self.min_score = min_score
        self.vocabulary = {t for c in self.chunks for t in tokens(c.text + " " + c.source)}

    def retrieve(self, question, k=4):
        return self.store.search(self.embedder.encode([question])[0], k)

    def find(self, source, *needles):
        """Return the first chunk of a document containing all the given words."""
        for c in self.chunks:
            if c.source == source and all(n in c.text.lower() for n in needles):
                return c
        return None

    def answer(self, question):
        hits = self.retrieve(question)
        unknown = sorted({t for t in tokens(question) if t not in self.vocabulary and t not in FILLER
                          and len(t) > 1})
        guided = self._guided(question)
        if guided and not unknown:
            return guided
        relevant = [(c, s) for c, s in hits if s >= self.min_score]
        if unknown or not relevant:
            text = INSUFFICIENT
            if unknown:
                text += f" Not covered: {', '.join(unknown)}."
            return {"answer": text, "sources": [], "sufficient": False,
                    "closest": [c.citation for c, _ in hits[:2]]}
        best = relevant[0][1]
        chosen = [c for c, s in relevant if s >= best * 0.6][:3]
        return self._result([f"{c.text} [{c.citation}]" for c in chosen], chosen)

    @staticmethod
    def _result(lines, chunks):
        return {"answer": "\n".join(lines), "sufficient": True,
                "sources": list(dict.fromkeys(c.citation for c in chunks)), "closest": []}

    def _limit(self, source, pattern):
        """Read a number (digits or words) out of a policy passage."""
        for chunk in self.chunks:
            if chunk.source == source:
                m = re.search(pattern, chunk.text.lower())
                if m:
                    return m[1], int(m[1]) if m[1].isdigit() else NUMBER_WORDS[m[1]]
        raise ValueError(f"{source} no longer states the expected time limit: {pattern}")

    def warranty_months(self, audio):
        kind = "audio products" if audio else "all other products"
        return self._limit("Product_Catalog.txt", kind + r" have a (\w+)-month")

    def _overview(self, question, toks, days):
        """Whole-policy questions and warranty length of a named product."""
        if days is not None:
            return None
        q = question.lower()
        if "warranty" in toks and not toks & {"defect", "replacement", "repair", "damage"}:
            product = next((c for c in self.chunks if c.source == "Product_Catalog.txt"
                            and " is in the " in c.text
                            and re.search(rf"\b{c.text.split(' is in the ')[0].lower()}s?\b", q)), None)
            if product:
                audio = "Audio category" in product.text
                rule = self.find("Product_Catalog.txt", "warranty", "audio" if audio else "other")
                if rule:
                    name = product.text.split(" is in the ")[0]
                    line = f"{name} warranty: {self.warranty_months(audio)[0]} months."
                    return self._result([line, f"- {rule.text} [{rule.citation}]",
                                         f"- {product.text} [{product.citation}]"], [rule, product])
        topic = re.search(r"\b(return|warranty|delivery|billing|refund|fulfil?lment)\s+polic", q)
        if topic:
            source = DOCUMENTS[tokens(topic[1])[0]]
            chunks = [c for c in self.chunks if c.source == source]
            return self._result([f"- {c.text} [{c.citation}]" for c in chunks], chunks)
        return None

    def _guided(self, question):
        """Apply the time-limit rules in the policies to a specific customer case."""
        toks = set(tokens(question))
        days = parse_days(question)
        audio = toks & {"earbuds", "headphones", "speaker", "audio"}
        lines, used = [], []
        overview = self._overview(question, toks, days)
        if overview:
            return overview

        def cite(source, *needles, note=None):
            chunk = self.find(source, *needles)
            if chunk:
                lines.append(f"- {note or chunk.text} [{chunk.citation}]")
                used.append(chunk)

        defect_case = toks & {"defect", "replacement", "repair"}
        if defect_case and toks & {"replacement", "repair", "defect"} and (days is not None or "replacement" in toks):
            replace_word, replace_days = self._limit("Warranty_Policy.txt", r"within (\w+) days")
            audio_word, audio_months = self.warranty_months(True)
            other_word, other_months = self.warranty_months(False)
            limit = 30 * audio_months if audio else (365 if other_months == 12 else 30 * other_months)
            depends = (f"It depends on the product: audio products have {audio_word} months of warranty, "
                       f"all others {other_word} months.")
            if days is None:
                verdict = ("A replacement is possible if a confirmed manufacturing defect is reported "
                           f"within {replace_word} days of delivery; later, repair applies during warranty.")
            elif days <= replace_days:
                verdict = (f"Yes. At {days} day(s) after delivery the product qualifies for replacement, "
                           "provided the manufacturing defect is confirmed and it is not accidental damage.")
            elif not audio and 30 * audio_months < days <= limit and not toks & set(tokens(
                    "fan cooler blender kettle air fryer lamp mouse keyboard webcam")):
                verdict = depends
            elif days <= limit:
                verdict = (f"No replacement: {days} days is past the {replace_word}-day window. An eligible "
                           "product qualifies for repair under warranty (accidental damage excluded).")
            else:
                verdict = f"No. {days} days is beyond the {audio_word if audio else other_word}-month warranty."
            lines.append(verdict)
            cite("Warranty_Policy.txt", "replacement")
            cite("Warranty_Policy.txt", "repair")
            cite("Warranty_Policy.txt", "accidental")
            cite("Product_Catalog.txt", "warranty", "audio" if audio else "other")
        elif "return" in toks and (days is not None or "opened" in toks or "unopened" in toks):
            opened = "opened" in toks
            window = self._limit("Return_Policy.txt", r"within (\w+) days")[1]
            if opened and "earbuds" in toks:
                lines.append("Opened earbuds cannot be returned for a change of mind. "
                             "If they are defective, the warranty policy applies.")
            elif days is not None and days > window:
                lines.append(f"No. {days} days is past the {window}-day return window.")
            elif opened:
                lines.append("The policy allows change-of-mind returns for unopened products. It states that "
                             "opened earbuds cannot be returned that way and does not say what applies to "
                             "other opened products. Defective products are covered by the warranty.")
            else:
                lines.append(f"Yes, if the product is unopened, within {window} days of delivery and you have "
                             "valid proof of purchase.")
            cite("Return_Policy.txt", "unopened")
            cite("Return_Policy.txt", "opened earbuds")
        else:
            return None
        return self._result(lines, used)
