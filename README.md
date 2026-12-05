# Disaster Aid Knowledge-Based System

Sistem berbasis pengetahuan yang menyimpulkan bantuan apa yang bisa diklaim korban bencana, dokumen yang kurang,
dan langkah selanjutnya, dari regulasi (UU 24/2007, PP 22/2008, Perbup Karawang 75/2015, Perbup Tabanan 9/2017,
Pergub Bali 4/2012). Representasi pengetahuan: FOL, aturan, taksonomi, dan knowledge graph Neo4j.

Laporan lengkap: [`docs/Final Project Report - Disaster Aid KBS.pdf`](docs/Final%20Project%20Report%20-%20Disaster%20Aid%20KBS.pdf).

## Cara menjalankan (Neo4j Desktop)

Database **tidak** ikut di repo. Setiap orang membangun graf-nya sendiri dari `kb/knowledge.yaml` dan `kb/cases.yaml`,
hasilnya sama persis.

1. **Prasyarat:** [Neo4j Desktop](https://neo4j.com/download/) dan Python 3.10+.
2. **Clone dan install:**
   ```
   git clone https://github.com/puspitawijayanti/fp-rsbp.git
   cd fp-rsbp
   pip install -r requirements.txt
   ```
3. **Buat instance di Neo4j Desktop:** Create instance (versi terbaru), isi password, lalu **Start** sampai status
   RUNNING. Catat password dan *Connection URI* (biasanya port 7687).
4. **Konfigurasi:** salin `.env.example` menjadi `.env`, isi `NEO4J_PASSWORD` dengan password instance kamu.
5. **Muat data ke graf:**
   ```
   python -m src.loader
   ```
   Ini membuat database `disasteraid`, lalu memuat 15 rule, 25 pasal, dokumen, prosedur, dan 8 kasus uji.
6. **Jalankan evaluasi** (juga membuat relasi hasil inferensi `ENTITLED_TO`, `UNMET`, `MISSING`):
   ```
   python -m tests.evaluate
   ```
   Hasil yang diharapkan: 8/8 kasus lolos.
7. **Jalankan web app:**
   ```
   python -m streamlit run app.py
   ```
   Buka http://localhost:8501. Dengan `?case=C6` di URL, kasus langsung teranalisis.

## Membuka graf di aplikasi Neo4j Desktop

Di Neo4j Desktop buka instance kamu, pilih **Query** (atau **Explore**), lalu pilih database **`disasteraid`**
(bukan `neo4j`). Query Q1-Q6, tampilan graf, dan cek knowledge base ada di `queries/queries.cypher`.
Contoh:

```cypher
MATCH (c:Case {id:'C6'})-[x:ENTITLED_TO|MISSING|UNMET]->(n) RETURN c, x, n;
```

## Peringatan

- `python -m src.loader` **menghapus semua isi database target** (`NEO4J_DATABASE`) sebelum memuat. Jangan arahkan
  ke database yang berisi pekerjaan lain. Defaultnya database khusus `disasteraid`.
- Jika instance kamu Neo4j Community (hanya satu database), set `NEO4J_DATABASE=neo4j` di `.env`.
- Jangan commit file `.env` (sudah ada di `.gitignore`).

## Struktur

```
kb/knowledge.yaml   regulasi, pasal (kutipan asli), rule, dokumen, prosedur, taksonomi
kb/cases.yaml       kasus uji dan jawaban yang diharapkan
src/                loader.py (memuat graf), inference.py (query Cypher Q1-Q6), db.py
tests/evaluate.py   evaluasi: precision/recall vs jawaban yang diharapkan
queries/            query Cypher untuk dicoba manual di Neo4j Desktop
app.py              web app Streamlit
docs/               laporan akhir (docx, pdf), proposal, screenshot
```

Informasi dari sistem ini bersifat awal dan bukan nasihat hukum. Kelayakan akhir ditetapkan BPBD, Dinsos, atau
instansi berwenang.
