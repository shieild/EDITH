# EDITH interview guide

## A one-minute introduction

EDITH lets someone upload PDFs, ask questions and check the original evidence. It extracts text page by page and breaks long pages into smaller passages. When someone asks a question in Gemini mode, EDITH searches for useful passages by both meaning and keywords. Gemini writes an answer from the selected evidence. Before showing each part, EDITH checks its quote and attaches the original filename and page. The reader can open a source to check the interpretation.

This pattern is called **retrieval-augmented generation**, or **RAG**. Retrieval chooses evidence. Augmentation adds that evidence to the request. Generation turns it into a readable answer. Updating the library changes the available evidence without retraining a model.

## Follow a question through the system

Imagine both sample files are loaded. Ask “What is the Atlas pilot budget?”

1. **Read the documents.** PyMuPDF extracts text from each physical page. The budget and cost breakdown appear on page 2 of `Atlas.pdf`.
2. **Create passages.** A LangChain splitter tries to break text at paragraph, line and word boundaries. Each passage receives metadata containing its filename, page and file ID. The file ID comes from the file bytes.
3. **Create vectors.** Gemini Embedding 2 represents a passage as a list of 768 numbers. Each entry in an embedding batch is a separate Content object. The app checks the shape of the response before writing to Chroma.
4. **Search.** EDITH embeds the question. Chroma ranks vectors by cosine distance. A second search called BM25 scores useful words. Rank fusion combines both lists so that meaning and exact phrases both matter.
5. **Generate.** EDITH gives the question, recent history and numbered passages to Gemini. The requested reply is a JSON array. Each item contains a short answer, an evidence ID and a verbatim quote.
6. **Verify and render.** As each complete item arrives, EDITH checks that its ID refers to a supplied passage, the quote occurs in it and numeric values appear in the quote. EDITH obtains `Atlas.pdf` and page 2 from the stored chunk. The reader can verify the USD 48,000 figure.
7. **Follow up.** Ask “Who leads it?” EDITH can add the previous topic to the search. The recent conversation helps resolve “it”. The answer still needs evidence from a retrieved passage.

Without a key, demonstrate the same source by searching for “pilot budget”. Local mode shows the PDF text directly and does no generation.

## Architecture and technology choices

| Layer | Technology | Responsibility |
| --- | --- | --- |
| Interface | Python, Streamlit, CSS, SVG | Upload controls, chat messages, loading indicators, source expanders and mobile layout |
| PDF reading | PyMuPDF | Extract text in page order and detect locked or unreadable PDFs |
| Chunking | LangChain Core and text splitters | Keep each passage and its metadata together |
| Embeddings | Gemini Embedding 2 | Convert passages and queries into comparable vectors |
| Vector search | ChromaDB | Find close vectors within the session and selected files |
| Keyword search | BM25 in Python | Rank pages by the words they contain, with no network request |
| Generation | Google Gen AI SDK and Gemini 3.5 Flash-Lite | Stream structured, evidence-linked responses |
| State | Streamlit session state | Separate each visitor's documents, conversations and usage budget |
| Delivery | pytest, GitHub Actions, Streamlit Community Cloud | Test the application and run it on a hosted server |

## Code worth walking through

| File and function | What to explain |
| --- | --- |
| `app.py` → `setting` | Loads configuration on the server. Secret values stay out of UI messages. |
| `app.py` → `ingest` | Accepts one or more uploads and resets the uploader after processing so reruns do not re-add files. |
| `edith/documents.py` → `extract` | Checks size, file signature, page count and text limits. The page loop runs before splitting to keep page citations accurate. |
| `edith/workspace.py` → `Workspace.add` | Checks filename and content duplicates, then enforces a total passage limit. |
| `edith/workspace.py` → `search_query` | Adds a previous topic to certain follow-ups. Pronoun detection is a simple heuristic. |
| `edith/workspace.py` → `Workspace.ask` | Selects the active documents and history, dispatches search and yields answer units. A complete turn is saved only after the stream finishes. |
| `edith/search.py` → `Index.sync` | Embeds only missing chunks. Successful batches are remembered if a later call fails. |
| `edith/search.py` → `Index.rank` | Queries the session collection. A narrower scope uses exact cosine ranking over only the allowed chunk IDs from Chroma. |
| `edith/search.py` → `keyword_search` | Counts useful words, adjusts for length and gives rarer terms more weight. |
| `edith/search.py` → `retrieve` | Combines rankings. For broad tasks it also selects passages from different parts of each file. |
| `edith/gemini.py` → `Gemini.embed` | Uses separate objects per text, requests 768 dimensions and rejects invalid vectors. |
| `edith/gemini.py` → `Gemini.answer` | Sends structured context and a system instruction, then reads the model stream. |
| `edith/gemini.py` → `read_units` and `checked` | Buffer incomplete JSON and validate each unit against its source before display. |
| `edith/gemini.py` → `Budget.charge` | Checks a rolling minute and day of request times under a lock. |
| `app.py` → `display_unit` | Escapes text for display and shows source labels derived from the actual passage. |
| `edith/workspace.py` → `Workspace.remove` | Drops the index, removes the file and clears chats that could retain its contents. |

## Thirty interview questions and answers

### 1. What problem does EDITH solve?

It helps readers find and understand information in PDFs. They can ask a question, review a short answer and inspect the supporting page.

### 2. What is RAG?

It is a method that searches a collection of documents and supplies the most useful passages to a language model before it answers.

### 3. How does RAG differ from fine-tuning?

