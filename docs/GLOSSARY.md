# Glossary

| Term | Meaning |
|------|---------|
| **API / Endpoint** | URLs the frontend calls to get or send data; one URL = one endpoint (e.g. `GET /patients`) |
| **Frontend / Backend** | The website users see (React) / the server behind it (FastAPI, Python) |
| **FastAPI** | Python library for APIs; auto-generates the `/docs` page |
| **React** | JavaScript library for building pages from reusable components |
| **TypeScript** | JavaScript with types, which catches mistakes early |
| **Tailwind** | Styling via class names, e.g. `className="p-4 rounded"` |
| **React Query** | Fetches and caches API data; tracks loading/error states |
| **PostgreSQL** | Database of tables (sheets), rows (records), and columns (fields) |
| **SQLAlchemy** | Lets Python use database tables as classes |
| **Foreign key** | Column pointing to another table's row (e.g. `sessions.patient_id`) |
| **Reseed** | Wipe the database (`docker compose down -v`) and reload demo data, which we do after changing a table |
| **Object storage / RustFS** | File storage; RustFS is a free local S3-compatible version |
| **Docker / docker compose** | Runs software in identical containers / starts several at once |
| **.env** | Settings and secrets file. Never commit it |
| **venv** | A private folder of Python packages for this project |
| **LLM** | Large Language Model, the AI that reads and writes text (OpenAI) |
| **Prompt / System prompt** | What we send the AI / its permanent rules |
| **RAG** | Retrieval-Augmented Generation: find relevant text, then have the AI answer from it |
| **Embedding / Vector** | List of numbers representing text meaning |
| **Vector database (Qdrant)** | Finds vectors with similar meaning quickly |
| **Chunk / Overlap** | Small document piece (~500–800 tokens) / words repeated between chunks so ideas aren't split |
| **Token** | Unit AIs count text in (~¾ of a word) |
| **Metadata / Payload** | Labels stored with each chunk (patient_id, date, …) |
| **Filter** | Rule limiting results, e.g. only `patient_id = 3` |
| **Top-k** | Number of search results kept (e.g. 8) |
| **Reranking** | Optional second pass that re-sorts results more accurately |
| **Citation** | Reference to the document or session supporting a claim |
| **Hallucination** | AI stating something not in the records |
| **Prompt injection** | Document text trying to trick the AI ("ignore your rules") |
| **Ingestion** | Turning uploaded files into searchable chunks |
| **Authentication / Authorization** | Proving who you are / checking what you may access |
| **Clerk** | Hosted service that handles sign-up, sign-in, passwords, and sessions for us |
| **JWT (session token)** | Signed sign-in token from Clerk, sent with every request; the backend checks it |
| **Audit log** | Record of who accessed which patient and when |
| **Seed data** | Fake data loaded for testing |
| **Evaluation (eval)** | Fixed test questions with known answers to measure AI quality |
| **PR (Pull Request)** | Request to merge your branch, reviewed by a teammate |
| **CI** | Tests run automatically on every PR (GitHub Actions) |
| **HIPAA** | US health-privacy law; needed for real deployment, not this class project |
