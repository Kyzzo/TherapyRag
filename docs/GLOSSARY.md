# Glossary

Words you'll hear a lot, explained simply.

| Word | Simple meaning |
|------|----------------|
| **API** | A list of URLs the frontend can call to get or send data. Like a restaurant menu. |
| **Endpoint** | One item on that menu, e.g. `GET /patients`. |
| **Frontend** | The part users see in their browser (React). |
| **Backend** | The server code users don't see (FastAPI / Python). |
| **FastAPI** | A Python library for building APIs. It also creates the `/docs` page automatically. |
| **React** | A JavaScript library for building web pages out of reusable "components". |
| **TypeScript** | JavaScript with types, which catches mistakes before you run the code. |
| **Tailwind** | CSS written as class names, e.g. `className="p-4 bg-white rounded"`. |
| **React Query** | Library that fetches data from the API, caches it, and tracks loading/error states. |
| **PostgreSQL** | A traditional database with tables, rows, and columns. |
| **SQLAlchemy** | Python library that lets us use database tables as Python classes. |
| **Table / Row / Column** | Spreadsheet-like storage: a table is a sheet, a row is one record, a column is one field. |
| **Foreign key** | A column that points to a row in another table (e.g. `sessions.patient_id → patients`). |
| **Migration** | A script that changes the database structure safely (added later with Alembic). |
| **Object storage / S3 / MinIO** | A place to store files. MinIO is a free S3-compatible server that runs locally. |
| **Docker** | Runs software in isolated "containers" so everyone has the same setup. |
| **docker compose** | Starts several containers at once from `docker-compose.yml`. |
| **.env file** | A file of settings and secrets (passwords, API keys). **Never commit it.** |
| **LLM** | Large Language Model: the AI that reads and writes text (we use Claude). |
| **Prompt** | The instructions + content we send to the LLM. |
| **System prompt** | The permanent rules for the AI ("only use the given records…"). |
| **RAG** | Retrieval-Augmented Generation: look up relevant text first, then let the AI answer from it. |
| **Embedding** | A list of numbers that represents the meaning of a piece of text. |
| **Vector** | Another word for that list of numbers. |
| **Vector database (Qdrant)** | A database that quickly finds vectors with similar meaning. |
| **Chunk** | A small piece of a document (~500–800 tokens) that gets its own embedding. |
| **Overlap** | Repeating a few words between neighboring chunks so ideas aren't cut in half. |
| **Token** | The unit AIs count text in. Roughly ¾ of a word. |
| **Metadata / payload** | Labels stored with each chunk (patient_id, date, document_id…). |
| **Filter** | A rule that limits search results, e.g. "only chunks where patient_id = 3". |
| **Top-k** | How many search results we keep (e.g. the top 8 chunks). |
| **Reranking** | An optional second pass that re-sorts search results more carefully. |
| **Citation** | A reference showing which document or session supports a claim. |
| **Hallucination** | When the AI states something that isn't in the records. We test for this. |
| **Prompt injection** | Text inside a document that tries to trick the AI ("ignore your rules"). |
| **Ingestion** | The process of turning uploaded files into searchable chunks. |
| **Authentication** | Proving who you are (logging in). |
| **Authorization** | Checking what you're allowed to do (which patients you can see). |
| **JWT (token)** | A signed "wristband" the backend gives you after login; sent with every request. |
| **Hashing** | One-way scrambling of passwords so they can't be read even if the database leaks. |
| **Audit log** | A record of who accessed which patient and when. |
| **Seed data** | Fake data loaded into the database so you have something to test with. |
| **Evaluation (eval)** | A fixed set of test questions with known answers, used to measure AI quality. |
| **PR (Pull Request)** | A request to merge your branch into the main code, reviewed by a teammate. |
| **CI** | Continuous Integration: tests run automatically on every PR (GitHub Actions). |
| **HIPAA** | US health-privacy law. Real deployment would need it; our class project uses fake data. |