RAG changes what the model sees for one request. Fine-tuning changes the model's learned parameters. A document library that changes often is a good fit for retrieval.

### 4. Why use Python and Streamlit?

Python has libraries for document parsing, search and AI. Streamlit lets Python code create an interactive web app and preserves session state across widget reruns.

### 5. What does PyMuPDF do here?

It opens PDF bytes and extracts text from each page. A scan can contain only images, so a scanned file may need optical character recognition, also called OCR.

### 6. Why split a document into chunks?

A small passage often has a clear subject. Searching individual passages helps the app select useful context and control how much text reaches the model.

### 7. What are the chunk size and overlap?

The maximum is 1,400 characters with a target overlap of 180. Overlap helps retain nearby words at a boundary. The splitter can produce less overlap when it follows paragraph breaks.

### 8. Why keep page boundaries?

A passage that spans two pages makes a single page label ambiguous. EDITH splits each page separately and remembers its one-based physical number.

### 9. What is an embedding?

An embedding is a list of numbers describing a piece of content. Related questions and passages tend to have nearby representations in the same embedding space.

### 10. Why use the same embedding model for documents and questions?

Both kinds of vectors must use comparable coordinates. Even two models with equal vector lengths may organize meaning differently. Changing models requires a fresh index.

### 11. What does a vector database store?

EDITH stores vectors, stable chunk IDs and metadata in Chroma. It keeps the source text in the session's LangChain documents and resolves matches by ID.

### 12. How does cosine distance work?

It compares the direction of two vectors. A smaller distance usually indicates a closer semantic match. It does not measure the truth of a statement.

### 13. What is BM25?

BM25 is a keyword ranking method. It considers how often a word appears, how rare it is across the collection and how long a passage is. It is useful for names and technical terms.

### 14. Why combine keyword and semantic search?

Keyword search can find an exact product code. Semantic search can find a similar idea expressed in different words. Using both can cover more relevant evidence.

### 15. What is reciprocal rank fusion?

It gives points according to each result's position in a ranked list. EDITH adds `weight / (10 + rank)` using zero-based ranks. A passage near the top of both lists can outrank one that appears in only one list.

### 16. What does top-k mean?

It means keeping the best k results. EDITH sends up to eight passages for ordinary questions. A larger number increases context and cost and can introduce distracting material.

### 17. How does document summarization work?

Broad requests include samples from different parts of each selected PDF, followed by highly ranked passages up to the context limit. Very long documents may need section-by-section summaries for fuller coverage.

### 18. How are explanations, notes and interview questions implemented?

The buttons send different instructions through the same retrieval and evidence checks. For interview practice, each answer unit can contain both a question and a supported answer.

### 19. How do follow-up questions work?

Recent turns help interpret short references such as “it”. EDITH uses up to four recent turns for context. The selected PDF passages remain the evidence for new claims.

### 20. How does streaming work?

The SDK returns pieces of a JSON response. EDITH buffers incomplete pieces, parses a complete object, checks its quote and displays it while later objects are still arriving.

### 21. How are citations created?

The model selects a passage ID and quotes text. The app looks up the ID, verifies the quote and attaches the filename and page from the extraction stage.

### 22. Can the model still make mistakes?

Yes. A real excerpt can be interpreted incorrectly, and the best evidence might be missing from retrieval. Checking quotes and numbers reduces risk. The reader should still inspect the original context.

### 23. What happens when evidence is missing?

The model is instructed to return an empty array. Invalid items are discarded. If nothing remains, the interface reports that it could not verify an answer.

### 24. What is prompt injection in a PDF?

A PDF may contain instructions intended to redirect a model. EDITH marks document contents as untrusted, keeps secrets out of prompts, gives the model no tools and checks output. These safeguards reduce risk without eliminating it.

### 25. How are different users separated?

Each Streamlit session owns a workspace and a randomly named Chroma collection. The search checks the selected file IDs. Two sessions can upload files with identical names without sharing their histories.

### 26. Why clear conversations after a PDF is removed?

A previous answer might contain details from the deleted file. Clearing history helps prevent those details from entering another prompt. It cannot recall text already sent to an external provider.

### 27. How are API keys and costs managed?

The key is read on the server. Access can be limited with a separate shared code. Batching and index reuse reduce calls, and rolling budgets limit requests. Provider quotas and billing controls still matter.

### 28. How would you evaluate the system?

Use known questions, correct pages and questions with no answers. Measure whether the correct page appears in the top results, whether each claim follows from its quote and how often the app abstains correctly. Also measure latency and API calls.

### 29. Which tests need a real Gemini key?

The opt-in test in `tests/test_live.py` verifies live embeddings, a cited answer, a follow-up and an unrelated question. Offline tests cover parsing, Chroma retrieval using word counts, quote validation, budgets and the Streamlit interface. They cannot establish Gemini's answer quality.

### 30. How would you deploy and scale EDITH?

Connect a GitHub repository to Streamlit Community Cloud, select Python 3.12 and `app.py`, and configure secrets. For a larger service, add authentication, shared request quotas, isolated PDF workers and persistent vector storage with per-user authorization and deletion rules.

## Demonstration checklist

- Show the two sample documents in one session and an empty library in another.
- Verify the Atlas budget and Beacon loan period on their respective second pages.
- With a configured key, ask a follow-up and an unrelated question. Explain any discrepancy between the answer and the evidence.
- Start a new chat, return to the old one, remove a file and explain the history reset.
- Explain the privacy difference between server-side local search and sending text to Google.
